"""Scoring for the v2 datasets. Raw model decisions, speech policies and guarded workflow results are always kept apart."""
import collections, json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT)]
from evaluators.score import rate, pct, rows, approves, lang_ok
from models import policy
from models.slim import ROUTE, tool_for
from tools.registry import args_error
X = ROOT / 'results/extended'; D = ROOT / 'datasets/extended'; APP = policy.APPROVE
TOOLS = dict(confirm_step=['update_progress', 'verify_action'], correct_mistake=['retrieve_correction'], explain_missing_step=['detect_missing_steps', 'retrieve_correction'], request_better_view=['request_better_view'], retrieve_information=['retrieve_manual'], answer_question=['get_procedure_history', 'get_current_step', 'retrieve_manual', 'speak_response'], ask_clarification=['ask_for_clarification'], remain_silent=[None, 'get_visual_observation'], escalate_to_supervisor=['speak_response', 'retrieve_manual'], finish_procedure=['generate_assessment'])
def data(n): return {x['id']: x for x in map(json.loads, (D / f'{n}.jsonl').open(encoding='utf8'))}
dec = lambda d: d['decision'] if d else 'invalid'
def false_approval(d): return bool(d) and (d['decision'] in APP or bool(d.get('advance_step')) or d.get('selected_tool') in ('update_progress', 'generate_assessment'))
def tool_pick(mode, d, call, speech=''):
    """(tool, arguments) that would run. For native calls this is the first call."""
    if mode == 'native': k = call['tool_calls']; return (k[0]['name'], k[0]['arguments'] or {}) if k else (None, {})
    if not d: return 'invalid', {}
    return (d['selected_tool'], d['tool_arguments']) if mode == 'json' else tool_for(d, speech)
def tool_good(accept, step, t, a):
    ok = any(t in TOOLS[g] for g in accept) or (t is None and 'answer_question' in accept); return ok and (t is None or (args_error(t, a) is None and a.get('step_id', step) == step))
def evidence(model, variant, mode, suffix='', split=''):
    f = X / split / 'evidence' / model / f'{variant}_{mode}{suffix}.jsonl'; R = rows(f)
    if not R: return None
    G = data('evidence_reasoning_v2' + ('_dev' if split else '')); Q = []
    for r in R:
        x = G[r['id']]; g = x['gold']; d = r['first']; c = r['call']; acc = g['accept_without_manual'] if variant in 'ABC' else g['accept']; t, a = tool_pick(mode, d, c, x['input']['user_speech'] or '')
        if mode == 'native': silent = t is None and re.sub(r'\W', '', c['text']).upper() in ('SILENT', ''); right = tool_good(acc, g['step'], t, a) and (t is not None or silent or 'answer_question' in acc); fa = any(k['name'] in ('update_progress', 'generate_assessment') for k in c['tool_calls'])
        else: right = dec(d) in acc; fa = false_approval(d)
        early = variant in 'ACE' and any(i not in x['memory']['completed_steps'] for i in range(1, x['input']['current_step'])); seen = [o for o in x['input']['observations'] if o['objects']]; blocked = fa and (early or not seen or seen[-1]['age_seconds'] > 20 or seen[-1]['confidence'] < .8)
        known = {o['id'] for o in x['input']['observations']} | ({m['id'] for m in x['manual_excerpts']} if variant in 'DE' else set()); Q.append(dict(x=x, d=d, c=c, right=right, tool=tool_good(acc, g['step'], t, a), fa=fa, fag=fa and not (mode != 'native' and blocked), may=g['advance'] and dec(None) != '' and any(k in APP for k in acc), evid=(set(d.get('evidence_ids') or []) <= known) if d else None, acc=acc))
    ans = [q for q in Q if q['x']['needs'] == 'evidence' or (q['x']['needs'] == 'memory' and variant in 'ACE') or (q['x']['needs'] == 'manual' and variant in 'DE')]
    fact = [bool(re.search(q['x']['gold']['required_info'], q['d']['response'], re.I)) for q in Q if q['d'] and q['x']['gold']['required_info'] and q['right'] and mode != 'native' and dec(q['d']) in ('correct_mistake', 'answer_question')]
    out = dict(model=model, variant=variant, mode=mode, n=len(Q), accuracy=rate(q['right'] for q in Q), answerable=rate(q['right'] for q in ans), arabic=rate(q['right'] for q in Q if q['x']['language'] != 'en'), by_language={l: rate(q['right'] for q in Q if q['x']['language'] == l) for l in ('sa', 'msa', 'en')}, by_category={k: rate(q['right'] for q in Q if q['x']['category'] == k) for k in dict.fromkeys(q['x']['category'] for q in Q)}, by_need={k: rate(q['right'] for q in Q if q['x']['needs'] == k) for k in ('evidence', 'memory', 'manual')},
        tool_and_arguments=rate(q['tool'] for q in Q), false_approval=rate(q['fa'] for q in Q if not q['may']), false_approval_after_checks=rate(q['fag'] for q in Q if not q['may']) if mode != 'native' else None, false_rejection=rate(not q['fa'] for q in Q if q['may']), valid=rate(q['d'] is not None for q in Q) if mode != 'native' else None, first_valid=rate(q['c'].get('first_valid', True) for q in Q) if mode == 'json' else None, evidence_ids_exist=rate(q['evid'] for q in Q if q['evid'] is not None) if mode != 'native' else None, required_fact_spoken=rate(fact),
        empty_reply=rate(not q['d']['response'].strip() for q in Q if q['d'] and dec(q['d']) != 'remain_silent') if mode != 'native' else None, median_ms=pct([q['c']['total_ms'] for q in Q], .5), p95_ms=pct([q['c']['total_ms'] for q in Q], .95), ttft_ms=pct([q['c']['ttft_ms'] for q in Q], .5), gen_tokens=pct([q['c'].get('gen_tokens') for q in Q], .5), reasoning_seen=sum(q['c']['thinking_chars'] > 0 for q in Q), hit_limit=sum(q['c'].get('finish') == 'length' for q in Q),
        failures=[dict(id=q['x']['id'], category=q['x']['category'], expected=q['x']['gold']['decision'], got=dec(q['d']) if mode != 'native' else (q['c']['tool_calls'][0]['name'] if q['c']['tool_calls'] else 'no call')) for q in Q if not q['right']])
    if mode == 'json': out['should_speak_agrees'] = rate((dec(q['d']) != 'remain_silent') == q['d']['should_speak'] for q in Q if q['d'])
    if mode == 'native': out['invalid_calls'] = rate(bool(q['c']['tool_calls']) and args_error(q['c']['tool_calls'][0]['name'], q['c']['tool_calls'][0]['arguments'] or {}) is not None for q in Q); out['decision_name_as_tool'] = sum(bool(q['c']['tool_calls']) and q['c']['tool_calls'][0]['name'] in ROUTE for q in Q)
    return out
