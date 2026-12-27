"""Paths, tables and split loading. Set BASIR_INDEGO_ROOT to the folder that holds raw/ and prepared/."""
import collections, csv, gzip, json, os
from pathlib import Path
HERE = Path(__file__).resolve().parent; RES = HERE / 'results'
ROOT = Path(os.environ.get('BASIR_INDEGO_ROOT') or 'BASIR_INDEGO_ROOT_is_not_set'); PREP = ROOT / 'prepared'
CACHE = Path(os.environ.get('BASIR_VISION_CACHE') or HERE.parents[1] / '.local/vision')  # features and weights, never in Git
TASKS = ['pc_assembly', 'workstation', 'battery', 'packaging', 'camera_mount']; SPLITS = ['train', 'validation', 'test']
def table(p):
    with p.open(encoding='utf-8-sig', newline='') as f: return list(csv.DictReader(f))
def clips(split=None): return [c for c in table(PREP / 'clips.csv') if split in (None, c['split'])]
def vocabulary(): return [(r['task'], int(r['step_index']), r['step_en'], r['step_ar']) for r in table(PREP / 'vocabulary.csv')]
def plan(split):
    """clip_id -> [(timestamp_ms, class index or -1, status)]. Labels are for training and evaluation only, never model input."""
    V = {(t, i): n for n, (t, i, *_) in enumerate(vocabulary())}; T = {c['clip_id']: c['task'] for c in clips(split)}; out = collections.defaultdict(list)
    with gzip.open(PREP / f'splits/{split}_5hz.csv.gz', 'rt', encoding='utf8', newline='') as f:
        for r in csv.DictReader(f): out[r['clip_id']].append((int(r['timestamp_ms']), V[T[r['clip_id']], int(r['active_step_indices'])] if r['status'] == 'single' else -1, r['status']))
    return dict(out)
def fold(task): return {s: [r['clip_id'] for r in table(PREP / f'unseen_task/{task}.csv') if r['split'] == s] for s in SPLITS}
def dump(p, x): p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(x, ensure_ascii=False, indent=1) + '\n', 'utf8', newline='\n')
