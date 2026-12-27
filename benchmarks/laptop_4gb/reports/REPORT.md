# BASIR laptop benchmark report: RTX 3050 Laptop (4 GB)

Branch `benchmarks/laptop-4gb`. Run 2026-12-25/26. All numbers below come from `results/*.json`.
Full tables are in [tables.md](tables.md), and reproduction steps are in [../README.md](../README.md).

**Hardware/software:** NVIDIA GeForce RTX 3050 Laptop GPU, 4096 MiB, driver 610.91. Python 3.12.14,
torch 2.6.0+cu124, transformers 4.57.6. Batch size 1, warm-up excluded, `cuda.synchronize()` around every
timed call. Median and p95 are reported with n. GPU runs are FP16 unless stated (Qwen3-ASR uses BF16).
Piper runs on CPU and is never ranked against GPU models.

> **Data provenance.** Vision, classification and embedding scores come from **synthetic or project-authored**
> data. They are smoke tests of the pipeline, latency and memory, **not** evidence of real assembly or manual
> quality. ASR word error rates come from **real** read speech (FLEURS, CC-BY-4.0). ASR command accuracy
> uses **synthetic Piper speech**. **No Saudi-dialect recordings were available**, so Saudi WER is PENDING. Human
> TTS ratings are PENDING (no listeners).

## Status

| Engine | Laptop status |
|---|---|
| Vision (3 encoders) | ✅ done |
| Step verification (5 heads × 3 encoders) | ✅ done |
| ASR: Whisper Base, Whisper Small | ✅ done (idle-machine timings) |
| ASR: Qwen3-ASR-0.6B | ⚠️ accuracy done. Latency invalid (run overlapped a pip install) → **desktop** |
| TTS: Piper ar/en | ✅ done |
| TTS: SILMA 150M | ⏸ env + weights prepared. **Not run on the laptop, by user decision** → desktop |
| Embeddings (e5-small, MiniLM, Qwen3-Embedding) | ⏸ script ready. **Not run on the laptop, by user decision** → desktop |
| IndustReal | 📄 investigated (Apache-2.0, 77 GB, participant-disjoint splits). Not downloaded (disk) → desktop |

## 1. Visual features (synthetic smoke test)

![vision](vision.png)

| Encoder | macro F1 | false completion | median / p95 ms | peak MiB |
|---|---|---|---|---|
| DINOv2 Small (CLS, 384-d) | 1.000 | 0 / 131 frames | 7.4 / 12.6 | 55 |
| MobileNetV3 Large (1280-d) | 0.996 | 1 / 131 (0.008) | 12.6 / 19.6 | 13 |
| EfficientNet-B0 (1280-d) | 1.000 | 0 / 131 | 10.5 / 16.3 | 14 |

932 frames from 120 clips, split by whole clip (train 555 / test 193 frames). There are four labels: correct, incorrect
placement, missing, and obscured. The obscured label is drawn independently of whether the part is present. The synthetic task
saturates, so the encoders **cannot be ranked on quality** here. Every encoder runs at ≥ 50 fps at batch size 1 and uses
≤ 55 MiB, so all three fit comfortably in 4 GB. DINOv2 Small was fastest. The CNNs were slower than their FLOPs suggest,
because batch-1 latency on this GPU is dominated by kernel launches rather than compute.

## 2. Step verification (synthetic)

![false completions](classification_false_completion.png)
![macro F1](classification_f1.png)

* **Recent-frame voting (k = 3)** was the only head with **zero false completions on every encoder**. Its cost
  is lag: macro F1 0.75 and 0.76 frames of mean mistake-detection delay (≈ 0.08 s at 10 fps), because transitions
  take two frames to flip.
* On DINOv2 features, every head reached zero false completions. On MobileNetV3 features, the single-frame logistic regression, MLP and
  GRU accepted 1 of 24 open attempts (4.2%), and the random forest accepted 3 (12.5%), or 2 (8.3%) with the gate.
* The **validation-calibrated acceptance gate** (accept "correct" only if P(correct) ≥ τ) never hurt safety,
  and helped the random forest. Thresholds were chosen on validation clips only.
* Head cost on the CPU is negligible: LR, MLP and voting take about 0.06 ms, the GRU 0.2–0.4 ms per streamed frame, and the random forest 6 ms.

Definitions: an *attempt false completion* is a contiguous open segment (incorrect, missing or obscured) in which any frame is
accepted as correct, divided by all open segments. *Detection delay* counts the frames from the first incorrect frame to the
first frame predicted incorrect.

## 3. Speech recognition

![WER](asr_wer.png)
![commands](asr_commands.png)
![RTF](asr_rtf.png)

FLEURS test, first 100 sentence ids per language. Arabic is `ar_eg` (MSA read by Egyptian-locale speakers).
The language is forced and decoding is greedy. Noise is white Gaussian at a fixed SNR, seed 42. Normalization: NFKC, lowercase, punctuation removed;
for Arabic, diacritics and tatweel removed, alef forms unified, ى→ي, ة→ه.

| Model | ar WER clean / 10 dB | en WER clean / 10 dB | RTF ar / en (clean) | peak MiB |
|---|---|---|---|---|
| Whisper Base (fp16) | 0.493 / 0.737 | 0.102 / 0.248 | 0.048 / 0.026 | see tables |
| Whisper Small (fp16) | 0.271 / 0.420 | 0.060 / 0.129 | 0.076 / 0.043 | see tables |
| Qwen3-ASR-0.6B (bf16) | **0.163 / 0.266** | **0.040 / 0.077** | invalid (rerun) | see tables |

