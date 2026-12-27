"""Frozen visual features at the existing 5 Hz timestamps. Usage: extract.py ENCODER SPLIT[,SPLIT] [--limit N]
Resumable: one file per clip. The encoder sees pixels only, and each timestamp uses the newest frame at or before it. Video decoding runs in parallel processes; the GPU runs one encoder."""
import argparse, glob, hashlib, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from common import *
ENC = {'dinov2-base': ('facebook/dinov2-base', 'f9e44c814b77203eaa57a6bdbbd535f21ede1415'), 'dinov2-small': ('facebook/dinov2-small', 'ed25f3a31f01632728cabb09d1542f84ab7b0056'), 'siglip-base': ('google/siglip-base-patch16-224', '7fd15f0689c79d79e38b1c2e2e2370a7bf2761ed')}
def find(name):
    """Local model folder: BASIR_MODEL_<NAME> or the Hugging Face cache."""
    e = os.environ.get('BASIR_MODEL_' + name.upper().replace('-', '_')); hub = Path(os.environ.get('HF_HOME') or Path.home() / '.cache/huggingface') / 'hub'
    return Path(e) if e else Path((glob.glob(str(hub / ('models--' + ENC[name][0].replace('/', '--')) / 'snapshots' / ENC[name][1])) or [sys.exit(f'{name}: revision {ENC[name][1]} is not in the cache; set BASIR_MODEL_{name.upper().replace("-", "_")}')])[0])
def decode(path, n):
    """Frames for timestamps 0, 200, 400 ... ms. Returns (uint8 [n, H, W, 3], source time of each frame in ms)."""
    import av
    out, at = [], []; last = None
    with av.open(path) as v:
        s = v.streams.video[0]; s.thread_count = 2
        for f in v.decode(s):
            ms = round(float(f.pts * f.time_base) * 1000)
            while len(out) < n and last is not None and len(out) * 200 < ms: out.append(last[0].to_ndarray(format='rgb24')); at.append(last[1])
            last = (f, ms)
            if len(out) >= n: break
    while len(out) < n: out.append(last[0].to_ndarray(format='rgb24')); at.append(last[1])
    return np.stack(out), np.array(at)
class Encoder:
    def __init__(s, name):
        import torch; from transformers import AutoImageProcessor, AutoModel
        s.t = torch; d = find(name); s.siglip = name.startswith('siglip'); m = AutoModel.from_pretrained(d, dtype=torch.float16); s.m = (m.vision_model if s.siglip else m).eval().cuda(); s.p = AutoImageProcessor.from_pretrained(d, use_fast=True); s.dir = d
    def __call__(s, x):  # x: uint8 [B, H, W, 3] -> [B, 2D]: image token (or pooled output) and mean of the patch tokens
        with s.t.inference_mode():
            q = s.p(images=s.t.from_numpy(x).permute(0, 3, 1, 2).cuda(), return_tensors='pt', device='cuda')['pixel_values'].half(); o = s.m(pixel_values=q); h = o.last_hidden_state; return s.t.cat([o.pooler_output, h.mean(1)] if s.siglip else [h[:, 0], h[:, 1:].mean(1)], 1).float().cpu().numpy()
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('encoder', choices=ENC); ap.add_argument('splits'); ap.add_argument('--limit', type=int); a = ap.parse_args(); import psutil, torch
    D = CACHE / 'features' / a.encoder; D.mkdir(parents=True, exist_ok=True); P = {s: plan(s) for s in a.splits.split(',')}; J = [(c, len(P[s][c['clip_id']])) for s in P for c in clips(s) if not (D / f"{c['clip_id']}.npy").exists()][:a.limit]
    if not J: return print(a.encoder, 'nothing to do')
    E = Encoder(a.encoder); E(np.zeros((8, 480, 480, 3), np.uint8)); torch.cuda.reset_peak_memory_stats(); t = time.time(); n = 0; gpu = 0; lag = 0
    with ProcessPoolExecutor(4) as pool:
        q = []; it = iter(J)
        def push():
            if (j := next(it, None)): q.append((j[0], pool.submit(decode, str(ROOT / j[0]['relative_path']), j[1])))
        [push() for _ in range(5)]
        while q:
            c, f = q.pop(0); x, at = f.result(); push(); g = time.time(); y = np.concatenate([E(x[i:i + 128]) for i in range(0, len(x), 128)]); gpu += time.time() - g; d = np.arange(len(x)) * 200 - at; assert (d >= 0).all(); lag = max(lag, int(d.max())); assert np.isfinite(y).all()
            tmp = D / f"{c['clip_id']}.tmp.npy"; np.save(tmp, y.astype(np.float16)); tmp.replace(D / f"{c['clip_id']}.npy"); n += len(x)
            if psutil.virtual_memory().available < 3 * 2**30: raise SystemExit('stopped: less than 3 GiB of RAM free')
    s = time.time() - t; r = dict(encoder=a.encoder, model=ENC[a.encoder][0], revision=ENC[a.encoder][1], weights_sha256=hashlib.sha256((E.dir / 'model.safetensors').read_bytes()).hexdigest(), feature_size=int(y.shape[1]), splits=a.splits, clips=len(J), frames=n, seconds=round(s, 1), frames_per_s=round(n / s), gpu_frames_per_s=round(n / gpu), peak_vram_mib=torch.cuda.max_memory_allocated() // 2**20, oldest_frame_used_ms=lag); print(json.dumps(r))
    if not a.limit: dump(RES / f"extraction/{a.encoder}_{a.splits.replace(',', '_')}.json", r)
if __name__ == '__main__': main()
