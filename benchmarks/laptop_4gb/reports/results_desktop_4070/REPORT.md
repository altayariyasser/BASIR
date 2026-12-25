# BASIR lightweight models on the desktop RTX 4070

Follow-up to the [laptop report](../REPORT.md), run on 2026-12-26 following [DESKTOP_4070.md](../../DESKTOP_4070.md).
It completes the three items the laptop deferred: Qwen3-ASR timing, SILMA TTS and manual search. It also repeats the
laptop suite on this PC. Full tables are in [tables.md](tables.md) and raw data is in `results_desktop_4070/`.

**Setup:** NVIDIA GeForce RTX 4070 (12 GB), driver 610.88, CUDA 12.4 build, Windows 11, Python 3.12.14, torch 2.6.0+cu124,
transformers 4.57.6, silma-tts 1.0.5. One model per process, batch size 1, warm-up excluded.

> **Read the scores with care.** Vision, step checking and manual search use small **synthetic or project-written** data.
> Word error rates use **real** read speech (FLEURS, 100 recordings per language). Commands are **synthetic** Piper speech.
> Saudi-dialect accuracy and human voice ratings are **PENDING**: there are no recordings or listeners.

## Status

| Item | Status |
|---|---|
| Qwen3-ASR 0.6B timing | Done, replaces the laptop's invalid timing |
| SILMA TTS, Arabic and English | Done, after one fix described below |
| Manual search, 3 models | Done |
| Repeat of vision, step checking, Whisper and Piper | Done |
| IndustReal, larger models, NFE sweep | Not run (optional) |
| Saudi dialect, listener ratings | PENDING |

## Speech recognition

![Word error rate](asr_wer.png)

| Model | Arabic WER, clean / noisy | English WER, clean / noisy | RTF Arabic / English | Peak MiB |
|---|---|---|---|---|
| Whisper Base | 0.489 / 0.736 | 0.102 / 0.248 | 0.028 / 0.014 | 174 |
| Whisper Small | 0.271 / 0.420 | 0.060 / 0.129 | 0.046 / 0.025 | 552 |
| Qwen3-ASR 0.6B | **0.165 / 0.269** | **0.042 / 0.076** | 0.129 / 0.101 | 1703 |

Noisy means white noise at 10 dB. RTF is processing time divided by audio length, on clean speech; below 1 is faster than speech.

- Qwen3-ASR has the lowest error in both languages. It is the slowest of the three, but still about 8 to 10 times faster
  than speech, and short synthetic commands took a median of 0.22 to 0.26 s.
- Every model got all English commands right at every noise level. Arabic was 0.75 on clean audio for all three.
- Qwen3-ASR's error rates differ from the laptop's by 0.0005 to 0.003 (laptop: Arabic 0.163 / 0.266, English 0.040 / 0.077).
  A repeat of 40 clean recordings on this PC gave 40 identical transcripts, and the recorded library versions match, so GPU
  numerical differences are the likely cause. This was not proven.

## Voice output

![Voice speed](tts_rtf.png)

| Voice | Language | Device | Median / p95 ms | First sound, median ms | RTF | Peak GPU MiB |
|---|---|---|---|---|---|---|
| Piper | Arabic | CPU | 82 / 96 | 50 | 0.023 | - |
| Piper | English | CPU | 66 / 79 | 38 | 0.020 | - |
| SILMA 150M | Arabic | GPU | 413 / 469 | 413 | 0.095 | 444 |
| SILMA 150M | English | GPU | 373 / 401 | 373 | 0.105 | 444 |

SILMA runs on the GPU and Piper on the CPU, so this is not a like-for-like ranking. SILMA does not stream, so its first
sound arrives when the whole clip is ready.

- As a basic check, Whisper Large v3 Turbo transcribed one SILMA clip per sentence. All 12 matched the intended sentence apart
  from small slips in five, such as "axle" heard as "Excel" and "part" as "pot". Either model could be at fault. This is not a pronunciation rating.
- **Fix:** silma-tts shortens reference clips over 8.05 s. Its approved clip is 8.48 s, so the end was cut off and the package
  tried to download Whisper to transcribe the rest. The limit was raised to 8.5 s to use the full clip with its
  official transcript. The first failure is kept in `failures.json`, marked as resolved.

## Manual search

![Search MRR](embeddings_mrr.png)

First place correct, over 12 questions and 16 passages per pairing:

| Model | Same language | Across languages | Total | Median ms | Peak MiB |
|---|---|---|---|---|---|
| E5 Small | **23/24** | 12/24 | 35/48 | 5 | 238 |
| MiniLM L12 | 18/24 | 12/24 | 30/48 | 5 | 238 |
| Qwen3-Embedding 0.6B | 20/24 | **18/24** | **38/48** | 31 to 44 | 1202 |

## Vision and step checking (synthetic)

| Encoder | Macro F1 | Frames wrongly accepted | Median / p95 ms | Peak MiB |
|---|---|---|---|---|
| DINOv2 Small | 1.000 | 0/131 | 4.2 / 6.3 | 55 |
| MobileNetV3 Large | 0.996 | 1/131 | 5.2 / 8.0 | 13 |
| EfficientNet-B0 | 1.000 | 0/131 | 6.4 / 14.5 | 14 |

The data is too easy to rank the encoders. As on the laptop, **recent-frame voting was the only method with zero wrong
approvals on all three encoders**, at a cost of about 0.76 frames of delay and a lower frame F1 (0.746).

The random forest changed slightly from the laptop. With the acceptance gate on MobileNetV3 features it wrongly
accepted 3 of 24 attempts here and 2 of 24 there.

## Laptop and desktop side by side

Each row is the same test on two machines. This is not a model ranking.

| Measure | Laptop RTX 3050 | Desktop RTX 4070 |
|---|---|---|
| DINOv2 Small, median ms | 7.4 | 4.2 |
| MobileNetV3 Large, median ms | 12.6 | 5.2 |
| EfficientNet-B0, median ms | 10.5 | 6.4 |
| Whisper Base RTF, Arabic / English | 0.048 / 0.026 | 0.028 / 0.014 |
| Whisper Small RTF, Arabic / English | 0.076 / 0.043 | 0.046 / 0.025 |
| Qwen3-ASR 0.6B RTF, Arabic / English | invalid | 0.129 / 0.101 |
| Piper RTF on CPU, Arabic / English | 0.122 / 0.036 | 0.023 / 0.020 |
| SILMA TTS, manual search | not run | measured above |

## Recommendations

1. **Step approval:** put recent-frame voting on top of the classifier. Confirm it on real recordings of the kit.
2. **Speech input:** Qwen3-ASR 0.6B, for accuracy. Whisper Small is the lighter, faster fallback.
3. **Voice output:** no winner yet. Piper is fast and leaves the GPU free. SILMA is also fast enough. Listeners should decide.
4. **Manual search:** E5 Small if the manual exists in both languages. Qwen3-Embedding 0.6B if Arabic questions must search
   an English manual, or the reverse. The test set is small, so confirm on a real manual.
5. **Vision encoder:** no quality ranking is possible yet.

## Limitations

- Desktop apps were open during the run, with the GPU at about 1% before it started. Timings come from a single run.
- Voice models were not rated by people. The Arabic speech test is read Modern Standard Arabic, not Saudi dialect.
- NeMo text normalization is stubbed for SILMA on Windows, as on the laptop. The test sentences contain no numbers.
- SILMA was measured with the reference-limit change before that change was committed, so the commit stored in
  `tts_silma.json` is the one before it.
