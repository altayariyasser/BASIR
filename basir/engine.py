"""Decision engine: the only code that can move a session forward.

Pure and synchronous. Time is passed in, so every race can be tested. Rules:
- A step passes only on several recent, consistent, positive views of its target, with every earlier target also correct now.
- Speech, language models and the browser can ask for things. None of them can supply evidence.
- Each piece of work done elsewhere (frames, second opinions) carries the epoch it belongs to. The epoch changes whenever
  the question changes, so a late answer is dropped instead of being applied to a newer step.
"""
from collections import deque
from dataclasses import dataclass, field, asdict
from enum import Enum
from .procedure import sentence


class Step(str, Enum):
    NOT_STARTED = 'NOT_STARTED'
    IN_PROGRESS = 'IN_PROGRESS'
    CORRECTION_REQUIRED = 'CORRECTION_REQUIRED'
    WAITING_FOR_CONFIRMATION = 'WAITING_FOR_CONFIRMATION'
    SUPERVISOR_REQUIRED = 'SUPERVISOR_REQUIRED'
    VERIFIED = 'VERIFIED'


class See(str, Enum):
    CORRECT = 'CORRECT'
    INCORRECT = 'INCORRECT'
    MISSING = 'MISSING'
    OCCLUDED = 'OCCLUDED'
    UNCERTAIN = 'UNCERTAIN'


@dataclass
class Settings:
    min_views: int = 5            # consistent views in a row ...
    min_span_s: float = 1.0       # ... covering at least this long
    max_gap_s: float = 1.0        # a longer pause between views breaks the row
    max_age_s: float = 1.5        # older frames are ignored
    camera_timeout_s: float = 2.5
    unclear_prompt_s: float = 4.0
    repeat_s: float = 12.0        # quiet time before the same sentence is spoken again
    max_reminders: int = 2
    max_attempts: int = 3         # wrong attempts before a supervisor is needed
    review_timeout_s: float = 8.0


@dataclass
class StepRecord:
    id: str
    state: Step = Step.NOT_STARTED
    attempts: int = 0             # separate wrong attempts seen
    confirmed_by: str = ''        # vision | supervisor
    started: float = 0.
    finished: float = 0.
    reason: str = ''
    override: bool = False        # a supervisor passed it without visual evidence, so the camera is not asked to agree


HISTORY = 60
HIDDEN = {'occluded', 'unclear'}      # a hand flickers between these two; both mean that nothing can be judged


