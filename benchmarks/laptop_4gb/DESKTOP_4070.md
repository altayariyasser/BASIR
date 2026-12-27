# BASIR · Desktop RTX 4070 follow-up run

This file finishes the laptop benchmark on the desktop. The laptop (RTX 3050, 4 GB) measured vision,
step verification, Piper TTS and Whisper ASR. The models below were deferred to the RTX 4070 for speed.
Laptop findings are in [reports/REPORT.md](reports/REPORT.md).

Give the desktop agent (Codex or Claude Code) this instruction:

> Read `benchmarks/laptop_4gb/DESKTOP_4070.md` on branch `benchmarks/laptop-4gb` of
> https://github.com/altayariyasser/BASIR and execute it. Run the experiments, do not just plan them.

## Rules (same as LAPTOP_BENCHMARKS.md)

- Local inference only. Run one model per process, at batch size 1 for latency, on an **otherwise idle machine**.
  Close browsers, sync clients and installs. A concurrent pip install invalidated the laptop's Qwen3-ASR timing.
- **Never overwrite laptop results.** Set `BASIR_RESULTS_DIR=results_desktop_4070` for every command below.
  Results then go to `results_desktop_4070/`, and charts and tables go to `reports/results_desktop_4070/`.
  Never mix laptop and desktop timings in one ranking.
- Keep weights, datasets, audio, features, virtual environments and caches out of Git. They live in `BASIR/.cache/`,
  which must be git-ignored: add `.cache/` and `.venv*/` to `.git/info/exclude` if they are not already there.
- Record failures in `results_desktop_4070/failures.json` (`run.py` does this automatically) and continue with
  independent steps. Never fabricate a measurement. Leave human ratings and Saudi-dialect WER as PENDING
  unless real, consented data exists.
- Commit only under `benchmarks/laptop_4gb/`, on a new branch. Do not merge into main, and leave
  `benchmarks/desktop-4070` untouched.

## 0. Setup

```bash
git clone https://github.com/altayariyasser/BASIR && cd BASIR
git checkout benchmarks/laptop-4gb
git checkout -b benchmarks/laptop-4gb-desktop-followup
printf '.cache/\n.venv*/\n' >> .git/info/exclude
cd benchmarks/laptop_4gb
nvidia-smi                      # record GPU, driver and free VRAM in the report
```

**Main environment** (Python 3.12):

```bash
python -m venv ../../.venv-main
# Windows: ..\..\.venv-main\Scripts\activate   Linux: source ../../.venv-main/bin/activate
pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cu124
pip install --no-deps qwen-asr==0.0.6      # its gradio/flask deps serve only the demo/server CLIs
pip check                                  # expected: only qwen-asr -> gradio, flask missing
python -c "import torch; print(torch.__version__, torch.cuda.get_device_name())"
```

**SILMA environment.** This is a separate venv because silma-tts pins numpy 1.26.4:

```bash
python -m venv ../../.venv-silma
../../.venv-silma/bin/pip install -r requirements-silma.txt --extra-index-url https://download.pytorch.org/whl/cu124
#   (Windows: ..\..\.venv-silma\Scripts\pip ...)
../../.venv-silma/bin/pip install --no-deps silma-tts==1.0.5 catt-tashkeel==1.0.2
../../.venv-silma/bin/python -c "import torch; print(torch.__version__)"   # must print 2.6.0+cu124
```

Two known traps:
- An unpinned `torchaudio` or a newer `x-transformers` silently replaces CUDA torch with a newer PyPI build.
  `requirements-silma.txt` pins `x-transformers==1.44.4` and the cu124 torch stack. Re-check the torch version after every install.
- On Linux you *may* install `nemo_text_processing==1.1.0`. The script still stubs it, so results stay comparable with
  the Windows protocol. The test texts contain no numbers to normalize.

## 1. Download and verify the models and data

All downloads use pinned revisions. The licenses were checked on the laptop: every model is Apache-2.0 or MIT,
FLEURS is CC-BY-4.0, and Vocos is MIT. The SILMA reference voice is used only as a SILMA reference, as its license permits.

```bash
export BASIR_RESULTS_DIR=results_desktop_4070     # Windows PowerShell: $env:BASIR_RESULTS_DIR="results_desktop_4070"
python fetch.py qasr qembed mini e5 base small dino mobile eff ar en
python verify_cache.py                 # must end with "all ok" (size + SHA-256 vs the pinned HF revisions)
python -I asr/fetch_fleurs.py 100      # FLEURS test subset: first 100 sentence ids for ar_eg and en_us
python -I tts/fetch_silma.py           # SILMA v1 weights, Vocos vocoder, silma-ref-voice-commercial.wav
```

