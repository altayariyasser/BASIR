# Production readiness

27 December 2026, measured on the RTX 3050 laptop.

## Decision

| Use | Decision |
|---|---|
| Demonstration in simulation or with recorded video | **GO** |
| Supervised trial: real mat, supervisor confirms each step | **CONDITIONAL GO**, after one successful session with the printed mat |
| Automatic approval by the camera on real work | **NO-GO** until the pilot recordings are scored |
| Any other task, safety checks, unsupervised use | **NO-GO** |

**Current level: 2, functional demonstration.** Level 3, supervised pilot, needs the printed mat and one good live session. Level 4, limited production for this procedure, needs the 54 pilot clips to pass. Level 5 is out of reach for now.

## Targets

| Target | Result | Enough evidence? |
|---|---|---|
| No false approval in critical scenarios | 0 in 22 scenarios, 0 in 24 soak sessions | **No.** Synthetic pictures only. No failure seen is not proof of reliability |
| 95% correct decisions | 22 of 22 scenarios; 463 of 466 clear correct parts recognized | No, synthetic |
| 95% of blocked views recognized | 598 of 600 | No, synthetic |
| Missing prerequisites rejected | yes | Yes for the logic |
| Feedback within 2 s | correction after 1.1 s, including 1 s of steady view | Yes on this laptop; not timed with a real camera |
| No unhandled errors | none in the final runs | Partly. Longest run: 3 minutes |
| No progress after camera loss | yes, noticed after 2 to 3 s | Yes for the logic. Unplugging a real camera is untested |
| Recovery from model timeouts | yes | Yes for the logic, with a stand-in model |
| Arabic and English | text, voice and commands work | No. Synthetic speech; no Saudi speaker, no listener |
| Reproducible installation | pinned script | Partly. Not tried on a clean computer |
| Sessions saved, supervisor review | yes, also after a crash | Yes |

## Open blockers

| Priority | Blocker | Closes when |
|---|---|---|
| **P0** | The camera check has never seen a real mat | T2 meets its limits |
| **P0** | Nobody has approved the exercise text | `approved_by` is filled in |
| P1 | No real speakers, no workshop noise | At least 5 people tested |
| P1 | Nobody has rated the Arabic voice | 3 listeners |
| P1 | Not run on the RTX 4070, no long run | T1 and T6 pass |
| P1 | No real trainee has used the page | 3 to 5 observed sessions |
| P2 | Piper is GPL-3.0 | Checked before BASIR is distributed as a closed product |

## Known limits of the camera check

- It sees color, position and coverage. A blue disc-shaped object that is not the wheel would pass.
- Someone could hold up a photo of a finished mat. That is why a supervisor reviews the session.
- Other colors, shapes or a different mat need new work.
- Glossy paper and strong colored light cause "unclear", not a wrong pass, in synthetic tests with tinted light. Glare was not tested.
