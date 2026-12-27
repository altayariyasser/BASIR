"""Scores REAL recordings of the mat against hand labels. This is the test that decides whether automatic approval may be used.

Usage: evaluate_pilot.py FOLDER_WITH_VIDEOS LABELS.csv [split]      file names are clip_id.mp4, labels follow vision_pilot/README.md
Frames are taken at 5 per second and go through the same verifier and engine as the app. Labels are used for scoring only."""
import collections, csv, json, math, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import cv2
from basir.engine import Engine
from basir.procedure import load_all
from basir.verifier import MatVerifier

P = load_all()['wheel_pair']; EXPECT = {s['target']: s['expect'] for s in P['steps']}
def see(t, l): return 'correct' if l == EXPECT[t] else {'empty': 'missing', 'occluded': 'unclear', 'unclear': 'unclear'}.get(l, 'wrong')


def upper(k, n):
    """Upper 95% limit (Wilson); for 0 of n close to 3.8/n."""
    if not n: return None
    z = 1.96; p = k / n; return round((p + z * z / 2 / n + z * math.sqrt(p * (1 - p) / n + z * z / 4 / n / n)) / (1 + z * z / n), 3)


def run(video):
    c = cv2.VideoCapture(str(video)); V, e, t, last = MatVerifier(), Engine(P, 'en', 'auto', now=0.), 0., -1.
    seen, passed = [], []
    while True:
        ok, im = c.read()
        if not ok: break
        t = c.get(cv2.CAP_PROP_POS_MSEC) / 1000
        if t - last < .19: continue
        last = t; h, w = im.shape[:2]; k = min(1, 1280 / w); im = cv2.resize(im, None, fx=k, fy=k) if k < 1 else im
        o = V.observe(im); labels = {a: b.label for a, b in o.targets.items()}; step = e.step['target']
        e.observe(labels, e.epoch, t, t, o.reason); seen.append((t, labels, o.reason)); passed += [(t, x['step']) for x in e.drain() if x['kind'] == 'verified']
    return seen, passed


def main(folder, labels, split=None):
    plan = {r['clip_id']: r for r in csv.DictReader((ROOT / 'vision_pilot/plan.csv').open(encoding='utf8'))}
    L = collections.defaultdict(list)
    for r in csv.DictReader(open(labels, encoding='utf8')): L[r['clip_id']].append(r)
    conf = collections.Counter(); wrong_pass, right_pass, missed, clips = [], 0, [], 0; reasons = collections.Counter()
    for cid, rows in sorted(L.items()):
        if split and plan.get(cid, {}).get('split') != split: continue
        f = next(Path(folder).glob(cid + '.*'), None)
        if not f: print('no video for', cid); continue
        clips += 1; seen, passed = run(f)
        at = lambda t, target: next((r for r in rows if r['target'] == target and int(r['start_ms']) <= t * 1000 < int(r['end_ms'])), None)
        for t, labels_, why in seen:
            reasons[why] += 1
            for target, l in labels_.items():
                if (r := at(t, target)): conf[r['visible_state'], see(target, l)] += 1
        for t, step in passed:
            r = at(t, step)
            if r and r['visible_state'] == 'correct': right_pass += 1
            else: wrong_pass.append(dict(clip=cid, step=step, second=round(t, 1), label=r and r['visible_state']))
        for s in EXPECT:                                            # correct for at least 2 s at the end of the clip, but not passed
            if any(r['target'] == s and r['visible_state'] == 'correct' and int(r['end_ms']) - int(r['start_ms']) >= 2000 for r in rows) and s not in [x for _, x in passed]: missed.append(dict(clip=cid, step=s))
    hold = sum(v for (a, b), v in conf.items() if a != 'correct'); bad = sum(v for (a, b), v in conf.items() if a != 'correct' and b == 'correct'); un = sum(v for (a, b), v in conf.items() if a == 'unclear')
    out = dict(data='REAL recordings', split=split or 'all', clips=clips, wrong_passes=wrong_pass, wrong_pass_rate_upper95=upper(len(wrong_pass), len(wrong_pass) + right_pass), right_passes=right_pass, correct_but_not_passed=missed,
               frames_that_should_be_held=hold, of_those_called_correct=bad, blocked_frames=un, blocked_frames_held=sum(v for (a, b), v in conf.items() if a == 'unclear' and b == 'unclear'), confusion={f'{a} -> {b}': v for (a, b), v in sorted(conf.items())}, frame_reasons=dict(reasons))
    (ROOT / f"results/pilot_{split or 'all'}.json").write_text(json.dumps(out, indent=1), 'utf8'); print(json.dumps(out, indent=1))


if __name__ == '__main__': main(*sys.argv[1:])
