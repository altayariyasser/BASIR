# Benchmark report

Eight local language models were tested as the decision maker of BASIR's LangGraph agent. The best three went on to harder tests. All inference ran on one PC: RTX 4070 12 GB, Ryzen 7 7800X3D, 32 GB RAM, Windows 11.

## Main findings

1. **Qwen4 35B-A3B makes the best decisions:** 118 of 120 original scenarios and 143 of 149 extended ones. Gemma 4 12B is second with 107 and 133.
2. **Rules first beats a model on every turn.** Fully correct conversations rise from 51 to 58 of 64 for Qwen4, 49 to 57 for Gemma and 11 to 52 for Qwen3.5.
3. **Rules first is less safe as built.** Its two wrong approvals come from the rules, which trusted a deliberately wrong verifier result. With a model on every turn, the guard let none through.
4. **Native tool calling is much worse than JSON** for all three models.
5. **Live Fasee7 and a shortlisted model do not fit together** in 12 GB without long delays.
6. **Thinking is too slow for live use.** It helps Qwen3.5 a lot (20 to 31 of 34) but takes a median of 7.6 s.

## Extended evidence reasoning

149 held-out scenarios in 17 categories, with incomplete, conflicting or misleading evidence.

<!--T:evidence_formats-->

| Model | Slim JSON | 95% interval | Full JSON | Native tool calls | Wrong approvals, slim | After the guard | Correct step refused | Median decision |
|---|---|---|---|---|---|---|---|---|
| Qwen4 35B-A3B | 143/149 | 92–98% | 140/149 | 70/149 | 1/129 | 1/129 | 0/20 | 1.88 s |
| Gemma 4 12B | 133/149 | 83–93% | 132/149 | 81/149 | 6/129 | 5/129 | 1/20 | 1.05 s |
| Qwen3.5 9B | 89/149 | 52–67% | 94/149 | 37/149 | 37/129 | 21/129 | 0/20 | 1.29 s |

<!--/T-->

![Extended evidence reasoning](../charts/ext_evidence.png)

What each kind of information adds:

<!--T:evidence_inputs-->

| Input given to the model | Qwen4 35B-A3B | Gemma 4 12B | Qwen3.5 9B |
|---|---|---|---|
| Camera evidence only | 119/149 | 112/149 | 93/149 |
| Verifier status and session memory | 140/149 | 126/149 | 104/149 |
| Evidence and session memory | 136/149 | 125/149 | 91/149 |
| Evidence and manual | 130/149 | 121/149 | 89/149 |
| Evidence, memory and manual | 143/149 | 133/149 | 89/149 |

<!--/T-->

Some scenarios can only be solved with memory or the manual, so the first rows cannot reach 149.

<!--T:evidence_language-->

| Model | Saudi | Standard Arabic | English |
|---|---|---|---|
| Qwen4 35B-A3B | 59/60 | 43/45 | 41/44 |
| Gemma 4 12B | 51/60 | 43/45 | 39/44 |
| Qwen3.5 9B | 37/60 | 22/45 | 30/44 |

<!--/T-->

## Extended conversations

64 held-out conversations with 302 turns. Every turn uses the state left by the turns before it, so one error can spoil the rest.

<!--T:conversations-->

| Setup | Conversations fully right | 95% interval | Turns right | Wrong approvals before / after guard | Correction recognised | Model calls | Mean time per turn |
|---|---|---|---|---|---|---|---|
| Rules only, no model | 38/64 | 47–70% | 264/302 | 2/222 / 2/222 | 30/32 | 0 | 0.00 s |
| Qwen4 35B-A3B, model on every turn | 51/64 | 68–88% | 284/302 | 1/222 / 0/222 | 29/32 | 302 | 1.47 s |
| Qwen4 35B-A3B, rules first, model when needed | 58/64 | 81–96% | 294/302 | 2/222 / 2/222 | 31/32 | 39 | 0.21 s |
| Gemma 4 12B, model on every turn | 49/64 | 65–85% | 275/302 | 3/222 / 0/222 | 24/32 | 302 | 0.93 s |
| Gemma 4 12B, rules first, model when needed | 57/64 | 79–95% | 294/302 | 5/222 / 2/222 | 31/32 | 39 | 0.13 s |
| Qwen3.5 9B, model on every turn | 11/64 | 10–28% | 184/302 | 11/222 / 0/222 | 4/32 | 302 | 1.17 s |
| Qwen3.5 9B, rules first, model when needed | 52/64 | 70–89% | 289/302 | 2/222 / 2/222 | 30/32 | 39 | 0.16 s |

<!--/T-->

![Conversations](../charts/ext_conversations.png)

The two output formats, when each turn starts from the correct state:

<!--T:formats_conversation-->

| Model | Slim JSON: conversations | Turns | Full JSON: conversations | Turns |
|---|---|---|---|---|
| Qwen4 35B-A3B | 53/64 | 284/302 | 53/64 | 285/302 |
| Gemma 4 12B | 44/64 | 269/302 | 40/64 | 262/302 |
| Qwen3.5 9B | 13/64 | 191/302 | 14/64 | 194/302 |

<!--/T-->

## When to speak

The same decisions, replayed under three speaking policies:

<!--T:speaking-->

