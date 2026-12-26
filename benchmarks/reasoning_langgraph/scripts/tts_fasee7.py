"""Selected voice, Fasee7 Najdi (VoxCPM2 plus a Najdi LoRA), voice A. JSON lines over stdin/stdout. Runs in the speech environment.
Usage: tts_fasee7.py CACHE_DIR STEPS KV_LENGTH [compile]"""
import json, sys, time
from pathlib import Path
real = sys.stdout; sys.stdout = sys.stderr; C = Path(sys.argv[1]); STEPS = int(sys.argv[2]); KV = int(sys.argv[3]); t0 = time.perf_counter()
import numpy as np, soundfile as sf, torch
from voxcpm import VoxCPM
from voxcpm.model.voxcpm2 import LoRAConfig, VoxCPM2Model
if KV:  # shorter key/value cache: replies are a few seconds long
    o = VoxCPM2Model.__init__
    def init(s, config, *a, **k): config.max_length = KV; o(s, config, *a, **k)
    VoxCPM2Model.__init__ = init
c = json.loads((C / 'fasee7/lora_config.json').read_text('utf8'))['lora_config']; F = getattr(LoRAConfig, 'model_fields', None) or LoRAConfig.__dataclass_fields__
torch.manual_seed(7); m = VoxCPM.from_pretrained(str(C / 'voxcpm2'), load_denoiser=False, optimize='compile' in sys.argv, device='cuda', lora_config=LoRAConfig(**{k: v for k, v in c.items() if k in F}), lora_weights_path=str(C / 'fasee7')); sr = m.tts_model.sample_rate
REF = str(C / 'voxcpm2/ref_najdi_own.wav'); RT = 'هلا والله! شف، لا تشيل هم، الموضوع بسيط مرة. نمشيها سوا خطوة خطوة، وإذا غلطت عادي، نعدلها.'
def speak(text, path=None):
    torch.manual_seed(7); t = time.perf_counter(); first = None; out = []; stamps = []
    for w in m.generate_streaming(text=text, prompt_wav_path=REF, prompt_text=RT, reference_wav_path=REF, inference_timesteps=STEPS):
        now = (time.perf_counter() - t) * 1000; first = first or now; out.append(np.asarray(w).reshape(-1)); stamps.append((now, len(out[-1]) / sr * 1000))
    a = np.concatenate(out); total = (time.perf_counter() - t) * 1000; played = 0; start = 0
    for now, d in stamps: start = max(start, now - played); played += d  # earliest start that never runs dry
    if path: sf.write(path, a, sr)
    return dict(first_chunk_ms=first, gapless_start_ms=start, total_ms=total, audio_ms=len(a) / sr * 1000, rtf=total / (len(a) / sr * 1000), peak_mib=torch.cuda.max_memory_allocated() // 2**20, reserved_mib=torch.cuda.memory_reserved() // 2**20)
def reply(**k): real.write(json.dumps(k) + '\n'); real.flush()
speak('هلا، نبدأ؟'); reply(ready=True, load_s=time.perf_counter() - t0, sample_rate=sr, allocated_mib=torch.cuda.memory_allocated() // 2**20)
for l in sys.stdin:
    q = json.loads(l)
    try: reply(**speak(q['text'], q.get('path')))
    except Exception as e: reply(error=repr(e)[:200])
