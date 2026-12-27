"""Settings from environment variables (see .env.example). Nothing secret has a default value."""
import os, secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_env = ROOT / '.env'
if _env.exists():
    for line in _env.read_text('utf8').splitlines():
        k, sep, v = line.partition('=')
        if sep and not k.strip().startswith('#'): os.environ.setdefault(k.strip(), v.strip())


def flag(name, default='0'): return os.environ.get(name, default).lower() in ('1', 'true', 'yes')


HOST = os.environ.get('BASIR_HOST', '127.0.0.1')
PORT = int(os.environ.get('BASIR_PORT', '8420'))
DATA = Path(os.environ.get('BASIR_DATA') or ROOT / 'basir-data')
MODELS = Path(os.environ.get('BASIR_MODELS') or ROOT / 'models')
AUDIO = Path(os.environ.get('BASIR_AUDIO') or MODELS / 'audio')        # prepared sentences, no personal data
PIN = os.environ.get('BASIR_SUPERVISOR_PIN') or ''
PIN_GENERATED = not PIN
PIN = PIN or f'{secrets.randbelow(10**6):06d}'
ASR = os.environ.get('BASIR_ASR', 'faster-whisper-small')            # folder in MODELS, or "off"
ASR_DEVICE = os.environ.get('BASIR_ASR_DEVICE', 'auto')          # auto | cuda | cpu
CUDA_DIR = os.environ.get('BASIR_CUDA_DIR', '')                      # folder with cublas64_12.dll and cudnn64_9.dll, if not installed by requirements-gpu.txt
ASR_TIMEOUT = float(os.environ.get('BASIR_ASR_TIMEOUT', '10'))
OLLAMA = os.environ.get('BASIR_OLLAMA_URL', 'http://127.0.0.1:11434')
LLM = os.environ.get('BASIR_LLM', '')                                # Ollama model for free questions, empty = off
LLM_TIMEOUT = float(os.environ.get('BASIR_LLM_TIMEOUT', '8'))
REVIEWER = os.environ.get('BASIR_REVIEWER', '')                      # Ollama vision model for the second opinion, empty = off
KEEP_IMAGES = flag('BASIR_KEEP_IMAGES')                              # evidence pictures, only if the trainee also agrees
RETENTION_DAYS = int(os.environ.get('BASIR_RETENTION_DAYS', '30'))
