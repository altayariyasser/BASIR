"""Shared helpers for the BASIR 4 GB laptop benchmarks.

Every experiment script runs ONE model per process so GPU memory is fully
released between runs (process exit), and records results through `save()`.
"""
import csv, gc, json, os, platform, random, subprocess, sys, time
from pathlib import Path

os.environ.setdefault('HF_HUB_OFFLINE', '1')          # local inference only
os.environ.setdefault('TRANSFORMERS_OFFLINE', '1')
os.environ.setdefault('TOKENIZERS_PARALLELISM', 'false')

import numpy as np

HERE = Path(__file__).resolve().parent
CACHE = (HERE / '..' / '..' / '.cache').resolve()        # git-ignored weights / raw data
# BASIR_RESULTS_DIR keeps other machines' runs separate, e.g. results_desktop_4070
RESULTS = HERE / os.environ.get('BASIR_RESULTS_DIR', 'results')
REPORTS = HERE / 'reports'
SEED = 42

# key: (repo id, pinned revision, license, local folder)
MODELS = {
    'dino':   ('facebook/dinov2-small', 'ed25f3a31f01632728cabb09d1542f84ab7b0056', 'Apache-2.0', CACHE / 'dino'),
    'mobile': ('timm/mobilenetv3_large_100.ra_in1k', '96f46a1c52932f27492dff66c72378eb99b443a7', 'Apache-2.0', CACHE / 'mobile'),
    'eff':    ('timm/efficientnet_b0.ra_in1k', '1b5383e5f79cc0f7fc067e372f8f26a5fa73f26a', 'Apache-2.0', CACHE / 'eff'),
    'base':   ('openai/whisper-base', 'e37978b90ca9030d5170a5c07aadb050351a65bb', 'Apache-2.0', CACHE / 'base'),
    'small':  ('openai/whisper-small', '973afd24965f72e36ca33b3055d56a652f456b4d', 'Apache-2.0', CACHE / 'small'),
    'qasr':   ('Qwen/Qwen3-ASR-0.6B', '5eb144179a02acc5e5ba31e748d22b0cf3e303b0', 'Apache-2.0', CACHE / 'qasr'),
    'qembed': ('Qwen/Qwen3-Embedding-0.6B', '97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3', 'Apache-2.0', CACHE / 'qembed'),
    'mini':   ('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2', 'e8f8c211226b894fcb81acc59f3b34ba3efd5f42', 'Apache-2.0', CACHE / 'mini'),
    'e5':     ('intfloat/multilingual-e5-small', '614241f622f53c4eeff9890bdc4f31cfecc418b3', 'MIT',
               CACHE / 'e5' if (CACHE / 'e5' / 'model.safetensors').exists() else
               Path.home() / '.cache/huggingface/hub/models--intfloat--multilingual-e5-small/snapshots/614241f622f53c4eeff9890bdc4f31cfecc418b3'),
    'ar':     ('rhasspy/piper-voices ar_JO-clartts-medium', '6f75de497640247e030d7607ac2a5fe335b6f8e9', 'voice trained on ClArTTS (CC-BY-4.0, attribution required)', CACHE / 'ar'),
    'en':     ('rhasspy/piper-voices en_US-ljspeech-medium', '6f75de497640247e030d7607ac2a5fe335b6f8e9', 'voice trained on LJSpeech (public domain)', CACHE / 'en'),
    'silma':  ('silma-ai/silma-tts', '226dd7a65cadf51f9a6dbe3953fc89003b3844d5', 'Apache-2.0 weights / MIT code', CACHE / 'silma'),
}


def seed_all(seed=SEED):
    random.seed(seed); np.random.seed(seed)
    try:
        import torch
        torch.manual_seed(seed); torch.cuda.manual_seed_all(seed)
    except ImportError:
        pass


def cuda_sync():
    import torch
    if torch.cuda.is_available():
        torch.cuda.synchronize()


def timed(fn, *args, cuda=True, **kw):
    """Run fn, return (output, milliseconds). Synchronizes the GPU before and after."""
    if cuda: cuda_sync()
    t = time.perf_counter()
    out = fn(*args, **kw)
    if cuda: cuda_sync()
    return out, (time.perf_counter() - t) * 1000


def lat(times, prefix=''):
    t = np.asarray(times, dtype=float)
    return {f'{prefix}n': int(t.size), f'{prefix}median_ms': float(np.median(t)), f'{prefix}p95_ms': float(np.percentile(t, 95))}


def peak_mib():
    import torch
    return float(torch.cuda.max_memory_allocated() / 2**20) if torch.cuda.is_available() else None


def free_gpu():
    gc.collect()
    try:
        import torch
        torch.cuda.empty_cache()
    except ImportError:
        pass


def _git_commit():
    try:
        return subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=HERE, text=True).strip()
    except Exception:
        return None


def env_info():
    info = dict(python=platform.python_version(), platform=platform.platform(), numpy=np.__version__, git_commit=_git_commit(),
                timestamp=time.strftime('%Y-%m-%dT%H:%M:%S'))
    for mod in ('torch', 'transformers', 'timm', 'sklearn', 'onnxruntime', 'qwen_asr', 'piper', 'jiwer'):
        try:
            info[mod] = __import__(mod).__version__
        except Exception:
            pass
    try:
        import torch
        if torch.cuda.is_available():
            info.update(cuda=torch.version.cuda, gpu=torch.cuda.get_device_name(0),
                        vram_total_mib=torch.cuda.get_device_properties(0).total_memory // 2**20)
            info['driver'] = subprocess.check_output(['nvidia-smi', '--query-gpu=driver_version', '--format=csv,noheader'], text=True).strip()
    except Exception:
        pass
    return info


def model_meta(key):
    repo, rev, lic, path = MODELS[key]
    return dict(model_key=key, model_id=repo, revision=rev, license=lic)


def save(name, rows, meta):
    """Write results/<name>.json (meta + rows) and results/<name>.csv (rows)."""
    RESULTS.mkdir(exist_ok=True)
    meta = dict(meta, env=env_info())
    (RESULTS / f'{name}.json').write_text(json.dumps(dict(meta=meta, rows=rows), indent=2, ensure_ascii=False, allow_nan=False), 'utf8')
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with (RESULTS / f'{name}.csv').open('w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader(); w.writerows(rows)
    print(f'saved results/{name}.json and .csv ({len(rows)} rows)', flush=True)


def log_failure(name, key, err):
    """Record a failed experiment instead of silently dropping it."""
    RESULTS.mkdir(exist_ok=True)
    p = RESULTS / 'failures.json'
    data = json.loads(p.read_text('utf8')) if p.exists() else []
    data = [d for d in data if not (d['experiment'] == name and d['model_key'] == key)]
    data.append(dict(experiment=name, model_key=key, error=str(err)[:2000], timestamp=time.strftime('%Y-%m-%dT%H:%M:%S')))
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False), 'utf8')
