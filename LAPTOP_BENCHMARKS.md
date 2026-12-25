# BASIR · Laptop benchmarks (4 GB VRAM)

Give Codex this instruction on the laptop:

> Read LAPTOP_BENCHMARKS.md in https://github.com/altayariyasser/BASIR and execute the laptop benchmark task below. Start running experiments, not just planning them.

## Task for Codex

BASIR (بصير) is a local voice assistant for physical assembly. It observes the work, identifies mistakes, explains corrections in Arabic or English and checks the fix before advancing. Your responsibility is to measure lightweight open-source candidates on the laptop. Larger models are being evaluated separately on a desktop RTX 4070.

1. Inspect the GPU, available VRAM, driver, CUDA, Python, disk space and repository. Assume 4 GB VRAM until verified. Clone https://github.com/altayariyasser/BASIR if needed. Read the README and any available design documents.
2. Create or resume branch `benchmarks/laptop-4gb` from main. Preserve existing work. Use an isolated Python environment. Keep all new tracked files under `benchmarks/laptop_4gb/`. Leave desktop experiments untouched.
3. Check the license of each model, voice, dependency and dataset, plus device compatibility, before downloading. Use local inference and no paid APIs. Download eligible models individually. Run one at a time with batch size one for latency. Release GPU memory between runs. Use FP16 or quantization when supported and record the exact mode. Label CPU fallback separately. If a model fails, record why and continue with independent tests.
4. Run the following experiments. Use identical test examples within each comparison. Keep raw data local.

## Experiments

### 1. Visual features — vision/
Compare DINOv2 Small, MobileNetV3 Large and EfficientNet-B0. Freeze each encoder and train the same type of linear classifier on each feature set. Measure macro F1, accuracy, incorrect-step recall, false completion rate, inference latency and peak VRAM.

### 2. Step verification — classification/
Compare logistic regression, random forest, MLP and GRU using a common encoder. Give the GRU only past and current frames. Compare with a single-frame baseline and recent-frame voting. Report the vision metrics above plus time to detect a mistake. Count a false completion when BASIR accepts an attempt that should stay open. Divide by all attempts that should stay open.

Investigate [IndustReal](https://github.com/TimSchoonbeek/IndustReal) for assembly verification. Use official splits where appropriate and check participant separation. Keep entire recordings together. If collecting examples, include correct, incorrect, missing and obscured parts, recovery and premature claims of completion. Label unclear views separately or calibrate rejection on validation data. Never infer an obscured view from a missing-part label alone.

### 3. Speech recognition — asr/
Compare multilingual Whisper Base, multilingual Whisper Small and Qwen3-ASR-0.6B. Measure Arabic and English word error rates separately, Saudi dialect performance where verified recordings exist, command accuracy, noisy versus clean performance and real-time factor. Include commands such as “خلصت؟”, “وش الخطوة اللي بعدها؟”, “أعد التعليمات” and “Check the wheel again.” Document text normalization and noise settings.

### 4. Speech generation — tts/
Compare SILMA TTS 150M with licensed Piper Arabic and English voices. Use matching instructions in each language, including corrections and requests for a clearer view. Measure generation time, time to first playable audio if supported, and real-time factor. Evaluate pronunciation and intelligibility through listener ratings when available. Leave human ratings pending without listeners. Use only permitted reference audio.

### 5. Manual retrieval — embeddings/
Compare multilingual-e5-small, paraphrase-multilingual-MiniLM-L12-v2 and Qwen3-Embedding-0.6B. Use the same bilingual procedure passages, labeled questions and plausible distractors. Follow each model’s required query and passage formatting. Report Recall@1, Recall@5, mean reciprocal rank and latency by language and for cross-language queries. Include more than five candidate passages.

## Evaluation and deliverables

- Prefer suitable licensed real datasets and consented project examples. Label synthetic tests and replay separately. If real data is unavailable, run useful smoke tests, document the gap and leave unsupported quality metrics pending.
- Fix seeds and splits before scoring. Record sample counts, model IDs and revisions, precision, device, versions, preprocessing and dataset sources. Warm up models, synchronize GPU timing, and report median and p95 latency with repetition counts. Real-time factor means processing seconds divided by audio seconds.
- Save reproducible scripts and pinned dependencies alongside the five experiment folders. Save CSV and JSON measurements in `results/` and comparison charts and a Markdown summary in `reports/`. Include commands to reproduce the run. Never fabricate scores or mix CPU and GPU rankings.
- Recommend a lightweight candidate per engine only where evidence supports it. Prioritize avoiding false approvals, then useful corrections, speed and memory. Explain limitations and list larger tests for the desktop.
- Exclude model weights, datasets, private recordings, secrets, cache files and virtual environments from Git. Check staged files. Commit benchmark code and publishable results on the laptop branch. Report the branch, commit, results paths and outstanding blockers. Do not merge into main.
