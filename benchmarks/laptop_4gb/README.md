# BASIR laptop benchmarks (RTX 3050 Laptop, 4 GB)

Lightweight candidate measurements for BASIR, following `LAPTOP_BENCHMARKS.md`.
Findings and recommendations are in **[reports/REPORT.md](reports/REPORT.md)**. Instructions for the desktop RTX 4070 follow-up run are in **[DESKTOP_4070.md](DESKTOP_4070.md)**. Its results are in **[reports/results_desktop_4070/REPORT.md](reports/results_desktop_4070/REPORT.md)**.

| Folder | Experiment | Data |
|---|---|---|
| `vision/` | DINOv2 Small, MobileNetV3 Large and EfficientNet-B0 as frozen encoders + identical linear probe | synthetic scenes (`vision/scenes.py`) |
| `classification/` | logistic regression, random forest, MLP, causal GRU, recent-frame voting, val-calibrated acceptance gate | synthetic; IndustReal notes in `classification/INDUSTREAL.md` |
| `asr/` | Whisper Base, Whisper Small, Qwen3-ASR-0.6B | FLEURS test (real, CC-BY-4.0) + synthetic Piper commands |
| `tts/` | Piper ar_JO ClArTTS / en_US LJSpeech (CPU), SILMA TTS 150M (GPU) | shared instruction set (`prompts.py`) |
| `embeddings/` | multilingual-e5-small, paraphrase-multilingual-MiniLM-L12-v2, Qwen3-Embedding-0.6B | project-authored bilingual passages (`embeddings/data.py`) |
| `diagnostics/` | startup / CUDA warm-up timing | – |

Model IDs, pinned revisions and licenses are in `common.py` (`MODELS`). Every result JSON stores
`meta` (dataset, preprocessing, seed, library versions, GPU, driver, git commit) and `rows`.

## Environments

* Main: Python 3.12.14, `pip install -r requirements.txt` (torch 2.6.0+cu124 from the PyTorch cu124 index).
  `qwen-asr==0.0.6` is installed with `--no-deps`. Its `gradio` and `flask` requirements only serve the
  demo and server CLIs and are not installed, so `pip check` reports exactly those two.
* SILMA: a separate venv, `requirements-silma.txt` (numpy 1.26.4). Install `silma-tts==1.0.5` and
  `catt-tashkeel==1.0.2` with `--no-deps`. `nemo_text_processing`/`pynini` have no Windows wheels and are stubbed (see `tts/silma_experiment.py`).

Weights, datasets, generated audio and features live in `BASIR/.cache/` (git-ignored). Use local inference only.
Scripts set `HF_HUB_OFFLINE=1`.

## Reproduce (from `benchmarks/laptop_4gb`, one model per process)

```bash
python fetch.py dino mobile eff base small qasr qembed mini ar en   # pinned, whitelisted files
python verify_cache.py                       # sizes + SHA-256 vs pinned HF revisions
python -I asr/fetch_fleurs.py 100            # FLEURS test subset -> .cache/data/fleurs
python -I tts/fetch_silma.py                 # SILMA weights, Vocos, permitted reference voice
python diagnostics/startup.py
python vision/experiment.py dino; python vision/experiment.py mobile; python vision/experiment.py eff
python classification/experiment.py dino; python classification/experiment.py mobile; python classification/experiment.py eff
python tts/experiment.py ar; python tts/experiment.py en        # also writes the command audio used by ASR
python asr/experiment.py base; python asr/experiment.py small; python asr/experiment.py qasr
<silma-venv>/python tts/silma_experiment.py
python embeddings/experiment.py e5; python embeddings/experiment.py mini; python embeddings/experiment.py qembed
python reports/make_report.py
```

`run.py` runs the whole sequence, with each step in its own subprocess.
Seeds are fixed at 42, and splits are by whole clip (synthetic) or fixed file lists (FLEURS).
Latency is measured at batch size 1 after warm-up, with `torch.cuda.synchronize()` around every timed call,
and reported as median and p95 with n.

`results/ar.*` and `results/en.*` hold the preliminary Piper measurements (3 instructions × 4, `use_tashkeel=False`).
They are preserved unchanged.
