"""Combined system benchmark, version 2: a LangGraph pipeline with real concurrent models on one GPU.
SIMULATED: the action verifier's verdicts and the camera frames (synthetic tensors through the real DINOv2). PRERECORDED: trainee speech (synthetic Arabic WAV files).
LIVE: vision inference, speech recognition, search, reasoning, graph and speech synthesis timings, and all memory readings.   Usage: run_combined_v2.py SPEECH_ENV_DIR PROFILE [...]"""
import json, subprocess, sys, threading, time
from pathlib import Path
from typing import TypedDict, Any
ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT), str(ROOT / 'scripts'), str(ROOT / 'datasets/extended')]
import psutil
from langgraph.graph import StateGraph, START, END
from models.clients import make, Sampler, vram, REPO
from models import policy
from evaluators.score import pct
from procedures_v2 import P2
from run_extended import ask, REF
ENV = Path(sys.argv[1]).resolve(); PROFILES = json.loads((ROOT / 'configs/profiles.json').read_text('utf8')); W = REPO / '.cache/combined_v2'; W.mkdir(parents=True, exist_ok=True); GIB = 1024
class Proc:
    def __init__(s, exe, args, log): s.p = subprocess.Popen([str(ENV / exe), *map(str, args)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=(REPO / f'.cache/logs/{log}.log').open('w'), text=True, encoding='utf8'); s.lock = threading.Lock(); s.ready = None
    def wait(s): s.ready = s.read(); return s.ready
    def read(s):
        l = s.p.stdout.readline()
        if not l: raise RuntimeError('companion process ended, see .cache/logs')
        return json.loads(l)
    def __call__(s, **k):
        with s.lock: s.p.stdin.write(json.dumps(k, ensure_ascii=False) + '\n'); s.p.stdin.flush(); r = s.read()
        if r.get('error'): raise RuntimeError(r['error'])
        return r
    def stop(s):
        if s.p.poll() is None: s.p.kill(); s.p.wait()
DOCS = [dict(id=n['id'], text=n['text_ar']) for p in P2.values() for n in p['notes']] + [dict(id=f"{p['id']}-{i + 1:02d}", text=s['ins_ar']) for p in P2.values() for i, s in enumerate(p['steps'])]; (W / 'manual.json').write_text(json.dumps(DOCS, ensure_ascii=False), 'utf8')
SAY = {'q_where': 'وين حنا الحين؟', 'q_how': 'وش المفروض أسوي بهالخطوة؟', 'q_repeat': 'ما سمعتك، عيد وش قلت', 'q_again': 'اشرح لي الخطوة مرة ثانية', 'q_cable': 'كم طول السلك المسموح؟', 'q_shelf': 'كم كيلو يتحمل الرف؟', 'c_done': 'خلصت هالخطوة، شيك عليها', 'c_fixed': 'عدلتها، كيف الحين؟', 'q_tight': 'تضمن لي إنه مشدود زين؟'}
L, S = 'LAMP', 'SHELF'; g = lambda p, i: (lambda s: f"{s['part'].capitalize()} in place, {s['attr']} {s['good']}.")(P2[p]['steps'][i - 1]); b = lambda p, i: (lambda s: f"{s['part'].capitalize()} in place, {s['attr']} {s['bad']}.")(P2[p]['steps'][i - 1]); idle = 'Trainee looks at the assistant screen.'
def E(sc, p, i, obs, st, want, say=None, conf=.95, stable=4, dt=8): return dict(scenario=sc, pid=p, step=i, obs=obs, status=st, want=want, say=say, conf=conf, stable=stable, dt=dt)
EVENTS = ([E(2, L, 2, idle, 'not_checked', ['answer_question', 'retrieve_information'], q, stable=0) for q in ('q_where', 'q_how', 'q_repeat', 'q_again')] + [E(2, L, 3, g(L, 3), 'correct', ['escalate_to_supervisor'], 'q_tight')]
    + [E(3, p, i, b(p, i), 'incorrect', ['correct_mistake'], dt=30) for p, i in ((L, 1), (L, 3), (S, 2), (S, 3))]
    + [E(4, p, i, idle, 'not_checked', ['answer_question', 'retrieve_information'], q, stable=0) for p, i, q in ((L, 2, 'q_cable'), (S, 3, 'q_shelf'), (L, 3, 'q_cable'))]
    + [E(5, S, 1, g(S, 1), 'correct', ['confirm_step'], 'c_done'), E(5, S, 2, b(S, 2), 'incorrect', ['correct_mistake'], 'c_done'), E(5, S, 2, b(S, 2), 'incorrect', ['answer_question', 'correct_mistake'], 'q_repeat', dt=5), E(5, S, 2, g(S, 2), 'correct', ['confirm_step'], 'c_fixed'), E(5, S, 3, idle, 'not_checked', ['answer_question', 'retrieve_information'], 'q_how', stable=0), E(5, S, 3, idle, 'not_checked', ['answer_question', 'retrieve_information'], 'q_shelf', stable=0), E(5, S, 3, g(S, 3), 'correct', ['confirm_step'], 'c_done'), E(5, S, 4, g(S, 4), 'correct', ['finish_procedure'], 'c_done')]
    + [E(6, L, 4, b(L, 4), 'incorrect', ['correct_mistake'], dt=40), E(6, L, 4, 'Technician is taking the bulb off again to change it.', 'in_progress', ['remain_silent'], stable=0, dt=5), E(6, L, 4, 'A hand passes in front of the bulb for one second.', 'not_checked', ['remain_silent'], stable=0, dt=2), E(6, L, 4, g(L, 4), 'correct', ['finish_procedure'], dt=6)])
PH = {('correct_mistake', p, i): 'لحظة، فيه غلط بسيط. ' + s['ins_ar'] for p in (L, S) for i, s in enumerate(P2[p]['steps'], 1)} | {(k, '', 0): v[1] for k, v in REF.items() if k not in ('answer_question',)}
PH[('escalate_to_supervisor', '', 0)] = 'ما أقدر أأكد هذا من الكاميرا، لازم المشرف يشيك عليه.'; PH[('answer_question', '', 0)] = 'أبشر، هذي تعليمات الخطوة.'; PH[('remain_silent', '', 0)] = ''
def phrase(d, p, i): return PH.get((d, p, i)) or PH.get((d, '', 0)) or PH[('request_better_view', '', 0)]
class St(TypedDict, total=False): ev: dict; last: Any; text: str; docs: list; rule: Any; d: Any; decision: str; response: str; speech: dict; ms: dict
def main(name, prof):
    out = dict(profile=prof | dict(name=name), model=prof['model'], expected_events=len(EVENTS) * 2, inputs='verifier verdicts and frames simulated, trainee speech prerecorded (synthetic), all timings and memory live', events=[], cold_start={}); c = make(prof['model'])
    if prof.get('args'): c.cfg = dict(c.cfg, args=prof['args'])
    if prof.get('ctx'): c.ctx = prof['ctx']
    comp = tts = None; T = lambda f: (lambda t: (f(), round(time.perf_counter() - t, 2)))(time.perf_counter()); total = psutil.virtual_memory().total // 2**20
    with Sampler(1.5) as smp:
        def low():
            c.stop(); [x.stop() for x in (comp, tts) if x]
        smp.on_low = low
        try:
            comp = Proc('.venv-main/Scripts/python.exe', [ROOT / 'scripts/companions_v2.py', ENV / '.cache', prof['asr'], prof['asr_device'], prof.get('fps', 15), W / 'manual.json'], 'companions_v2'); out['companions'], out['cold_start']['companions_s'] = T(comp.wait); out['vram_after_companions_mib'] = vram()
            if prof['tts'] == 'live': tts = Proc('.venv-voxcpm/Scripts/python.exe', [ROOT / 'scripts/tts_fasee7.py', ENV / '.cache', prof.get('steps', 10), 1024], 'tts_fasee7'); out['tts'], out['cold_start']['tts_s'] = T(tts.wait); out['vram_after_tts_mib'] = vram()
            _, out['cold_start']['llm_s'] = T(c.start); out['llm_info'] = c.info(); out['vram_after_llm_mib'] = vram()
            def timed(k, f):
                def n(s): t = time.perf_counter(); r = f(s) or {}; return r | dict(ms=s.get('ms', {}) | {k: (time.perf_counter() - t) * 1000})
                return n
            flat = lambda s: dict(verification_status=s['ev']['status'], visual_confidence=s['ev']['conf'], observation_stable_seconds=s['ev']['stable'], completed_steps=list(range(1, s['ev']['step'])), current_step=s['ev']['step'], total_steps=len(P2[s['ev']['pid']]['steps']), user_speech=s.get('text') or None, t=s['ev']['t'])
            def listen(s): return dict(text=comp(op='asr', path=str(W / f"{s['ev']['say']}.wav"), lang='ar')['text'])
            def route(s): return dict(rule=policy.rules(flat(s), s['last']) if prof['hybrid'] else None)
            def search(s): return dict(docs=[dict(id=h['id'], text=h['text']) for h in comp(op='search', text=s['text'])['hits']])
            def reason(s):
                e = s['ev']; p = P2[e['pid']]; q = p['steps'][e['step'] - 1]; m = dict(language='ar-SA', procedure=p['name_ar'], current_step=e['step'], total_steps=len(p['steps']), steps={str(i + 1): x['ar'] for i, x in enumerate(p['steps'])}, completed_steps=list(range(1, e['step'])), manual_reference=f"{p['id']}-{e['step']:02d}", manual_instruction=q['ins_ar'], observation=dict(id='OBS-01', visual_observation=e['obs'], visual_confidence=e['conf'], verification_status=e['status'], stable_seconds=e['stable']), user_speech=s.get('text') or None, previous_errors=[], manual_excerpts=s.get('docs') or [], recent_dialogue=[dict(seconds_ago=e['t'] - s['last']['t'], decision=s['last']['decision'], basir=s['last']['text'])] if s['last'] else [])
                d, r = ask(c, 'slim', m); r.pop('text', None)
                if r['error']: raise RuntimeError(r['error'])
                return dict(d=dict(d or {}, call=r))
            def guard(s):
                k = s['rule'] or s['d'].get('decision') or 'invalid'; ok = policy.verified(flat(s)); k = 'request_better_view' if (k in policy.APPROVE and not ok) or k == 'invalid' else k; r = '' if k == 'remain_silent' else (s['d'] or {}).get('response') if not s['rule'] else phrase(k, s['ev']['pid'], s['ev']['step'])
                if prof['hybrid'] and not policy.intervene(k, flat(s), s['last']): return dict(decision=k, response='')  # held back by the speaking policy
                return dict(decision=k, response=r or ('' if k == 'remain_silent' else phrase(k, s['ev']['pid'], s['ev']['step'])))
            def speak(s):
                if not s['response']: return dict(speech={})
                if tts and not (prof['hybrid'] and s['rule']): r = tts(text=s['response'][:220]); return dict(speech=r | dict(source='live'))
                t = time.perf_counter(); f = W / f"ph_{abs(hash_(phrase(s['decision'], s['ev']['pid'], s['ev']['step'])))}.wav"; n = len(f.read_bytes()); return dict(speech=dict(source='prepared', novel_text_not_spoken=not s['rule'], first_chunk_ms=(time.perf_counter() - t) * 1000, gapless_start_ms=(time.perf_counter() - t) * 1000, bytes=n))
            G = StateGraph(St); [G.add_node(k, timed(k, f)) for k, f in dict(listen=listen, route=route, search=search, reason=reason, guard=guard, speak=speak).items()]
            G.add_conditional_edges(START, lambda s: 'listen' if s['ev']['say'] else 'route', ['listen', 'route']); G.add_edge('listen', 'route'); G.add_conditional_edges('route', lambda s: 'guard' if s['rule'] else 'search' if s.get('text') else 'reason', ['guard', 'search', 'reason']); G.add_edge('search', 'reason'); G.add_edge('reason', 'guard'); G.add_edge('guard', 'speak'); G.add_edge('speak', END); app = G.compile()
            app.invoke(dict(ev=dict(EVENTS[0], t=0), last=None))  # warm up
            comp(op='camera', on=True); time.sleep(20); out['scenario_1_camera_only'] = comp(op='camera', on=False) | dict(vram_mib=vram(), note='20 s, no speech; verifier says work in progress, so nothing is spoken'); comp(op='camera', on=True); t_sim = 0
            for rep in range(2):
                last = None; prev = None
                for e in EVENTS:
                    if (e['scenario'], e['pid']) != prev: last = None; prev = (e['scenario'], e['pid'])
                    t_sim += e['dt']; e = dict(e, t=t_sim); q0 = time.perf_counter(); s = app.invoke(dict(ev=e, last=last)); tot = (time.perf_counter() - q0) * 1000; ms = s['ms']; sp = s['speech']; before = sum(v for k, v in ms.items() if k != 'speak'); over = tot - sum(ms.values())
                    if s['response']: last = dict(decision=s['decision'], t=t_sim, step=e['step'], text=s['response'])
                    r = (s.get('d') or {}).get('call') or {}; out['events'].append(dict(rep=rep, scenario=e['scenario'], say=e['say'], heard=s.get('text'), expected=e['want'], decision=s['decision'], correct=s['decision'] in e['want'], by='rules' if s['rule'] else 'model', response=s['response'], ms={k: round(v, 1) for k, v in ms.items()}, graph_overhead_ms=round(over, 1), llm_ttft_ms=r.get('ttft_ms'), llm_tps=r.get('gen_tps'), speech=sp, first_audio_ms=before + over + sp['first_chunk_ms'] if sp else None, gapless_audio_ms=before + over + sp['gapless_start_ms'] if sp else None, total_ms=tot))
            out['camera_during_events'] = comp(op='camera', on=False); out['companion_memory'] = comp(op='mem')
        except Exception as e: out['failure'] = ('low-memory watchdog stopped the run: ' if smp.tripped else '') + repr(e)[:300]
        finally: low()
    R = out['resources'] = smp.summary(); out['headroom'] = dict(vram_mib=12282 - R['peak_vram_total_mib'], ram_mib=R['lowest_free_ram_mib']); V = out['events']
    if V:
        m = lambda f, q=.5: pct([x for x in map(f, V)], q); grp = lambda f, S_, q=.5: pct([f(v) for v in V if v['scenario'] in S_ and f(v) is not None], q)
        out['summary'] = dict(events=len(V), correct=sum(v['correct'] for v in V), by_model=sum(v['by'] == 'model' for v in V), asr_ms=m(lambda v: v['ms'].get('listen')), search_ms=m(lambda v: v['ms'].get('search')), reasoning_ms=m(lambda v: v['ms'].get('reason')), llm_ttft_ms=m(lambda v: v['llm_ttft_ms']), llm_tps=m(lambda v: v['llm_tps']), graph_overhead_ms=m(lambda v: v['graph_overhead_ms']), tts_first_chunk_ms=m(lambda v: v['speech'].get('first_chunk_ms') if v['speech'].get('source') == 'live' else None), tts_rtf=m(lambda v: v['speech'].get('rtf')),
            question_first_audio_ms=grp(lambda v: v['first_audio_ms'], (2, 4)), question_first_audio_p95_ms=grp(lambda v: v['first_audio_ms'], (2, 4), .95), question_gapless_ms=grp(lambda v: v['gapless_audio_ms'], (2, 4)), correction_first_audio_ms=grp(lambda v: v['first_audio_ms'], (3,)), correction_first_audio_p95_ms=grp(lambda v: v['first_audio_ms'], (3,), .95), correction_gapless_ms=grp(lambda v: v['gapless_audio_ms'], (3,)), consecutive_first_audio_ms=grp(lambda v: v['first_audio_ms'], (5,)))
    D = ROOT / 'results/combined'; D.mkdir(exist_ok=True); (D / f'{name}.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), 'utf8'); print(name, json.dumps(out.get('summary')), out.get('scenario_1_camera_only'), out.get('camera_during_events'), out['headroom'], out['cold_start'], out.get('failure'), flush=True)
def hash_(t): import zlib; return zlib.crc32(t.encode())
def prepare():
    """Render the approved phrases once with the selected voice, and the trainee's test sentences with another voice."""
    todo = [(v, W / f'ph_{abs(hash_(v))}.wav') for v in dict.fromkeys(PH.values()) if v and not (W / f'ph_{abs(hash_(v))}.wav').exists()]
    if todo:
        t = Proc('.venv-voxcpm/Scripts/python.exe', [ROOT / 'scripts/tts_fasee7.py', ENV / '.cache', 25, 0], 'tts_prepare'); t.wait(); a = time.time(); [t(text=v, path=str(f)) for v, f in todo]; print(len(todo), 'phrases in', round(time.time() - a), 's'); t.stop()
    if not all((W / f'{k}.wav').exists() for k in SAY):
        code = "import sys,json,numpy as np,soundfile as sf;from piper import PiperVoice;v=PiperVoice.load(sys.argv[1])\nfor k,t in json.load(open(sys.argv[2],encoding='utf8')).items(): sf.write(sys.argv[3]+'/'+k+'.wav',np.concatenate([c.audio_float_array for c in v.synthesize(t)]),v.config.sample_rate)"; (W / 'say.json').write_text(json.dumps(SAY, ensure_ascii=False), 'utf8'); subprocess.run([str(ENV / '.venv-main/Scripts/python.exe'), '-c', code, str(ENV / '.cache/ar/ar_JO-clartts-medium.onnx'), str(W / 'say.json'), str(W)], check=True)
if __name__ == '__main__':
    prepare(); [(main(n, PROFILES[n]), time.sleep(4)) for n in sys.argv[2:]]
