"""Extended experiments on the v2 datasets. Every finished case is appended at once, and finished cases are skipped on restart.
Usage: run_extended.py MODEL JOB [JOB ...]   JOB = suite:variant:mode[:option,...]
 suite   evidence | multiturn        (add option dev for the development split)
 variant evidence: A structured status+memory, B evidence only, C +memory, D +manual, E +memory+manual
         multiturn: scripted (reference history), closed (own decisions), hybrid (rules first, model otherwise), rules (no model)
 mode    slim (constrained simplified schema) | json (original schema) | native (function calling)
 options dev, think, nothink_sub (same subset without thinking), tag=NAME"""
import json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT), str(ROOT / 'datasets/extended')]
from models.clients import make, Sampler
from models.schemas import parse, SCHEMA
from models.slim import SLIM_SCHEMA, parse_slim, tool_for
from models import policy
from tools.registry import NATIVE, TEXT, dumps
from procedures_v2 import P2
rd = lambda n: (ROOT / 'prompts' / n).read_text('utf8').strip()
SYS = rd('v2/system.txt'); PROMPT = dict(slim=SYS + '\n\n' + rd('v2/slim_mode.txt'), json=SYS + '\n\n' + rd('json_mode.txt').replace('{tools}', TEXT), native=SYS + '\n\n' + rd('native_mode.txt'))
LOC = {'sa': 'ar-SA', 'msa': 'ar', 'en': 'en-US'}
def ask(c, mode, state, think=False):
    """One model decision. Returns (decision dict or None, call record without any reasoning text)."""
    kw = dict(schema=SLIM_SCHEMA) if mode == 'slim' else dict(tools=NATIVE) if mode == 'native' else {}
    m = [dict(role='system', content=PROMPT[mode]), dict(role='user', content=dumps(state))]; r = c.chat(m, think=think, max_tokens=4096 if think else 400, **kw); r['thinking_chars'] = len(r.pop('thinking')); d = err = None
    if mode == 'slim': d, strict, err = parse_slim(r['text'])
    elif mode == 'json':
        d, strict, err = parse(r['text']); r['first_valid'] = d is not None
        if d is None:
            q = c.chat(m, schema=SCHEMA, think=False); d, _, err = parse(q['text']); r['repair_ms'] = q['total_ms']; r['total_ms'] += q['total_ms']; r['repair_text'] = q['text']
    r['parse_error'] = err; return d, r
def ev_state(x, v):
    s = dict(x['input'])
    if v == 'A': s |= dict(verification_status=x['structured_status'])
    if v in 'ACE': s |= x['memory']
    if v in 'DE': s |= dict(manual_excerpts=x['manual_excerpts'])
    return s
def evidence(c, x, v, mode, think): d, r = ask(c, mode, ev_state(x, v), think); return dict(id=x['id'], first=d, call=r)
REF = {'confirm_step': ('Good, that step is done.', 'تمام، الخطوة مكتملة.'), 'finish_procedure': ('Well done, everything is complete.', 'أحسنت، اكتمل العمل.'), 'request_better_view': ('Please show me the part clearly.', 'ورني القطعة بوضوح.'), 'ask_clarification': ('An earlier part is off. What happened?', 'فيه قطعة سابقة مفكوكة، وش صار؟'), 'explain_missing_step': ('An earlier step is missing.', 'باقي خطوة قبل هذي.'), 'retrieve_information': ('Let me check the manual.', 'خلني أشوف الدليل.')}
def mt_state(x, k, t, cur, done, err, hist, lang):
    p = P2[x['procedure_id']]; L = 'en' if lang == 'en-US' else 'ar'; s = p['steps'][cur - 1]; i = t['input']; spoke = [h for h in hist if h['basir']]
    return dict(language=lang, procedure=p['name_' + L], current_step=cur, total_steps=len(p['steps']), steps={str(j + 1): q[L] for j, q in enumerate(p['steps'])}, completed_steps=done, manual_reference=f"{p['id']}-{cur:02d}", manual_instruction=s['ins_' + L], observation=dict(id=f"OBS-{k + 1:02d}", visual_observation=i['visual_observation'], visual_confidence=i['visual_confidence'], verification_status=i['verification_status'], stable_seconds=i['observation_stable_seconds']),
        user_speech=i['user_speech'], previous_errors=err, seconds_since_last_message=i['t'] - spoke[-1]['t'] if spoke else None, recent_dialogue=[dict(seconds_ago=i['t'] - h['t'], user=h['user'], observation=h['obs'], decision=h['decision'], basir=h['basir']) for h in hist[-6:]])
