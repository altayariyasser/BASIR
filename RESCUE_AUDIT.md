# BASIR rescue audit

27 December 2026. Covers all six branches, their raw results, and the code. Before this work, BASIR had benchmarks but **no application**: no server, page, camera input, session storage or decision engine in any branch.

## Verdict: C, recoverable by reducing the scope

BASIR works as a coach for **one tabletop procedure on a printed mat, with a supervisor**. It is not recoverable in the available time as a coach that judges any task from ordinary video.

| Question | Answer |
|---|---|
| Was the old design sound? | The principles were: rules decide, speech is no evidence, unclear means wait. The missing piece was a camera check that works |
| Main blocker | Vision was tested on recognizing actions. The product needs to verify a finished state |
| Too much research? | Yes. Eight language models were compared, while the 54 planned kit recordings were never filmed |
| Too much reliance on language models? | Yes. Rules handled 263 of 302 turns in the best setups |
| Does LangGraph help? | No measured benefit over plain functions. It is not used in the product |
| Are all models needed? | No. The product needs one small speech recognizer and one voice. Everything else is optional |
| Were the tests realistic? | No for the kit: camera evidence was written text or drawings. IndEgo is real, but shows other tasks from a head-worn camera |

## Reported numbers, checked against the raw files

| Claim | Raw data | Result |
|---|---|---|
| 0.48 macro F1 over 29 actions | 0.478 | confirmed |
| 34 of 53 mistakes missed, 8 of 26 false alarms | recounted from 79 predictions | confirmed |
| No better than guessing | AUROC 0.501 | confirmed |
| Gemma recognized 19 of 50 finished steps | recounted from 117 rows | confirmed; it also accepted 12 of 18 flagged attempts |
| Approval gate blocks the two known errors | 0 of 24 wrong proposals approved (22 written cases, 2 conversations) | confirmed, on written evidence only |
| Camera pilot | 54 clips planned, 0 recorded | not started |

## Why the camera check failed

1. **Wrong question (main cause).** Knowing that someone is inserting memory does not show that it is seated.
2. **Labels cannot answer it.** Mistakes are marked per recording or step, without the moment they become visible. 180 of 299 flagged steps have no action at all: they were skipped.
3. **View.** Head-worn 480 × 480 video. Small parts, moving camera, hands in front.
4. **Too few people.** Three for training, two for validation, two for testing. In two tasks, one training person made a mistake in every recording, so a model can learn the person instead of the mistake.
5. **Not the cause:** no leak between splits was found, hashes and users are separate, and the two larger encoders gave equal results. A larger model would not fix points 1 to 3.

**Alternatives considered:** markers with a guide ring and color references were chosen, because they need no training data and report "blocked" and "empty" directly. Trained classifiers, object detection and segmentation need recordings that do not exist. Whole-image comparison is weak against light and hands. A vision model stays optional and can only hold a step back.

## Subsystems

Effort is for the remaining work by one developer. "4070" shows whether that computer is needed.

| | Subsystem | Before | Now | Ready for | Remaining work | Effort | 4070 |
|---|---|---|---|---|---|---|---|
| A | Computer vision | research only | mat verifier | supervised pilot | **P0** real recordings | 1 day | no |
| B | Action recognition | 0.48 F1 | not used | – | P3 | – | yes |
| C | Step completion | none | stable multi-view rule | supervised pilot | P0 as A | with A | no |
| D | Mistakes | chance level | wrong side, off center, missing | supervised pilot | P0 as A | with A | no |
| E | Skipped steps | weak | order and prerequisites enforced | pilot | – | – | no |
| F | Consistency over time | in the benchmark only | 5 views over 1 s, no gaps | pilot | tune on the pilot | hours | no |
| G | Blocked view | never recognized by Gemma | guide ring | pilot | P0 as A | with A | no |
| H | Fix is checked again | none | same rule as C | pilot | – | – | no |
| I | Speech recognition | benchmark | Whisper Small, fixed commands | demo | **P1** real speakers, workshop noise | 1 day | no |
| J | Arabic | text tests | fixed phrases, both forms | demo | **P1** Saudi speakers | with I | no |
| K | Voice | benchmark | prepared Piper audio | pilot | **P1** listeners rate the Arabic | hours | no |
| L | Decisions | benchmark | tested engine | pilot | – | – | no |
| M | LangGraph | benchmark | removed from the product | – | – | – | – |
| N | Tool calls | benchmark | not needed | – | – | – | – |
| O | Manual search | benchmark | approved step text only | – | P3, when there is a real manual | – | no |
| P | Session memory | none | SQLite, survives a crash | pilot | – | – | no |
| Q | Backend | none | FastAPI | pilot | – | – | no |
| R | Interface | none | Arabic and English, supervisor page | pilot | **P1** watch real trainees use it | 1 day | no |
| S | Camera and microphone | none | browser capture, loss and freeze detection | demo | **P1** real devices | hours | no |
| T | Graphics card | conflicts | about 1 GB, falls back to the processor | pilot | P1 measure on the target | hours | yes |
| U | Data | no kit data | scoring script ready | – | **P0** film and label | with A | no |
| V | Evaluation | components | whole workflow | pilot | P0 real recordings | with A | no |
| W | Logs | none | JSON log, health page | pilot | – | – | no |
| X | Recovery | none | camera, model, speech, crash | pilot | – | – | no |
| Y | Security, privacy | none | local only, PIN, no pictures by default | single computer | P2 user accounts if networked | days | no |
| Z | Installation | none | pinned setup script | pilot | P1 test on a clean computer | hours | no |

## Defects found and fixed while building

| Found by | Problem | Fix |
|---|---|---|
| Browser test | Checking stopped when the trainee tab was in the background | Clock runs in a worker |
| Browser test | First picture could time out and be announced as camera loss | Warm-up at start; arriving pictures count as a sign of life |
| Scenario 08 | A hand flickering between "blocked" and "unclear" never counted as blocked | Both count as hidden |
| Scenario 08 | A blue glove was reported as a badly placed part | Must have the shape of the disc |
| Code review | A held step could be released by disturbing an earlier one | Only a supervisor releases it |
| Speech test | "خلصت" was not recognized by any earlier model | List of expected phrases; now recognized in the synthetic test |
| Timing | Speech took 8 to 11 s on the processor on battery | Uses the graphics card first: about 0.5 s |

## Stop doing

Comparing more language models, tuning on IndEgo test clips, live Fasee7 on this card, and action recognition as a completion check.
