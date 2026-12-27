"""Plays one recording at real speed and prints one JSON line per 200 ms. Only the current frame and the model's own past state are used. No label file is opened.
Usage: vision_worker.py VIDEO TASK_INDEX ENCODER"""
import base64, io, json, sys, time
import av, numpy as np, torch
from PIL import Image
from extract import Encoder; from experiments import Net, K, CT, OUT
def main():
    path, task, enc = sys.argv[1], int(sys.argv[2]), sys.argv[3]; E = Encoder(enc); m = torch.load(OUT / f'action_gru_{enc}.pt'); N = []
    for s in m['states']: n = Net(len(m['mu']), m['hidden'], K, 0).cuda(); n.load_state_dict(s); N.append(n.eval())
    H = [None] * len(N); C = np.where(CT == task)[0]; blank = np.zeros((1, 480, 480, 3), np.uint8)
    for _ in range(10): E(blank)
    say = lambda **k: print(json.dumps(k), flush=True); v = av.open(path); it = v.decode(video=0); say(ready=True, vram_mib=torch.cuda.memory_reserved() // 2**20); sys.stdin.readline(); t0 = time.time(); skipped = 0
    for i, f in enumerate(it):
        ms = round(float(f.pts * f.time_base) * 1000); due = t0 + ms / 1000
        if ms % 200: continue
        if time.time() - due > .4: skipped += 1; continue  # too late: drop the frame, as a live camera would
        time.sleep(max(0, due - time.time())); x = f.to_ndarray(format='rgb24')
        with torch.no_grad():
            z = ((torch.from_numpy(E(x[None])) - m['mu']) / m['sd']).cuda()[None]; P = []
            for j, n in enumerate(N): o, H[j] = n(z, H[j]); P.append(o[0, 0].softmax(0))
            p = torch.stack(P).mean(0).cpu().numpy()[C]
        p = p / p.sum(); b = io.BytesIO(); Image.fromarray(x).save(b, 'JPEG', quality=92); say(ms=ms, due=due, done=time.time(), step=int(p.argmax()), p=float(p.max()), jpeg=base64.b64encode(b.getvalue()).decode())
    say(end=True, skipped=skipped)
if __name__ == '__main__': main()
