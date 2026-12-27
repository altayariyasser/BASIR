"""Time each startup phase (imports, CUDA init, weight read, model build, first and warm inference).
Usage: python diagnostics/startup.py   (from benchmarks/laptop_4gb)"""
import time, json, os, sys
t0 = time.perf_counter(); phases = {}
def mark(name):
    global t0
    now = time.perf_counter(); phases[name] = round((now - t0) * 1000, 1); t0 = now
import numpy; mark('import_numpy')
import torch; mark('import_torch')
torch.zeros(1, device='cuda'); torch.cuda.synchronize(); mark('cuda_context')
import transformers; mark('import_transformers')
import timm; mark('import_timm')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import CACHE
p = CACHE / 'small' / 'model.safetensors'
with open(p, 'rb') as f:
    while f.read(1 << 24): pass
mark('read_whisper_small_967MB_cold_or_os_cached')
from transformers import WhisperForConditionalGeneration
m = WhisperForConditionalGeneration.from_pretrained(CACHE / 'small', dtype=torch.float16); mark('build_whisper_small_cpu')
m.cuda(); torch.cuda.synchronize(); mark('to_cuda')
x = torch.zeros(1, 80, 3000, dtype=torch.float16, device='cuda')
with torch.inference_mode():
    m.generate(x, max_new_tokens=5); torch.cuda.synchronize(); mark('first_generate')
    m.generate(x, max_new_tokens=5); torch.cuda.synchronize(); mark('second_generate')
print(json.dumps(dict(phases_ms=phases, torch_threads=torch.get_num_threads(), cudnn_benchmark=torch.backends.cudnn.benchmark), indent=1))
from common import save
save('startup', [dict(phase=k, ms=v) for k, v in phases.items()],
     dict(experiment='diagnostics', model='openai/whisper-small', torch_threads=torch.get_num_threads(),
          note='fresh process; first-ever run in a new venv was ~10 s slower in imports (pyc compile / AV scan)'))
