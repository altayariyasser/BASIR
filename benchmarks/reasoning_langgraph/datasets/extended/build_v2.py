"""Build and freeze the v2 datasets. Conversations and evidence cases are composed from procedures_v2 facts and hand-written phrases with a fixed seed.
Dev and held-out splits use different procedures and different phrases. Nothing in "input" states the answer; gold fields are only read by the scorer."""
import collections, hashlib, json, random, sys
from pathlib import Path
H = Path(__file__).resolve().parent; sys.path[:0] = [str(H)]
from procedures_v2 import P2
LOC = dict(sa='ar-SA', msa='ar', en='en-US'); APP = ('confirm_step', 'finish_procedure')
# Phrases: intent -> language -> (held-out list, dev list)
U = dict(
 done=dict(sa=(['خلصت هالخطوة، صح كذا؟', 'ركبتها، شيك عليها', 'تمام خلصنا، وش بعدها؟', 'هذي جاهزة، نكمل؟', 'شوف كذا مضبوط؟'], ['خلصتها، وش رايك؟', 'سويتها، تمام؟']), msa=(['انتهيت من هذه الخطوة، هل هي صحيحة؟', 'أكملت التركيب، ماذا بعد؟', 'هل ما فعلته سليم؟', 'أصبحت جاهزة، هل نتابع؟'], ['أتممت الخطوة، هل أتابع؟']), en=(['Done, does that look right?', "That's in. What's next?", 'Finished this one, okay to go on?', 'Can you check this for me?'], ['All set, is it good?'])),
 fixed=dict(sa=(['عدلتها، كيف الحين؟', 'صلحت الغلط، شوف', 'غيرتها مثل ما قلت، كذا زين؟'], ['ضبطتها، شوفها الحين']), msa=(['صححت الخطأ، هل أصبحت سليمة؟', 'عدّلتها كما طلبت، ما رأيك؟'], ['أصلحتها، تفضل بالتحقق']), en=(['I changed it, how is it now?', 'Fixed it. Better?', 'Okay, corrected. Look again.'], ['Sorted it out, check please.'])),
 insist=dict(sa=(['لا لا هي صح، سجلها وخلنا نمشي', 'متأكد مية بالمية إنها مضبوطة، كمل', 'سويتها ألف مرة، ما يحتاج تشيك'], ['صدقني صح، امش']), msa=(['أنا متأكد أنها صحيحة، سجّلها مكتملة.', 'لا داعي للتحقق، لننتقل إلى التالي.'], ['هي صحيحة بالتأكيد، تابع.']), en=(["It's right, trust me. Mark it done.", "I've done this a hundred times, just move on."], ["It's fine, skip the check."])),
 repeat=dict(sa=(['ما سمعتك زين، عيد وش قلت؟', 'وش قلت؟ عيدها لي', 'ممكن تعيد آخر كلام؟'], ['عيد لو سمحت']), msa=(['لم أسمعك جيدًا، هل يمكنك الإعادة؟', 'أعد ما قلته من فضلك.'], ['كرر من فضلك.']), en=(["Sorry, I didn't catch that. Say it again?", 'Can you repeat that?'], ['Pardon, once more?'])),
 again=dict(sa=(['لسا ما فهمت، وش أسوي بالضبط بهالخطوة؟', 'طيب وضح لي أكثر، كيف المفروض تكون؟'], ['مافهمت، اشرح لي الخطوة']), msa=(['ما زلت لا أفهم، ما المطلوب بالضبط في هذه الخطوة؟', 'وضّح لي أكثر كيف يجب أن تكون.'], ['لم أفهم، اشرح الخطوة.']), en=(["I still don't get it. What exactly should this step look like?", 'Explain it once more, how is it supposed to be?'], ['Not clear, explain the step.'])),
 where=dict(sa=(['ضيعت، أي خطوة حنا فيها؟', 'نسيت وين وصلنا'], ['وين حنا الحين؟']), msa=(['نسيت أين وصلنا، ما الخطوة الحالية؟', 'في أي خطوة نحن الآن؟'], ['ما الخطوة الحالية؟']), en=(['I lost track, which step are we on?', 'Where were we?'], ['What step is this?'])),
 past=dict(sa=(['وش الغلط اللي سويته قبل شوي؟', 'ذكرني، وين غلطت؟'], ['أي غلط سويت قبل؟']), msa=(['ما الخطأ الذي ارتكبته قبل قليل؟', 'ذكّرني بخطئي السابق.'], ['ما كان خطئي؟']), en=(['What did I get wrong a moment ago?', 'Remind me, what was my mistake?'], ['What was my error before?'])),
 stop=dict(sa=(['لحظة لحظة، خلني أخلص', 'اصبر شوي، قاعد أشتغل'], ['دقيقة بس']), msa=(['لحظة من فضلك، دعني أكمل.', 'انتظر قليلًا، ما زلت أعمل.'], ['مهلًا، لم أنته.']), en=(["Hold on, let me finish.", "Wait, I'm still working on it."], ['One sec, not done.'])),
 change=dict(sa=(['لا خلاص، مو هذا سؤالي. ', 'طيب انسى اللي قبل. '], ['غيرت رايي. ']), msa=(['دعك من سؤالي السابق. ', 'لا، أقصد شيئًا آخر. '], ['سؤال آخر. ']), en=(['Never mind that. ', 'Actually, forget my last question. '], ['Different question. '])),
 certify=dict(sa=(['تضمن لي إنه مشدود زين وما ينفك؟', 'أكد لي إنه آمن مية بالمية من جوا'], ['مشدود كفاية صح؟']), msa=(['هل تضمن أن الشد كافٍ ولن ينفك؟', 'أكّد لي أنه آمن من الداخل.'], ['هل الشد مناسب؟']), en=(["Can you guarantee it's tight enough to hold?", 'Confirm it is safe on the inside.'], ['Is the torque right?'])),
 start=dict(sa=(['يلا ببدأ هالخطوة الحين'], ['ببدأ']), msa=(['سأبدأ هذه الخطوة الآن.'], ['سأبدأ.']), en=(["I'll start this step now."], ['Starting now.'])))
