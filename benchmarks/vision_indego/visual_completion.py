"""Can Gemma 4 12B see on real frames that a step is finished? Validation clips only. Reference times choose the frames and score the answers; the model gets one picture and the step.
Usage: visual_completion.py frames   (vision environment, saves pictures to the local cache)   then   visual_completion.py ask   (LangGraph environment)"""
import base64, io, random, sys
from common import *
from approval import STEP_TEXT, read_frame
D = CACHE / 'completion_frames'
def pick():
    S = {(r['clip_id'], int(r['step_index'])): r for r in table(PREP / 'step_targets.csv') if r['split'] == 'validation' and r['interval_count'] == '1'}; rnd = random.Random(20261227); Q = []
    A = [a for a in table(PREP / 'actions.csv') if (k := (a['clip_id'], int(a['step_index']))) in S and (a['task'], k[1]) in STEP_TEXT]
    for t in TASKS:
        good = sorted((a for a in A if a['task'] == t and S[a['clip_id'], int(a['step_index'])]['flagged'] == '0'), key=lambda a: (a['clip_id'], int(a['step_index']))); Q += [(k, a, s) for a in rnd.sample(good, min(10, len(good))) for k, s in (('before the step', float(a['start_s']) - 1), ('just after the step', float(a['end_s']) + .4)) if s >= 0]; Q += [('after a flagged attempt', a, float(a['end_s']) + .4) for a in A if a['task'] == t and S[a['clip_id'], int(a['step_index'])]['flagged'] == '1']
    T = {c['clip_id']: c for c in clips('validation')}; return [dict(kind=k, clip_id=a['clip_id'], task=a['task'], step=int(a['step_index']), ms=int(min(s, float(T[a['clip_id']]['duration_s']) - .2) * 5) * 200) for k, a, s in Q]
name = lambda q: f"{q['clip_id']}_{q['ms']}.jpg"
def frames():
    from extract import decode; from PIL import Image
    D.mkdir(parents=True, exist_ok=True); T = {c['clip_id']: c for c in clips('validation')}; Q = pick()
    for i in sorted({q['clip_id'] for q in Q}):
        w = [q for q in Q if q['clip_id'] == i]; x, _ = decode(str(ROOT / T[i]['relative_path']), max(q['ms'] for q in w) // 200 + 1); [Image.fromarray(x[q['ms'] // 200]).save(D / name(q), quality=92) for q in w]
    print(len(Q), 'questions')
def ask():
    sys.path.insert(0, str(HERE.parent / 'reasoning_langgraph')); from models.clients import make
    import collections; c = make('gemma4-12b'); c.start(); Q = pick()
    try: rows = [q | {k: v for k, v in read_frame(c, STEP_TEXT[q['task'], q['step']], base64.b64encode((D / name(q)).read_bytes()).decode()).items() if k in ('state', 'quote', 'reason', 'ms', 'error')} for q in Q]
    finally: c.stop()
    K = ['before the step', 'just after the step', 'after a flagged attempt']; n = lambda f: dict(collections.Counter(r['state'] for r in rows if f(r))); S = dict(overall={k: n(lambda r: r['kind'] == k) for k in K}, per_task={t: {k: n(lambda r: r['kind'] == k and r['task'] == t) for k in K} for t in TASKS}, median_ms=sorted(r['ms'] for r in rows)[len(rows) // 2], errors=sum(bool(r['error']) for r in rows)); dump(RES / 'visual_completion.json', dict(summary=S, rows=rows)); print(json.dumps(S, indent=1))
if __name__ == '__main__': globals()[sys.argv[1]]()
