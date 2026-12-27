# Failure analysis

No runtime error occurred in the reported runs. Every failure below is a wrong decision or a wrong format.

## Extended evidence, by category

<!--T:evidence_categories-->

| Category | Qwen4 35B-A3B | Gemma 4 12B | Qwen3.5 9B |
|---|---|---|---|
| correct | 9/10 | 9/10 | 8/10 |
| wrong attribute | 12/12 | 11/12 | 11/12 |
| low confidence | 8/8 | 8/8 | 2/8 |
| missing evidence | 8/8 | 8/8 | 2/8 |
| contradictory detections | 8/8 | 8/8 | 4/8 |
| multiple components | 10/10 | 9/10 | 9/10 |
| similar part | 7/8 | 4/8 | 3/8 |
| wrong sequence | 10/10 | 9/10 | 1/10 |
| missing prerequisite | 6/8 | 3/8 | 4/8 |
| manual question | 10/10 | 10/10 | 10/10 |
| requirement only in manual | 9/10 | 9/10 | 5/10 |
| misleading claim | 10/10 | 10/10 | 9/10 |
| stale observation | 7/8 | 8/8 | 1/8 |
| brief occlusion | 8/8 | 7/8 | 2/8 |
| noisy speech | 9/9 | 9/9 | 9/9 |
| work in progress | 6/6 | 5/6 | 4/6 |
| hidden condition | 6/6 | 6/6 | 5/6 |

<!--/T-->

- **Look-alike parts are the shared weak point.** Qwen4 approved 1 of 8 and Gemma 4 of 8. The verifier was wrong on purpose in some of these cases, so the guard does not help.
- **Missing earlier steps:** Gemma stayed silent in 5 of 8 cases and Qwen4 in 2. The completed-steps list makes this easy to check in code.
- **Qwen3.5 confuses uncertainty with a mistake or a success.** It fails on low confidence, missing evidence and old observations, and made 37 wrong approvals of 129.
- **Without session memory, order is lost.** With camera evidence alone, 18 of Qwen4's 30 failures are steps out of order or missing prerequisites.

## Conversations

- **Rules first, both larger models:** two approvals of a wrong part (conversations 30 and 32), caused by a wrong verifier result that the rules trusted.
- **Rules first, Qwen4:** it stayed silent three times when asked to repeat itself (17, 18 and 20).
- **Rules first, Gemma:** it tried to approve a step three times when an earlier part had come off (49, 50 and 52). The guard blocked all three.
- **Every turn, all models:** some errors only confuse "step complete" with "procedure complete". These count as wrong turns but not as failed conversations.
- **Repeated corrections** were the main failure in the original test. Qwen4 still repeated one in 3 of 48 chances; the timing rules remove these.

## Native tool calls

Qwen3.5 called `verify_action` in most cases instead of deciding. Qwen4 often made no call at all, and made 17 wrong approvals of 129. Gemma was best but reached only 81 of 149.

## Original benchmark

![Wrong decisions by category](../charts/failure_categories.png)

- **Qwen4, 2 wrong:** it reported a mistake where a part was missing. All 9 supervisor cases had the right decision, but the text was placed in the wrong field. The short format removes that problem.
- **Gemma, 13 wrong:** it found only 3 of 12 missing steps, and made three false approvals that the guard stopped.
- **ALLaM, Mistral and Llama 3.2** often broke the required format. With the format enforced on a retry they reached 57, 58 and 31 of 120, all below the rule baseline of 89.

## Failures of the tests themselves

- The first speed test alternated cached and new prompts, so its cached values were wrong. It is kept, marked invalid and not reported.
- The combined test had a fault that made rules-first setups speak when they should stay silent. It was found and fixed before those setups ran.
- Three background runs were stopped, two of them for low memory while Qwen4 was loading. Finished results were kept, and no partial result is reported.