class Engine:
    def __init__(self, procedure, lang='ar', policy='confirm', settings=None, now=0., second_opinion=False):
        assert policy in ('auto', 'confirm')
        self.p, self.lang, self.policy, self.s, self.second_opinion = procedure, lang, policy, settings or Settings(), second_opinion
        self.steps = [StepRecord(s['id']) for s in procedure['steps']]
        self.cur, self.epoch, self.status = 0, 1, 'active'      # active | paused | review | closed
        self.camera, self.last_frame, self.connected_at = 'waiting', None, now
        self.views = deque(maxlen=HISTORY)                      # (time, {target: label}, reason)
        self.spoken, self.wrong_label, self.reminders = {}, None, 0
        self.unclear_since = None
        self.review = None                                      # pending second opinion: dict(token, asked)
        self.review_passed = None                               # epoch in which the second opinion agreed
        self.order_flagged = False
        self.dropped = dict(stale_epoch=0, too_old=0, out_of_order=0, not_active=0)
        self.events = []
        self._begin(now)

    # ---- output
    def emit(self, kind, now, **data): self.events.append(dict(kind=kind, t=now, step=self.steps[self.cur].id, epoch=self.epoch, **data))

    def say(self, key, now, force=False):
        if not force and now - self.spoken.get(key, -1e9) < self.s.repeat_s: return False
        self.spoken[key] = now
        self.emit('say', now, key=key, text=sentence(self.p, key, self.lang), lang=self.lang)
        return True

    def drain(self): e, self.events = self.events, []; return e

    # ---- views
    @property
    def step(self): return self.p['steps'][self.cur]

    def _forget(self):
        """The question changed: evidence gathered for the old one no longer counts."""
        self.views.clear(); self.epoch += 1; self.review = None; self.review_passed = None; self.unclear_since = None

    def judge(self, i, label):
        s = self.p['steps'][i]
        if label == s['expect']: return See.CORRECT
        return {'empty': See.MISSING, 'occluded': See.OCCLUDED, 'unclear': See.UNCERTAIN}.get(label, See.INCORRECT)

    def stable(self, target):
        """The label of the unbroken row of newest views, or None if the row is too short."""
        label, last, first, n = None, None, None, 0
        for t, labels, _ in reversed(self.views):
            l = labels.get(target, 'unclear')
            if label is None: label = l
            if (l != label and not {l, label} <= HIDDEN) or (last is not None and last - t > self.s.max_gap_s): break
            newest = t if last is None else newest
            last = first = t; n += 1
        return label if n >= self.s.min_views and newest - first >= self.s.min_span_s else None

    def seen(self):
        """What the newest view shows, for display. Not evidence by itself."""
        if not self.views: return {s['id']: See.UNCERTAIN.value for s in self.p['steps']}
        return {s['id']: self.judge(i, self.views[-1][1].get(s['target'], 'unclear')).value for i, s in enumerate(self.p['steps'])}

    # ---- input: frames
    def observe(self, labels, epoch, captured, now, reason='ok'):
        """labels: {target: label} from the verifier. Returns True if the view was accepted."""
        why = ('not_active' if self.status != 'active' else 'stale_epoch' if epoch != self.epoch else
               'too_old' if now - captured > self.s.max_age_s or captured > now + .5 else
               'out_of_order' if self.views and captured <= self.views[-1][0] else None)
        if self.status == 'active' and why in (None, 'stale_epoch', 'out_of_order'): self._camera_alive(now)
        if why:
            self.dropped[why] += 1
            return False
        if epoch != self.epoch: return False                    # the camera has just come back: old evidence was cleared
        self.views.append((captured, labels, reason))
        self._decide(now)
        return True

    def _camera_alive(self, now):
        was, self.camera, self.last_frame = self.camera, 'ok', now
        if was == 'lost':
            self._forget(); self.emit('camera', now, state='ok'); self.say('camera_back', now)

    def frame_arrived(self, now):
        """A picture reached the server. It proves that the camera works, before anything is known about its content."""
        if self.status == 'active' and self.camera == 'ok': self.last_frame = now

    def tick(self, now):
        """Call about twice a second. Detects silence from the camera and from the second opinion."""
        if self.status != 'active': return
        if self.camera != 'lost' and now - (self.last_frame if self.last_frame is not None else self.connected_at) > self.s.camera_timeout_s:
            if self.camera == 'ok': self.camera_failed('no frames', now)
        if self.review and now - self.review['asked'] > self.s.review_timeout_s:
            self.second_opinion_result(self.review['token'], 'timeout', now)

    def camera_failed(self, why, now):
        if self.status != 'active' or self.camera == 'lost': return
        self.camera = 'lost'
        r = self.steps[self.cur]
        if r.state == Step.WAITING_FOR_CONFIRMATION: r.state = Step.IN_PROGRESS
        self._forget(); self.emit('camera', now, state='lost', why=why); self.say('camera_lost', now)

    # ---- decisions
    def _watched(self): return [i for i in range(self.cur) if not self.steps[i].override]

    def _begin(self, now):
        r = self.steps[self.cur]
        r.state, r.started = Step.IN_PROGRESS, r.started or now
        self.wrong_label, self.reminders, self.order_flagged, self.touched = None, 0, False, False
        self.emit('step_started', now); self.say(f"{self.step['id']}.instruct", now, force=True)

    def _go(self, i, now):
        self._forget(); self.cur = i; self._begin(now)

    def _decide(self, now):
        # 1. earlier work must still be right
        held = self.steps[self.cur].state == Step.SUPERVISOR_REQUIRED      # a held step is released by the supervisor only
        for i in self._watched() if not held else ():
            l = self.stable(self.p['steps'][i]['target'])
            if l is not None and self.judge(i, l) in (See.INCORRECT, See.MISSING):
                self.steps[self.cur].state = Step.NOT_STARTED
                self.steps[i].state, self.steps[i].confirmed_by, self.steps[i].finished = Step.IN_PROGRESS, '', 0.
                self.emit('undone', now, undone=self.steps[i].id, label=l)
                self.say('undone', now, force=True); return self._go(i, now)
        r, s = self.steps[self.cur], self.step
        label = self.stable(s['target'])
        see = self.judge(self.cur, label) if label else None
        if r.state == Step.WAITING_FOR_CONFIRMATION and see not in (None, See.CORRECT):
            r.state = Step.IN_PROGRESS; self.review_passed = None; self.review = None; self.emit('confirmation_withdrawn', now, label=label)
        if see in (See.OCCLUDED, See.UNCERTAIN) or (see is None and self.unclear_since is not None and self.judge(self.cur, self.views[-1][1].get(s['target'], 'unclear')) in (See.OCCLUDED, See.UNCERTAIN)):
            self.unclear_since = self.unclear_since if self.unclear_since is not None else now
            if now - self.unclear_since >= self.s.unclear_prompt_s:
                why = self.views[-1][2]
                self.say('bad_lighting' if why in ('bad_lighting', 'too_dark') else 'clearer_view' if why == 'ok' else 'mat_not_visible', now)
        elif see is not None: self.unclear_since = None
        if r.state == Step.SUPERVISOR_REQUIRED or see is None: return
        if see in (See.OCCLUDED, See.UNCERTAIN): self.touched = True             # hands were in: the next wrong view is a new attempt
        if see == See.CORRECT: return self._correct(now)
        self.review = self.review_passed = None                                  # an opinion about a part that has since moved is void
        if see == See.INCORRECT: return self._wrong(label, now)
        if see == See.MISSING:
            if r.state == Step.CORRECTION_REQUIRED: r.state = Step.IN_PROGRESS      # taken out to fix it
            self.wrong_label = None
            if not self.order_flagged and any(self.judge(j, self.stable(self.p['steps'][j]['target']) or 'empty') in (See.CORRECT, See.INCORRECT) for j in range(self.cur + 1, len(self.steps))):
                self.order_flagged = True; self.emit('order_issue', now); self.say('order', now)

    def _wrong(self, label, now):
        r, key = self.steps[self.cur], f"{self.step['id']}.{'misaligned' if label == 'misaligned' else 'wrong_face'}"
        if label != self.wrong_label or self.touched:
            self.wrong_label, self.reminders, self.touched = label, 0, False
            r.attempts += 1; r.state = Step.CORRECTION_REQUIRED
            self.emit('mistake', now, label=label, attempt=r.attempts)
            if r.attempts > self.s.max_attempts: return self.need_supervisor('repeated mistakes', now)
            self.say(key, now, force=True)
        elif self.reminders < self.s.max_reminders and self.say(key, now): self.reminders += 1

    def _correct(self, now):
        r = self.steps[self.cur]
        # every earlier target must be visible and correct at the same time
        if any(self.judge(i, self.stable(self.p['steps'][i]['target']) or 'unclear') != See.CORRECT for i in self._watched()): return
        if self.second_opinion and self.review_passed != self.epoch:
            if not self.review:
                self.review = dict(token=(self.epoch, r.id, now), asked=now); self.emit('second_opinion_wanted', now, token=self.review['token'])
            return
        if self.policy == 'confirm':
            if r.state != Step.WAITING_FOR_CONFIRMATION:
                r.state = Step.WAITING_FOR_CONFIRMATION; self.emit('visually_correct', now); self.say('waiting_confirm', now)
            return
        self._pass('vision', now)

    def _pass(self, by, now, reason=''):
        r = self.steps[self.cur]
        r.state, r.confirmed_by, r.finished, r.reason = Step.VERIFIED, by, now, reason
        self.emit('verified', now, by=by, reason=reason, views=len(self.views))
        self.say(f"{self.step['id']}.done" if by == 'vision' else 'confirmed', now, force=True)
        nxt = next((i for i, x in enumerate(self.steps) if x.state != Step.VERIFIED), None)
        if nxt is None:
            self._forget(); self.status = 'review'; self.emit('finished', now); self.say('finished', now, force=True)
        else: self._go(nxt, now)

    def need_supervisor(self, reason, now):
        r = self.steps[self.cur]
        if self.status != 'active' or r.state == Step.SUPERVISOR_REQUIRED: return
        r.state, r.reason = Step.SUPERVISOR_REQUIRED, reason
        self._forget(); self.emit('supervisor_required', now, reason=reason); self.say('supervisor', now, force=True)

    def second_opinion_result(self, token, verdict, now):
        """verdict: complete | not_complete | unclear | timeout | error. It can only hold a step back, never pass one alone."""
        if not self.review or tuple(token) != self.review['token']:
            self.dropped['stale_epoch'] += 1
            return False
        self.review = None; self.emit('second_opinion', now, verdict=verdict)
        if verdict == 'complete': self.review_passed = self.epoch      # the next correct view is still required
        else: self.need_supervisor(f'second opinion: {verdict}', now)
        return True

    # ---- input: trainee
    def command(self, intent, now):
        """repeat | help | check | supervisor | pause | resume | unknown. No command can complete a step."""
        if self.status in ('review', 'closed'): return
        self.emit('command', now, intent=intent)
        sid, r = self.step['id'], self.steps[self.cur]
        if self.status == 'paused' and intent != 'resume': return self.say('paused', now, force=True)
        if intent == 'repeat': self.say(f'{sid}.instruct', now, force=True)
        elif intent == 'help':
            l = self.stable(self.step['target'])
            see = self.judge(self.cur, l) if l else None
            self.say(f"{sid}.{'misaligned' if l == 'misaligned' else 'wrong_face'}" if see == See.INCORRECT else f'{sid}.why', now, force=True)
            if see != See.INCORRECT: self.say(f'{sid}.instruct', now, force=True)
        elif intent == 'check': self._answer_check(now)
        elif intent == 'supervisor': self.need_supervisor('asked by the trainee', now)
        elif intent == 'pause' and self.status == 'active': self.status = 'paused'; self._forget(); self.say('paused', now, force=True)
        elif intent == 'resume' and self.status == 'paused':
            self.status = 'active'; self.camera, self.last_frame, self.connected_at = 'waiting', None, now
            self._forget(); self.say('resumed', now, force=True); self.say(f'{sid}.instruct', now, force=True)
        elif intent == 'unknown': self.say('not_heard', now, force=True)

    def _answer_check(self, now):
        """'Am I done?' gets an honest answer about the current evidence and changes nothing."""
        r, sid = self.steps[self.cur], self.step['id']
        if self.camera == 'lost': return self.say('camera_lost', now, force=True)
        if r.state == Step.SUPERVISOR_REQUIRED: return self.say('supervisor', now, force=True)
        if r.state == Step.WAITING_FOR_CONFIRMATION: return self.say('waiting_confirm', now, force=True)
        l = self.stable(self.step['target'])
        see = self.judge(self.cur, l) if l else None
        if see == See.MISSING: key = f'{sid}.missing'
        elif see == See.INCORRECT: key = f"{sid}.{'misaligned' if l == 'misaligned' else 'wrong_face'}"
        elif see in (See.OCCLUDED, See.UNCERTAIN): key = 'clearer_view' if self.views[-1][2] == 'ok' else 'bad_lighting' if self.views[-1][2] in ('bad_lighting', 'too_dark') else 'mat_not_visible'
        else: key = 'checking'
        self.say(key, now, force=True)

    # ---- input: supervisor (the server checks who is asking)
    def supervisor(self, action, now, epoch=None, note=''):
        """confirm | redo | close_passed | close_failed. confirm must name the epoch it was looking at."""
        r = self.steps[self.cur]
        if action == 'confirm':
            if self.status != 'active' or epoch != self.epoch: return False
            if r.state not in (Step.WAITING_FOR_CONFIRMATION, Step.SUPERVISOR_REQUIRED): return False
            seen = r.state == Step.WAITING_FOR_CONFIRMATION
            r.override = not seen
            self.emit('supervisor', now, action=action, note=note)
            self._pass('supervisor', now, note or ('confirmed with visual evidence' if seen else 'manual decision without visual evidence')); return True
        if action == 'redo' and self.status == 'active':
            self.emit('supervisor', now, action=action, note=note)
            r.attempts, r.reason = 0, ''
            self._forget(); self.say('reopened', now, force=True); self._begin(now); return True
        if action in ('close_passed', 'close_failed') and self.status != 'closed':
            if action == 'close_passed' and self.status != 'review': return False
            self.emit('supervisor', now, action=action, note=note); self.status = 'closed'; return True
        return False

    # ---- persistence
    def snapshot(self):
        return dict(procedure=self.p['id'], version=self.p['version'], lang=self.lang, policy=self.policy, cur=self.cur, epoch=self.epoch, status=self.status,
                    steps=[asdict(x) | dict(state=x.state.value) for x in self.steps], dropped=self.dropped, second_opinion=self.second_opinion)

    @classmethod
    def restore(cls, procedure, d, now, settings=None):
        """Restarted sessions come back paused, in a new epoch, with no evidence."""
        e = cls(procedure, d['lang'], d['policy'], settings, now, d.get('second_opinion', False)); e.events = []
        if d['version'] != procedure['version']: raise ValueError('the procedure changed since this session started')
        e.steps = [StepRecord(**(x | dict(state=Step(x['state'])))) for x in d['steps']]
        e.cur, e.epoch, e.dropped = d['cur'], d['epoch'] + 1, d['dropped']
        e.status = 'paused' if d['status'] == 'active' else d['status']
        if e.steps[e.cur].state == Step.WAITING_FOR_CONFIRMATION: e.steps[e.cur].state = Step.IN_PROGRESS
        return e

    def view(self):
        """Everything the browser shows."""
        r = self.steps[self.cur]
        return dict(status=self.status, epoch=self.epoch, cur=self.cur, camera=self.camera, lang=self.lang, policy=self.policy, seen=self.seen(),
                    view_reason=self.views[-1][2] if self.views else 'no view', views_in_row=len(self.views), dropped=self.dropped, reviewing=bool(self.review),
                    steps=[dict(id=x.id, state=x.state.value, attempts=x.attempts, confirmed_by=x.confirmed_by, reason=x.reason, title=s['title']) for x, s in zip(self.steps, self.p['steps'])])
