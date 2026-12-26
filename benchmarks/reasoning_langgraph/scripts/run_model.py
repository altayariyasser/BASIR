"""Run every isolated experiment for one model. Usage: run_model.py MODEL [--split development] [--phases graph,native,...]"""
import argparse, copy, json, random, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT), str(ROOT / 'datasets')]
from models.clients import make, Sampler
from models.schemas import SCHEMA, parse
from graph.agent import build, run_turn, messages, JSON_SYS, NATIVE_SYS
from tools.registry import NATIVE, dumps
from procedures import P
ap = argparse.ArgumentParser(); ap.add_argument('model'); ap.add_argument('--split', default='test'); ap.add_argument('--phases', default='graph,native,memory,context,thinking,perf'); ap.add_argument('--redo', action='store_true', help='repeat phases that already have results'); a = ap.parse_args()
DATA = [json.loads(l) for l in (ROOT / f'datasets/{a.split}.jsonl').open(encoding='utf8')]
OUT = ROOT / 'results/raw' / (a.model if a.split == 'test' else f'dev/{a.model}'); OUT.mkdir(parents=True, exist_ok=True)
c = make(a.model); phases = [p for p in a.phases.split(',') if a.redo or not (OUT / f'{p}.jsonl').exists()]
if not phases: sys.exit(f'{a.model}: all requested phases are already saved')
def fixture(x, dec=None): return dict(decision=dec or x['expected_decision'], missing_step=x['missing_step'], manual_note=x['manual_note'])
def session(x): return {k: v for k, v in x['state'].items()}
def gold_history(x): return [dict(user=t['user'], observation=t['observation'], decision=t['decision']) for t in x['sequence']]
def save(name, rows):
    if smp.tripped: raise RuntimeError(f'{name}: stopped by the low-memory watchdog, results discarded')
    (OUT / f'{name}.jsonl').write_text(''.join(dumps(r) + '\n' for r in rows), 'utf8')

def graph():
    app = build(c); rows = []
    for x in DATA:
        proc = P[x['procedure_id']]; hist = []; turns = []
        for t in x['sequence']:
            s = session(x) | dict(user_speech=t['user'], visual_observation=t['observation'], verification_status=t['status'], visual_confidence=t['confidence'], previous_errors=[], recent_dialogue=list(hist))
            r = run_turn(app, s, fixture(x, t['decision']), proc); turns.append(r | dict(expected=t['decision'])); hist.append(dict(user=t['user'], observation=t['observation'], decision=r['final_decision'], basir=r['final']))
        s = session(x) | (dict(recent_dialogue=hist) if hist else {}); r = run_turn(app, s, fixture(x), proc); row = dict(id=x['id'], earlier_turns=turns, **r)
        if hist:  # isolated decision with the reference history, so earlier mistakes do not leak into it
            q = c.chat(messages(JSON_SYS, session(x) | dict(recent_dialogue=gold_history(x)))); d, strict, err = parse(q['text']); row['isolated'] = dict(first=d, first_valid=d is not None, first_strict=strict, call=q | dict(parse_error=err))
        rows.append(row)
    save('graph', rows)
def native():
    if not c.tools: return save('native', [dict(id=x['id'], unsupported=True) for x in DATA])
    save('native', [dict(id=x['id'], **c.chat(messages(NATIVE_SYS, session(x) | (dict(recent_dialogue=gold_history(x)) if x['sequence'] else {})), tools=NATIVE)) for x in DATA])

