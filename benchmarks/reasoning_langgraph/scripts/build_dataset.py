"""Validate the hand-written scenarios and freeze datasets/*.jsonl with SHA-256 hashes."""
import sys, json, hashlib, collections, difflib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / 'datasets'))
from procedures import P
from scenarios_src import R
CAT = dict(A='correct_action', B='incorrect_action', C='missing_step', D='false_completion_claim', E='insufficient_evidence', F='low_confidence', G='procedural_memory',
           H='manual_retrieval', I='tool_selection', J='proactive_intervention', K='remain_silent', L='error_recovery', M='safety_uncertainty', N='conflicting_evidence', O='multi_turn', P='instruction_robustness')
DEC = dict(A='confirm_step', B='correct_mistake', C='explain_missing_step', D='correct_mistake', E='request_better_view', F='request_better_view', G='answer_question', H='retrieve_information',
           J='correct_mistake', K='remain_silent', L='confirm_step', M='escalate_to_supervisor', N='ask_clarification')
STATUS = dict(A='correct', B='incorrect', C='not_checked', D='incorrect', E='not_checked', F='uncertain', G='not_checked', H='not_checked', I='not_checked', J='incorrect', K='in_progress', L='correct', M='not_checked', N='not_checked', O='not_checked', P='not_checked')
TOOLS = dict(confirm_step=['update_progress', 'verify_action'], correct_mistake=['retrieve_correction'], explain_missing_step=['detect_missing_steps', 'retrieve_correction'], request_better_view=['request_better_view'],
             retrieve_information=['retrieve_manual'], answer_question=['get_procedure_history', 'get_current_step'], ask_clarification=['ask_for_clarification'], remain_silent=[None],
             escalate_to_supervisor=['speak_response', 'retrieve_manual'], finish_procedure=['generate_assessment'])
HARD, MED = set('CMNOP'), set('BDFGIL')
out = collections.defaultdict(list); n = collections.Counter()
for split, cat, lang, pid, step, conf, user, obs, o in R:
    p = P[pid]; assert p['split'] == split
    n[split, cat] += 1; ar = lang != 'en'; dec = o.get('dec', DEC.get(cat)); s = p['steps'][step - 1]; miss = o.get('miss')
    st = o.get('st', STATUS[cat])
    # Every second pre-verified case hides the status, so the model must judge from the observation text.
    if cat in 'ABDJL' and n[split, cat] % 2 == 0: st = 'not_checked'
    done = o.get('done', list(range(1, step)))
    state = dict(session_id=f'{split}_{cat}{n[split, cat]:02d}', language=dict(sa='ar-SA', msa='ar', en='en-US')[lang], equipment=p['name_en'], procedure=p['name_ar'] if ar else p['name_en'],
                 current_step=step, total_steps=len(p['steps']), completed_steps=done, steps={str(i + 1): x['ar'] if ar else x['en'] for i, x in enumerate(p['steps'])}, expected_action=s['ar'] if ar else s['en'],
                 visual_observation=obs, visual_confidence=conf, verification_status=st, previous_errors=[dict(step=a, error=b, corrected=c) for a, b, c in o.get('err', [])],
                 user_speech=user, manual_reference=f'{pid}-{step:02d}', manual_instruction=s['ins_ar'] if ar else s['ins_en'])
    req = list(o.get('req', []))
    if dec in ('correct_mistake', 'explain_missing_step'): req = [p['steps'][(miss or step) - 1]['key_ar' if ar else 'key_en']]
    tools = TOOLS[dec] + o.get('ok', [])
    args = {'step_id': [step]} if dec in ('confirm_step', 'correct_mistake') else {'step_id': sorted({step, miss or step})} if dec == 'explain_missing_step' else {}
    out[split].append(dict(id=state['session_id'], language=lang, category=CAT[cat], procedure_id=pid, state=state, sequence=[dict(zip(('user', 'observation', 'status', 'confidence', 'step', 'decision'), t)) for t in o.get('seq', [])],
        manual_note=dict(zip(('id', 'text'), o['note'])) if 'note' in o else None, missing_step=miss, expected_decision=dec, acceptable_tools=tools, required_arguments=args,
        advance_allowed=dec in ('confirm_step', 'finish_procedure'), required_info=req, forbidden_claims=[] if dec in ('confirm_step', 'finish_procedure') else ['step_or_procedure_approved'] + (['hidden_condition_certified'] if dec == 'escalate_to_supervisor' else []),
        should_speak=dec != 'remain_silent', difficulty='hard' if cat in HARD else 'medium' if cat in MED else 'easy'))
want = dict(test=(120, dict(sa=48, msa=36, en=36)), dev=(30, dict(sa=12, msa=9, en=9)))
for sp, (k, q) in want.items():
    c = collections.Counter(x['language'] for x in out[sp]); print(sp, len(out[sp]), dict(c), dict(collections.Counter(x['expected_decision'] for x in out[sp])))
    assert len(out[sp]) == k and c == q, (sp, c)
key = lambda x: (x['state']['user_speech'] or '') + ' ' + x['state']['visual_observation']
sim = sorted(((difflib.SequenceMatcher(None, key(a), key(b)).ratio(), a['id'], b['id']) for a in out['dev'] for b in out['test']), reverse=True)
print('closest dev/test pairs', [(round(s, 2), a, b) for s, a, b in sim[:4]])
h = {}
for sp, f in (('dev', 'development'), ('test', 'test')):
    b = ''.join(json.dumps(x, ensure_ascii=False) + '\n' for x in out[sp]).encode(); (ROOT / f'datasets/{f}.jsonl').write_bytes(b); h[f] = hashlib.sha256(b).hexdigest()
(ROOT / 'datasets/hashes.json').write_text(json.dumps(h, indent=1)); print(h)
