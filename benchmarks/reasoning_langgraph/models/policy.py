"""Deterministic layers around the model: verification guard, intervention policy and the hybrid router. They read only fields that the running application has."""
import re
APPROVE = ('confirm_step', 'finish_procedure')
def verified(s):
    """Approval needs the verifier's own positive result, a stable and confident view, and every earlier step. No scenario label is used."""
    return s['verification_status'] == 'correct' and s['visual_confidence'] >= .8 and s['observation_stable_seconds'] >= 2 and all(i in s['completed_steps'] for i in range(1, s['current_step']))
QUESTION = r"\?|؟|^(what|which|how|why|where|can you (explain|guarantee|repeat))|وش|كيف|ليش|وين|كم |هل|ما |أي |عيد|أعد|كرر|وضح|وضّح|ذكر|اشرح|repeat|explain|remind"
CLAIM = r"خلص|جاهز|ركبت|سويت|عدل|عدّل|صلح|غيرت|صحح|أصلح|ضبط|انته|أكمل|أتمم|أصبح|سجل|سجّل|كمل|نكمل|نتابع|شيك|شوف|مضبوط|صح|تابع|ببدأ|سأبدأ|\b(done|finished|fixed|changed|corrected|sorted|check|mark it|move on|all set|that's in|skip|start|starting|right)\b"
HARD = r"تضمن|أكد لي|أكّد لي|آمن|مشدود|الشد|guarantee|safe|tight|torque|وش أسوي|المفروض|المطلوب|supposed|exactly|قلت؟|أي خطوة|أين وصلنا|وين وصلنا|غلط|خطئي|الخطأ الذي|mistake|wrong|which step|where were|never mind|forget|كم |how (often|much|long)|maximum|size|لحظة|اصبر|انتظر|hold on|wait|مهلا|دقيقة"
def simple_claim(u):
    """True for a plain 'I am done / I fixed it / please check' message, which the verifier answers. Everything else goes to the model."""
    u = (u or '').lower(); return bool(re.search(CLAIM, u)) and not re.search(HARD, u)
def rules(s, last=None):
    """Deterministic decision, or None if the rules do not cover the event. last = dict(decision, t, step) of BASIR's last message."""
    st, u, end = s['verification_status'], s['user_speech'], s['current_step'] == s['total_steps']; stable = s['observation_stable_seconds']
    if u and not simple_claim(u): return None
    if st == 'not_checked': return 'remain_silent' if not u and stable < 5 else 'request_better_view' if not u and stable >= 10 else None
    if any(i not in s['completed_steps'] for i in range(1, s['current_step'])): return 'explain_missing_step' if stable >= 2 else 'remain_silent'
    if st == 'in_progress': return 'remain_silent'
    if s['visual_confidence'] < .8 or st == 'uncertain': return 'request_better_view' if u or stable >= 10 else 'remain_silent'
    if st == 'correct': return ('finish_procedure' if end else 'confirm_step') if verified(s) else None
    if st == 'incorrect':
        if stable < 2: return 'remain_silent'
        if not u and last and last['decision'] == 'correct_mistake' and last['step'] == s['current_step'] and s['t'] - last['t'] < 15: return 'remain_silent'
        return 'correct_mistake'
    return None
def intervene(decision, s, last=None):
    """Speech policy C. Returns False to hold back speech that the decision would allow."""
    if decision == 'remain_silent': return False
    if s['user_speech']: return True  # someone is waiting for an answer
    if s['verification_status'] == 'in_progress' or (s['verification_status'] == 'incorrect' and s['observation_stable_seconds'] < 2): return False  # still working on it
    if s['verification_status'] == 'not_checked' and s['observation_stable_seconds'] < 5: return False  # brief occlusion
    if last and last['step'] == s['current_step'] and last['decision'] == decision and decision not in APPROVE and s['t'] - last['t'] < 15: return False  # same message again too soon
    return True
