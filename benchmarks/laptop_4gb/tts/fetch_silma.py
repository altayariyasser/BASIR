"""Fetch SILMA TTS v1 weights, the Vocos vocoder and the permitted reference voice at pinned revisions.
Resumes partial downloads and verifies SHA-256 of LFS files. Output: .cache/silma (git-ignored).

Licenses: silma-ai/silma-tts weights Apache-2.0 (code MIT); charactr/vocos-mel-24khz MIT;
silma-ref-voice-commercial.wav: "may use ... solely as a reference voice for SILMA TTS v1" (SILMA README).
The default ar.ref.24k.wav reference is demo-only and is NOT used.
Usage: python -I tts/fetch_silma.py
"""
import hashlib, sys, urllib.request as u
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import CACHE

HF = 'https://huggingface.co'
FILES = [
    (f'{HF}/silma-ai/silma-tts/resolve/226dd7a65cadf51f9a6dbe3953fc89003b3844d5/model.pt', 'model.pt',
     'f43256d0b78b8803c638aed0875da5a4b372b4a784690a0156e5baff14f7336c'),
    (f'{HF}/silma-ai/silma-tts/resolve/226dd7a65cadf51f9a6dbe3953fc89003b3844d5/vocab.txt', 'vocab.txt', None),
    (f'{HF}/charactr/vocos-mel-24khz/resolve/0feb3fdd929bcd6649e0e7c5a688cf7dd012ef21/config.yaml', 'vocos/config.yaml', None),
    (f'{HF}/charactr/vocos-mel-24khz/resolve/0feb3fdd929bcd6649e0e7c5a688cf7dd012ef21/pytorch_model.bin', 'vocos/pytorch_model.bin',
     '97ec976ad1fd67a33ab2682d29c0ac7df85234fae875aefcc5fb215681a91b2a'),
    ('https://raw.githubusercontent.com/SILMA-AI/silma-tts/2d9ee870b14da9a049fa19391a15296fcb29c5f8/src/silma_tts/infer/ref_audio_samples/silma-ref-voice-commercial.wav',
     'silma-ref-voice-commercial.wav', None),
]


def sha256(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        while b := f.read(1 << 24): h.update(b)
    return h.hexdigest()


for url, name, digest in FILES:
    dest = CACHE / 'silma' / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and (digest is None or sha256(dest) == digest):
        print('ok', name); continue
    part = dest.with_name(dest.name + '.part')
    have = part.stat().st_size if part.exists() else 0
    req = u.Request(url, headers={'Range': f'bytes={have}-'} if have else {})
    with u.urlopen(req, timeout=120) as s, part.open('ab' if have and s.status == 206 else 'wb') as f:
        while b := s.read(1 << 20): f.write(b)
    if digest and sha256(part) != digest:
        raise SystemExit(f'sha256 mismatch for {name}; delete {part} and retry')
    part.replace(dest)
    print('downloaded', name, flush=True)
