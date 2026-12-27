"""Experiment 4b - SILMA TTS v1 (150M, F5-TTS/DiT + Vocos) on the shared bilingual instruction set.

Runs in a SEPARATE environment (requirements-silma.txt): silma-tts pins numpy<=1.26.4.
Windows deviations from the upstream install (recorded in results):
  * nemo_text_processing needs pynini, which has no Windows wheels. NeMo normalization is replaced by an
    identity stub and number normalization is disabled (normalize_numbers=False). The test texts contain no
    digits/abbreviations, so the input text is unaffected.
  * Weights/vocoder load from .cache/silma (tts/fetch_silma.py) instead of cached_path/hf_hub downloads.
  * model.pt (2.6 GB training checkpoint) is reduced once to model_state_dict -> model_only.safetensors so the
    full checkpoint is never copied into 4 GB of VRAM.
  * silma-tts cuts references over 8.05 s and re-transcribes them with Whisper. The permitted clip is 8.48 s, and the
    cut removes its last words, so the limit is raised to 8.5 s to keep the full clip with its official transcript.
Reference audio: silma-ref-voice-commercial.wav (permitted "solely as a reference voice for SILMA TTS v1").
SILMA is not streaming: time to first audio == total generation time.
Human pronunciation / intelligibility ratings: PENDING.

Usage: <silma-venv>/python tts/silma_experiment.py
"""
import functools, sys, time, types
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import CACHE, MODELS, lat, model_meta, peak_mib, save, seed_all
from prompts import instructions
import numpy as np
import soundfile as sf
import torch

# ---- stub NeMo (identity); only used for number/abbreviation normalization ----
class _IdentityNormalizer:
    def __init__(self, *a, **k): pass
    def normalize(self, text, **k): return text
for name in ['nemo_text_processing', 'nemo_text_processing.text_normalization', 'nemo_text_processing.text_normalization.normalize']:
    sys.modules[name] = types.ModuleType(name)
sys.modules['nemo_text_processing.text_normalization.normalize'].Normalizer = _IdentityNormalizer

D = CACHE / 'silma'
REF = D / 'silma-ref-voice-commercial.wav'
REF_TEXT = 'ويدقق النظر في القرآن الكريم وسائر الكتب السماوية ويتبع مسالك الرسل العظام عليهم الصلاة والسلام.'
NFE = 16          # package default
SEED = 42
REPS = 3

slim = D / 'model_only.safetensors'
if not slim.exists():
    from safetensors.torch import save_file
    ck = torch.load(D / 'model.pt', map_location='cpu', weights_only=True)
    print('checkpoint keys:', list(ck))
    sd = {k: v.contiguous() for k, v in ck['model_state_dict'].items()}
    save_file(sd, slim)
    del ck

import silma_tts.api as api
local = {'hf://silma-ai/silma-tts/model.pt': slim, 'hf://silma-ai/silma-tts/vocab.txt': D / 'vocab.txt'}
api.cached_path = lambda url, cache_dir=None: str(local[url])
api.preprocess_ref_audio_text = functools.partial(api.preprocess_ref_audio_text, max_allowed_ref_duration=8.5)

seed_all()
t0 = time.perf_counter()
tts = api.SilmaTTS(enable_normalizer=False, force_tashkeel=True, vocoder_local_path=str(D / 'vocos'), device='cuda')
torch.cuda.synchronize()
load_s = time.perf_counter() - t0
dtype = str(next(tts.ema_model.parameters()).dtype).replace('torch.', '')
torch.cuda.reset_peak_memory_stats()


def speak(text):
    torch.cuda.synchronize(); t = time.perf_counter()
    wav, sr, _ = tts.infer(ref_file=str(REF), ref_text=REF_TEXT, gen_text=text, seed=SEED, nfe_step=NFE,
                           normalize_numbers=False, force_tashkeel=True, show_info=lambda *a, **k: None)
    torch.cuda.synchronize()
    return np.asarray(wav), sr, (time.perf_counter() - t) * 1000


speak(instructions['en'][0]); speak(instructions['ar'][0])       # warm-up (excluded)
rows = []
out = CACHE / 'tts'; out.mkdir(exist_ok=True)
for lang in ('ar', 'en'):
    totals, secs = [], 0.0
    for rep in range(REPS):
        for i, s in enumerate(instructions[lang]):
            wav, sr, t = speak(s)
            totals.append(t); secs += len(wav) / sr
            if rep == 0: sf.write(out / f'silma_{lang}_instr{i}.wav', wav, sr)
    rows.append(dict(**model_meta('silma'), lang=lang, engine='silma-tts 1.0.5', precision=f'{dtype} (DiT) + vocos', device='cuda',
                     texts=len(instructions[lang]), reps=REPS, **lat(totals), first_audio_median_ms=float(np.median(totals)),
                     first_audio_note='not streaming: equals full generation time', audio_s=round(secs, 2),
                     RTF=sum(totals) / 1000 / secs, nfe_step=NFE, seed=SEED, sample_rate=sr, load_s=round(load_s, 2),
                     reference_audio='silma-ref-voice-commercial.wav (Arabic speaker; English is cross-lingual)',
                     deviations='NeMo normalization stubbed (no pynini on Windows); normalize_numbers=False; reference limit raised from 8.05 s to 8.5 s',
                     pronunciation_rating='PENDING (no listeners)', intelligibility_rating='PENDING (no listeners)'))
    print({k: rows[-1][k] for k in ('lang', 'median_ms', 'p95_ms', 'RTF', 'audio_s')}, flush=True)
for r in rows: r['peak_alloc_MiB'] = peak_mib()
save('tts_silma', rows, dict(experiment='tts', texts=instructions, ref_text=REF_TEXT,
                             note='Matching texts and repetition protocol as tts/experiment.py (Piper), but Piper runs on CPU.'))
