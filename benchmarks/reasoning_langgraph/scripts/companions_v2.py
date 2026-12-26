"""Companion models without speech synthesis: DINOv2 Small on a continuous camera loop, speech recognition, and manual search. JSON lines over stdin/stdout.
Usage: companions_v2.py CACHE_DIR ASR(qasr|qasr17|whisper) ASR_DEVICE(GPU|CPU) TARGET_FPS MANUAL_JSON"""
import glob, json, sys, threading, time
from pathlib import Path
real = sys.stdout; sys.stdout = sys.stderr; C = Path(sys.argv[1]); kind, dev, FPS = sys.argv[2], 'cuda:0' if sys.argv[3] == 'GPU' else 'cpu', float(sys.argv[4]); DOC = json.loads(Path(sys.argv[5]).read_text('utf8')); t0 = time.perf_counter()
import numpy as np, torch, soundfile as sf, librosa
from transformers import AutoModel, AutoTokenizer
torch.set_num_threads(6 if dev == 'cpu' else 3); gpu = lambda: torch.cuda.memory_allocated() // 2**20; mem = {}
dino = AutoModel.from_pretrained(C / 'dino', dtype=torch.float16).eval().cuda(); head = torch.nn.Linear(384, 6).half().cuda(); mem['vision'] = gpu(); hub = Path.home() / '.cache/huggingface/hub'; snap = lambda n: glob.glob(str(hub / n / 'snapshots/*'))[0]
if kind.startswith('qasr'):
    from qwen_asr import Qwen3ASRModel
    asr = Qwen3ASRModel.from_pretrained(str(C / 'qasr') if kind == 'qasr' else snap('models--Qwen--Qwen3-ASR-1.7B'), dtype=torch.bfloat16 if dev != 'cpu' else torch.float32, device_map=dev, max_inference_batch_size=1, max_new_tokens=96); hear = lambda x, l: asr.transcribe(audio=(x, 16000), language=dict(ar='Arabic', en='English')[l])[0].text
else:
    from transformers import pipeline
    asr = pipeline('automatic-speech-recognition', snap('models--openai--whisper-large-v3-turbo'), torch_dtype=torch.float16 if dev != 'cpu' else torch.float32, device=dev); hear = lambda x, l: asr(dict(raw=x, sampling_rate=16000), generate_kwargs=dict(language=dict(ar='arabic', en='english')[l], task='transcribe'))['text'].strip()
mem['speech_recognition'] = gpu() - mem['vision']; tok = AutoTokenizer.from_pretrained(C / 'e5'); e5 = AutoModel.from_pretrained(C / 'e5').eval()
def embed(xs):
    with torch.inference_mode(): b = tok(xs, return_tensors='pt', truncation=True, padding=True); h = e5(**b).last_hidden_state; k = b['attention_mask'][..., None]; return torch.nn.functional.normalize((h * k).sum(1) / k.sum(1), dim=1)
index = embed(['passage: ' + d['text'] for d in DOC]); rng = torch.Generator('cuda').manual_seed(0); clip = torch.randn(32, 3, 224, 224, dtype=torch.float16, device='cuda', generator=rng)  # synthetic frames
def see(i):
    with torch.inference_mode(): return head(dino(pixel_values=clip[i % 32][None]).last_hidden_state[:, 0]).argmax().item()
rows = []; on = threading.Event()
def camera():
    i = 0; due = time.perf_counter()
    while True:
        if not on.is_set(): time.sleep(.01); due = time.perf_counter(); continue
        a = time.perf_counter(); see(i); i += 1; b = time.perf_counter(); rows.append((b, (b - a) * 1000)); due = max(due + 1 / FPS, b - 1 / FPS); time.sleep(max(0, due - b))
see(0); hear(np.zeros(16000, np.float32), 'ar'); threading.Thread(target=camera, daemon=True).start()
def reply(**k): real.write(json.dumps(k, ensure_ascii=False) + '\n'); real.flush()
reply(ready=True, load_s=time.perf_counter() - t0, weights_mib=mem)
for l in sys.stdin:
    q = json.loads(l)
    try:
        if q['op'] == 'asr':
            x, sr = sf.read(q['path'], dtype='float32'); x = librosa.resample(x, orig_sr=sr, target_sr=16000) if sr != 16000 else x; a = time.perf_counter(); s = hear(x, q['lang']); reply(text=s, ms=(time.perf_counter() - a) * 1000, audio_ms=len(x) / 16)
        elif q['op'] == 'search': a = time.perf_counter(); s = (embed(['query: ' + q['text']]) @ index.T)[0]; k = s.topk(q.get('k', 3)).indices.tolist(); reply(hits=[DOC[i] for i in k], ms=(time.perf_counter() - a) * 1000)
        elif q['op'] == 'camera':
            (on.set if q['on'] else on.clear)(); r = list(rows); rows.clear(); d = [x[1] for x in r]; reply(frames=len(r), fps=(len(r) - 1) / (r[-1][0] - r[0][0]) if len(r) > 1 else None, frame_ms_median=float(np.median(d)) if d else None, frame_ms_p95=float(np.percentile(d, 95)) if d else None, worst_gap_ms=max((b[0] - a[0]) * 1000 for a, b in zip(r, r[1:])) if len(r) > 1 else None)
        elif q['op'] == 'mem': reply(allocated=gpu(), reserved=torch.cuda.memory_reserved() // 2**20)
    except Exception as e: reply(error=repr(e)[:200])