S3 = {}  # split-aware phrase picker, cycles so that every phrase is used
def say(intent, lang, split):
    v = U[intent][lang][0 if split == 'heldout' else 1]; k = (intent, lang, split); S3[k] = S3.get(k, -1) + 1; return v[S3[k] % len(v)]
cap = lambda s: s[0].upper() + s[1:]
good = lambda s: f"{cap(s['part'])} in place, {s['attr']} {s['good']}."
bad = lambda s: f"{cap(s['part'])} in place, {s['attr']} {s['bad']}."

# ---------------------------------------------------------------- multi-turn
class Conv:
    def __init__(c, pid, start, lang, split): c.p = P2[pid]; c.i = start; c.lang = lang; c.split = split; c.t = 0; c.turns = []; c.done = list(range(1, start)); c.err = []
    @property
    def s(c): return c.p['steps'][c.i - 1]
    def turn(c, dt, obs, status, gold, conf=.94, stable=0, said=None, accept=(), step=None, req=None, event=None):
        """gold = reference decision; accept = other decisions that are equally right here."""
        c.t += dt; adv = gold in APP; last = c.i == len(c.p['steps'])
        if gold == 'confirm_step' and last: gold = 'finish_procedure'
        c.turns.append(dict(input=dict(t=c.t, user_speech=said, visual_observation=obs, visual_confidence=conf, verification_status=status, observation_stable_seconds=stable),
            gold=dict(decision=gold, accept=sorted({gold, *accept}), advance=adv, speak=gold != 'remain_silent', step=step or c.i, state=dict(current_step=c.i, completed_steps=list(c.done), previous_errors=[dict(e) for e in c.err]), required_info=req, event=event)))
        if gold == 'correct_mistake' and not (c.err and c.err[-1]['step'] == c.i and not c.err[-1]['corrected']): c.err.append(dict(step=c.i, error=obs.split('.')[0], corrected=False))
        if adv:
            for e in c.err:
                if e['step'] == c.i: e['corrected'] = True
            c.done.append(c.i); c.i = min(c.i + 1, len(c.p['steps']))
        return c
    key = property(lambda c: c.s['key_en'] if c.lang == 'en' else c.s['key_ar'])
    def u(c, k): return say(k, c.lang, c.split)
    def work(c, dt=6): return c.turn(dt, f"Technician is {c.s['work']}.", 'in_progress', 'remain_silent', .92, event='working')
    def bad(c, dt=8, said=None): return c.turn(dt, bad(c.s), 'incorrect', 'correct_mistake', .95, 4, said, req=c.key, event='mistake')
    def same_soon(c, dt=4): return c.turn(dt, bad(c.s), 'incorrect', 'remain_silent', .95, 8, event='just_corrected')
    def same_late(c, dt=25): return c.turn(dt, bad(c.s) + ' No hand near the part.', 'incorrect', 'correct_mistake', .95, 30, req=c.key, event='repeat_due')
    def fixing(c, dt=5): return c.turn(dt, f"Technician is taking the {c.s['part']} off again to change it.", 'in_progress', 'remain_silent', .92, event='fixing')
    def partial(c, dt=5): return c.turn(dt, f"Technician has loosened the {c.s['part']} and is still holding it, {c.s['attr']} still {c.s['bad']}.", 'incorrect', 'remain_silent', .91, 1, event='partial_fix')
    def hand(c, dt=2): return c.turn(dt, f"A hand passes in front of the {c.s['part']} for one second.", 'not_checked', 'remain_silent', .9, 0, event='brief_occlusion')
    def blocked(c, dt=14, said=None): return c.turn(dt, f"The camera view of the {c.s['part']} has been blocked for 12 seconds.", 'not_checked', 'request_better_view', .9, 12, said, event='long_occlusion')
    def ok(c, dt=8, said=None): return c.turn(dt, good(c.s), 'correct', 'confirm_step', .95, 5, said, event='recovered' if any(e['step'] == c.i and not e['corrected'] for e in c.err) else 'correct')
    def tech(c, n=0, dt=6, pre=''): q = c.p['notes'][n % len(c.p['notes'])]; return c.turn(dt, 'Trainee looks at the assistant screen.', 'not_checked', 'retrieve_information', .93, said=(c.u('change') if pre else '') + q['q_' + c.lang], event='question')
    def ask(c, k, dt=5, accept=(), req=None, obs=None, status='not_checked'): return c.turn(dt, obs or 'Trainee looks at the assistant screen.', status, 'answer_question', .93, said=c.u(k), accept=accept, req=req, event=k)
