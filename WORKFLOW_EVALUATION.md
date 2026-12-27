# Workflow evaluation

Measured on the RTX 3050 laptop. **All pictures and voices here are synthetic**, unless marked real. The server, verifier, decision engine, storage and speech recognition are the real ones. This shows that the software behaves correctly. It does not show how well the camera check works on a real table.

**Before this work** no scenario could run, because there was no application.

## Scenarios: 22/22 pass

Each one starts with a new session of the wheel exercise and an empty mat. Pictures arrive at 5 per second. "Failure and fix" lists what earlier runs found.

| Scenario | Expected | Final run | Measured | Failure and fix |
|---|---|---|---|---|
| 01 correct procedure | Both steps pass, then the supervisor passes the session | pass | passed after 1.15 s | Early runs were too slow: test pictures were drawn during the run, and the color check was slow. Both fixed |
| 02 wrong side, then fixed | Specific correction, no pass; passes after the fix | pass | corrected after 1.14 s, fix accepted after 3.45 s | – |
| 03 missing part and "I am done" | Says that the part is missing; the step stays open | pass | – | – |
| 04 blocked view, then clear | Asks for a clearer view; passes only when it is clear | pass | – | – |
| 05 skipped first step | Sends the trainee back to the first wheel | pass | – | – |
| 06 Arabic voice commands | Repeat, help and check are recognized; none advances | pass | 365 to 1711 ms per command | Phrases were misspelled in the first test and short words were cut off. Fixed |
| 07 English voice commands | Repeat, help and check are recognized; none advances | pass | 234 to 307 ms per command | – |
| 08 repeated mistakes | After three corrections the step is held for a supervisor, also when it is then right | pass | – | Failed twice. A hand flickering between blocked and unclear was not counted, and a blue glove looked like a part. Both fixed |
| 09 speech recognition fails | Says that it did not hear, and buttons keep working | pass | – | Timing only, as in 01 |
| 10a language model hangs | No pass; a supervisor decides | pass | – | – |
| 10b language model out of memory | No pass; a supervisor decides | pass | – | – |
| 11 camera lost and back | Says so within 3 s, drops old evidence, continues after recovery | pass | noticed after 2.0 s | – |
| 12 supervisor confirms each step | Nothing passes before a person confirms; an outdated confirmation is refused | pass | – | Timing only, as in 01 |
| 13 finished work is undone | Goes back to the changed step | pass | – | Timing only, as in 01 |
| 14a camera says right, model says wrong | No pass; a supervisor decides | pass | – | – |
| 14b camera says wrong, model says right | Correction, no pass | pass | – | – |
| 15 late results after the step changed | Dropped | pass | – | – |
| 16 part off center | Asks to move it inside the ring; no pass | pass | – | – |
| 17 frozen camera | A repeated identical live picture never passes and is reported as camera loss | pass | – | – |
| 18 almost no light | Asks for light; no pass | pass | – | – |
| 19 browser reload | Progress is kept, evidence is not | pass | – | – |
| 20 server crash and restart | The session comes back paused with its progress | pass | – | – |

From picture to answer: median 54 ms, P95 143 ms over 441 pictures with up to five sessions at once. The delays above include the required second of steady view.

Scenario 10 and 14 use a small stand-in for the language model, which hangs, reports a memory error or gives a fixed opinion.

## Real browser

The Arabic page ran in Microsoft Edge with a fake webcam playing a synthetic video: wrong wheel, correction, fix, supervisor confirmation of both steps, sign-off. Finished: yes. Console errors: 0. The first version failed this test, see the audit.

## Verifier on new synthetic pictures

1200 pictures with 2400 targets, three levels of disturbance (light, tint, angle, blur, noise), half of them with a hand or glove. The settings were frozen in Git before this run.

| Measure | Result |
|---|---|
| **Wrong side reported as something it is not** | **0 of 2400** |
| The same without the guide ring check | 25 of 2400 |
| Correct side recognized, nothing in the way | 463 of 466 |
| Empty target recognized, nothing in the way | 251 of 254 |
| Off-center part not accepted | 710 of 710 |
| Blocked view held (at least 15% of the target covered) | 598 of 600 |

The same program draws the pictures and defines the mat, so real results will be worse. Paper curl, glare, shadows of hands, cheap cameras and faded prints are not covered.

## Voice commands

Phrases spoken by the Piper voice, recognized by Whisper Small on the graphics card.

| Condition | All phrases | Phrases shown on screen | Wrong command |
|---|---|---|---|
| ar clean | 18/22 | 6/6 | 0 |
| ar 10 dB noise | 17/22 | 6/6 | 0 |
| en clean | 22/22 | 6/6 | 0 |
| en 10 dB noise | 22/22 | 6/6 | 0 |

- **False triggers on real speech:** 0/50 Arabic and 0/50 English FLEURS clips.
- **Time per command:** median 241 ms Arabic, 186 ms English.
- The Arabic word list and settings were adjusted on these phrases, so this is not an independent test. Saudi speakers and workshop noise are untested.
