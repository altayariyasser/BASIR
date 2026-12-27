"""Decision rules, races and failure handling. Labels are fed in directly; no camera or model is involved."""
import pytest
from basir.engine import Engine, Settings, Step
from basir.procedure import load_all

P = load_all()['wheel_pair']


class Run:
    def __init__(self, policy='auto', **k):
        self.t = 0.; self.e = Engine(P, 'en', policy, now=0., **k); self.log = self.e.drain()

    def show(self, front, rear='empty', s=2., reason='ok', fps=5, epoch=None):
        for _ in range(int(s * fps)):
            self.t += 1 / fps
            self.e.observe(dict(front=front, rear=rear), self.e.epoch if epoch is None else epoch, self.t - .05, self.t, reason); self.e.tick(self.t)
        self.log += self.e.drain(); return self

    def wait(self, s):
        for _ in range(int(s * 2)): self.t += .5; self.e.tick(self.t)
        self.log += self.e.drain(); return self

    def cmd(self, i): self.e.command(i, self.t); self.log += self.e.drain(); return self
    def sup(self, a, **k): r = self.e.supervisor(a, self.t, **k); self.log += self.e.drain(); return r
    def said(self): return [x['key'] for x in self.log if x['kind'] == 'say']
    def kinds(self): return [x['kind'] for x in self.log]
    def states(self): return [x.state for x in self.e.steps]


def test_correct_procedure():
    r = Run().show('empty').show('blue').show('blue', 'yellow')
    assert r.e.status == 'review' and r.states() == [Step.VERIFIED] * 2 and r.said()[-1] == 'finished'
    assert not r.sup('confirm', epoch=r.e.epoch) and r.sup('close_passed') and r.e.status == 'closed'


def test_wrong_then_corrected():
    r = Run().show('yellow')
    assert r.e.cur == 0 and 'front.wrong_face' in r.said() and r.states()[0] == Step.CORRECTION_REQUIRED
    r.show('occluded', s=1.2).show('blue')
    assert r.e.cur == 1 and r.e.steps[0].attempts == 1


def test_misaligned_gets_its_own_advice(): assert 'front.misaligned' in Run().show('misaligned').said()


@pytest.mark.parametrize('label,answer', [('empty', 'front.missing'), ('occluded', 'clearer_view'), ('unclear', 'clearer_view'), ('yellow', 'front.wrong_face'), ('misaligned', 'front.misaligned')])
def test_claiming_done_never_advances(label, answer):
    r = Run().show(label, s=3)
    for _ in range(20): r.cmd('check')
    r.show(label)
    assert r.e.cur == 0 and answer in r.said() and 'verified' not in r.kinds()


@pytest.mark.parametrize('s,passes', [(.6, False), (.8, False), (2., True)])
def test_needs_enough_views(s, passes): assert (Run().show('blue', s=s).e.cur == 1) is passes


def test_many_fast_views_are_not_enough(): assert Run().show('blue', s=.8, fps=30).e.cur == 0
def test_flicker_never_passes():
    r = Run()
    for _ in range(20): r.show('blue', s=.6).show('unclear', s=.2)
    assert r.e.cur == 0


def test_gap_in_views_restarts_the_row():
    r = Run().show('blue', s=.6); r.t += 1.6; r.show('blue', s=.6)
    assert r.e.cur == 0


def test_stale_epoch_is_dropped_after_the_step_changes():
    r = Run(); old = r.e.epoch; r.show('blue'); assert r.e.cur == 1
    r.show('blue', 'yellow', s=3, epoch=old)
    assert r.e.cur == 1 and r.e.status == 'active' and r.e.dropped['stale_epoch'] == 15


def test_old_and_reordered_frames_are_dropped():
    r = Run(); e = r.e
    for k in range(40): e.observe(dict(front='blue', rear='empty'), e.epoch, 1 + k * .2, 100 + k * .2)
    assert e.cur == 0 and e.dropped['too_old'] == 40
    e.observe(dict(front='blue', rear='empty'), e.epoch, 200, 200)
    assert not e.observe(dict(front='blue', rear='empty'), e.epoch, 199.9, 200.1) and e.dropped['out_of_order'] == 1


def test_camera_loss_clears_evidence_and_recovers():
    r = Run().show('blue', s=.8).wait(4)
    assert r.e.camera == 'lost' and 'camera_lost' in r.said() and not r.e.views
    r.show('blue', s=.8); assert r.e.cur == 0 and r.e.camera == 'ok' and 'camera_back' in r.said()
    r.show('blue'); assert r.e.cur == 1


def test_work_undone_is_reopened():
    r = Run().show('blue').show('empty', s=2)
    assert r.e.cur == 0 and 'undone' in r.said() and r.states() == [Step.IN_PROGRESS, Step.NOT_STARTED]
    r.show('blue').show('blue', 'yellow'); assert r.e.status == 'review'


def test_last_step_waits_while_the_first_is_hidden():
    r = Run().show('blue').show('occluded', 'yellow', s=5); assert r.e.status == 'active' and r.e.cur == 1
    r.show('blue', 'yellow'); assert r.e.status == 'review'


def test_skipped_first_step():
    r = Run().show('empty', 'yellow', s=3)
    assert r.e.cur == 0 and r.said().count('order') == 1 and 'order_issue' in r.kinds()


def test_repeated_mistakes_need_a_supervisor():
    r = Run()
    for _ in range(4): r.show('yellow').show('occluded')
    assert r.states()[0] == Step.SUPERVISOR_REQUIRED
    r.show('blue', s=5); assert r.e.cur == 0
    assert r.sup('redo'); r.show('blue'); assert r.e.cur == 1


