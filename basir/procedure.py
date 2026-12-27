"""Loads and validates procedures. A procedure is data: steps, the expected visible state, and approved sentences."""
import json
from pathlib import Path
from . import mat

DIR = Path(__file__).parent / 'procedures'
STEP_KEYS = ('instruct', 'wrong_face', 'misaligned', 'missing', 'done', 'why')
PROMPTS = json.loads((DIR / 'prompts.json').read_text('utf8'))


def check(p):
    def text(t, where):
        for l in ('en', 'ar'):
            if not (isinstance(t.get(l), str) and t[l].strip()): raise ValueError(f"{p.get('id')}: missing {l} text in {where}")
    text(p['title'], 'title')
    if p['verifier'] != 'mat_v1': raise ValueError(f"{p['id']}: unknown verifier {p['verifier']}")
    if not p['steps']: raise ValueError(f"{p['id']}: no steps")
    if len({s['id'] for s in p['steps']}) != len(p['steps']) or len({s['target'] for s in p['steps']}) != len(p['steps']): raise ValueError(f"{p['id']}: step ids and targets must be unique")
    for s in p['steps']:
        if s['target'] not in mat.TARGETS or s['expect'] not in mat.PATCHES: raise ValueError(f"{p['id']}/{s['id']}: unknown target or expected face")
        text(s['title'], s['id'])
        for k in STEP_KEYS: text(s['say'][k], f"{s['id']}.{k}")
    return p


def load_all():
    return {p['id']: p for p in (check(json.loads(f.read_text('utf8'))) for f in sorted(DIR.glob('*.json')) if f.name != 'prompts.json')}


def sentence(proc, key, lang):
    """key is 'step_id.kind' or the name of a general prompt."""
    if '.' in key:
        sid, kind = key.split('.')
        return next(s for s in proc['steps'] if s['id'] == sid)['say'][kind][lang]
    return PROMPTS[key][lang]


def all_sentences():
    out = {(l, t) for p in PROMPTS.values() for l, t in p.items()}
    for p in load_all().values():
        for s in p['steps']:
            for k in STEP_KEYS: out |= {(l, s['say'][k][l]) for l in ('en', 'ar')}
    return sorted(out)
