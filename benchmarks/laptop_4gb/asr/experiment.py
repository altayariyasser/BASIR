"""Experiment 3 - speech recognition: Whisper Base, Whisper Small, Qwen3-ASR-0.6B.

Test sets (identical for every model):
  * REAL: FLEURS test subset (CC-BY-4.0), ar_eg and en_us, first 100 sentence ids (asr/fetch_fleurs.py).
    Read speech; Arabic speakers are Egyptian-locale MSA readers - NOT Saudi dialect.
  * SYNTHETIC: BASIR commands spoken by Piper voices (tts/experiment.py writes .cache/tts/piper_*_cmd*.wav).
    TTS audio is clean and machine-generated, so command accuracy here is a smoke test only.
Noise: additive white Gaussian noise at fixed SNRs (seeded). Language is forced (no auto-detect).
Saudi-dialect WER: PENDING - no verified, consented Saudi recordings are available.

Usage: python asr/experiment.py base|small|qasr
"""
import csv, re, sys, time, unicodedata
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import CACHE, MODELS, SEED, lat, model_meta, peak_mib, save, seed_all, timed
import numpy as np
import soundfile as sf
import librosa
import jiwer
import torch
from rapidfuzz import fuzz
from prompts import commands

key = sys.argv[1]
seed_all()
SR = 16000
FLEURS_SNRS = [None, 10]
COMMAND_SNRS = [None, 20, 10, 5]
LANG = dict(ar=('arabic', 'Arabic', 'ar_eg'), en=('english', 'English', 'en_us'))

# ---------------- text normalization ----------------
AR_DIAC = re.compile('[ؐ-ًؚ-ٰٟۖ-ۭـ]')   # harakat, Quranic marks, tatweel


