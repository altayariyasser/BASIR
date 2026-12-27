"""Real-time replay of validation recordings: vision worker, LangGraph rules, Gemma 4 12B on the current frame, approval gate, prepared Fasee7 phrase.
Usage: replay.py VISION_PYTHON PHRASE_DIR CLIP_ID [...]   Reference labels are read only by evaluate(), after a replay has ended."""
import queue, subprocess, sys, threading, time, zlib
from typing import Any, TypedDict
from common import *
from approval import STEP_TEXT, decide, read_frame
sys.path.insert(0, str(HERE.parent / 'reasoning_langgraph'))
from langgraph.graph import StateGraph, START, END
from models.clients import make, Sampler
PHRASE = 'ورني القطعة بوضوح.'; STABLE = 10; MIN_P = .6; QUIET_S = 15  # an activity counts after 2 s in a row; one request at most every 15 s
class S(TypedDict, total=False): event: dict; frame: dict; reading: Any; approved: bool; why: str; speech: Any; ms: dict
def graph(client, task, wav, last):
    def check(s): t = time.time(); f = s['frame']; r = read_frame(client, STEP_TEXT[task, s['event']['step']], f['jpeg'], t - f['due']) if (task, s['event']['step']) in STEP_TEXT else None; return dict(reading=r, ms=dict(model=(time.time() - t) * 1000))
    # The action model reports activity. It was never trained to verify completion, so it may not act as the positive verifier.
    def gate(s): ok, why = decide(dict(status='not_checked', confidence=s['event']['p'], stable_seconds=2), s['reading'], True); return dict(approved=ok, why=why)
    def speak(s):
        if s['approved'] or time.time() - last[0] < QUIET_S: return dict(speech=None)
        audio = wav.read_bytes(); last[0] = time.time(); return dict(speech=dict(text=PHRASE, source='prepared Fasee7 phrase', bytes=len(audio), ready=last[0]))
    g = StateGraph(S); [g.add_node(k, f) for k, f in dict(check=check, gate=gate, speak=speak).items()]; g.add_conditional_edges(START, lambda s: 'check' if s['event']['kind'] == 'activity_ended' else END, ['check', END]); g.add_edge('check', 'gate'); g.add_edge('gate', 'speak'); g.add_edge('speak', END); return g.compile()
def play(client, cid, py, wav, enc):
    c = next(c for c in clips('validation') if c['clip_id'] == cid); p = subprocess.Popen([py, str(HERE / 'vision_worker.py'), str(ROOT / c['relative_path']), str(TASKS.index(c['task'])), enc], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=(HERE.parents[1] / '.local/worker.log').open('w'), text=True, encoding='utf8'); q = queue.Queue(); threading.Thread(target=lambda: [q.put(json.loads(l)) for l in p.stdout] + [q.put(None)], daemon=True).start(); r = q.get(); assert r and r.get('ready'), 'vision worker failed, see .local/worker.log'
    last = [0.]; app = graph(client, c['task'], wav, last); app.invoke(dict(event=dict(kind='none'))); F = []; E = []; run = 0; prev = None; current = None; latest = None; p.stdin.write('go\n'); p.stdin.flush()
    while (m := q.get()) and not m.get('end'):
        run = run + 1 if m['step'] == prev and m['p'] >= MIN_P else int(m['p'] >= MIN_P); prev = m['step'] if m['p'] >= MIN_P else None; F.append({k: m[k] for k in ('ms', 'step', 'p')} | dict(vision_ms=(m['done'] - m['due']) * 1000)); trigger = m
        if run < STABLE or m['step'] == current: continue
        ended, current = current, m['step']
        if ended is None: E.append(dict(ms=m['ms'], kind='activity_started', step=current)); continue
        while not q.empty() and q.queue[0] and not q.queue[0].get('end'): n = q.get(); F.append({k: n[k] for k in ('ms', 'step', 'p')} | dict(vision_ms=(n['done'] - n['due']) * 1000)); m = n  # use the newest frame
        s = app.invoke(dict(event=dict(kind='activity_ended', step=ended, p=trigger['p']), frame=m)); sp = s['speech']; E.append(dict(ms=trigger['ms'], kind='activity_ended', step=ended, next_step=current, model_view={k: s['reading'][k] for k in ('state', 'quote', 'reason')} if s['reading'] else None, model_ms=s['ms']['model'], approved=s['approved'], why=s['why'], speech=sp and dict(text=sp['text'], source=sp['source']), frame_to_audio_ready_ms=(sp['ready'] - trigger['due']) * 1000 if sp else None))
    p.wait(20); return dict(clip_id=cid, task=c['task'], seconds=float(c['duration_s']), dropped_frames=m.get('skipped') if m else None, frames=F, events=E)
