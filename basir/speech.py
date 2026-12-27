"""Local speech: Piper voices on the processor (cached per sentence) and Whisper through CTranslate2."""
import hashlib, io, os, threading, time, wave
from pathlib import Path
import numpy as np
from . import config

VOICES = {'ar': 'ar_JO-clartts-medium', 'en': 'en_US-ljspeech-medium'}


class Voice:
    def __init__(self):
        self.voices, self.lock, self.error = {}, threading.Lock(), ''

    def available(self): return {l: (config.MODELS / 'piper' / f'{n}.onnx').exists() for l, n in VOICES.items()}

    def wav(self, text, lang):
        """WAV bytes for a sentence. Raises if the voice is missing; the browser then falls back to text."""
        f = config.AUDIO / f"{lang}-{hashlib.sha256((VOICES[lang] + text).encode()).hexdigest()[:20]}.wav"
        if f.exists(): return f.read_bytes()
        with self.lock:
            if lang not in self.voices:
                from piper import PiperVoice
                self.voices[lang] = PiperVoice.load(config.MODELS / 'piper' / f'{VOICES[lang]}.onnx')
            b = io.BytesIO()
            with wave.open(b, 'wb') as w: self.voices[lang].synthesize_wav(text, w)
        f.parent.mkdir(parents=True, exist_ok=True)
        t = f.with_suffix(f'.{threading.get_ident()}.tmp'); t.write_bytes(b.getvalue()); t.replace(f)
        return b.getvalue()


def cuda_libraries():
    """Lets CTranslate2 find the CUDA libraries that pip packages or an existing PyTorch installation bring along."""
    import site
    dirs = [Path(config.CUDA_DIR)] if config.CUDA_DIR else [d for s in site.getsitepackages() for d in Path(s).glob('nvidia/*/bin')]
    for d in dirs:
        if d.is_dir() and hasattr(os, 'add_dll_directory'): os.add_dll_directory(str(d)); os.environ['PATH'] = f"{d};{os.environ['PATH']}"


class Recognizer:
    def __init__(self):
        self.model, self.lock, self.state = None, threading.Lock(), 'off' if config.ASR == 'off' else 'not loaded'

    def load(self):
        if self.model or config.ASR == 'off': return self.model
        path = config.MODELS / config.ASR
        if not (path / 'model.bin').exists():
            self.state = 'model missing'
            return None
        cuda_libraries()
        for device in ('cuda', 'cpu') if config.ASR_DEVICE == 'auto' else (config.ASR_DEVICE,):
            try:
                from faster_whisper import WhisperModel
                m = WhisperModel(str(path), device=device, compute_type='int8' if device == 'cpu' else 'int8_float16', cpu_threads=4, local_files_only=True)
                t = time.perf_counter(); noise = np.random.default_rng(0).normal(0, .1, 16000).astype(np.float32)
                for _ in range(2): t = time.perf_counter(); list(m.transcribe(noise, language='en', beam_size=1, max_new_tokens=4, temperature=0.)[0])      # the first call is slow; also proves that the libraries work
                self.model, self.state = m, f'ready on {device}, about {time.perf_counter() - t:.1f} s per command'
                return m
            except Exception as e: self.state = f'failed on {device}: {type(e).__name__}'
        return None

    HINT = {'ar': 'خلصت. أعد التعليمات. ساعدني. تأكد منها. وش الخطوة اللي بعدها. وش الغلط. نادِ المشرف. توقف. انتظر. كمّل.', 'en': 'Done. Repeat. Help. Check it. What is the next step. Supervisor. Pause. Continue.'}

    def transcribe(self, pcm, lang):
        """pcm: 16 kHz mono float32. Returns (text, milliseconds). Silence and non-speech give an empty text."""
        t = time.perf_counter()
        with self.lock:
            if not self.load(): raise RuntimeError(self.state)
            seg, _ = self.model.transcribe(pcm, language=lang, beam_size=1, temperature=0., condition_on_previous_text=False, vad_filter=True, vad_parameters=dict(threshold=.35, min_speech_duration_ms=80, speech_pad_ms=400), initial_prompt=self.HINT[lang], without_timestamps=True, max_new_tokens=48)
            text = ' '.join(s.text for s in seg if s.no_speech_prob < .7 and s.avg_logprob > -1.2).strip()
        return text, (time.perf_counter() - t) * 1000


def read_wav(b, max_s=8):
    with wave.open(io.BytesIO(b)) as w:
        if w.getframerate() != 16000 or w.getnchannels() != 1 or w.getsampwidth() != 2: raise ValueError('expected 16 kHz mono 16-bit WAV')
        if w.getnframes() > max_s * 16000: raise ValueError('recording too long')
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