If a download stops partway, rerun the command. `fetch_silma.py` resumes and checks SHA-256, while `fetch.py` restarts the missing files.

## 2. Required: the deferred experiments

Run them in this order, one at a time. Check `nvidia-smi` between runs to confirm the GPU is idle.

```bash
python tts/experiment.py ar            # Piper; also writes the synthetic command audio that ASR needs
python tts/experiment.py en
python asr/experiment.py qasr          # Qwen3-ASR-0.6B: valid timing (the laptop timing was invalid)
../../.venv-silma/bin/python tts/silma_experiment.py      # SILMA TTS 150M, ar + en
python embeddings/experiment.py e5
python embeddings/experiment.py mini
python embeddings/experiment.py qembed
```

Expected checks:
- Qwen3-ASR WER should reproduce the laptop exactly, because decoding is greedy (FLEURS ar 0.163 clean / 0.266 at 10 dB,
  en 0.040 / 0.077). If it differs, record both values and investigate before reporting.
- SILMA converts `model.pt` (2.6 GB) once into `.cache/silma/model_only.safetensors`. It prints `checkpoint keys:`.
  If the key is not `model_state_dict`, stop, inspect the keys, adjust that line, and note the change.
- SILMA is not streaming. Its time to first audio equals the total generation time, and the script records this.
- The embedding script asserts that the Qwen3-Embedding tokenizer appends `<|endoftext|>`. If that assertion fails,
  add the EOS token explicitly and record the change.

## 3. Recommended: the full suite on the 4070 for desktop latency

This gives directly comparable desktop numbers for every engine:

```bash
python run.py diagnostics vision classification tts asr embeddings      # each model in its own subprocess
SILMA_PYTHON=../../.venv-silma/bin/python python run.py tts             # adds SILMA to the sequence
python reports/make_report.py          # -> reports/results_desktop_4070/*.png + tables.md
```

`run.py` re-runs the steps already done in section 2. Skip it, or pass only the missing groups, if time is short.

## 4. Report and commit

1. Write `reports/results_desktop_4070/REPORT.md`, following the structure of `reports/REPORT.md`:
   - **Hardware and software:** GPU, driver, CUDA, OS, Python, and the torch, transformers and silma-tts versions.
   - **Per-engine tables:** n, median, p95, peak VRAM, RTF, and the quality metrics.
   - A clear label on every synthetic or project-authored dataset.
   - **PENDING items:** human ratings and Saudi WER.
   - **Recommendations:** pick per engine only where the evidence supports it. Priority order: avoiding false
     approvals, then useful corrections, then speed and memory.
   - **Laptop vs desktop:** compare in separate columns, never as one ranking.
2. Check what you are about to stage. It must be code, JSON/CSV, Markdown and small PNGs only:

   ```bash
   git add benchmarks/laptop_4gb
   git status --short && git diff --cached --stat
   git diff --cached --name-only | grep -Ei '\.(wav|npy|npz|pt|safetensors|onnx|tar|gz|zip)$' && echo "REMOVE THESE"
   ```
3. Commit on `benchmarks/laptop-4gb-desktop-followup`, push, and report the branch, commit hash, result paths and blockers.
   Do not merge into main.

## 5. Optional larger experiments (desktop only)

Each of these needs its own results folder and an explicit note in the report:

- **IndustReal** (Apache-2.0, ~77 GB, participant-disjoint official splits). Follow the protocol in
  `classification/INDUSTREAL.md`. Reuse `vision/experiment.py` and `classification/experiment.py` on real frames,
  fit on train, choose thresholds on val, and score test once. Never infer "obscured" from a missing-part label.
- **Larger ASR:** Whisper large-v3 and large-v3-turbo, and Qwen3-ASR-1.7B, using the same FLEURS subset, noise and normalization.
  Check each model's license first.
- **Saudi-dialect ASR**, only on verified and consented recordings, including the BASIR commands
  (خلصت؟ / وش الخطوة اللي بعدها؟ / أعد التعليمات). All three laptop models missed "خلصت؟" in synthetic speech.
- **SILMA quality–speed sweep:** `NFE` 16 vs 32 (edit the constant and save under a new result name).
- **Larger embeddings** (Qwen3-Embedding-4B/8B) and a real BASIR manual corpus in place of `embeddings/data.py`.
- **Listener ratings** (pronunciation and intelligibility) for Piper and SILMA in both languages, with listeners recruited and consenting.
