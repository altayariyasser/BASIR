"""Action recognition and whole-recording mistake detection on frozen features.
Usage: experiments.py actions|mistakes|folds, then missing   choose settings on validation and freeze them
       experiments.py test                     score the frozen choices on test data, once
Models see visual features only. GRUs run forward in time. Labels come from the plan files and are used for training and scoring."""
import hashlib, sys, time
import numpy as np, torch, torch.nn.functional as F
from sklearn.metrics import roc_auc_score
from common import *
CFG = json.loads((HERE / 'configs/candidates.json').read_text('utf8')); DEV = 'cuda'; OUT = CACHE / 'models'; OUT.mkdir(parents=True, exist_ok=True); FREEZE = HERE / 'configs/frozen'; V = vocabulary(); K = len(V); CT = np.array([TASKS.index(v[0]) for v in V])
torch.backends.cudnn.deterministic = True; META = {c['clip_id']: c for c in clips()}
def feats(enc, ids): return [torch.from_numpy(np.load(CACHE / f'features/{enc}/{i}.npy').astype(np.float32)) for i in ids]
def norm(X): a = torch.cat(X); return a.mean(0), a.std(0) + 1e-3
# ---- metrics
def f1s(y, p, classes): return np.array([2 * (t := ((y == c) & (p == c)).sum()) / max(1, (y == c).sum() + (p == c).sum()) if (y == c).any() else np.nan for c in classes])
def macro(y, p, classes=range(K)): return float(np.nanmean(f1s(y, p, classes)))
def binary(y, p):
    y, p = np.asarray(y, bool), np.asarray(p, bool); tp, fp, fn, tn = int((y & p).sum()), int((~y & p).sum()), int((y & ~p).sum()), int((~y & ~p).sum()); pr, rc, sp = tp / max(1, tp + fp), tp / max(1, tp + fn), tn / max(1, tn + fp)
    return dict(n=len(y), mistakes=int(y.sum()), precision=pr if tp + fp else None, recall=rc, f1=2 * tp / max(1, 2 * tp + fp + fn), balanced_accuracy=(rc + sp) / 2, missed_mistakes=fn, false_alarms=fp, correct_recordings=fp + tn, true_positives=tp)
def auroc(y, s): return float(roc_auc_score(y, s)) if len(set(y)) == 2 else None
# ---- actions
def softmax_lr(X, y, l2, bal):
    w = torch.bincount(y, minlength=K).float(); w = (len(y) / K / w.clamp(min=1)) if bal else torch.ones(K, device=DEV); W = torch.zeros(X.shape[1] + 1, K, device=DEV, requires_grad=True); o = torch.optim.LBFGS([W], max_iter=150, history_size=10, line_search_fn='strong_wolfe')
    def c(): o.zero_grad(); l = F.cross_entropy(X @ W[:-1] + W[-1], y, weight=w) + l2 * W[:-1].square().sum() / 2; l.backward(); return l
    o.step(c); return W.detach()
def smooth(L, s):  # mean of the current and past logits only
    n = max(1, int(s * 5)); c = torch.cat([torch.zeros_like(L[:1]), L.cumsum(0)]); i = torch.arange(1, len(L) + 1, device=L.device); j = (i - n).clamp(min=0); return (c[i] - c[j]) / (i - j)[:, None]
class Net(torch.nn.Module):
    def __init__(s, d, h, k, drop): super().__init__(); s.i = torch.nn.Linear(d, h); s.g = torch.nn.GRU(h, h, batch_first=True); s.o = torch.nn.Linear(h, k); s.d = torch.nn.Dropout(drop)
    def forward(s, x, state=None): h, state = s.g(s.d(F.relu(s.i(s.d(x)))), state); return s.o(s.d(h)), state
