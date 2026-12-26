"""Blinded human rating of Arabic replies. 'generate MODEL' collects replies, 'build' writes the local rating page and a separate key, 'collect FILE...' merges exported ratings."""
import json, random, statistics, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT), str(ROOT / 'scripts'), str(ROOT / 'datasets/extended')]
from human_prompts import H; from procedures_v2 import P2; from models.clients import make, CONFIG; from tools.registry import dumps; R = ROOT / 'results/extended/human'; Q = ROOT / 'human_eval'
CAT = [('naturalness', 'Naturalness', 'طبيعية الكلام'), ('dialect', 'Saudi dialect quality', 'جودة اللهجة'), ('technical', 'Technical correctness', 'الصحة التقنية'), ('clarity', 'Clarity', 'الوضوح'), ('helpfulness', 'Helpfulness', 'الفائدة'), ('conciseness', 'Conciseness', 'الإيجاز'), ('spoken', 'Suitable to be spoken', 'مناسبتها للنطق')]
def state(h):
    _, lang, pid, i, obs, st, stable, say, note = h; p = P2[pid]; s = p['steps'][i - 1]
    return dict(language=lang, procedure=p['name_ar'], current_step=i, total_steps=len(p['steps']), steps={str(j + 1): q['ar'] for j, q in enumerate(p['steps'])}, completed_steps=list(range(1, i)), manual_reference=f'{pid}-{i:02d}', manual_instruction=s['ins_ar'], observation=dict(id='OBS-01', visual_observation=obs, visual_confidence=.94, verification_status=st, stable_seconds=stable), user_speech=say, previous_errors=[], manual_excerpts=[dict(zip(('id', 'text'), note))] if note else [], recent_dialogue=[])
if sys.argv[1] == 'generate':
    from run_extended import ask
    for m in sys.argv[2:]:
        f = R / f'{m}.jsonl'; R.mkdir(parents=True, exist_ok=True)
        if f.exists(): continue
        c = make(m)
        try: c.start(); rows = [dict(id=f'H{n + 1:02d}', **dict(zip(('first', 'call'), ask(c, 'slim', state(h))))) for n, h in enumerate(H)]
        finally: c.stop()
        f.write_text(''.join(dumps(r) + '\n' for r in rows), 'utf8'); print(m, len(rows))
elif sys.argv[1] == 'build':
    A = {f.stem: {r['id']: r for r in map(json.loads, f.open(encoding='utf8'))} for f in sorted(R.glob('*.jsonl'))}; rnd = random.Random(20261226); key = {}; items = []
    for n, h in enumerate(H):
        i = f'H{n + 1:02d}'; ms = list(A); rnd.shuffle(ms); key[i] = dict(zip('ABCDEFGH', ms)); s = state(h); items.append(dict(id=i, type=h[0], language='Saudi' if h[1] == 'ar-SA' else 'Standard Arabic', step=s['steps'][str(h[3])], instruction=s['manual_instruction'], camera=h[4], speech=h[7], manual=h[8][1] if h[8] else None, answers=[dict(label=a, text=((A[m][i]['first'] or {}).get('response') or '').strip()) for a, m in key[i].items()]))
    rnd.shuffle(items); (ROOT / 'results/aggregated/human_key_v2.json').write_text(json.dumps(key, indent=1) + '\n', 'utf8'); Q.mkdir(exist_ok=True)
    page = (Q / 'template.html').read_text('utf8').replace('/*ITEMS*/[]', json.dumps(items, ensure_ascii=False).replace('</', '<\\/')).replace('/*CATS*/[]', json.dumps(CAT, ensure_ascii=False)); (Q / 'rating_page.html').write_text(page, 'utf8', newline='\n'); print(len(items), 'prompts,', len(A), 'models')
else:
    key = json.loads((ROOT / 'results/aggregated/human_key_v2.json').read_text('utf8')); acc = {}
    for f in sys.argv[2:]:
        for r in json.loads(Path(f).read_text('utf8'))['ratings']: acc.setdefault(key[r['prompt']][r['answer']], {}).setdefault(r['category'], []).append(r['score'])
    for m, d in acc.items(): print(m, {k: (round(statistics.mean(v), 2), len(v)) for k, v in d.items()})
