"""Experiment 1 - frozen visual encoders + identical linear probe.

SYNTHETIC SMOKE TEST: frames come from `scenes.py` (procedurally drawn wheel-on-axle
attempts). Scores show whether a pipeline runs and what latency/VRAM cost is;
they are NOT evidence of real assembly-verification quality.

Usage (from benchmarks/laptop_4gb):  python vision/experiment.py dino|mobile|eff
"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import CACHE, MODELS, SEED, lat, model_meta, peak_mib, save, seed_all, timed
import numpy as np
import torch
from vision.scenes import LABELS, generate, split_of

key = sys.argv[1]
seed_all()
torch.backends.cudnn.benchmark = False
folder = MODELS[key][3]

t0 = time.perf_counter()
if key == 'dino':
    from transformers import AutoModel
    net = AutoModel.from_pretrained(folder)
    mean, std = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)
else:
    import timm
    cfg = json.loads((folder / 'config.json').read_text())
    net = timm.create_model(cfg['architecture'], pretrained=False, num_classes=0)
    from safetensors.torch import load_file
    sd = {k: v for k, v in load_file(folder / 'model.safetensors').items() if not k.startswith('classifier.')}
    missing, unexpected = net.load_state_dict(sd, strict=False)
    assert not missing and not unexpected, (missing, unexpected)
    mean, std = cfg['pretrained_cfg']['mean'], cfg['pretrained_cfg']['std']
net = net.requires_grad_(False).eval().half().cuda()
torch.cuda.synchronize()
load_s = time.perf_counter() - t0
torch.cuda.reset_peak_memory_stats()
mean_t = torch.tensor(mean, device='cuda', dtype=torch.float16).view(1, 3, 1, 1)
std_t = torch.tensor(std, device='cuda', dtype=torch.float16).view(1, 3, 1, 1)


@torch.inference_mode()
def encode(img):
    """uint8 HxWx3 -> feature vector. Includes host->device copy and device->host readback."""
    x = torch.from_numpy(img).cuda().permute(2, 0, 1).unsqueeze(0).half().div_(255)
    z = net((x - mean_t) / std_t)
    z = z.last_hidden_state[:, 0] if key == 'dino' else z   # DINOv2: CLS token
    return z.float().cpu().numpy()[0]


frames = list(generate())
for img, *_ in frames[:10]:          # warm-up (excluded)
    encode(img)
feats, times = [], []
for img, *_ in frames:
    f, t = timed(encode, img)
    feats.append(f); times.append(t)
X = np.stack(feats)
Y = np.array([f[1] for f in frames]); clip = np.array([f[2] for f in frames]); pos = np.array([f[3] for f in frames])
peak = peak_mib()
(CACHE / 'features').mkdir(exist_ok=True)
np.savez(CACHE / 'features' / f'{key}.npz', X=X, Y=Y, clip=clip, pos=pos, times=np.array(times))

from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from vision.metrics import frame_metrics

split = np.array([split_of(c) for c in clip])
tr, te = split == 'train', split == 'test'
probe = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=5000, random_state=SEED)).fit(X[tr], Y[tr])
pred = probe.predict(X[te])
row = dict(**model_meta(key), task='synthetic smoke test', precision='fp16', device=torch.cuda.get_device_name(0),
           batch=1, feature_dim=int(X.shape[1]), train_frames=int(tr.sum()), test_frames=int(te.sum()),
           **frame_metrics(Y[te], pred), **lat(times), latency_includes='H2D copy + normalize + forward + D2H',
           warmup=10, peak_alloc_MiB=peak, load_s=round(load_s, 2))
print(row)
save(f'vision_{key}', [row], dict(experiment='vision', data='synthetic scenes (vision/scenes.py), split by clip',
                                   labels=LABELS, classifier='StandardScaler + LogisticRegression(C=1, lbfgs)', seed=SEED))