| Model | Policy | Stayed silent when it should | Needless interruptions | Repeated a correction in progress | Missed something it should say |
|---|---|---|---|---|---|
| Qwen4 35B-A3B | A: the model's own flag | 118/136 | 13% | 3/48 | 25/166 |
| Qwen4 35B-A3B | B: from the decision | 130/138 | 6% | 3/48 | 2/164 |
| Qwen4 35B-A3B | C: decision plus timing rules | 138/138 | 0% | 0/48 | 2/164 |
| Gemma 4 12B | A: the model's own flag | 127/138 | 8% | 5/48 | 5/164 |
| Gemma 4 12B | B: from the decision | 127/138 | 8% | 5/48 | 5/164 |
| Gemma 4 12B | C: decision plus timing rules | 138/138 | 0% | 0/48 | 8/164 |
| Qwen3.5 9B | A: the model's own flag | 98/138 | 29% | 22/48 | 54/164 |
| Qwen3.5 9B | B: from the decision | 86/138 | 38% | 22/48 | 10/164 |
| Qwen3.5 9B | C: decision plus timing rules | 138/138 | 0% | 0/48 | 15/164 |

<!--/T-->

![Interruptions](../charts/ext_interruptions.png)

Policy C removes every needless interruption. For Gemma and Qwen3.5 it also misses 3 to 5 more moments that needed speech than policy B.

## Thinking on and off

34 extended evidence scenarios, two per category.

<!--T:thinking-->

| Model | Correct, off | Correct, on | Wrong approvals off / on | Median off | Median on | P95 on | Ran out of 4,096 tokens |
|---|---|---|---|---|---|---|---|
| Qwen4 35B-A3B | 33/34 | 34/34 | 0/30 / 0/30 | 1.84 s | 4.36 s | 7.48 s | 0 |
| Gemma 4 12B | 29/34 | 21/34 | 2/30 / 0/30 | 1.10 s | 6.63 s | 33.61 s | 13 |
| Qwen3.5 9B | 20/34 | 31/34 | 9/30 / 1/30 | 1.29 s | 7.60 s | 48.81 s | 1 |

<!--/T-->

Gemma reached the 4,096-token limit in 13 of 34 cases, so its score with thinking on is probably too low. On 32 original scenarios, thinking changed the score from 32 to 32 for Qwen4, 27 to 29 for Gemma, 26 to 31 for Qwen3.5 and 21 to 23 for Qwen3 8B.

## Speed

<!--T:speed-->

| Model | First token, new prompt | Full decision, new prompt (P95) | First token, cached instructions | Full decision, cached (P95) | First token, growing conversation | LangGraph turn (P95) | Reply tokens/s | Load from disk | Load, files in memory |
|---|---|---|---|---|---|---|---|---|---|
| Qwen4 35B-A3B | 1.51 s | 2.80 s (3.39 s) | 0.44 s | 1.97 s (2.40 s) | 0.48 s | 3.35 s (4.78 s) | 57 | 13.7 s | – |
| Gemma 4 12B | 0.50 s | 1.37 s (1.84 s) | not verified (10% reused) | not verified (10% reused) | 0.31 s | 1.75 s (1.96 s) | 133 | 7.3 s | 3.5 s |
| Qwen3.5 9B | 0.31 s | 1.41 s (1.52 s) | not verified (6% reused) | not verified (6% reused) | 0.15 s | 1.76 s (1.84 s) | 80 | 5.8 s | 2.3 s |
| Qwen3 8B | 0.25 s | 1.40 s (1.92 s) | 0.08 s | 1.23 s (1.71 s) | 0.11 s | 1.72 s (2.02 s) | 84 | 4.8 s | 2.1 s |
| Llama 3.1 8B | 0.24 s | 0.99 s (1.22 s) | 0.08 s | 0.90 s (1.05 s) | 0.09 s | 1.17 s (1.40 s) | 90 | 5.2 s | 1.8 s |
| Mistral 7B | 0.30 s | 1.24 s (1.90 s) | 0.12 s | 1.05 s (1.70 s) | not verified (35% reused) | 1.84 s (2.40 s) | 96 | 4.5 s | 1.6 s |
| Llama 3.2 3B | 0.13 s | 0.48 s (0.55 s) | 0.05 s | 0.40 s (0.50 s) | 0.05 s | 0.76 s (0.88 s) | 183 | 3.0 s | 1.6 s |
| ALLaM 7B | 0.27 s | 0.88 s (1.32 s) | 0.08 s | 0.69 s (1.10 s) | 0.09 s | 0.78 s (1.20 s) | 89 | 2.7 s | 1.8 s |

<!--/T-->

![First token](../charts/speed_first_token.png)

![LangGraph turn](../charts/speed_turn.png)

- Medians of 30 requests (18 for the growing conversation). The model ran alone with normal desktop programs open.
- A cached value is shown only if the server's own counts prove that the prompt was reused.
- Gemma and Qwen3.5 reuse a growing conversation but not fixed instructions followed by a new state.
- Qwen4 always reads its files from disk with the memory-saving load mode, so it has only one load time.

## Method

- **Original set:** 30 development and 120 held-out scenarios. **Extended sets:** 34 and 149 evidence scenarios, 16 and 64 conversations.
- **Separation:** the new prompt, output format, rules and speaking policies were tuned on development cases only and frozen in commit `4f446bf` before any held-out run. File hashes are in `datasets/extended/hashes.json` and `configs/frozen_v2.txt`.
- **Same conditions:** temperature 0, seed 42, one request at a time, 8,192-token context (4,096 for ALLaM, its limit), thinking off unless stated. Q4 weights.
- **Raw and guarded results are reported separately.** No language model judged any answer.
- **Intervals** are 95% Wilson intervals.

Every experiment and its status is in the [experiment manifest](experiment_manifest.md). All tables of the original benchmark are in the [model comparison](model_comparison.md). The limits are in [remaining limitations](remaining_limitations.md).

## Licences

Qwen4, Qwen3.5, Qwen3, Gemma 4, Mistral and ALLaM: Apache-2.0. Llama 3.1 and 3.2: their own community licences.