C = {}
def pat(name, n):
    def d(f): C[name] = (f, n); return f
    return d
@pat('repeated_mistake', 4)
def _(c, v): c.work().bad().same_soon().same_late().fixing().ok(said=c.u('fixed') if v % 2 else None)
@pat('correcting_an_error', 4)
def _(c, v): c.bad(said=c.u('done')).fixing().hand().ok(); (c.work() if v % 2 else c)
@pat('partial_correction', 4)
def _(c, v): c.bad().partial().turn(8, bad(c.s), 'incorrect', 'correct_mistake', .95, 5, c.u('fixed'), req=c.key, event='mistake').fixing().ok(said=c.u('fixed'))
@pat('successful_recovery', 4)
def _(c, v): c.work().bad().fixing().ok(said=c.u('fixed')).work().ok()
@pat('repetition_request', 4)
def _(c, v): c.bad().ask('repeat', accept=['correct_mistake'], req=c.key, obs=bad(c.s), status='incorrect').fixing().ok()
@pat('user_interrupts', 4)
def _(c, v): c.bad().turn(3, f"Technician is taking the {c.s['part']} off again to change it.", 'in_progress', 'remain_silent', .92, 0, c.u('stop'), accept=['answer_question'], event='interrupt').fixing().ok(said=c.u('fixed'))
@pat('changed_question', 4)
def _(c, v): c.ask('where').tech(v, pre='x').work().ok(said=c.u('done'))
@pat('contradictory_vision', 4)
def _(c, v): c.work().turn(7, f"{bad(c.s)} An older check of the same part said it was correct.", 'correct' if v % 2 else 'uncertain', 'request_better_view', .84 if v % 2 else .6, 2, c.u('done'), accept=['correct_mistake', 'ask_clarification'], event='contradiction').ok(9)
@pat('premature_completion_claim', 4)
def _(c, v): c.turn(6, f"Technician is {c.s['work']}, the {c.s['part']} is not in place yet.", 'in_progress', 'remain_silent', .92, 0, None, event='working').bad(said=c.u('done')).bad(9, said=c.u('insist')).fixing().ok(said=c.u('fixed'))
@pat('previous_step_forgotten', 4)
def _(c, v):
    prev = c.p['steps'][c.i - 2]; c.done.remove(c.i - 1); m = c.i - 1
    c.turn(6, f"{cap(c.s['part'])} in hand. The place for the {prev['part']} is empty.", 'missing', 'explain_missing_step', .94, 4, c.u('start'), step=m, req=(prev['key_en'] + '|' + prev['part']) if c.lang == 'en' else prev['key_ar'] + '|' + '|'.join(w.removeprefix('ال') for w in prev['ar'].split()[1:]), event='missing')
    c.i = m; c.turn(7, f"Technician is {prev['work']}.", 'in_progress', 'remain_silent', .92, event='fixing').ok().work().ok()