def normalize(text, lang):
    t = unicodedata.normalize('NFKC', text).lower()
    if lang == 'ar':
        t = AR_DIAC.sub('', t)
        t = re.sub('[إأآٱ]', 'ا', t).replace('ى', 'ي').replace('ة', 'ه')
        t = t.translate(str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789'))
    t = re.sub(r"[^\w\s']", ' ', t).replace('_', ' ')
    return re.sub(r'\s+', ' ', t).strip()


def add_noise(x, snr, rng):
    if snr is None: return x
    p = np.mean(x ** 2)
    return (x + rng.normal(0, np.sqrt(p / 10 ** (snr / 10)), x.shape)).astype(np.float32)


def match_command(text, lang):
    """Nearest command by normalized character similarity; below 60 = no command."""
    scores = [fuzz.ratio(normalize(text, lang), normalize(c, lang)) for c in commands[lang]]
    best = int(np.argmax(scores))
    return (best if scores[best] >= 60 else -1), float(scores[best])


# ---------------- model ----------------
folder = MODELS[key][3]
t0 = time.perf_counter()
if key == 'qasr':
    from qwen_asr import Qwen3ASRModel
    PREC = 'bf16'
    asr = Qwen3ASRModel.from_pretrained(str(folder), dtype=torch.bfloat16, device_map='cuda:0', max_inference_batch_size=1, max_new_tokens=256)

    def transcribe(wav, lang):
        return asr.transcribe(audio=(wav, SR), language=LANG[lang][1])[0].text
else:
    from transformers import WhisperForConditionalGeneration, WhisperProcessor
    PREC = 'fp16'
    proc = WhisperProcessor.from_pretrained(folder)
    model = WhisperForConditionalGeneration.from_pretrained(folder, dtype=torch.float16).eval().cuda()

    @torch.inference_mode()
    def transcribe(wav, lang):
        feats = proc(wav, sampling_rate=SR, return_tensors='pt').input_features.to('cuda', torch.float16)
        ids = model.generate(feats, language=LANG[lang][0], task='transcribe', num_beams=1, do_sample=False, max_new_tokens=220)
        return proc.batch_decode(ids, skip_special_tokens=True)[0].strip()
torch.cuda.synchronize()
load_s = time.perf_counter() - t0
torch.cuda.reset_peak_memory_stats()


def load_wav(p):
    x, sr = sf.read(p, dtype='float32')
    if x.ndim > 1: x = x.mean(1)
    return librosa.resample(x, orig_sr=sr, target_sr=SR) if sr != SR else x


# warm-up (excluded): 3 calls per language
for lang in ('ar', 'en'):
    w = np.random.default_rng(0).normal(0, 0.01, SR * 3).astype(np.float32)
    for _ in range(3): transcribe(w, lang)

rows, samples = [], []
for lang in ('ar', 'en'):
    # ---- real read speech: FLEURS ----
    d = CACHE / 'data' / 'fleurs' / LANG[lang][2]
    items = list(csv.DictReader((d / 'subset.tsv').open(encoding='utf8'), delimiter='\t'))
    audio = [load_wav(d / 'wav' / it['file']) for it in items]
    for snr in FLEURS_SNRS:
        rng = np.random.default_rng(SEED)
        refs, hyps, times, secs = [], [], [], 0.0
        for it, wav in zip(items, audio):
            x = add_noise(wav, snr, rng)
            text, t = timed(transcribe, x, lang)
            refs.append(normalize(it['raw'], lang)); hyps.append(normalize(text, lang)); times.append(t); secs += len(x) / SR
            if len(samples) < 400: samples.append(dict(set='fleurs', lang=lang, snr=snr, file=it['file'], hyp=text))
        rows.append(dict(**model_meta(key), set='FLEURS test (real read speech)', lang=lang, snr_db=snr if snr else 'clean',
                         utterances=len(items), audio_s=round(secs, 1), WER=jiwer.wer(refs, hyps), CER=jiwer.cer(refs, hyps),
                         command_accuracy=None, **lat(times), RTF=sum(times) / 1000 / secs, precision=PREC, device='cuda'))
        print({k: rows[-1][k] for k in ('lang', 'snr_db', 'WER', 'CER', 'RTF', 'median_ms')}, flush=True)
    # ---- synthetic commands (Piper TTS) ----
    cmd_files = sorted((CACHE / 'tts').glob(f'piper_{lang}_cmd*.wav'))
    if not cmd_files:
        print('no synthetic command audio; run tts/experiment.py first', flush=True); continue
    cmd_audio = [(int(re.search(r'cmd(\d+)', p.stem).group(1)), load_wav(p)) for p in cmd_files]
    for snr in COMMAND_SNRS:
        rng = np.random.default_rng(SEED)
        refs, hyps, times, secs, hits = [], [], [], 0.0, 0
        for rep in range(3):        # 3 noise draws per command
            for i, wav in cmd_audio:
                x = add_noise(wav, snr, rng)
                text, t = timed(transcribe, x, lang)
                refs.append(normalize(commands[lang][i], lang)); hyps.append(normalize(text, lang))
                times.append(t); secs += len(x) / SR; hits += match_command(text, lang)[0] == i
                if rep == 0: samples.append(dict(set='commands_tts', lang=lang, snr=snr, file=f'cmd{i}', ref=commands[lang][i], hyp=text))
        rows.append(dict(**model_meta(key), set='BASIR commands (SYNTHETIC Piper TTS)', lang=lang, snr_db=snr if snr else 'clean',
                         utterances=len(refs), audio_s=round(secs, 1), WER=jiwer.wer(refs, hyps), CER=jiwer.cer(refs, hyps),
                         command_accuracy=hits / len(refs), **lat(times), RTF=sum(times) / 1000 / secs, precision=PREC, device='cuda'))
        print({k: rows[-1][k] for k in ('lang', 'set', 'snr_db', 'WER', 'command_accuracy', 'RTF')}, flush=True)

for r in rows: r.update(peak_alloc_MiB=peak_mib(), load_s=round(load_s, 2), batch=1, decoding='greedy, forced language')
rows.append(dict(**model_meta(key), set='Saudi dialect (verified recordings)', lang='ar', WER='PENDING', note='no verified Saudi recordings available'))
save(f'asr_{key}', rows, dict(
    experiment='asr', sample_rate=SR, seed=SEED,
    fleurs=dict(repo='google/fleurs', revision='70bb2e84b976b7e960aa89f1c648e09c59f894dd', license='CC-BY-4.0',
                subset='first 100 unique sentence ids of test.tsv sorted by file name', reference='raw transcription, then normalize()'),
    noise='additive white Gaussian noise scaled to target SNR over the whole utterance, numpy default_rng(42)',
    normalization='NFKC, lowercase, strip punctuation (keep apostrophes), collapse spaces; Arabic: remove diacritics/tatweel, '
                  'unify alef forms to ا, ى->ي, ة->ه, Arabic-Indic digits -> ASCII. Numbers are not verbalized.',
    command_matching='rapidfuzz ratio of normalized transcript vs each command in the same language; best >= 60 counts, else no command',
    commands=commands))
(CACHE / 'asr_samples').mkdir(exist_ok=True)
import json
(CACHE / 'asr_samples' / f'{key}.json').write_text(json.dumps(samples, ensure_ascii=False, indent=1), 'utf8')