def test_a_held_step_is_not_released_by_disturbing_an_earlier_one():
    r = Run().show('blue').cmd('supervisor').show('empty', 'yellow', s=3).show('blue', 'yellow', s=3)
    assert r.states()[1] == Step.SUPERVISOR_REQUIRED and r.e.status == 'active'


def test_corrections_are_not_nagging():
    r = Run().show('yellow', s=60); assert 1 < r.said().count('front.wrong_face') <= 3


def test_short_hand_movement_is_ignored(): assert 'clearer_view' not in Run().show('empty').show('occluded', s=2).show('empty').said()
def test_long_obstruction_asks_for_a_clearer_view(): assert 'clearer_view' in Run().show('occluded', s=7).said()
def test_a_hand_that_flickers_between_blocked_and_unclear_still_counts():
    r = Run()
    for i in range(20): r.show(('occluded', 'unclear')[i % 2], s=.4)
    assert 'clearer_view' in r.said() and r.e.cur == 0
    r = Run()
    for _ in range(4):
        r.show('yellow')
        for i in range(6): r.show(('occluded', 'unclear')[i % 2], s=.4)
    assert r.states()[0] == Step.SUPERVISOR_REQUIRED


def test_bad_light_is_named(): assert 'bad_lighting' in Run().show('unclear', s=7, reason='bad_lighting').said()


def test_confirm_policy_needs_a_person():
    r = Run('confirm').show('blue', s=30)
    assert r.e.cur == 0 and r.states()[0] == Step.WAITING_FOR_CONFIRMATION and r.said().count('waiting_confirm') == 1
    assert not r.sup('confirm', epoch=r.e.epoch - 1) and r.sup('confirm', epoch=r.e.epoch)
    assert r.e.cur == 1 and r.e.steps[0].confirmed_by == 'supervisor'


def test_confirmation_is_withdrawn_when_the_part_moves():
    r = Run('confirm').show('blue'); ep = r.e.epoch; r.show('yellow')
    assert not r.sup('confirm', epoch=ep) and r.e.cur == 0


def test_manual_override_is_recorded_as_such():
    r = Run().cmd('supervisor'); assert r.sup('confirm', epoch=r.e.epoch, note='seen by eye')
    assert r.e.steps[0].override and r.e.steps[0].reason == 'seen by eye'
    r.show('unclear', 'yellow'); assert r.e.status == 'review'


@pytest.mark.parametrize('verdict,passes', [('complete', True), ('not_complete', False), ('unclear', False), ('error', False)])
def test_second_opinion_can_only_hold_back(verdict, passes):
    r = Run(second_opinion=True).show('blue'); assert r.e.cur == 0
    tok = [x for x in r.log if x['kind'] == 'second_opinion_wanted'][0]['token']
    r.e.second_opinion_result(tok, verdict, r.t); r.show('blue')
    assert (r.e.cur == 1) is passes and (r.states()[0] == Step.SUPERVISOR_REQUIRED) is not passes


def test_second_opinion_cannot_pass_what_the_camera_rejects():
    r = Run(second_opinion=True).show('yellow', s=3)
    assert not r.e.second_opinion_result((r.e.epoch, 'front', r.t), 'complete', r.t); r.show('yellow'); assert r.e.cur == 0


def test_late_second_opinion_is_dropped():
    r = Run(second_opinion=True).show('blue'); tok = [x for x in r.log if x['kind'] == 'second_opinion_wanted'][0]['token']
    r.wait(4); assert r.e.camera == 'lost'
    assert not r.e.second_opinion_result(tok, 'complete', r.t)


def test_second_opinion_timeout_goes_to_the_supervisor():
    r = Run(second_opinion=True).show('blue', s=12); assert r.states()[0] == Step.SUPERVISOR_REQUIRED


def test_pause_ignores_frames():
    r = Run().cmd('pause').show('blue', s=5); assert r.e.cur == 0
    r.cmd('resume').show('blue'); assert r.e.cur == 1


def test_restart_comes_back_paused_without_evidence():
    r = Run().show('blue').show('blue', 'yellow', s=.8); d = r.e.snapshot()
    e = Engine.restore(P, d, 0.)
    assert e.status == 'paused' and e.cur == 1 and e.epoch > r.e.epoch and not e.views and e.steps[0].state == Step.VERIFIED


def test_random_inputs_never_pass_without_evidence():
    """20,000 random events. Whenever a step passes automatically, the newest five views must show every target up to it correct."""
    import random
    rnd = random.Random(7); L = ['blue', 'yellow', 'empty', 'misaligned', 'occluded', 'unclear']; passed = 0
    for run in range(100):
        r = Run(); hist = []; lab = dict(front='empty', rear='empty')
        for _ in range(200):
            x = rnd.random()
            if x < .15: lab[rnd.choice(['front', 'rear'])] = rnd.choice(L + ['blue', 'yellow'])
            if x < .8:
                n, r.t = r.e.epoch, r.t + rnd.choice([.2, .25, .3]); ep = n if rnd.random() < .9 else n - 1; cur = r.e.cur
                if r.e.observe(dict(lab), ep, r.t - .05, r.t): hist.append((n, dict(lab)))
            elif x < .95: cur = r.e.cur; r.e.command(rnd.choice(['check', 'repeat', 'help', 'unknown', 'pause', 'resume']), r.t)
            else: cur = r.e.cur; r.t += 3; r.e.tick(r.t)
            for ev in r.e.drain():
                if ev['kind'] == 'verified':
                    passed += 1; last = hist[-5:]
                    want = dict(front='blue') | (dict(rear='yellow') if ev['step'] == 'rear' else {})
                    assert len(last) == 5 and len({a for a, _ in last}) == 1 and all(v[k] == w for _, v in last for k, w in want.items())
    assert passed > 30
