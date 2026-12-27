"""Experiment 2 - step-verification heads on a common frozen encoder.

Inputs: cached features from vision/experiment.py (.cache/features/<encoder>.npz).
SYNTHETIC SMOKE TEST (see vision/scenes.py) - not evidence of real-world quality.

Heads (per frame unless noted): single-frame logistic regression (baseline), random forest,
MLP, recent-frame voting over the baseline (causal, last 3 frames), causal GRU (past+current only).
Each head is scored twice: plain argmax, and with an acceptance gate (accept 'correct' only if
P(correct) >= tau; tau is the smallest value giving zero false completions on the VALIDATION clips).

Usage: python classification/experiment.py [dino|mobile|eff]   (default dino)
"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import CACHE, SEED, lat, save, seed_all
import numpy as np
import torch
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler
from vision.metrics import frame_metrics
from vision.scenes import LABELS, split_of

enc = sys.argv[1] if len(sys.argv) > 1 else 'dino'
FPS = 10   # assumed camera sampling (IndustReal RGB is 10 fps) for converting detection delay to seconds
VOTE_K = 3
seed_all()
torch.set_num_threads(4)
d = np.load(CACHE / 'features' / f'{enc}.npz')
X, Y, clip = d['X'], d['Y'], d['clip']
split = np.array([split_of(c) for c in clip])
scaler = StandardScaler().fit(X[split == 'train'])
Xs = scaler.transform(X).astype(np.float32)
clips = {s: [c for c in np.unique(clip) if split_of(c) == s] for s in ('train', 'val', 'test')}
idx = {c: np.where(clip == c)[0] for c in np.unique(clip)}   # frames already in temporal order


def segments(y):
    """Maximal runs of open (non-zero) labels = attempts that must stay open."""
    out, start = [], None
    for i, v in enumerate(list(y) + [0]):
        if v != 0 and start is None: start = i
        if v == 0 and start is not None: out.append((start, i)); start = None
    return out


def attempt_metrics(clip_list, preds):
    open_attempts = accepted = 0
    delays, missed = [], 0
    for c in clip_list:
        y, p = Y[idx[c]], preds[c]
        for s, e in segments(y):
            open_attempts += 1
            accepted += bool((p[s:e] == 0).any())
        err = np.where(y == 1)[0]
        if err.size:   # first mistake frame -> first frame flagged 'incorrect'
            seg_end = next(e for s, e in segments(y) if s <= err[0] < e)
            hit = np.where(p[err[0]:seg_end] == 1)[0]
            if hit.size: delays.append(int(hit[0]))
            else: missed += 1
    return dict(open_attempts=open_attempts, false_completion_attempts=accepted,
                attempt_false_completion_rate=accepted / open_attempts,
                mistakes=len(delays) + missed, mistakes_missed=missed,
                detect_delay_frames_mean=float(np.mean(delays)) if delays else None,
                detect_delay_frames_max=int(np.max(delays)) if delays else None,
                detect_delay_s_at_10fps_mean=float(np.mean(delays)) / FPS if delays else None)


def gate(probs, tau):
    p = probs.argmax(1)
    if tau is not None:
        nz = probs[:, 1:].argmax(1) + 1
        p = np.where((p == 0) & (probs[:, 0] < tau), nz, p)
    return p


def calibrate(val_probs):
    """Smallest tau with zero val false completions (frame level)."""
    for tau in np.linspace(0.5, 0.999, 500):
        if all(((gate(val_probs[c], tau) == 0) & (Y[idx[c]] != 0)).sum() == 0 for c in val_probs): return float(tau)
    return 1.0


def vote(probs):
    p = probs.argmax(1); out = []
    for i in range(len(p)):
        w = list(p[max(0, i - VOTE_K + 1):i + 1])
        counts = {v: w.count(v) for v in w}
        best = max(counts.values())
        out.append(next(v for v in reversed(w) if counts[v] == best))   # tie -> most recent
    return np.array(out)


class GRU(torch.nn.Module):
    def __init__(self, dim, hidden=64):
        super().__init__()
        self.inp = torch.nn.Sequential(torch.nn.Dropout(0.2), torch.nn.Linear(dim, hidden), torch.nn.ReLU())
        self.gru = torch.nn.GRU(hidden, hidden, batch_first=True)    # unidirectional = causal
        self.out = torch.nn.Linear(hidden, 4)

    def forward(self, x, h=None):
        z, h = self.gru(self.inp(x), h)
        return self.out(z), h


def train_gru():
    seed_all()
    m = GRU(Xs.shape[1]); opt = torch.optim.Adam(m.parameters(), 1e-3, weight_decay=1e-4)
    w = torch.tensor(1 / np.bincount(Y[split == 'train'], minlength=4).clip(1), dtype=torch.float32); w = w / w.sum() * 4
    lossf = torch.nn.CrossEntropyLoss(weight=w)
    rng = np.random.default_rng(SEED)
    for epoch in range(80):
        m.train()
        for c in rng.permutation(clips['train']):
            x = torch.from_numpy(Xs[idx[c]]).unsqueeze(0); y = torch.from_numpy(Y[idx[c]]).long()
            opt.zero_grad(); loss = lossf(m(x)[0][0], y); loss.backward(); opt.step()
    return m.eval()


# ---- fit heads ----
t0 = time.perf_counter()
tr = split == 'train'
heads = {
    'single_frame_logreg': LogisticRegression(C=1.0, max_iter=5000, random_state=SEED).fit(Xs[tr], Y[tr]),
    'random_forest': RandomForestClassifier(n_estimators=300, random_state=SEED, n_jobs=1).fit(Xs[tr], Y[tr]),
    'mlp': MLPClassifier((256,), alpha=1e-3, max_iter=600, early_stopping=False, random_state=SEED).fit(Xs[tr], Y[tr]),
}
gru = train_gru()
fit_s = time.perf_counter() - t0


def per_clip_probs(name, clip_list):
    out, times = {}, []
    for c in clip_list:
        xs = Xs[idx[c]]
        if name == 'gru':
            h, ps = None, []
            with torch.inference_mode():
                for x in xs:      # streaming: one frame at a time, carries hidden state (past + current only)
                    t = time.perf_counter(); o, h = gru(torch.from_numpy(x).view(1, 1, -1), h); ps.append(o.softmax(-1)[0, 0].numpy())
                    times.append((time.perf_counter() - t) * 1000)
            out[c] = np.stack(ps)
        else:
            m = heads['single_frame_logreg' if name == 'recent_vote' else name]; ps = []
            for x in xs:
                t = time.perf_counter(); ps.append(m.predict_proba(x[None])[0]); times.append((time.perf_counter() - t) * 1000)
            out[c] = np.stack(ps)
    return out, times


rows = []
for name in ['single_frame_logreg', 'recent_vote', 'random_forest', 'mlp', 'gru']:
    val_p, _ = per_clip_probs(name, clips['val'])
    test_p, times = per_clip_probs(name, clips['test'])
    for mode in ('argmax', 'val_gate'):
        tau = calibrate(val_p) if mode == 'val_gate' else None
        if name == 'recent_vote':
            if tau is not None:   # gate each frame, then vote over gated labels
                preds = {c: vote(np.eye(4)[gate(test_p[c], tau)]) for c in test_p}
            else:
                preds = {c: vote(test_p[c]) for c in test_p}
        else:
            preds = {c: gate(test_p[c], tau) for c in test_p}
        y = np.concatenate([Y[idx[c]] for c in clips['test']]); p = np.concatenate([preds[c] for c in clips['test']])
        rows.append(dict(encoder=enc, head=name, acceptance=mode, tau=tau, test_clips=len(clips['test']), test_frames=int(y.size),
                         **frame_metrics(y, p), **attempt_metrics(clips['test'], preds),
                         **lat(times, 'head_'), head_device='CPU (4 threads)', causal=True))
        print({k: rows[-1][k] for k in ('head', 'acceptance', 'macro_f1', 'false_completion_rate', 'attempt_false_completion_rate', 'detect_delay_frames_mean', 'head_median_ms')}, flush=True)

save(f'classification_{enc}', rows, dict(
    experiment='classification', data='synthetic scenes, split by whole clip (train/val/test = 3/1/1 of clips)',
    encoder_features=f'.cache/features/{enc}.npz (fp16 GPU encoder, see vision_{enc})', labels=LABELS, seed=SEED,
    vote_window=VOTE_K, assumed_fps_for_delay=FPS, gru='Linear(·,64)+GRU(64), 80 epochs Adam 1e-3, class-weighted CE, CPU',
    fit_seconds_all_heads=round(fit_s, 1),
    definitions=dict(false_completion_rate='frames labeled open (incorrect/missing/obscured) predicted correct / all open frames',
                     attempt_false_completion_rate='open segments where any frame is accepted as correct / all open segments',
                     detect_delay_frames='frames from first incorrect-label frame to first frame predicted incorrect')))