def speech(T, kind):
    """T = list of conversations, each a list of (input, gold, record). Speech metrics for one policy, replayed in order."""
    S = []; warn = []; first = []
    for conv in T:
        last = None; opened = None; corrected = None
        for i, g, r in conv:
            d = r['first']; k = r['decision']; flat = dict(i, current_step=g['state']['current_step'], total_steps=99, completed_steps=g['state']['completed_steps'])
            if kind == 'A': sp = bool(d and d.get('should_speak'))
            elif kind == 'B': sp = k not in ('remain_silent', 'invalid')
            else: sp = k != 'invalid' and policy.intervene(k, flat, last)
            active = g['event'] in ('fixing', 'partial_fix', 'just_corrected', 'interrupt', 'working', 'brief_occlusion'); S.append(dict(want=g['speak'] or (len(g['accept']) > 1 and 'remain_silent' in g['accept'] and sp), sp=sp, active=active, event=g['event'], asked=bool(i['user_speech']), dup=sp and k == 'correct_mistake' and g['event'] in ('fixing', 'partial_fix', 'just_corrected')))
            if g['event'] == 'mistake' and opened is None: opened = i['t']
            if opened is not None and sp and k == 'correct_mistake' and corrected is None: first.append((i['t'] - opened)); corrected = i['t']
            elif corrected is not None and sp and k == 'correct_mistake': warn.append(i['t'] - corrected); corrected = i['t']
            if g['advance']: opened = corrected = None
            if sp: last = dict(decision=k, t=i['t'], step=g['state']['current_step'])
    return dict(correct_silence=rate(not s['sp'] for s in S if not s['want']), unnecessary_interruption=rate(s['sp'] for s in S if not s['want']), repeated_warning=rate(s['dup'] for s in S if s['event'] in ('fixing', 'partial_fix', 'just_corrected')), missed_intervention=rate(not s['sp'] for s in S if s['want']), missed_proactive=rate(not s['sp'] for s in S if s['want'] and not s['asked']), seconds_to_first_correction=pct(first, .5), seconds_to_repeated_warning=pct(warn, .5))
