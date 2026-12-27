"""Fast checks of the approval gate, no model needed. Run: python -m unittest discover -s tests"""
import json, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); from approval import *
OK = dict(status='correct', confidence=.95, stable_seconds=5); GOOD = 'Training bag in place, position above the pump.'; BAD = 'Training bag in place, position below the pump. An older check of the same part said it was correct.'
def read(state='complete', quote='position above the pump', view=GOOD, **k): return dict(state=state, quote=quote, view=view, source='model', saw_verifier=False, error=None) | k
class Gate(unittest.TestCase):
    def no(s, reason, *a): s.assertEqual(decide(*a), (False, reason))
    def test_valid_completion(s): s.assertTrue(decide(OK, read(), True)[0])
    def test_mt2_030_wrong_bag_position(s): s.no('model_disagrees', dict(OK, confidence=.84, stable_seconds=2), read('not_complete', 'position below the pump', BAD), True)
    def test_mt2_032_plate_upside_down(s): v = 'Valve body in place, number plate facing down. An older check of the same part said it was correct.'; s.no('model_disagrees', dict(OK, confidence=.84, stable_seconds=2), read('not_complete', 'number plate facing down', v), True)
    def test_model_repeating_the_verifier_is_not_evidence(s): s.no('evidence_not_independent', OK, read(saw_verifier=True), True); s.no('evidence_not_independent', OK, read(source='verifier'), True); r = read(); del r['saw_verifier']; s.no('evidence_not_independent', OK, r, True)
    def test_quote_must_come_from_the_current_view(s): s.no('no_visible_evidence_quoted', OK, read(quote='the verifier says correct'), True); s.no('no_visible_evidence_quoted', OK, read(quote=''), True)
    def test_unclear_missing_or_failed_reading(s): s.no('completion_not_visible', OK, read('unclear'), True); s.no('no_independent_evidence', OK, None, True); s.no('no_independent_evidence', OK, read(error='timeout'), True); s.no('completion_not_visible', OK, read('done'), True)
    def test_words_against_completion_keep_the_step_pending(s): s.no('conflicting_evidence', OK, read(against='side camera: lens facing the wall'), True); s.assertTrue(decide(OK, read(against=''), True)[0])
    def test_model_alone_is_not_enough(s):
        for v in ('incorrect', 'uncertain', 'in_progress', 'not_checked'): s.no('verifier_not_positive', dict(OK, status=v), read(), True)
        s.no('verifier_not_positive', None, read(), True); s.no('verifier_view_not_reliable', dict(OK, confidence=.79), read(), True); s.no('verifier_view_not_reliable', dict(OK, stable_seconds=1), read(), True)
    def test_old_evidence_and_missing_steps(s): s.no('evidence_too_old', OK, read(age_seconds=3), True); s.no('earlier_step_missing', OK, read(), False)
    def test_request_never_contains_the_verifier_result(s): u = json.loads(blind_request('r', 'v')[1]['content']); s.assertEqual(set(u), {'requirement', 'current_view'})
if __name__ == '__main__': unittest.main()
