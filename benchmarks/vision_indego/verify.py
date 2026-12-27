"""Checks the dataset, the participant splits and the unseen-task folds, and reports training-only statistics that could be shortcuts."""
import collections, hashlib
from common import *
C = clips(); by = collections.Counter(c['split'] for c in C); assert len(C) == 250 and by == dict(train=127, validation=44, test=79) and {c['task'] for c in C} == set(TASKS)
U = {s: {c['participant'] for c in C if c['split'] == s} for s in SPLITS}; assert not (U['train'] & U['validation'] or U['train'] & U['test'] or U['validation'] & U['test'])
H = {c['clip_id']: hashlib.sha256((ROOT / c['relative_path']).read_bytes()).hexdigest() for c in C}; assert all(H[c['clip_id']] == c['sha256'] for c in C) and len(set(H.values())) == 250
for s in SPLITS:
    assert [c['clip_id'] for c in table(PREP / f'splits/{s}.csv')] == [c['clip_id'] for c in C if c['split'] == s]; P = plan(s); assert set(P) == {c['clip_id'] for c in C if c['split'] == s}
F = {}
T = {c['clip_id']: c for c in C}
for t in TASKS:
    f = fold(t); assert not {T[i]['task'] for i in f['train'] + f['validation']} & {t} and {T[i]['task'] for i in f['test']} == {t} and all(T[i]['split'] == s for s in SPLITS for i in f[s]); F[t] = {s: [len(f[s]), sum(T[i]['has_mistake'] == '1' for i in f[s])] for s in SPLITS}
assert len({c['clip_id'] for c in C if c['has_step_targets'] == '0'}) == 6
st = collections.Counter((s, x[2]) for s in SPLITS for v in plan(s).values() for x in v); cls = collections.Counter(x[1] for v in plan('train').values() for x in v if x[1] >= 0); med = lambda v: sorted(v)[len(v) // 2] if v else None
out = dict(clips=250, splits=dict(by), participants={s: sorted(U[s]) for s in U}, hashes_verified=250, timestamps={f'{a}/{b}': n for (a, b), n in sorted(st.items())}, classes=len(vocabulary()), classes_missing_in_train=[vocabulary()[i][:3] for i in range(len(vocabulary())) if not cls[i]], fewest_training_timestamps=min(cls.values()), folds_clips_and_mistakes=F,
    training_shortcuts={t: dict(median_duration_correct=med([float(c['duration_s']) for c in C if c['task'] == t and c['split'] == 'train' and c['has_mistake'] == '0']), median_duration_mistake=med([float(c['duration_s']) for c in C if c['task'] == t and c['split'] == 'train' and c['has_mistake'] == '1']), participant_room={f"{k[0]}/{k[1]}": v for k, v in sorted(collections.Counter((c['participant'], c['room']) for c in C if c['task'] == t and c['split'] == 'train').items())}, mistakes_by_participant={u: f"{sum(c['has_mistake'] == '1' for c in C if c['task'] == t and c['participant'] == u)}/{sum(c['task'] == t and c['participant'] == u for c in C)}" for u in sorted(U['train'])}) for t in TASKS})
dump(RES / 'dataset_check.json', out); print(json.dumps(out, indent=1))
