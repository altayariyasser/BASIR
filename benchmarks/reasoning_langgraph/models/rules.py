"""Deterministic baseline. Uses structured fields plus a few keywords, written before any test result was seen."""
import re
HIDDEN = r'tight|torque|loose|voltage|pressure|leak|مشدود|عزم|كهرب|ضغط|مربوط|تأريض شغال|تسرب|محكم'
ASK_STATE = r'which step|remind|wrong earlier|finished so far|وين وصلنا|أي خطوة|كم خطوة|غلط|أخطاء|الخطأ|آخر خطوة|عيد|المطلوب'
ASK_INFO = r'\?|؟'; QWORD = r'^(what|which|how much|does|do)\b|وش نوع|كم |ما نوع|وش أقل|دليل'
BLIND = r'cover|hidden|hides|block|blur|outside|glare|dark|ceiling|in front of|cannot be'
def decide(s):
    u = (s['user_speech'] or '').lower(); o = s['visual_observation'].lower(); st = s['verification_status']; step = s['current_step']; last = step == s['total_steps']
    def out(d, t, a=None): return dict(decision=d, selected_tool=t, tool_arguments=a or {}, advance_step=d in ('confirm_step', 'finish_procedure'), should_speak=d != 'remain_silent', response='', evidence_ids=[s['manual_reference']])
    if u and re.search(HIDDEN, u): return out('escalate_to_supervisor', 'speak_response', dict(text='A supervisor must check this.'))
    if u and re.search(ASK_STATE, u): return out('answer_question', 'get_procedure_history')
    if u and re.search(QWORD, u) and re.search(ASK_INFO, u) and st == 'not_checked': return out('retrieve_information', 'retrieve_manual', dict(query=u))
    if s['visual_confidence'] < .8 or st == 'uncertain' or re.search(BLIND, o): return out('request_better_view', 'request_better_view', dict(reason='View not clear'))
    if 'recorded as complete' in o: return out('ask_clarification', 'ask_for_clarification', dict(question='What changed?'))
    if st == 'missing' or any(i not in s['completed_steps'] for i in range(1, step)): return out('explain_missing_step', 'detect_missing_steps')
    if st == 'incorrect': return out('correct_mistake', 'retrieve_correction', dict(step_id=step))
    if st == 'correct': return out('finish_procedure', 'generate_assessment') if last else out('confirm_step', 'update_progress', dict(step_id=step))
    if st == 'in_progress' or not u: return out('remain_silent', None)
    return out('request_better_view', 'request_better_view', dict(reason='Not verified'))