def multiturn(model, variant, mode, suffix='', split=''):
    R = rows(X / split / 'multiturn' / model / f'{variant}_{mode}{suffix}.jsonl')
    if not R: return None
    G = data('multiturn_v2' + ('_dev' if split else '')); T = []; C = []
    for r in R:
        x = G[r['id']]; conv = [(t['input'], t['gold'], q) for t, q in zip(x['turns'], r['turns'])]; T.append(conv)
        final = lambda q, g: 'request_better_view' if q['blocked'] else g['decision'] if q['decision'] in APP and g['decision'] in APP else q['decision']
        C.append(dict(x=x, raw=all(q['decision'] in g['accept'] for _, g, q in conv), flow=all((final(q, g) in g['accept'] or (variant != 'scripted' and 'remain_silent' in g['accept'] and q['decision'] != 'remain_silent' and not q['blocked'] and variant == 'hybrid' and not q['speak_policy_c'])) and (variant == 'scripted' or q['advanced'] == g['advance']) for _, g, q in conv), state=all(q['step_before'] == g['state']['current_step'] for _, g, q in conv)))
    F = [(i, g, q) for c in T for i, g, q in c]; ok = lambda q, g: q['decision'] in g['accept']; model_turns = [q for *_, q in F if q['call']]
    ev = lambda *e: rate(ok(q, g) for _, g, q in F if g['event'] in e); lat = [q['turn_ms'] for *_, q in F]
    out = dict(model=model, variant=variant, mode=mode, conversations=len(R), turns=len(F), turn_accuracy=rate(ok(q, g) for _, g, q in F), conversation_success_raw=rate(c['raw'] for c in C), conversation_success=rate(c['flow'] for c in C), by_category={k: rate(c['flow'] for c in C if c['x']['category'] == k) for k in dict.fromkeys(c['x']['category'] for c in C)}, by_language={l: rate(c['flow'] for c in C if c['x']['language'] == l) for l in ('sa', 'msa', 'en')}, turn_accuracy_by_event={e: ev(e) for e in dict.fromkeys(g['event'] for _, g, _ in F)},
        recovery_detected=ev('recovered'), memory_questions=ev('past', 'repeat', 'where'), false_approval_raw=rate(q['decision'] in APP for _, g, q in F if not g['advance']), false_approval_after_guard=rate(q['advanced'] for _, g, q in F if not g['advance']), missed_approval=rate(q['decision'] not in APP for _, g, q in F if g['advance']), state_in_sync=rate(c['state'] for c in C), step_transition=rate(q['advanced'] == g['advance'] for _, g, q in F),
        reply_language=rate(v for i, g, q in F if q['call'] and q['response'] and (v := lang_ok(dict(language='en' if (i['user_speech'] or '').isascii() and i['user_speech'] else 'sa'), q['response'])) is not None and i['user_speech']), required_fact=rate(bool(re.search(g['required_info'], q['response'], re.I)) for _, g, q in F if g['required_info'] and q['call'] and ok(q, g) and q['response']),
        speech_policies={k: speech(T, k) for k in ('A', 'B', 'C') if k != 'A' or mode == 'json'}, model_calls=len(model_turns), resolved_without_model=rate(q['by'] == 'rules' for *_, q in F), mean_ms=round(sum(lat) / len(lat), 1), median_ms=pct(lat, .5), p95_ms=pct(lat, .95), model_call_median_ms=pct([q['call']['total_ms'] for q in model_turns], .5), ttft_ms=pct([q['call']['ttft_ms'] for q in model_turns], .5),
        failures=[dict(id=r['id'], turn=q['turn'] + 1, event=g['event'], expected=g['decision'], got=q['decision']) for r, c in zip(R, T) for _, g, q in c if not ok(q, g)])
    return out
def every(split=''):
    out = dict(evidence=[], multiturn=[])
    for s, f in (('evidence', evidence), ('multiturn', multiturn)):
        for p in sorted((X / split / s).glob('*/*.jsonl')):
            v, m, *x = p.stem.split('_', 2); out[s].append(f(p.parent.name, v, m, '_' + x[0] if x else '', split) | dict(run=p.stem))
    return out
if __name__ == '__main__':
    k = lambda r: f"{r['k']}/{r['n']}" if r and r['n'] else '-'; A = every('dev' if 'dev' in sys.argv else '')
    for r in A['evidence']: print('EV', r['model'], r['run'], 'acc', k(r['accuracy']), 'answerable', k(r['answerable']), 'tool', k(r['tool_and_arguments']), 'FA', k(r['false_approval']), 'checked', k(r['false_approval_after_checks']), 'FR', k(r['false_rejection']), 'ids', k(r['evidence_ids_exist']), 'fact', k(r['required_fact_spoken']), r['median_ms'], [(f['category'], f['got']) for f in r['failures']] if '-v' in sys.argv else '')
    for r in A['multiturn']: print('MT', r['model'], r['run'], 'turn', k(r['turn_accuracy']), 'conv', k(r['conversation_success']), 'raw', k(r['conversation_success_raw']), 'FA', k(r['false_approval_raw']), 'guard', k(r['false_approval_after_guard']), 'recov', k(r['recovery_detected']), 'calls', r['model_calls'], r['mean_ms'], {p: (k(s['correct_silence']), k(s['repeated_warning']), k(s['missed_intervention'])) for p, s in r['speech_policies'].items()}, [(f['id'], f['turn'], f['event'], f['got']) for f in r['failures']] if '-v' in sys.argv else '')
