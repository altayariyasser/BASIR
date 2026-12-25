"""Verify cached model files against the Hugging Face tree API at the pinned revisions
(size for every file; SHA-256 for LFS weight files). Writes results/cache_verification.json.
Needs network access for the API only; no weights are downloaded.

Usage: python verify_cache.py [keys...]   (default: all models fetched by fetch.py, plus e5)
"""
import hashlib, json, sys, urllib.request as u
from pathlib import Path
from common import MODELS, RESULTS

PIPER = {'ar': 'ar/ar_JO/clartts/medium/ar_JO-clartts-medium', 'en': 'en/en_US/ljspeech/medium/en_US-ljspeech-medium'}


def sha256(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        while b := f.read(1 << 24): h.update(b)
    return h.hexdigest()


def remote(repo, rev, path=''):
    return json.load(u.urlopen(f'https://huggingface.co/api/models/{repo}/tree/{rev}/{path}', timeout=60))


report = []
for k in sys.argv[1:] or ['dino', 'mobile', 'eff', 'base', 'small', 'qasr', 'qembed', 'mini', 'e5', 'ar', 'en']:
    repo, rev, _, folder = MODELS[k]
    if k in PIPER:
        sub = PIPER[k].rsplit('/', 1)[0]
        tree = [x for x in remote('rhasspy/piper-voices', rev, sub) if x['path'].startswith(PIPER[k])]
    else:
        tree = remote(repo, rev)
    for x in tree:
        local = folder / Path(x['path']).name
        if not local.exists() or x['type'] != 'file':
            continue
        ok = local.stat().st_size == x['size']
        oid = x.get('lfs', {}).get('oid')
        if ok and oid: ok = sha256(local) == oid
        report.append(dict(model_key=k, file=local.name, size=x['size'], sha256_checked=bool(oid), ok=ok))
        print(k, local.name, 'OK' if ok else 'MISMATCH', flush=True)
    for p in folder.glob('*.part'):
        report.append(dict(model_key=k, file=p.name, ok=False, note='incomplete download')); print(k, p.name, 'INCOMPLETE')
RESULTS.mkdir(exist_ok=True)
(RESULTS / 'cache_verification.json').write_text(json.dumps(report, indent=1), 'utf8')
print('all ok' if all(r['ok'] for r in report) else 'PROBLEMS FOUND')