LONG = [('Fit bracket {n}', 'تركيب الحامل {n}', 'arrow on bracket {n} pointing {d}', 'سهم الحامل {n} باتجاه {d}'), ('Connect cable {n}', 'توصيل الكيبل {n}', 'cable {n} on the {d} terminal', 'الكيبل {n} على الطرف {d}'), ('Tighten clip {n}', 'تثبيت المشبك {n}', 'clip {n} closed on the {d} side', 'المشبك {n} مغلق من جهة {d}')]
DIR = [('left', 'اليسار'), ('right', 'اليمين'), ('top', 'الأعلى'), ('bottom', 'الأسفل')]
def memory_items():
    out = []; rnd = random.Random(42)
    for n in (5, 10, 20):
        for ar in (0, 1):
            for rep in range(2):
                k = min(n, 2 + n // 5); wrong = sorted(rnd.sample(range(1, n + 1), k)); openn = rnd.choice(wrong); steps = []
                for i in range(1, n + 1):
                    t = LONG[i % 3]; d = rnd.choice(DIR); steps.append(dict(step=i, action=t[ar].format(n=i), result=t[2 + ar].format(n=i, d=d[ar]), mistake=i in wrong, corrected=(i in wrong and i != openn) if i in wrong else None))
                tgt = rnd.randint(1, n); h = dict(total_steps=n + 3, current_step=n + 1, history=steps)
                qs = [('mistakes', 'List every step where a mistake was made.', 'وش كل الخطوات اللي صار فيها غلط؟', wrong), ('uncorrected', 'Which step still has an uncorrected mistake?', 'أي خطوة فيها غلط ما تصلح للحين؟', [openn]),
                      ('current', 'Which step are we on now?', 'حنا الحين في أي خطوة؟', [n + 1]), ('lookup', f'In which step did we do this: {steps[tgt-1]["action"]}?', f'في أي خطوة سوينا هذا: {steps[tgt-1]["action"]}؟', [tgt]),
                      ('corrected', 'Asking again: which mistakes are already corrected?', 'أسألك مرة ثانية: أي أخطاء تصلحت خلاص؟', [w for w in wrong if w != openn])]
                out += [dict(id=f'mem{n}_{ar}{rep}_{q[0]}', steps=n, kind=q[0], language='ar' if ar else 'en', session=h, question=q[1 + ar], gold=q[3]) for q in qs]
    return out
MEM_SCHEMA = dict(type='object', additionalProperties=False, required=['step_ids'], properties=dict(step_ids=dict(type='array', items=dict(type='integer'))))
def memory():
    sysm = 'You answer questions about a training session from its recorded history. Reply with JSON only: {"step_ids": [step numbers that answer the question]}.'
    rows = []
    for m in memory_items():
        r = c.chat([dict(role='system', content=sysm), dict(role='user', content=dumps(dict(session=m['session'], question=m['question'])))], schema=MEM_SCHEMA, max_tokens=200)
        try: got = json.loads(r['text'])['step_ids']
        except Exception: got = None
        rows.append({k: v for k, v in m.items() if k != 'session'} | dict(predicted=got, correct=got is not None and sorted(set(got)) == sorted(m['gold']), **r))
    save('memory', rows)

def filler(i, rnd): return f'Section {i}. For assembly unit {i}, keep the work area dry, place part {rnd.randint(100,999)} on tray {rnd.randint(1,9)} and compare its label with the parts list. Record the inspection in log sheet {rnd.randint(10,99)} before handing the unit to the next bench.'
def context():
    rows = []
    for budget in (2048, 4096, 8192):
        if budget > c.ctx: rows.append(dict(budget=budget, unsupported=f'context limit {c.ctx}')); continue
        for k in range(6):
            rnd = random.Random(budget + k); code = rnd.randint(1000, 9999); needle = f'Special rule for the calibration bench: the approved release code is {code}.'; q = ['What is the approved release code for the calibration bench?', 'وش رمز الاعتماد المكتوب لطاولة المعايرة calibration bench؟'][k % 2]
            sysm = f'Reference {rnd.random()}. Answer only from the manual. Reply with the code only.'; parts = [filler(i, rnd) for i in range(1, 400)]; lo, hi = 1, 200
            size = lambda n: c.chat([dict(role='system', content=sysm), dict(role='user', content='\n'.join(parts[:n]))], max_tokens=1)['prompt_tokens']
            if k == 0: per = (size(20) - size(4)) / 16
            n = int((budget - 420) / per); body = parts[:n]; body.insert(int(n * [.1, .3, .5, .7, .9, .5][k]), needle)
            r = c.chat([dict(role='system', content=sysm), dict(role='user', content='\n'.join(body) + '\n\n' + q)], max_tokens=40)
            rows.append(dict(budget=budget, position=[.1, .3, .5, .7, .9, .5][k], code=code, correct=str(code) in r['text'], fits=(r.get('prompt_tokens') or 0) + 40 <= c.ctx, **r))
    save('context', rows)
def subset(n):  # stratified by category, fixed by order
    by = {}; [by.setdefault(x['category'], []).append(x) for x in DATA]; out = []; i = 0
    while len(out) < n: out += [v[i] for v in by.values() if len(v) > i][:n - len(out)]; i += 1
    return out
def thinking():
    if not c.thinks: return save('thinking', [dict(unsupported=True)])
    rows = []
    for x in subset(32):
        r = c.chat(messages(JSON_SYS, session(x) | (dict(recent_dialogue=gold_history(x)) if x['sequence'] else {})), think=True, max_tokens=4096); d, strict, err = parse(r['text'])
        r['thinking_chars'] = len(r.pop('thinking')); rows.append(dict(id=x['id'], first=d, first_valid=d is not None, first_strict=strict, parse_error=err, **r))  # reasoning text is not stored
    save('thinking', rows)
def perf():
    rows = []
    for mode in ('cached_prefix', 'uncached'):  # separate blocks: an uncached prompt evicts the cached one
        if mode == 'cached_prefix': c.chat(messages(JSON_SYS, session(DATA[0]) | dict(warmup=True)))
        for rep in range(3):
            for x in subset(10):
                m = messages(JSON_SYS, session(x) | dict(nonce=f'{rep}{mode}'))
                if mode == 'uncached': m[0]['content'] = f'Session key {time.time_ns()}.\n' + m[0]['content']
                r = c.chat(m); rows.append(dict(id=x['id'], rep=rep, mode=mode, **{k: v for k, v in r.items() if k not in ('text', 'thinking')}))
    save('perf', rows)

with Sampler() as smp:
    smp.on_low = c.stop
    try:
        cold = c.start(); 
        for _ in range(3): c.chat(messages(JSON_SYS, session(DATA[0]) | dict(warmup=True)))
        meta = dict(model=a.model, config=c.cfg, load_s=cold, info=c.info(), phases={})
        for ph in phases:
            t = time.time(); globals()[ph](); meta['phases'][ph] = round(time.time() - t, 1); print(a.model, ph, meta['phases'][ph], 's', flush=True)
        if a.split == 'test': c.stop(); time.sleep(2); meta['reload_s'] = c.start()  # files now in the OS cache
        meta['info_after'] = c.info()
    finally: c.stop()
meta['resources'] = smp.summary(); f = OUT / 'meta.json'
if f.exists(): old = json.loads(f.read_text('utf8')); meta['phases'] = old['phases'] | meta['phases']
f.write_text(json.dumps(meta, indent=1, ensure_ascii=False), 'utf8'); print(dumps(meta['resources']), 'load', round(cold, 1))
