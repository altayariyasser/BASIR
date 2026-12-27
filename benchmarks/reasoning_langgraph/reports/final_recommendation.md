# Final recommendation

**Status: one gap remains.** Qwen4 has not been tested with vision, speech recognition and search loaded beside it. Two attempts to load it for long runs were stopped because the PC ran low on memory. The choice between Qwen4 and Gemma for the live assistant depends on that test.

## In short

- **Use rules first and a language model only when needed.** It handled more conversations correctly than a model on every turn, for all three models, with 87% fewer model calls.
- **Qwen4 35B-A3B reasons best.** Gemma 4 12B is close once the rules handle routine events, and it is about twice as fast.
- **Live Fasee7 does not fit** beside any shortlisted model on a 12 GB card without a long delay.
- **Do not let the rules approve a step alone.** They trusted a wrong vision result twice. The model must also agree.

| Question | Answer | Evidence |
|---|---|---|
| Best overall reasoning | Qwen4 35B-A3B | 118 of 120 original, 143 of 149 extended |
| Best lightweight model | Gemma 4 12B, no RAM pressure, 9 GiB of graphics memory | 107 of 120, 133 of 149 |
| Best on Arabic decisions | Qwen4 35B-A3B | 102 of 105 extended Arabic cases, against 94 for Gemma. Nobody has rated how natural the Arabic sounds |
| Best Qwen4 settings | 1.5 GB of graphics memory kept free, batch 2048 | [optimization report](optimization_report.md) |
| Best measured real-time setup | Rules first, Gemma 4 12B, Fasee7 phrases prepared in advance | 44 of 48 right; needs a second voice solution for new answers |
| Best measured setup with every answer spoken live | Rules first, Qwen3.5 9B, live Fasee7, speech recognition on the processor | 42 of 48 right, but 3.2 s to the first sound after a question and 4.4 s without gaps |
| Keep native tool calling? | No | 70, 81 and 37 of 149, against 143, 133 and 89 with short JSON |
| Is routing between two models justified? | No | Rules plus one model reaches 57 to 58 of 64 conversations; two models would not fit in memory together |
| Can the model stay loaded with the other parts? | Gemma: yes with prepared phrases, but only 0.3 GiB of graphics memory stays free. Qwen3.5: yes, 2.6 GiB free. Qwen4: not measured | [combined system report](combined_system_report.md) |

## Targets

| Target | Qwen4 35B-A3B | Gemma 4 12B |
|---|---|---|
| Decisions, 95% | met: 98% original, 96% extended | missed: 89% and 89% |
| Tool and arguments, 95% | met with the short JSON format (96%); 92.5% originally | missed: 89% |
| Unclear or missing view, 95% | met: 16 of 16 | met: 16 of 16 |
| Conversations, 90% | met narrowly with rules first: 58 of 64 | missed narrowly: 57 of 64 |
| No unsupported approval | **missed** with rules first: 2. None with the model on every turn; 1 in the evidence test | **missed** with rules first: 2. None with the model on every turn; 5 in the evidence test |
| First token under 1 s | met only when the instructions are cached (0.44 s); 1.51 s on a new prompt | met: 0.50 s |
| Full decision under 2 s | met narrowly when cached (1.97 s); 2.80 s on a new prompt | met: 1.37 s |
| Stable beside the other parts | not measured | 48 of 48 events completed, very little memory left |

58 and 57 of 64 are not reliably different, and the 95% intervals reach well below the 90% target.

## What to build first

1. Rules for clear verifier results, and the model for questions, conflicts and anything unusual.
2. The model checks every approval against the camera text before a step is recorded. This follows from the failures but **has not been tested**.
3. The short JSON format: decision, step, evidence, reason and reply. Code chooses the tool.
4. Speaking policy C, which removed needless interruptions in the test.
5. Fasee7 phrases recorded in advance for corrections and confirmations.
6. A decision on how new answers are spoken: accept 3 to 4 seconds, use a lighter voice, or use a second graphics card.

## Before relying on this

- Test Qwen4 with the other parts loaded.
- Get three people to rate the Arabic. The method is in [human evaluation](human_evaluation.md).
- Test with real camera output and real trainees. See [remaining limitations](remaining_limitations.md).
