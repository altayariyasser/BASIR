"""Batch-one latency of the live path: processor, encoder, copy to host and one GRU step, plus video decoding. Usage: bench_latency.py ENCODER"""
import sys, time
import numpy as np, psutil, torch
from common import *; from extract import Encoder, decode; from experiments import Net, K, OUT
def main():
    e = sys.argv[1]; ram0 = psutil.Process().memory_info().rss; c = sorted(clips('validation'), key=lambda c: c['clip_id'])[0]; t = time.perf_counter(); x, _ = decode(str(ROOT / c['relative_path']), 320); dec = (time.perf_counter() - t) * 1000 / (len(x) * 2); torch.cuda.reset_peak_memory_stats(); E = Encoder(e); m = torch.load(OUT / f'action_gru_{e}.pt'); n = Net(len(m['mu']), m['hidden'], K, 0).cuda(); n.load_state_dict(m['states'][0]); n.eval(); mu, sd = m['mu'], m['sd']; h = None; T = []; H = []
    with torch.no_grad():
        for i in range(320):
            a = time.perf_counter(); f = torch.from_numpy(E(x[i][None])); b = time.perf_counter(); o, h = n(((f - mu) / sd).cuda()[None], h); o.argmax().item(); T.append((time.perf_counter() - a) * 1000); H.append((time.perf_counter() - b) * 1000)
    T, H = T[20:], H[20:]; r = dict(encoder=e, frames=len(T), total_p50_ms=np.percentile(T, 50), total_p95_ms=np.percentile(T, 95), action_head_p50_ms=np.percentile(H, 50), decode_ms_per_video_frame=dec, peak_vram_allocated_mib=torch.cuda.max_memory_allocated() // 2**20, vram_reserved_mib=torch.cuda.max_memory_reserved() // 2**20, process_ram_mib=psutil.Process().memory_info().rss // 2**20, batch_frames_per_s={f.stem: json.loads(f.read_text())['frames_per_s'] for f in (RES / 'extraction').glob(f'{e}_*.json')}); r = {k: round(v, 2) if isinstance(v, float) else v for k, v in r.items()}; dump(RES / f'latency/{e}.json', r); print(json.dumps(r))
if __name__ == '__main__': main()
