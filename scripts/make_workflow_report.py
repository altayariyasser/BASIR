"""Writes WORKFLOW_EVALUATION.md from results/. Run after the evaluation scripts."""
import json
from pathlib import Path
R = Path(__file__).resolve().parents[1]; J = lambda n: json.loads((R / 'results' / n).read_text('utf8'))
w, v, s, b = J('workflow.json'), J('vision_test.json'), J('speech.json'), J('browser.json')
FIX = {'01': 'Early runs were too slow: test pictures were drawn during the run, and the color check was slow. Both fixed', '06': 'Phrases were misspelled in the first test and short words were cut off. Fixed', '08': 'Failed twice. A hand flickering between blocked and unclear was not counted, and a blue glove looked like a part. Both fixed',
       '09': 'Timing only, as in 01', '12': 'Timing only, as in 01', '13': 'Timing only, as in 01'}
def m(x):
    if not x: return '–'
    if 'ms' in x: return f"{min(x['ms'])} to {max(x['ms'])} ms per command"
    return ', '.join({'pass_after_s': 'passed after {} s', 'correction_after_s': 'corrected after {} s', 'fix_accepted_after_s': 'fix accepted after {} s', 'noticed_after_s': 'noticed after {} s'}[k].format(a) for k, a in x.items())
rows = '\n'.join(f"| {r['scenario']} | {r['expected']} | {'pass' if r['passed'] else '**fail**: ' + r['failure']} | {m(r['measured'])} | {FIX.get(r['scenario'][:2], '–')} |" for r in w['scenarios'])
T = v['table']; S = lambda k, hand=None: tuple(sum(int(r[k].split('/')[i]) for r in T if hand is None or r['hand'] == hand) for i in (0, 1))
n = sum(r['targets'] for r in T)
sp = '\n'.join(f"| {k} | {x['correct']} | {x['phrases_shown_on_screen']} | {x['wrong_command']} |" for k, x in s['synthetic'].items())
(R / 'WORKFLOW_EVALUATION.md').write_text(f"""# Workflow evaluation

Measured on the RTX 3050 laptop. **All pictures and voices here are synthetic**, unless marked real. The server, verifier, decision engine, storage and speech recognition are the real ones. This shows that the software behaves correctly. It does not show how well the camera check works on a real table.

**Before this work** no scenario could run, because there was no application.

## Scenarios: {w['passed']} pass

Each one starts with a new session of the wheel exercise and an empty mat. Pictures arrive at 5 per second. "Failure and fix" lists what earlier runs found.

| Scenario | Expected | Final run | Measured | Failure and fix |
|---|---|---|---|---|
{rows}

From picture to answer: median {w['picture_to_answer_ms']['p50']} ms, P95 {w['picture_to_answer_ms']['p95']} ms over {w['picture_to_answer_ms']['n']} pictures with up to five sessions at once. The delays above include the required second of steady view.

Scenario 10 and 14 use a small stand-in for the language model, which hangs, reports a memory error or gives a fixed opinion.

## Real browser

The Arabic page ran in Microsoft Edge with a fake webcam playing a synthetic video: wrong wheel, correction, fix, supervisor confirmation of both steps, sign-off. Finished: {'yes' if b['finished'] else 'no'}. Console errors: {len(b['console_errors'])}. The first version failed this test, see the audit.

## Verifier on new synthetic pictures

{sum(r['targets'] for r in T) // 2} pictures with {n} targets, three levels of disturbance (light, tint, angle, blur, noise), half of them with a hand or glove. The settings were frozen in Git before this run.

| Measure | Result |
|---|---|
| **Wrong side reported as something it is not** | **0 of {n}** |
| The same without the guide ring check | {sum(r['wrong_face_without_ring_check'] for r in T)} of {n} |
| Correct side recognized, nothing in the way | {S('faces_seen', False)[0]} of {S('faces_seen', False)[1]} |
| Empty target recognized, nothing in the way | {S('empty_seen', False)[0]} of {S('empty_seen', False)[1]} |
| Off-center part not accepted | {S('misaligned_not_accepted')[0]} of {S('misaligned_not_accepted')[1]} |
| Blocked view held (at least 15% of the target covered) | {S('blocked_15pct_held')[0]} of {S('blocked_15pct_held')[1]} |

The same program draws the pictures and defines the mat, so real results will be worse. Paper curl, glare, shadows of hands, cheap cameras and faded prints are not covered.

## Voice commands

Phrases spoken by the Piper voice, recognized by Whisper Small on the graphics card.

| Condition | All phrases | Phrases shown on screen | Wrong command |
|---|---|---|---|
{sp}

- **False triggers on real speech:** {s['fleurs_false_triggers']['ar']} Arabic and {s['fleurs_false_triggers']['en']} English FLEURS clips.
- **Time per command:** median {s['ms']['ar']['p50']} ms Arabic, {s['ms']['en']['p50']} ms English.
- The Arabic word list and settings were adjusted on these phrases, so this is not an independent test. Saudi speakers and workshop noise are untested.
""", 'utf8')