def pad(X): return torch.nn.utils.rnn.pad_sequence(X, batch_first=True)
def labels(split, ids): P = plan(split); return [torch.tensor([r[1] for r in P[i]]) for i in ids]
def action_gru(Xt, yt, Xv, yv, h, seed, q):
    torch.manual_seed(seed); m = Net(Xt[0].shape[1], h, K, q['dropout']).to(DEV); o = torch.optim.AdamW(m.parameters(), q['learning_rate'], weight_decay=q['weight_decay']); best = (-1, 0, None); g = np.random.default_rng(seed); A, B = pad(Xv), np.concatenate([y.cpu().numpy() for y in yv]); lens = [len(x) for x in Xv]
    for e in range(q['epochs']):
        m.train()
        for b in np.array_split(g.permutation(len(Xt)), 16):
            x = pad([Xt[i] for i in b]); y = torch.nn.utils.rnn.pad_sequence([yt[i] for i in b], batch_first=True, padding_value=-1); o.zero_grad(); l = F.cross_entropy(m(x + q['input_noise'] * torch.randn_like(x))[0].flatten(0, 1), y.flatten(), ignore_index=-1); l.backward(); torch.nn.utils.clip_grad_norm_(m.parameters(), 1); o.step()
        m.eval()
        with torch.no_grad(): L = m(A)[0]
        p = torch.cat([L[i, :n].argmax(1) for i, n in enumerate(lens)]).cpu().numpy(); s = macro(B[B >= 0], p[B >= 0])
        if s > best[0]: best = (s, e + 1, {k: v.clone() for k, v in m.state_dict().items()})
    return best
def actions():
    ids = {s: [c['clip_id'] for c in clips(s)] for s in ('train', 'validation')}; yt, yv = [[y.to(DEV) for y in labels(s, ids[s])] for s in ids]; Yt = torch.cat(yt); Yv = torch.cat(yv).cpu().numpy(); ok = Yv >= 0; log = []; chosen = {}
    for enc in CFG['encoders']:
        T0 = time.time(); X = feats(enc, ids['train']); mu, sd = norm(X); Xt = [((x - mu) / sd).to(DEV) for x in X]; Xv = [((x - mu) / sd).to(DEV) for x in feats(enc, ids['validation'])]; XT = torch.cat(Xt)[Yt >= 0]; best = {}
        for l2 in CFG['actions']['linear']['l2']:
            for bal in CFG['actions']['linear']['class_weights']:
                W = softmax_lr(XT, Yt[Yt >= 0], l2, bal)
                for s in CFG['actions']['smoothing_seconds']:
                    f = macro(Yv[ok], torch.cat([smooth(x @ W[:-1] + W[-1], s).argmax(1) for x in Xv]).cpu().numpy()[ok]); kind = 'smoothed' if s else 'linear'; log.append(dict(encoder=enc, kind=kind, l2=l2, class_weights=bal, smoothing_s=s, validation_macro_f1=f))
                    if f > best.get(kind, (0,))[0]: best[kind] = (f, dict(l2=l2, class_weights=bal, smoothing_s=s), W)
        for kind, (f, c, W) in best.items(): torch.save(dict(W=W.cpu(), mu=mu, sd=sd, **c), OUT / f'action_{kind}_{enc}.pt'); chosen[f'{kind}/{enc}'] = dict(settings=c, validation_macro_f1=f)
        q = CFG['actions']['gru']; r = {h: [action_gru(Xt, yt, Xv, yv, h, s, q) for s in q['seeds']] for h in q['hidden']}; h = max(r, key=lambda h: np.mean([b[0] for b in r[h]])); log += [dict(encoder=enc, kind='gru', hidden=k, seed=s, epoch=b[1], validation_macro_f1=b[0]) for k in r for s, b in zip(q['seeds'], r[k])]
        torch.save(dict(states=[{k: v.cpu() for k, v in b[2].items()} for b in r[h]], hidden=h, mu=mu, sd=sd), OUT / f'action_gru_{enc}.pt'); chosen[f'gru/{enc}'] = dict(settings=dict(hidden=h, epochs=[b[1] for b in r[h]]), validation_macro_f1=float(np.mean([b[0] for b in r[h]])), per_seed=[b[0] for b in r[h]]); print(enc, round(time.time() - T0), 's', {k: round(v['validation_macro_f1'], 3) for k, v in chosen.items() if enc in k}, flush=True)
    freeze('actions', dict(chosen=chosen, winner=max(chosen, key=lambda k: chosen[k]['validation_macro_f1']))); dump(RES / 'actions_validation.json', log)