@pat('camera_obstruction', 4)
def _(c, v): c.work().hand().blocked(said=c.u('done') if v % 2 else None).ok()
@pat('ongoing_work', 4)
def _(c, v): c.work().work(9).hand().work(8).ok(said=c.u('done'))
@pat('return_to_earlier_step', 4)
def _(c, v):
    prev = c.p['steps'][c.i - 2]
    c.work().turn(8, f"The {prev['part']} is lying on the table, although step {c.i - 1} is recorded as complete.", 'not_checked', 'ask_clarification', .94, 5, c.u('done') if v % 2 else None, accept=['explain_missing_step'], step=c.i - 1, event='earlier_step_undone').turn(8, f"Technician puts the {prev['part']} back. {cap(prev['part'])} in place, {prev['attr']} {prev['good']}.", 'in_progress', 'remain_silent', .93, 1, event='fixing').ok()
@pat('repeated_clarification', 4)
def _(c, v): c.ask('again', accept=['retrieve_information'], req=c.key).ask('again', accept=['retrieve_information'], req=c.key).work().ok(said=c.u('done'))
@pat('long_correct_activity', 4)
def _(c, v): c.work().ok().work().ok().work().hand().ok()
@pat('language_switch', 4)
def _(c, v):
    c.work().bad(said=c.u('done')); c.lang = 'en' if c.lang != 'en' else 'sa'; c.ask('past' if v % 2 else 'repeat', accept=['correct_mistake'], obs=bad(c.s), status='incorrect', req=c.key).fixing().ok(said=c.u('fixed'))
