# Combined system report

**The full assistant with a live Fasee7 voice does not fit well on an RTX 4070 12 GB.** With phrases prepared in advance, Gemma 4 12B and Qwen3.5 9B run steadily beside vision, speech recognition and search.

**Not run: all four Qwen4 setups.** Claude Code stopped the queue when the PC ran low on memory while Qwen4 was loading. No Qwen4 result here is estimated or filled in.

<!--T:combined-->

| Setup | Right | Model calls of 48 | Mistake to first audio | Question to first audio | Question to gap-free audio | Model decision | Tokens/s | Camera fps (longest gap) | Lowest free graphics memory / RAM, GiB |
|---|---|---|---|---|---|---|---|---|---|
| A. Qwen4 with live Fasee7 | not run | – | – | – | – | – | – | – | – |
| A. Qwen4, Fasee7 phrases prepared in advance | not run | – | – | – | – | – | – | – | – |
| A. Qwen4, prepared phrases, ASR on the processor | not run | – | – | – | – | – | – | – | – |
| B. Gemma 4 12B with live Fasee7 | 40/48 | 48 | 10.03 s | 10.46 s | 11.94 s | 8.85 s | 15 | 14.4 (1.9 s) | 0.1 / 2.5 |
| B. Gemma 4 12B, prepared phrases | 40/48 | 48 | 1.07 s | 1.49 s * | – | 1.04 s | 123 | 15.0 (0.1 s) | 0.3 / 19.8 |
| C. Qwen3.5 9B with live Fasee7 | 34/48 | 48 | 4.06 s | 4.35 s | 5.86 s | 3.05 s | 68 | 13.9 (1.2 s) | 0.1 / 6.9 |
| C. Qwen3.5 9B, prepared phrases | 34/48 | 48 | 1.40 s | 1.80 s * | – | 1.35 s | 76 | 15.0 (0.1 s) | 2.6 / 20.6 |
| D. Rules first, Qwen4 when needed, prepared phrases | not run | – | – | – | – | – | – | – | – |
| D. Rules first, Gemma 4 12B when needed, prepared phrases | 44/48 | 22 | 0.001 s | 1.57 s * | – | 1.10 s | 122 | 15.0 (0.1 s) | 0.3 / 19.8 |
| D. Rules first, Gemma 4 12B when needed, live Fasee7, ASR on the processor | 44/48 | 22 | 0.002 s | 5.62 s | 6.87 s | 4.17 s | 43 | 14.5 (0.7 s) | 0.1 / 5.2 |
| D. Rules first, Qwen3.5 9B when needed, live Fasee7 | 42/48 | 22 | 0.002 s | 4.85 s | 6.64 s | 3.42 s | 70 | 13.9 (1.4 s) | 0.1 / 5.5 |
| D. Rules first, Qwen3.5 9B when needed, live Fasee7, ASR on the processor | 42/48 | 22 | 0.002 s | 3.22 s | 4.39 s | 1.70 s | 76 | 14.4 (0.7 s) | 0.0 / 8.4 |

<!--/T-->

\* The new answer was not spoken. With prepared phrases, only fixed sentences have audio, so a real answer would take longer than shown.

![First audio](../charts/combined_first_audio.png)

![Free memory](../charts/combined_memory.png)

## What this shows

- **Prepared phrases make corrections immediate.** With rules first, the audio is ready about a millisecond after the verifier reports a mistake. The time the camera needs to notice the mistake is not included.
- **Live Fasee7 pushes the language model out of graphics memory.** Gemma falls from 123 to 15 tokens per second, and a correction takes 10 s.
- **Moving speech recognition to the processor helps.** For Qwen3.5 with live Fasee7, a question is answered in 3.2 s instead of 4.9 s, although recognition itself slows from 0.4 to 1.0 s.
- **Gemma leaves only 0.3 GiB of graphics memory free** with prepared phrases. Any other program using the card could slow or stop it. Qwen3.5 leaves 2.6 GiB.
- **Vision holds about 15 frames per second with prepared phrases.** With live Fasee7 it drops to about 14, with gaps of up to 1.9 s.

## Fasee7 alone

<!--T:fasee7-->

| Setting | First sound | P95 | Wait for gap-free playback | Seconds to make 1 s of speech | Graphics memory added, GiB | Load time |
|---|---|---|---|---|---|---|
| 10 steps | 0.27 s | 0.40 s | 0.87 s | 1.3 | 6.0 | 15 s |
| 25 steps | 0.49 s | 0.77 s | 4.84 s | 2.6 | 5.9 | 17 s |
| 10 steps, default context | 0.27 s | 0.45 s | 1.09 s | 1.2 | 6.2 | 16 s |
| 10 steps, compiled | 0.27 s | 0.34 s | 0.98 s | 1.3 | 6.0 | 18 s |

<!--/T-->

Fasee7 is slower than real time on this PC even with nothing else running. The 10-step setting is the practical one, but nobody has compared its sound with 25 steps. Loading it briefly needs about 12 GiB of RAM.

## How it was measured

All parts ran at the same time in separate programs: DINOv2 Small at 15 frames per second, Qwen3-ASR 0.6B, multilingual E5 Small on the processor, the language model, LangGraph and, where stated, Fasee7. Each setup ran 24 events twice.

| Part | Real or simulated |
|---|---|
| Model, speech recognition, search, vision and voice timings, memory | measured live |
| Trainee speech | recorded in advance with a synthetic voice (Piper), used only as input |
| Camera frames | random images, for load only |
| Step verifier results | simulated |

Memory is for the whole PC, including the desktop. Runs stop if free RAM falls below 2 GiB (1.5 GiB for the first setup); none of the completed runs reached that. Switching models while running was not tested. Load times in the [benchmark report](benchmark_report.md) show the minimum cost: 2 to 14 seconds.
