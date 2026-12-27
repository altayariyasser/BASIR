"""How often does the local vision model agree with a wrong result? Usage: evaluate_reviewer.py OLLAMA_MODEL [pictures]
Pictures are SYNTHETIC. The model may only hold a step back, so the number that matters is agreement with wrong states."""
import collections, json, os, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.environ['BASIR_REVIEWER'] = sys.argv[1]
import cv2, numpy as np
from basir import llm, sim
n = int(sys.argv[2]) if len(sys.argv) > 2 else 60; rng = np.random.default_rng(11); C, ms, rows = collections.Counter(), [], []
for i in range(n):
    s = ['blue', 'yellow', 'empty', 'misaligned_blue', 'hand', 'blue'][i % 6]
    im = sim.scene(rng, 'blue' if s == 'hand' else s, ['empty', 'yellow', 'blue'][i % 3], hand='front' if s == 'hand' else None, cover=14., level=.7)
    t = time.perf_counter(); v = llm.second_opinion(cv2.imencode('.jpg', im)[1].tobytes(), 'front', 'blue'); ms.append((time.perf_counter() - t) * 1000); C[s, v] += 1; print(i, s, v, round(ms[-1]), flush=True)
good = sum(v for (s, _), v in C.items() if s == 'blue'); bad = n - good
out = dict(data='SYNTHETIC', model=sys.argv[1], pictures=n, agreed_when_correct=f"{C['blue', 'complete']}/{good}", agreed_when_wrong=f"{sum(v for (s, a), v in C.items() if s != 'blue' and a == 'complete')}/{bad}", errors=sum(v for (_, a), v in C.items() if a in ('error', 'timeout')), ms_p50=round(float(np.median(ms))), ms_p95=round(float(np.percentile(ms, 95))), table={f'{a} -> {b}': v for (a, b), v in sorted(C.items())})
(ROOT / f"results/reviewer_{sys.argv[1].replace(':', '-').replace('/', '-')}.json").write_text(json.dumps(out, indent=1), 'utf8'); print(json.dumps(out, indent=1))
