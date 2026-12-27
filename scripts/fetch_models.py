"""Downloads the pinned speech models into models/ and checks their SHA-256. Files that are already correct are kept."""
import hashlib, sys, urllib.request
from pathlib import Path
M = Path(__file__).resolve().parents[1] / 'models'
W = 'https://huggingface.co/Systran/faster-whisper-small/resolve/536b0662742c02347bc0e980a01041f333bce120/'                 # MIT
P = 'https://huggingface.co/rhasspy/piper-voices/resolve/6f75de497640247e030d7607ac2a5fe335b6f8e9/'                      # ar: ClArTTS, CC BY 4.0. en: LJSpeech, public domain
AR, EN = 'ar/ar_JO/clartts/medium/ar_JO-clartts-medium.onnx', 'en/en_US/ljspeech/medium/en_US-ljspeech-medium.onnx'
FILES = {
    'faster-whisper-small/config.json': (W + 'config.json', 'b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828'),
    'faster-whisper-small/model.bin': (W + 'model.bin', '3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671'),
    'faster-whisper-small/tokenizer.json': (W + 'tokenizer.json', 'fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab'),
    'faster-whisper-small/vocabulary.txt': (W + 'vocabulary.txt', '34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913'),
    'piper/ar_JO-clartts-medium.onnx': (P + AR, '51b34b7b88800a6c76ec6e7ea9a6f968b7c8a76803ca7cf4410b0fc801bc8a09'),
    'piper/ar_JO-clartts-medium.onnx.json': (P + AR + '.json', '45a33261eefcb92547bda8a2dd3b3071dc3be1b55a9bdaed266a0dd2deb189bd'),
    'piper/en_US-ljspeech-medium.onnx': (P + EN, '6f52a751e2349abe7a76735eb09dc1875298c77ea2342ffd2fef79ff81b87f22'),
    'piper/en_US-ljspeech-medium.onnx.json': (P + EN + '.json', '141d612cc0a95ed7efc1ca936b845c2364967f2e9217c5dbfcf69fc4d6c65860'),
}


def sha(f):
    h = hashlib.sha256()
    with f.open('rb') as x:
        while b := x.read(1 << 20): h.update(b)
    return h.hexdigest()


for name, (url, want) in FILES.items():
    f = M / name
    if f.exists() and sha(f) == want: print('ok        ', name); continue
    print('download  ', name, flush=True); f.parent.mkdir(parents=True, exist_ok=True); t = f.with_suffix(f.suffix + '.part')
    with urllib.request.urlopen(url, timeout=60) as r, t.open('wb') as o:
        while b := r.read(1 << 20): o.write(b)
    if sha(t) != want: t.unlink(); sys.exit(f'checksum mismatch: {name}')
    t.replace(f)