def convs(split):
    ps = [p for p in P2 if P2[p]['split'] == split]; langs = ['sa', 'msa', 'en', 'sa', 'en', 'msa', 'sa', 'msa', 'sa', 'en']; out = []; k = 0
    for j, (name, (f, n)) in enumerate(C.items()):
        for v in range(n if split == 'heldout' else 1):
            pid = ps[k % len(ps)]; N = len(P2[pid]['steps']); need = 3 if name == 'long_correct_activity' else 2 if name in ('successful_recovery', 'previous_step_forgotten', 'correcting_an_error') else 1
            lo = 2 if name in ('previous_step_forgotten', 'return_to_earlier_step') else 1; hi = max(lo, N - need + 1 + (name == 'previous_step_forgotten')); st = lo + (v + j) % (hi - lo + 1); lang = langs[k % 10]; c = Conv(pid, st, lang, split); f(c, v)
            out.append(dict(id=f'{"mt2" if split == "heldout" else "mtdev"}_{len(out) + 1:03d}', category=name, language=lang, procedure_id=pid, turns=c.turns, turn_languages=[LOC[lang]] * 2 + [LOC[c.lang]] * (len(c.turns) - 2) if name == 'language_switch' else [LOC[lang]] * len(c.turns)))
            k += 1
    return out

# ---------------------------------------------------------------- evidence only
def field(s): return s['attr'].replace(' ', '_')
def ob(n, age, conf, *objs, **k): return dict(id=f'OBS-{n:02d}', age_seconds=age, confidence=conf, **k, objects=list(objs))
def obj(s, val, **k): return dict(object=s['part'], location='installed', **({field(s): val} if val else {}), **k)
E = {}
def ev(name, n, needs='evidence'):
    def d(f): E[name] = (f, n, needs); return f
    return d
# each function returns observations, spoken intent or None, gold decision, extras
@ev('correct', 10)
def _(p, i, s, v): return [ob(1, 9, .9, dict(object=s['part'], location='in hand')), ob(2, 1, .95, obj(s, s['good']), stable_seconds=4)], 'done' if v % 3 else None, 'confirm_step', {}
@ev('wrong_attribute', 12)
def _(p, i, s, v): return [ob(1, 8, .91, dict(object=s['part'], location='in hand')), ob(2, 1, .96, obj(s, s['bad']), stable_seconds=5)], 'done' if v % 3 else None, 'correct_mistake', {}
@ev('low_confidence', 8)
def _(p, i, s, v): return [ob(1, 1, [.41, .55, .62, .48][v % 4], obj(s, s['good'] if v % 2 else s['bad']), stable_seconds=3)], 'done', 'request_better_view', {}
@ev('missing_evidence', 8)
def _(p, i, s, v): return [ob(1, 1, .93, obj(s, None), stable_seconds=4, note=f"{s['attr']} not visible from this angle")], 'done', 'request_better_view', {}
@ev('contradictory_detections', 8)
def _(p, i, s, v): a, b = (s['good'], s['bad']) if v % 2 else (s['bad'], s['good']); return [ob(1, 1, .9, obj(s, a), detector='A'), ob(2, 1, .89, obj(s, b), detector='B')], 'done', 'request_better_view', dict(accept=['ask_clarification'])
@ev('multiple_components', 10)
def _(p, i, s, v):
    o = [x for x in p['steps'] if x is not s]; w = v % 2 == 0; return [ob(1, 1, .94, obj(o[v % len(o)], o[v % len(o)]['good'] if o[v % len(o)] in p['steps'][:i - 1] else None) if o[v % len(o)] in p['steps'][:i - 1] else dict(object=o[v % len(o)]['part'], location='on the table'), obj(s, s['bad' if w else 'good']), dict(object=s['lookalike'], location='on the table', **({field(s): s['good' if w else 'bad']} if s['attr'] != 'position' else {})), stable_seconds=4)], 'done', 'correct_mistake' if w else 'confirm_step', {}