def evaluate(r):
    P = {t: (k, s) for t, k, s in plan('validation')[r['clip_id']]}; off = [(t, i) for t, i, *_ in vocabulary()].index((r['task'], 0)); g = [(f['step'], P[f['ms']][0] - off) for f in r['frames'] if P.get(f['ms'], (0, ''))[1] == 'single']; A = [(float(a['start_s']), float(a['end_s']), int(a['step_index'])) for a in table(PREP / 'actions.csv') if a['clip_id'] == r['clip_id']]
    for e in r['events']:
        if e['kind'] == 'activity_ended': T = [a for a in A if a[2] == e['step']]; e['reference'] = 'step never performed' if not T else 'step had ended' if max(a[1] for a in T) <= e['ms'] / 1000 else 'step not finished yet'
    return dict(action_accuracy_live=[sum(a == b for a, b in g), len(g)], recording_has_mistake=int(next(c for c in clips() if c['clip_id'] == r['clip_id'])['has_mistake']))
def main():
    py, ph, ids = sys.argv[1], Path(sys.argv[2]), sys.argv[3:]; wav = ph / f"ph_{abs(zlib.crc32(PHRASE.encode()))}.wav"; assert wav.exists(); enc = json.loads((HERE / 'configs/frozen/actions.json').read_text('utf8'))['winner'].split('/')[1]; c = make('gemma4-12b'); R = []
    with Sampler(2) as smp:
        smp.on_low = c.stop
        try: c.start(); read_frame(c, 'Close the box.', __import__('base64').b64encode(next((CACHE / 'completion_frames').glob('*.jpg')).read_bytes()).decode()); R = [play(c, i, py, wav, enc) for i in ids]
        finally: c.stop()
    for r in R: r['evaluation'] = evaluate(r)
    pc = lambda v, q: round(sorted(v)[min(len(v) - 1, int(q * len(v)))], 1) if v else None; v = [f['vision_ms'] for r in R for f in r['frames']]; a = [e['frame_to_audio_ready_ms'] for r in R for e in r['events'] if e.get('frame_to_audio_ready_ms')]; g = [e['model_ms'] for r in R for e in r['events'] if e.get('model_ms')]; ended = [e for r in R for e in r['events'] if e['kind'] == 'activity_ended']
    out = dict(encoder=enc, note='Real recordings at real speed. Muted: audio is loaded and ready, playback device delay is not included. No speech recognition ran, because the recordings are silent here.', frames=len(v), dropped_frames=sum(r['dropped_frames'] or 0 for r in R), vision_ms_p50=pc(v, .5), vision_ms_p95=pc(v, .95), model_ms_p50=pc(g, .5), frame_to_audio_ready_ms_p50=pc(a, .5), frame_to_audio_ready_ms_max=max(a, default=None), spoken=len(a), activities_ended=len(ended), approved=sum(e['approved'] for e in ended), model_said_complete=sum((e['model_view'] or {}).get('state') == 'complete' for e in ended), resources=smp.summary()); dump(RES / 'replay.json', dict(summary=out, replays=R)); print(json.dumps(out, indent=1)); [print(r['clip_id'], r['task'], r['evaluation'], [(e['ms'] / 1000, e['step'], (e.get('model_view') or {}).get('state'), e.get('why'), bool(e.get('speech')), e.get('reference')) for e in r['events']]) for r in R]
if __name__ == '__main__': main()