# ---- mistakes
def pool(x): return torch.cat([x.mean(0), x.std(0)])
def duration(i, stats=None): c = META[i]; v = np.log(float(c['duration_s'])); return (v - stats[c['task']][0]) / stats[c['task']][1] if stats else v
def logreg(X, y, l2):
    w = torch.zeros(X.shape[1] + 1, device=X.device, dtype=torch.float64, requires_grad=True); X = X.double(); t = y.double(); p = t.mean(); cw = torch.where(t > 0, .5 / p, .5 / (1 - p)); o = torch.optim.LBFGS([w], max_iter=200, line_search_fn='strong_wolfe')
    def c(): o.zero_grad(); l = F.binary_cross_entropy_with_logits(X @ w[:-1] + w[-1], t, weight=cw) + l2 * w[:-1].square().sum() / 2; l.backward(); return l
    o.step(c); return w.detach()
def threshold(y, s):
    y = np.asarray(y); u = np.unique(s); c = np.concatenate([[u[0] - 1e-6], (u[1:] + u[:-1]) / 2, [u[-1] + 1e-6]]); b = [binary(y, s > t)['balanced_accuracy'] for t in c]; m = max(b); return float(np.median([t for t, q in zip(c, b) if q >= m - 1e-9]))
def clip_gru(Xt, yt, seed, q, marks):
    torch.manual_seed(seed); m = Net(Xt[0].shape[1], q['hidden'][0], 1, q['dropout']).to(DEV); o = torch.optim.AdamW(m.parameters(), q['learning_rate'], weight_decay=q['weight_decay']); g = np.random.default_rng(seed); out = {}; w = torch.tensor((1 - yt.float().mean()) / yt.float().mean(), device=DEV)
    for e in range(max(marks)):
        m.train()
        for b in np.array_split(g.permutation(len(Xt)), max(1, len(Xt) // 8)): o.zero_grad(); z = torch.stack(score_gru(m, [Xt[i] + q['input_noise'] * torch.randn_like(Xt[i]) for i in b])); F.binary_cross_entropy_with_logits(z, yt[b].float(), pos_weight=w).backward(); torch.nn.utils.clip_grad_norm_(m.parameters(), 1); o.step()
        if e + 1 in marks: out[e + 1] = {k: v.clone() for k, v in m.state_dict().items()}
    return out
def score_gru(m, X): L = m(pad(X))[0][..., 0]; return [L[i, :len(x)].mean() for i, x in enumerate(X)]
def fit_mistakes(tr, va, tag, known_task):
    """Selects every pipeline on the given training and validation clips only. Returns frozen settings."""
    yt, yv = [np.array([int(META[i]['has_mistake']) for i in s]) for s in (tr, va)]; Yt = torch.tensor(yt, device=DEV); res = {}; blob = {}
    st = {t: (np.mean(v), np.std(v) + 1e-6) for t in {META[i]['task'] for i in tr} if (v := [duration(i) for i in tr if META[i]['task'] == t])} if known_task else None; A = torch.tensor([[duration(i, st)] for i in tr], device=DEV); a, b = A.mean(0), A.std(0); w = logreg((A - a) / b, Yt, .01); s = (((torch.tensor([[duration(i, st)] for i in va], device=DEV) - a) / b) @ w[:-1] + w[-1]).cpu().numpy(); res['duration'] = dict(settings={}, validation_auroc=auroc(yv, s), threshold=threshold(yv, s)); blob['duration'] = dict(st=st, a=a.cpu(), b=b.cpu(), w=w.cpu())
    for enc in CFG['encoders']:
        Rt, Rv = feats(enc, tr), feats(enc, va)
        for kind, cut in (('pooled', None), ('first2s', 10)):  # first2s is a shortcut diagnostic, never a candidate
            Pt, Pv = [torch.stack([pool(x[:cut]) for x in R]).to(DEV) for R in (Rt, Rv)]; mu, sd = Pt.mean(0), Pt.std(0) + 1e-3; best = None
            for l2 in CFG['mistakes']['pooled']['l2']:
                w = logreg((Pt - mu) / sd, Yt, l2); s = (((Pv - mu) / sd).double() @ w[:-1] + w[-1]).cpu().numpy(); u = auroc(yv, s)
                if best is None or u > best[0] or (u == best[0] and l2 > best[1]): best = (u, l2, w, s)
            res[f'{kind}/{enc}'] = dict(settings=dict(l2=best[1]), validation_auroc=best[0], threshold=threshold(yv, best[3])); blob[f'{kind}/{enc}'] = dict(mu=mu.cpu(), sd=sd.cpu(), w=best[2].cpu())
        q = CFG['mistakes']['gru']; mu, sd = norm(Rt); Xt, Xv = [[((x[::5 // q['rate_hz']] - mu) / sd).to(DEV) for x in R] for R in (Rt, Rv)]; M = [clip_gru(Xt, Yt, s, q, q['epochs']) for s in q['seeds']]; best = None
        for e in q['epochs']:
            s = np.mean([run_clip(M[j][e], Xv, q) for j in range(len(M))], 0); u = auroc(yv, s)
            if best is None or u > best[0]: best = (u, e, s)
        res[f'gru/{enc}'] = dict(settings=dict(epochs=best[1]), validation_auroc=best[0], threshold=threshold(yv, best[2])); blob[f'gru/{enc}'] = dict(mu=mu, sd=sd, states=[{k: v.cpu() for k, v in M[j][best[1]].items()} for j in range(len(M))])
    torch.save(blob, OUT / f'mistakes_{tag}.pt'); cand = [k for k in res if k.startswith(('pooled', 'gru'))]; maj = int(yt.mean() >= .5)
    for k in res:
        s = score_clips(k, blob, va); res[k]['validation'] = binary(yv, s > res[k]['threshold'])
    print(tag, {k: (round(v['validation_auroc'], 2), round(v['validation']['balanced_accuracy'], 2)) for k, v in res.items()}, flush=True); return dict(pipelines=res, winner=max(cand, key=lambda k: res[k]['validation_auroc']), majority=maj, development_tasks=sorted({META[i]['task'] for i in tr + va}))
def run_clip(state, X, q):
    m = Net(X[0].shape[1], q['hidden'][0], 1, q['dropout']).to(DEV); m.load_state_dict(state); m.eval()
    with torch.no_grad(): return torch.stack(score_gru(m, X)).cpu().numpy()
def score_clips(k, blob, ids):
    b = blob[k]; kind, _, enc = k.partition('/')
    if kind == 'duration': return ((torch.tensor([[duration(i, b['st'])] for i in ids]) - b['a']) / b['b'] @ b['w'][:-1] + b['w'][-1]).numpy()
    R = feats(enc, ids)
    if kind == 'gru': q = CFG['mistakes']['gru']; X = [((x[::5 // q['rate_hz']] - b['mu']) / b['sd']).to(DEV) for x in R]; return np.mean([run_clip(s, X, q) for s in b['states']], 0)
    P = torch.stack([pool(x[:10 if kind == 'first2s' else None]) for x in R]); return (((P - b['mu']) / b['sd']).double() @ b['w'][:-1] + b['w'][-1]).numpy()
def freeze(name, x): dump(FREEZE / f'{name}.json', x)
def mistakes(): freeze('mistakes', fit_mistakes([c['clip_id'] for c in clips('train')], [c['clip_id'] for c in clips('validation')], 'standard', True))
def folds():
    r = {}
    for t in TASKS: f = fold(t); r[t] = fit_mistakes(f['train'], f['validation'], 'unseen_' + t, False); assert t not in r[t]['development_tasks']
    freeze('unseen_task', r)
# ---- missing steps
def step_runs(split, ids):
    """Longest run in seconds of each step of the known task, per recording, from causal predictions."""
    z = json.loads((FREEZE / 'actions.json').read_text('utf8')); k = max((k for k in z['chosen'] if k.startswith('gru/')), key=lambda k: z['chosen'][k]['validation_macro_f1']); m = torch.load(OUT / f"action_gru_{k.split('/')[1]}.pt"); N = []; R = []
    for s in m['states']: n = Net(len(m['mu']), m['hidden'], K, 0).to(DEV); n.load_state_dict(s); N.append(n.eval())
    for i, x in zip(ids, feats(k.split('/')[1], ids)):
        with torch.no_grad(): p = torch.stack([n(((x - m['mu']) / m['sd']).to(DEV)[None])[0][0].softmax(1) for n in N]).mean(0).cpu().numpy()
        C = np.where(CT == TASKS.index(META[i]['task']))[0]; q = C[p[:, C].argmax(1)]; b = {c: 0 for c in C}; run = 0
        for j, c in enumerate(q): run = run + 1 if j and q[j - 1] == c else 1; b[c] = max(b[c], run)
        R.append({int(c): v / 5 for c, v in b.items()})
    return k, R
def missing():
    ids = [c['clip_id'] for c in clips('validation')]; y = np.array([int(META[i]['has_mistake']) for i in ids]); k, R = step_runs('validation', ids); S = {t: binary(y, [min(r.values()) < t for r in R]) for t in CFG['missing_step']['seconds']}; t = max(S, key=lambda t: S[t]['balanced_accuracy']); freeze('missing_step', dict(action_model=k, seconds=t, validation=S[t], all_settings={str(t): round(v['balanced_accuracy'], 3) for t, v in S.items()})); print(k, t, S[t], {t: round(v['balanced_accuracy'], 2) for t, v in S.items()})
# ---- test
def boot(fn, n, groups=None, B=1000): g = np.random.default_rng(0); v = [x for _ in range(B) if (x := fn(g.integers(0, n, n))) is not None and np.isfinite(x)]; return [float(np.quantile(v, .025)), float(np.quantile(v, .975))]
def test():
    Z = {f.stem: json.loads(f.read_text('utf8')) for f in FREEZE.glob('*.json')}; files = sorted(OUT.glob('*.pt')); assert {'actions', 'mistakes', 'unseen_task', 'missing_step'} <= set(Z); ids = [c['clip_id'] for c in clips('test')]; Y = [y.numpy() for y in labels('test', ids)]; yy = np.concatenate(Y); ok = yy >= 0; cid = np.repeat(np.arange(len(ids)), [len(y) for y in Y])[ok]; A = {}; tk = [TASKS.index(META[i]['task']) for i in ids]
    trn = torch.cat(labels('train', [c['clip_id'] for c in clips('train')])); top = int(torch.bincount(trn[trn >= 0]).argmax()); y = yy[ok]
    def report(P, extra):  # P: list of per-clip logits
        p = torch.cat([l.argmax(1) for l in P]).cpu().numpy()[ok]; mask = [torch.tensor(np.where(CT == t, 0., -1e9), device=l.device, dtype=l.dtype) for l, t in zip(P, tk)]; pk = torch.cat([(l + m).argmax(1) for l, m in zip(P, mask)]).cpu().numpy()[ok]; yt_ = CT[y]; C = np.zeros((len(ids), K, 3)); np.add.at(C, (cid, y, 0), y == p); np.add.at(C, (cid, y, 1), 1); np.add.at(C, (cid, p, 2), 1)
        def mf(i): s = C[i].sum(0); return float(np.nanmean(np.where(s[:, 1] > 0, 2 * s[:, 0] / np.maximum(1, s[:, 1] + s[:, 2]), np.nan)))
        return dict(macro_f1=macro(y, p), ci95=boot(mf, len(ids)), accuracy=float((y == p).mean()), macro_f1_task_known=macro(y, pk), per_task={t: dict(timestamps=int((yt_ == j).sum()), macro_f1=float(np.nanmean(f1s(y, p, np.where(CT == j)[0]))), macro_f1_task_known=float(np.nanmean(f1s(y, pk, np.where(CT == j)[0])))) for j, t in enumerate(TASKS)}, per_class={f'{V[c][0]}: {V[c][2]}': [round(float(f), 3), int((y == c).sum())] for c, f in enumerate(f1s(y, p, range(K)))}, **extra), p
    conf = None
    for enc in CFG['encoders']:
        X = feats(enc, ids)
        for kind in ('linear', 'smoothed'): m = torch.load(OUT / f'action_{kind}_{enc}.pt'); W = m['W'].to(DEV); A[f'{kind}/{enc}'], p = report([smooth(((x - m['mu']) / m['sd']).to(DEV) @ W[:-1] + W[-1], m['smoothing_s']) for x in X], dict(validation=Z['actions']['chosen'][f'{kind}/{enc}']['validation_macro_f1']))
        m = torch.load(OUT / f'action_gru_{enc}.pt'); L = []
        for s in m['states']:
            n = Net(X[0].shape[1], m['hidden'], K, 0).to(DEV); n.load_state_dict(s); n.eval()
            with torch.no_grad(): L.append([n(((x - m['mu']) / m['sd']).to(DEV)[None])[0][0] for x in X])
        seeds = [report(l, {})[0]['macro_f1'] for l in L]; A[f'gru/{enc}'], p = report([torch.stack([l[i].softmax(1) for l in L]).mean(0).log() for i in range(len(X))], dict(validation=Z['actions']['chosen'][f'gru/{enc}']['validation_macro_f1'], macro_f1_each_seed=seeds, note='mean of three seeds'))
    maj = dict(macro_f1=macro(y, np.full_like(y, top)), accuracy=float((y == top).mean()))
    def clipwise(z, tag, ids):
        b = torch.load(OUT / f'mistakes_{tag}.pt', weights_only=False)  # our own file
        yb = np.array([int(META[i]['has_mistake']) for i in ids]); R = {}
        for k in ['majority', *z['pipelines']]:
            s = np.full(len(ids), float(z['majority'])) if k == 'majority' else score_clips(k, b, ids); p = s > (.5 if k == 'majority' else z['pipelines'][k]['threshold']); R[k] = binary(yb, p) | dict(auroc=None if k == 'majority' else auroc(yb, s), balanced_accuracy_ci95=boot(lambda i: binary(yb[i], p[i])['balanced_accuracy'] if 0 < yb[i].sum() < len(i) else None, len(ids)), per_task={t: binary(yb[j], p[j]) for t in TASKS if len(j := np.array([n for n, i in enumerate(ids) if META[i]['task'] == t], int))}, predictions=[int(q) for q in p])
        return dict(selected=z['winner'], results=R, clip_ids=ids, truth=[int(v) for v in yb])
    M = clipwise(Z['mistakes'], 'standard', ids); U = {t: clipwise(Z['unseen_task'][t], 'unseen_' + t, fold(t)['test']) for t in TASKS}
    pooled = {}; kk, R = step_runs('test', ids); assert kk == Z['missing_step']['action_model']; yb = np.array(M['truth']); p = np.array([min(r.values()) < Z['missing_step']['seconds'] for r in R]); M['results']['missing_step'] = binary(yb, p) | dict(auroc=None, balanced_accuracy_ci95=boot(lambda i: binary(yb[i], p[i])['balanced_accuracy'] if 0 < yb[i].sum() < len(i) else None, len(ids)), per_task={t: binary(yb[j], p[j]) for t in TASKS if len(j := np.array([n for n, i in enumerate(ids) if META[i]['task'] == t], int))}, predictions=[int(q) for q in p])
    tg = {(r['clip_id'], int(r['step_index'])): r for r in table(PREP / 'step_targets.csv')}; G = [(tg[i, V[c][1]]['interval_count'] == '0', v < Z['missing_step']['seconds']) for i, r in zip(ids, R) if META[i]['has_step_targets'] == '1' for c, v in r.items()]; M['skipped_steps'] = dict(note='steps without any reference interval, in recordings that have step targets') | binary([a for a, _ in G], [b for _, b in G])
    for k in ['majority', 'duration', 'selected']: tr = sum((U[t]['truth'] for t in TASKS), []); pr = sum((U[t]['results'][U[t]['selected'] if k == 'selected' else k]['predictions'] for t in TASKS), []); pooled[k] = binary(tr, pr)
    dump(RES / 'test_results.json', dict(frozen_selection_sha256={f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(FREEZE.glob('*.json'))}, models_sha256={f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in files}, actions=dict(selected=Z['actions']['winner'], majority=maj, results=A), mistakes=M, unseen_task=dict(folds=U, all_folds=pooled)))
    print('actions majority', maj); [print(k, round(v['validation'], 3), round(v['macro_f1'], 3), [round(c, 3) for c in v['ci95']], round(v['accuracy'], 3), 'task known', round(v['macro_f1_task_known'], 3)) for k, v in A.items()]; sh = lambda r: (r['auroc'] and round(r['auroc'], 2), 'BA', round(r['balanced_accuracy'], 2), 'miss', f"{r['missed_mistakes']}/{r['mistakes']}", 'false', f"{r['false_alarms']}/{r['correct_recordings']}")
    [print('mistakes', k, sh(r)) for k, r in M['results'].items()]; print('selected', M['selected']); [print('unseen', t, U[t]['selected'], sh(U[t]['results'][U[t]['selected']]), 'majority', sh(U[t]['results']['majority'])) for t in TASKS]; print(pooled)
if __name__ == '__main__': t = time.time(); globals()[sys.argv[1]](); print(sys.argv[1], 'took', round(time.time() - t), 's')
