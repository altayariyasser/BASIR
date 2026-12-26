"""Companion models for the combined test. Runs in the existing speech environment and talks JSON lines over stdin/stdout.
Usage: companions.py CACHE_DIR GPU|CPU   (device of speech recognition; the vision encoder is always on the GPU)"""
import json, sys, threading, time, wave, io
from pathlib import Path
real = sys.stdout; sys.stdout = sys.stderr
C = Path(sys.argv[1]); asr_dev = 'cuda:0' if sys.argv[2] == 'GPU' else 'cpu'
import numpy as np, torch, soundfile as sf, librosa
from transformers import AutoModel, AutoTokenizer
from qwen_asr import Qwen3ASRModel
from piper import PiperVoice
torch.set_num_threads(4); t = time.perf_counter(); gpu = lambda: torch.cuda.memory_allocated() // 2**20; mem = {}
dino = AutoModel.from_pretrained(C / 'dino', dtype=torch.float16).eval().cuda(); mem['vision'] = gpu()
asr = Qwen3ASRModel.from_pretrained(str(C / 'qasr'), dtype=torch.bfloat16, device_map=asr_dev, max_inference_batch_size=1, max_new_tokens=128); mem['speech_recognition'] = gpu() - mem['vision']
tok = AutoTokenizer.from_pretrained(C / 'e5'); e5 = AutoModel.from_pretrained(C / 'e5').eval()
voices = {l: PiperVoice.load(str(next((C / l).glob('*.onnx')))) for l in ('ar', 'en')}
def tts(text, l, first_only=False):
    out = []
    for ch in voices[l].synthesize(text):
        out.append(np.frombuffer(ch.audio_int16_bytes, np.int16)); sr = ch.sample_rate
        if first_only: break
    return np.concatenate(out), sr
def vision():
    with torch.inference_mode(): dino(pixel_values=torch.zeros(1, 3, 224, 224, dtype=torch.float16, device='cuda')).last_hidden_state.sum().item()
def embed(q):
    with torch.inference_mode(): return e5(**tok('query: ' + q, return_tensors='pt', truncation=True)).last_hidden_state.mean(1)
frames = []; busy = threading.Event(); end = threading.Event()
def camera():
    while not end.is_set():
        if busy.is_set():
            a = time.perf_counter(); vision(); d = time.perf_counter() - a; frames.append(d * 1000); time.sleep(max(0, .2 - d))
        else: time.sleep(.02)
vision(); embed('warm up'); [tts('مرحبا', 'ar'), tts('hello', 'en')]
threading.Thread(target=camera, daemon=True).start()
def reply(**k): real.write(json.dumps(k) + '\n'); real.flush()
reply(ready=True, load_s=time.perf_counter() - t, weights_mib=mem)
for line in sys.stdin:
    m = json.loads(line); a = time.perf_counter()
    if m['op'] == 'make': x, sr = tts(m['text'], m['lang']); sf.write(m['path'], x, sr); reply(ok=True)
    elif m['op'] == 'asr':
        x, sr = sf.read(m['path'], dtype='float32'); x = librosa.resample(x, orig_sr=sr, target_sr=16000) if sr != 16000 else x; a = time.perf_counter()
        r = asr.transcribe(audio=(x, 16000), language=dict(ar='Arabic', en='English')[m['lang']])[0].text; b = time.perf_counter(); embed(r); reply(text=r, asr_ms=(b - a) * 1000, embed_ms=(time.perf_counter() - b) * 1000)
    elif m['op'] == 'tts': tts(m['text'], m['lang'], True); reply(tts_ms=(time.perf_counter() - a) * 1000)
    elif m['op'] == 'camera': (busy.set if m['on'] else busy.clear)(); n = list(frames); frames.clear(); reply(frames=len(n), frame_ms_median=float(np.median(n)) if n else None, frame_ms_p95=float(np.percentile(n, 95)) if n else None)
end.set()