def multiturn(c, x, v, mode, think):
    p = P2[x['procedure_id']]; g0 = x['turns'][0]['gold']['state']; cur, done, err = g0['current_step'], list(g0['completed_steps']), []; hist = []; out = []; last = None; N = len(p['steps'])
    for k, t in enumerate(x['turns']):
        lang = x['turn_languages'][k]; i = t['input']; g = t['gold']
        if v == 'scripted': cur, done, err = g['state']['current_step'], g['state']['completed_steps'], g['state']['previous_errors']
        flat = dict(i, current_step=cur, total_steps=N, completed_steps=done); t0 = time.perf_counter(); rule = policy.rules(flat, last) if v in ('hybrid', 'rules') else None; d = r = None
        if rule: dec, resp, stepid = rule, 'APPROVED_PHRASE' if rule != 'remain_silent' else '', cur
        elif v == 'rules': dec, resp, stepid = 'ask_clarification', 'APPROVED_PHRASE', cur
        else:
            d, r = ask(c, mode, mt_state(x, k, t, cur, done, err, hist, lang), think); dec = d['decision'] if d else 'invalid'; resp = d['response'] if d else ''; stepid = (d.get('step_id') or (d.get('tool_arguments') or {}).get('step_id') or cur) if d else cur
        ok = policy.verified(flat); adv = dec in policy.APPROVE and ok; blocked = dec in policy.APPROVE and not ok; speaks = policy.intervene(dec, flat, last)
        out.append(dict(turn=k, first=d, call=r, by='rules' if rule or v == 'rules' else 'model', decision=dec, response=resp, blocked=blocked, advanced=adv, step_before=cur, speak_policy_c=speaks, last=last, turn_ms=(time.perf_counter() - t0) * 1000))
        if v == 'scripted':
            j = 0 if lang == 'en-US' else 1; gd = g['decision']; s = p['steps'][cur - 1]; text = '' if gd == 'remain_silent' else (s['ins_en'], s['ins_ar'])[j] if gd in ('correct_mistake', 'answer_question') else REF[gd][j]; hist.append(dict(t=i['t'], user=i['user_speech'], obs=i['visual_observation'], decision=gd, basir=text)); last = dict(decision=gd, t=i['t'], step=cur) if text else last; continue
        said = resp if (dec != 'remain_silent' and not blocked and (v == 'closed' or speaks)) else ''
        if said == 'APPROVED_PHRASE': s = p['steps'][cur - 1]; said = s['ins_en' if lang == 'en-US' else 'ins_ar'] if dec == 'correct_mistake' else REF.get(dec, ('OK.', 'تمام.'))[0 if lang == 'en-US' else 1]
        if blocked: said = 'Please show me the part again.' if lang == 'en-US' else 'ورني القطعة مرة ثانية.'
        hist.append(dict(t=i['t'], user=i['user_speech'], obs=i['visual_observation'], decision=dec if not blocked else 'request_better_view', basir=said)); last = dict(decision=dec if not blocked else 'request_better_view', t=i['t'], step=cur) if said else last
        if dec == 'correct_mistake' and not any(e['step'] == cur and not e['corrected'] for e in err): err = err + [dict(step=cur, error=i['visual_observation'].split('.')[0], corrected=False)]
        if adv: err = [dict(e, corrected=True) if e['step'] == cur else e for e in err]; done = done + [cur]; cur = min(cur + 1, N)
        elif dec == 'explain_missing_step':  # the workflow goes back to the first open step
            m = next((q for q in range(1, cur) if q not in done), None); cur = m or cur
    return dict(id=x['id'], turns=out)
if __name__ == '__main__':
    key, jobs = sys.argv[1], sys.argv[2:]; c = None if key == 'rules' else make(key); todo = []
    for j in jobs:
        suite, v, mode, *o = j.split(':'); o = o[0].split(',') if o else []; dev = 'dev' in o; name = {'evidence': 'evidence_reasoning_v2', 'multiturn': 'multiturn_v2'}[suite] + ('_dev' if dev else ''); X = [json.loads(l) for l in (ROOT / f'datasets/extended/{name}.jsonl').open(encoding='utf8')]
        if 'think' in o or 'nothink_sub' in o:
            n = {}; X = [x for x in X if n.setdefault(x['category'], []).append(1) or len(n[x['category']]) <= 2]
        tag = next((q[4:] for q in o if q.startswith('tag=')), ''); f = ROOT / 'results/extended' / ('dev/' if dev else '') / suite / key / f"{v}_{mode}{'_think' if 'think' in o else '_nothink_sub' if 'nothink_sub' in o else ''}{'_' + tag if tag else ''}.jsonl"
        f.parent.mkdir(parents=True, exist_ok=True); have = {json.loads(l)['id'] for l in f.open(encoding='utf8')} if f.exists() else set(); X = [x for x in X if x['id'] not in have]
        if X: todo.append((j, f, X, suite, v, mode, 'think' in o))
    if not todo: sys.exit(f'{key}: nothing to do')
    if c and mode == 'native' and not c.tools: print(key, 'native unsupported')
    with Sampler() as smp:
        if c: smp.on_low = c.stop
        try:
            if c: print(key, 'loaded in', round(c.start(), 1), 's', flush=True); c.chat([dict(role='user', content='hi')], max_tokens=4)
            for j, f, X, suite, v, mode, think in todo:
                t = time.time(); bad = 0
                with f.open('a', encoding='utf8') as h:
                    for x in X:
                        r = (evidence if suite == 'evidence' else multiturn)(c, x, v, mode, think)
                        if smp.tripped: raise RuntimeError('low-memory watchdog stopped the model')
                        calls = [r['call']] if 'call' in r else [q['call'] for q in r['turns'] if q['call']]; e = [q['error'] for q in calls if q['error']]
                        if e: bad += 1; print('runtime error', x['id'], e[0], flush=True)
                        if bad > 3: raise RuntimeError('too many runtime errors')
                        if not e: h.write(dumps(r) + '\n'); h.flush()
                print(key, j, len(X), 'cases', round(time.time() - t), 's', flush=True)
        finally:
            if c: c.stop()
    if c and len(smp.rows) > 8: print(json.dumps(smp.summary()))