* Qwen3-ASR-0.6B had the lowest WER in both languages and under noise, and it fits in 4 GB (BF16).
  Its timing was taken while a CPU-heavy install ran in parallel. The same overlap had inflated Whisper Small's English RTF
  from 0.043 to 0.137, which its clean rerun confirmed, so the Qwen3-ASR RTF is withheld.
* Synthetic command accuracy: English is 1.00 for every model at every SNR down to 5 dB. Arabic is 0.75 for all three
  models. Each model fails "خلصت؟" (one short colloquial word: "هل يستوى؟", "هلس too", "حلستو"). Qwen3-ASR
  reached 0.83 at 20 and 10 dB, and Whisper Base fell to 0.42 at 5 dB. The commands were spoken by a classical-Arabic Piper
  voice, so this **is not a Saudi-dialect measurement**.

## 4. Speech generation

![TTS RTF](tts_rtf.png)

| Voice (CPU, ONNX fp32) | median / p95 ms per instruction | first audio median ms | RTF |
|---|---|---|---|
| Piper ar_JO ClArTTS medium (tashkeel on) | 366 / 537 | 224 | 0.122 |
| Piper en_US LJSpeech medium | 122 / 304 | 73 | 0.036 |

The run used 6 matching instructions per language (corrections, requests for a clearer view, confirmations) × 5 reps.
In the preliminary run, which used 3 instructions and `use_tashkeel=False` and is preserved in `results/ar.*` and `results/en.*`, Arabic RTF was 0.046. Automatic
diacritization roughly doubles Arabic cost, but it matches how the ClArTTS voice was trained. Both voices are far faster than
real time on the CPU, leaving the GPU free for vision and ASR. **SILMA TTS was not measured** (see the handoff). Pronunciation and
intelligibility ratings are PENDING.

## 5. Manual retrieval

Not run on the laptop. `embeddings/experiment.py` uses the bilingual set in `embeddings/data.py`: 16 candidate passages per
language, including 4 distractors, and 12 paraphrased questions in English and Saudi-colloquial Arabic. It applies each
model's required formatting (e5 prefixes, Qwen instruction plus last-token pooling, MiniLM mean pooling) and is ready for the desktop.

## Recommendations for the 4 GB laptop (evidence-limited)

1. **Safety first: gate completions temporally.** Use recent-frame voting (or a val-calibrated gate) on top of any
   frame classifier. It was the only configuration with zero false completions across encoders, and it costs under one
   frame of delay.
2. **ASR: Qwen3-ASR-0.6B** is the accuracy pick for Arabic and English (Arabic WER 40% below Whisper Small on real
   speech). It fits in 4 GB. Confirm its latency on an idle machine before adopting it. **Whisper Small** is the fallback:
   proven real-time (RTF ≤ 0.08), with Arabic WER 0.27. Whisper Base is too inaccurate in Arabic (0.49).
3. **TTS: Piper** (CPU) is a viable, fast default for both languages with tashkeel on. Choosing between Piper and SILMA needs
   SILMA timings and listener ratings.
4. **Vision encoder: no quality ranking is possible** from synthetic data. All three are cheap. DINOv2 Small was fastest
   at batch size 1. Pick an encoder only after an IndustReal or real-project evaluation.
5. **Operations:** move `.cache` out of the OneDrive-synced folder, run benchmarks on an idle machine, and keep one model
   per process. Startup is about 6 s of Python imports (17 s on the first run after install), plus 0.9–2 s of first-call CUDA warm-up
   (`results/startup.json`).

## Handoff to the desktop RTX 4070

Full step-by-step instructions: [../DESKTOP_4070.md](../DESKTOP_4070.md). Summary, run from `benchmarks/laptop_4gb`:

```bash
python fetch.py qasr qembed mini && python verify_cache.py qasr qembed mini e5
python -I asr/fetch_fleurs.py 100 && python asr/experiment.py qasr        # Qwen3-ASR timing (accuracy should reproduce)
python -I tts/fetch_silma.py && <silma-venv>/python tts/silma_experiment.py   # see requirements-silma.txt
python embeddings/experiment.py e5; python embeddings/experiment.py mini; python embeddings/experiment.py qembed
python reports/make_report.py
```

On the desktop, use desktop-specific result names or a separate branch, so laptop and desktop timings are never mixed.
Larger desktop tests:
* **IndustReal** (Apache-2.0, ~77 GB) with the official participant-disjoint splits. See `classification/INDUSTREAL.md`.
* **Saudi-dialect ASR** on consented project recordings, including the BASIR command set. Also try larger Whisper models (large-v3 and
  turbo) and Qwen3-ASR-1.7B.
* SILMA at higher NFE, larger embedding models (Qwen3-Embedding-4B/8B), and a real BASIR manual corpus.
* Listener ratings (pronunciation and intelligibility) for Piper and SILMA in both languages.

## Limitations

The vision, classification and retrieval data are synthetic or project-authored. Arabic ASR is MSA read speech, not Saudi conversational
speech. The command test has 4 commands × 3 noise draws per language. Noise is white Gaussian, not workshop noise.
Each result is a single run on a single laptop.
