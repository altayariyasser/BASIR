"""Download the FLEURS test split (CC-BY-4.0, google/fleurs @ pinned revision) for ar_eg and en_us
and extract a fixed, deterministic subset (first N rows of test.tsv sorted by file name) as 16 kHz WAV.
Raw data stays in .cache/data/fleurs (git-ignored).

Usage: python -I asr/fetch_fleurs.py [N=100]
"""
import csv, shutil, sys, tarfile, urllib.request as u
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import CACHE

REV = '70bb2e84b976b7e960aa89f1c648e09c59f894dd'
N = int(sys.argv[1]) if len(sys.argv) > 1 else 100
out = CACHE / 'data' / 'fleurs'
for lang in ('ar_eg', 'en_us'):
    d = out / lang; d.mkdir(parents=True, exist_ok=True)
    base = f'https://huggingface.co/datasets/google/fleurs/resolve/{REV}/data/{lang}'
    tsv = d / 'test.tsv'
    if not tsv.exists():
        with u.urlopen(f'{base}/test.tsv', timeout=60) as s, tsv.open('wb') as f: shutil.copyfileobj(s, f)
    rows = list(csv.reader(tsv.open(encoding='utf8'), delimiter='\t', quoting=csv.QUOTE_NONE))
    # columns: id, file name, raw transcription, normalized transcription, phonemes, num samples, gender
    seen, sel = set(), []
    for r in sorted(rows, key=lambda r: r[1]):
        if r[0] not in seen: seen.add(r[0]); sel.append(r)   # one recording per sentence id
    sel = sel[:N]
    want = {r[1] for r in sel}
    wav = d / 'wav'; wav.mkdir(exist_ok=True)
    if len(list(wav.glob('*.wav'))) < len(want):
        tgz = d / 'test.tar.gz'
        if not tgz.exists():
            print('downloading', lang, flush=True)
            with u.urlopen(f'{base}/audio/test.tar.gz', timeout=120) as s, tgz.with_suffix('.part').open('wb') as f:
                shutil.copyfileobj(s, f, 1 << 20)
            tgz.with_suffix('.part').replace(tgz)
        with tarfile.open(tgz, 'r:gz') as t:
            for m in t:
                name = Path(m.name).name
                if m.isfile() and name in want:
                    (wav / name).write_bytes(t.extractfile(m).read())
    with (d / 'subset.tsv').open('w', encoding='utf8', newline='') as f:
        w = csv.writer(f, delimiter='\t'); w.writerow(['file', 'raw', 'normalized', 'gender'])
        for r in sel: w.writerow([r[1], r[2], r[3], r[6]])
    print(lang, len(sel), 'utterances ready', flush=True)
