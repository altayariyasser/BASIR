"""Frame-level test of the mat verifier on SYNTHETIC pictures (basir/sim.py). Says nothing about a real camera.

usage: evaluate_vision.py dev|test [frames per condition]
Tune only on dev seeds. The ablation row "no ring check" shows what the printed guide ring contributes.
"""
import collections, json, os, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
STATES = ['blue', 'yellow', 'empty', 'misaligned_blue', 'misaligned_yellow']


def job(a):
    import cv2, numpy as np
    from basir import sim, verifier
    cv2.setNumThreads(1)
    split, level, blocked, seeds = a
    V = verifier.MatVerifier(); W = verifier.MatVerifier(); W.MAX_BAD_SEGMENTS = 99
    rows = []
    for s in seeds:
        rng = np.random.default_rng([{'dev': 1, 'test': 2}[split], int(level * 10), int(blocked), s])
        truth = {t: STATES[rng.integers(5)] for t in ('front', 'rear')}
        hand = ('front', 'rear')[rng.integers(2)] if blocked else None
        info = {}
        im = sim.scene(rng, info=info, **truth, hand=hand, level=level, cover=rng.uniform(0, 22) if blocked else None)
        t0 = time.perf_counter(); o = V.observe(im); ms = (time.perf_counter() - t0) * 1000; w = W.observe(im)
        for t in truth: rows.append((truth[t].split('_')[0] if '_' in truth[t] else truth[t], truth[t], o.label(t), w.label(t), hand == t and info['covered'] >= .15, o.reason, ms))
    return level, blocked, rows


def main(split, n):
    cells = [(l, b) for l in (.4, 1., 1.5) for b in (0, 1)]
    jobs = [(split, l, b, range(k, min(n, k + 50))) for l, b in cells for k in range(0, n, 50)]
    out = collections.defaultdict(list)
    with ProcessPoolExecutor(min(6, os.cpu_count() - 2)) as ex:
        for l, b, r in ex.map(job, jobs): out[l, b] += r
    table, ms, wrong = [], [], []
    for (l, b), rows in out.items():
        face = lambda i: [r for r in rows if r[i] in ('blue', 'yellow') and r[1] != r[i]]
        clear = [r for r in rows if not r[4]]; cov = [r for r in rows if r[4]]
        table.append(dict(disturbance=l, hand=bool(b), targets=len(rows), wrong_face_reported=len(face(2)), wrong_face_without_ring_check=len(face(3)),
                          faces_seen=f"{sum(r[2] == r[1] for r in clear if r[1] in ('blue', 'yellow'))}/{sum(r[1] in ('blue', 'yellow') for r in clear)}",
                          empty_seen=f"{sum(r[2] == 'empty' for r in clear if r[1] == 'empty')}/{sum(r[1] == 'empty' for r in clear)}",
                          misaligned_not_accepted=f"{sum(r[2] not in ('blue', 'yellow') for r in clear if '_' in r[1])}/{sum('_' in r[1] for r in clear)}",
                          misaligned_named=f"{sum(r[2] == 'misaligned' for r in clear if '_' in r[1])}/{sum('_' in r[1] for r in clear)}",
                          blocked_15pct_held=f"{sum(r[2] in ('occluded', 'unclear') for r in cov)}/{len(cov)}",
                          blocked_labels=dict(collections.Counter(r[2] for r in cov if r[2] not in ('occluded', 'unclear'))),
                          false_empty=sum(r[2] == 'empty' != r[1] for r in rows), reasons=dict(collections.Counter(r[5] for r in rows if r[5] != 'ok'))))
        ms += [r[6] for r in rows]; wrong += [r[1:4] for r in face(2)]
    ms.sort()
    res = dict(data='SYNTHETIC pictures only', split=split, wrong_faces_examples=wrong[:10], table=table, verifier_ms=dict(p50=round(ms[len(ms) // 2], 1), p95=round(ms[int(len(ms) * .95)], 1), note='several processes in parallel'))
    (ROOT / f'results/vision_{split}.json').write_text(json.dumps(res, indent=1), 'utf8')
    for r in table: print(r)
    print(res['verifier_ms'], wrong[:10])


if __name__ == '__main__': main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 100)
