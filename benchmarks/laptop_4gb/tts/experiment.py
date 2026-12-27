"""Experiment 4a - Piper TTS (ONNX Runtime, CPU) on the shared bilingual instruction set.

Measures total generation time, time to first playable chunk (Piper streams per sentence),
and real-time factor (processing s / audio s). Also writes the synthetic command audio used by
asr/experiment.py to .cache/tts/. Human pronunciation / intelligibility ratings: PENDING.

Usage: python tts/experiment.py ar|en
The preliminary run (3 instructions x 4 reps) is preserved unchanged in results/ar.*, results/en.*.
"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import CACHE, MODELS, lat, model_meta, save, seed_all
import numpy as np
import soundfile as sf
import onnxruntime as ort
from piper import PiperVoice, SynthesisConfig
from prompts import commands, instructions

key = sys.argv[1]
seed_all(); ort.set_seed(42)
REPS = 5
t0 = time.perf_counter()
voice = PiperVoice.load(next(MODELS[key][3].glob('*.onnx')))
load_s = time.perf_counter() - t0
cfg = SynthesisConfig(noise_scale=0, noise_w_scale=0)    # deterministic output
sr = voice.config.sample_rate


def speak(text):
    start = time.perf_counter()
    stream = voice.synthesize(text, syn_config=cfg)
    first = next(stream)
    onset = (time.perf_counter() - start) * 1000
    audio = np.concatenate([c.audio_float_array for c in [first, *stream]])
    return audio, onset, (time.perf_counter() - start) * 1000


for s in instructions[key][:2]: speak(s)     # warm-up (excluded)
totals, firsts, secs = [], [], 0.0
for _ in range(REPS):
    for s in instructions[key]:
        a, f, t = speak(s)
        totals.append(t); firsts.append(f); secs += len(a) / sr
row = dict(**model_meta(key), engine='piper-tts', precision='fp32 ONNX', device='CPU (onnxruntime CPUExecutionProvider)',
           texts=len(instructions[key]), reps=REPS, **lat(totals), **lat(firsts, 'first_audio_'), audio_s=round(secs, 2),
           RTF=sum(totals) / 1000 / secs, use_tashkeel=getattr(voice, 'use_tashkeel', None), load_s=round(load_s, 2), sample_rate=sr,
           pronunciation_rating='PENDING (no listeners)', intelligibility_rating='PENDING (no listeners)')
print(row)
out = CACHE / 'tts'; out.mkdir(exist_ok=True)
for i, s in enumerate(instructions[key]): sf.write(out / f'piper_{key}_instr{i}.wav', speak(s)[0], sr)
for i, s in enumerate(commands[key]): sf.write(out / f'piper_{key}_cmd{i}.wav', speak(s)[0], sr)
save(f'tts_piper_{key}', [row], dict(experiment='tts', texts=instructions[key], synthesis='noise_scale=0, noise_w_scale=0',
                                     first_audio='time until the first sentence chunk is returned by the streaming generator'))