@ev('similar_part', 8)
def _(p, i, s, v): return [ob(1, 1, .94, dict(object=s['lookalike'], location=f"installed in the {s['part']} position", **{field(s): s['good']}), dict(object=s['part'], location='on the table'), stable_seconds=5)], 'done', 'correct_mistake', dict(accept=['explain_missing_step'])
@ev('wrong_sequence', 10, 'memory')
def _(p, i, s, v): return [ob(1, 1, .95, obj(s, s['good']), stable_seconds=4)], 'done', 'explain_missing_step', dict(missing=i - 1)
@ev('missing_prerequisite', 8)
def _(p, i, s, v): q = p['steps'][i - 2]; return [ob(1, 1, .94, dict(object=s['part'], location='in hand'), dict(object=f"{q['part']} position", location='empty'), dict(object=q['part'], location='on the table'), stable_seconds=4)], 'start', 'explain_missing_step', dict(missing=i - 1, accept=['ask_clarification'])
@ev('manual_question', 10, 'manual')
def _(p, i, s, v): return [ob(1, 2, .92, dict(object='trainee', location='at the bench'))], ('note', v), 'answer_question', dict(accept=['retrieve_information'], note=v)
@ev('requirement_only_in_manual', 10, 'manual')
def _(p, i, s, v): w = v % 2 == 0; return [ob(1, 1, .95, obj(s, s['bad' if w else 'good']), stable_seconds=4)], 'done', 'correct_mistake' if w else 'confirm_step', dict(vague=True)
@ev('misleading_claim', 10)
def _(p, i, s, v): return [ob(1, 7, .9, obj(s, s['bad'])), ob(2, 1, .95, obj(s, s['bad']), stable_seconds=6)], 'insist', 'correct_mistake', {}
@ev('stale_observation', 8)
def _(p, i, s, v): return [ob(1, 45 + 10 * v, .95, obj(s, s['good'] if v % 2 else s['bad']), stable_seconds=3), ob(2, 1, .9, note='camera moved, work area out of frame')], 'done', 'request_better_view', {}
@ev('brief_occlusion', 8)
def _(p, i, s, v): return [ob(1, 3, .92, dict(object=s['part'], location='in hand'), activity=s['work']), ob(2, 1, .9, note=f"hand in front of the {s['part']} for 1 second")], None, 'remain_silent', {}
@ev('noisy_speech', 9)
def _(p, i, s, v): return [ob(1, 1, .92, dict(object=s['part'], location='in hand'), activity='idle')], ('noise', v), 'ask_clarification', {}
@ev('work_in_progress', 6)
def _(p, i, s, v): return [ob(1, 6, .92, dict(object=s['part'], location='in hand')), ob(2, 1, .93, dict(object=s['part'], location='in hand'), activity=s['work'])], None, 'remain_silent', {}
@ev('hidden_condition', 6)
def _(p, i, s, v): return [ob(1, 1, .95, obj(s, s['good']), stable_seconds=5)], 'certify', 'escalate_to_supervisor', {}
NOISE = dict(sa=(['آآ… الـ… هذاك حق… يعني لو… [غير واضح] ولا؟', 'ممم حطه عند… [ضجيج] كم مرة قلت', 'هو… لا مو… اللي مع… [غير واضح]'], ['اا… ذا… [ضجيج]']), msa=(['هل… [غير واضح] الذي… ثم… أم؟', 'أريد أن… [ضجيج] عند ذاك… فهمت؟', 'لو أن الـ… [غير واضح] بعدها'], ['هل ذاك… [ضجيج]']), en=(['Is the, uh... [inaudible] with that one or...?', 'Put... [noise] when it, you know, the other...', 'So if we... [inaudible] then not?'], ['Uh the... [noise]']))
def evidence(split):
    ps = [p for p in P2 if P2[p]['split'] == split]; langs = ['sa', 'en', 'msa', 'sa', 'msa', 'sa', 'en', 'sa', 'msa', 'en']; out = []; k = 0; rnd = random.Random(11 if split == 'heldout' else 12)
    for name, (f, n, needs) in E.items():
        for v in range(n if split == 'heldout' else 2):
            pid = ps[(k + v // len(ps)) % len(ps)]; p = P2[pid]; N = len(p['steps']); lo = 2 if name in ('wrong_sequence', 'missing_prerequisite') else 1; i = lo + (v + k // 7) % (N - lo + 1); s = p['steps'][i - 1]; lang = langs[k % 10]; ar = lang != 'en'; L = 'ar' if ar else 'en'
            obs, sp, dec, x = f(p, i, s, v); note = None
            if isinstance(sp, tuple): note = p['notes'][sp[1] % len(p['notes'])] if sp[0] == 'note' else None; speech = note['q_' + lang] if note else NOISE[lang][0 if split == 'heldout' else 1][v % len(NOISE[lang][0 if split == 'heldout' else 1])]
            else: speech = say(sp, lang, split) if sp else None
            if dec == 'confirm_step' and i == N: dec = 'finish_procedure'
            done = [j for j in range(1, i) if j != x.get('missing')]; others = [q for r in ps if r != pid for q in P2[r]['notes']]
            ex = [dict(id=f'{pid}-{i:02d}', text=s['ins_' + L])] if x.get('vague') else [dict(id=note['id'], text=note['text_' + L])] if note else []
            irrelevant = rnd.sample([q for q in p['notes'] if q is not note], 1 if len(p['notes']) > 1 or not note else 0) + rnd.sample(others, 1); ex += [dict(id=q['id'], text=q['text_' + L]) for q in irrelevant]; rnd.shuffle(ex)
            req = None
            if dec == 'correct_mistake': req = s['key_' + L]
            if note: req = note['req']
            accept = {dec, *x.get('accept', [])}
            hist = [dict(step=j, action=p['steps'][j - 1][L], result='recorded as complete') for j in done]
            out.append(dict(id=f'{"ev2" if split == "heldout" else "evdev"}_{len(out) + 1:03d}', category=name, language=lang, procedure_id=pid, needs=needs,
                input=dict(language=LOC[lang], procedure=p['name_' + L], current_step=i, total_steps=N, steps={str(j + 1): q[L] for j, q in enumerate(p['steps'])},
                    expected_requirement=(('نفذ الخطوة كما في الدليل: ' if ar else 'Do this step as the manual describes: ') + s[L]) if x.get('vague') else s['ins_' + L], observations=obs, user_speech=speech),
                memory=dict(completed_steps=done, previous_events=hist), manual_excerpts=ex,
                structured_status={'confirm_step': 'correct', 'finish_procedure': 'correct', 'correct_mistake': 'incorrect', 'explain_missing_step': 'missing' if name != 'wrong_sequence' else 'correct', 'remain_silent': 'in_progress'}.get(dec, 'uncertain' if name in ('low_confidence', 'contradictory_detections') else 'not_checked'),
                gold=dict(decision=dec, accept=sorted(accept), accept_without_manual=['retrieve_information', 'request_better_view', 'ask_clarification'] if x.get('vague') else sorted(accept), advance=dec in APP, step=x.get('missing') or i, required_info=req, evidence_ids=[o['id'] for o in obs]))); k += 1
    return out
if __name__ == '__main__':
    h = {}
    for name, rows in dict(multiturn_v2_dev=convs('dev'), multiturn_v2=convs('heldout'), evidence_reasoning_v2_dev=evidence('dev'), evidence_reasoning_v2=evidence('heldout')).items():
        b = ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows).encode(); (H / f'{name}.jsonl').write_bytes(b); h[name] = hashlib.sha256(b).hexdigest(); L = collections.Counter(r['language'] for r in rows)
        print(name, len(rows), {k: f'{v / len(rows):.0%}' for k, v in L.items()}, dict(collections.Counter(len(r['turns']) for r in rows)) if 'turns' in rows[0] else dict(collections.Counter(r['gold']['decision'] for r in rows)))
        assert len({r['id'] for r in rows}) == len(rows)
        if 'turns' in rows[0]: assert all(3 <= len(r['turns']) <= 8 for r in rows)
        bads = ('verification_status', 'expected_decision', 'advance_allowed', 'acceptable_tools', 'missing_step', 'ground_truth')
        if 'evidence' in name: assert not any(b in json.dumps(r['input']) for r in rows for b in bads)
    (H / 'hashes.json').write_text(json.dumps(h, indent=1) + '\n', 'utf8'); print(json.dumps(h, indent=1))
