"""Controlled speed benchmark, version 2. Each cache condition runs in its own block and counts only if the runtime's own token counts prove it.
A load: cold files (evicted from the Windows file cache, proven by disk reads) and cached files.  B warm model, uncached prompt.
C warm model, cached system prefix.  D conversation that grows turn by turn.  E complete LangGraph turn.   Usage: perf_controlled.py MODEL [--args "..."] [--tag NAME] [--quick]"""
import argparse, ctypes, glob, json, os, re, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT), str(ROOT / 'datasets')]
import psutil
from models.clients import make, Sampler, REPO
from models.schemas import parse
from graph.agent import build, run_turn, messages, JSON_SYS
from evaluators.score import load, pct
from procedures import P
ap = argparse.ArgumentParser(); ap.add_argument('model'); ap.add_argument('--args'); ap.add_argument('--ctx', type=int); ap.add_argument('--tag', default=''); ap.add_argument('--quick', action='store_true'); a = ap.parse_args()
c = make(a.model)
if a.args is not None: c.cfg = dict(c.cfg, args=a.args.split())
if a.ctx: c.ctx = a.ctx
DATA = list(load('development' if a.quick else 'test').values()); by = {}; [by.setdefault(x['category'], []).append(x) for x in DATA]; SUB = [v[0] for v in by.values()][:10]; REPS = 1 if a.quick else 3
def files():
    if c.cfg['runtime'] == 'llamacpp': f = glob.glob(os.path.expanduser(c.cfg['path'])) or [str(REPO / c.cfg['path'])]; return [q for g in f for q in (glob.glob(g.replace('00001-of', '*-of')) if '-of-' in g else [g])]
    n, t = (c.cfg['name'].split(':') + ['latest'])[:2]; base = Path(os.environ.get('OLLAMA_MODELS') or Path.home() / '.ollama/models'); m = json.loads((base / 'manifests/registry.ollama.ai/library' / n / t).read_text()); return [str(base / 'blobs' / l['digest'].replace(':', '-')) for l in m['layers'] if l['size'] > 5e7]
def evict():
    """Opening a file unbuffered makes Windows drop its cached pages. No system setting changes."""
    k = ctypes.windll.kernel32; k.CreateFileW.restype = ctypes.c_void_p
    for f in files():
        h = k.CreateFileW(f, 0x80000000, 1, None, 3, 0x20000000, None)
        if h not in (None, ctypes.c_void_p(-1).value): k.CloseHandle(ctypes.c_void_p(h))
LOG = REPO / '.cache/logs/ollama_private.log'
def call(m, **k):
    pos = LOG.stat().st_size if c.cfg['runtime'] == 'ollama' and LOG.exists() else 0; r = c.chat(m, **k); t = time.perf_counter(); d, strict, err = parse(r['text']); r['postprocess_ms'] = (time.perf_counter() - t) * 1000
    if c.cfg['runtime'] == 'ollama':  # server log: tokens evaluated and tokens reused
        for _ in range(20):
            with LOG.open('rb') as f: f.seek(pos); s = f.read().decode('utf8', 'replace')
            e = re.findall(r'prompt eval time =\s*([\d.]+) ms /\s*(\d+) tokens', s); n = re.findall(r'cached n_tokens = (\d+)', s)
            if e: break
            time.sleep(.05)
        r['evaluated_tokens'] = int(e[-1][1]) if e else None; r['cached_tokens'] = int(n[0]) if n else 0 if e else None
        if e: r['prompt_tps'] = int(e[-1][1]) / float(e[-1][0]) * 1000 if float(e[-1][0]) else None; r['prompt_tokens'] = r['evaluated_tokens'] + r['cached_tokens']
    else: r['evaluated_tokens'] = (r.get('prompt_tokens') or 0) - (r.get('cached_tokens') or 0)
    r['valid'] = d is not None; r['total_with_validation_ms'] = r['total_ms'] + r['postprocess_ms']; return r
KEEP = ('ttft_ms', 'total_ms', 'total_with_validation_ms', 'postprocess_ms', 'prompt_tokens', 'evaluated_tokens', 'cached_tokens', 'prompt_tps', 'gen_tokens', 'gen_tps', 'valid', 'error', 'finish')
def summ(rows):
    s = {k: dict(median=pct([r.get(k) for r in rows], .5), p95=pct([r.get(k) for r in rows], .95)) for k in KEEP[:10]}; return s | dict(n=len(rows), valid=sum(r['valid'] for r in rows), errors=sum(bool(r['error']) for r in rows), reused_share=round(sum(r['cached_tokens'] or 0 for r in rows) / max(1, sum(r['prompt_tokens'] or 0 for r in rows)), 3))
out = dict(model=a.model, tag=a.tag, args=c.cfg.get('args'), ctx=c.ctx, subset=[x['id'] for x in SUB], repetitions=REPS, load=[], conditions={}, rows=[])
def block(name, f):
    with Sampler() as s: s.on_low = c.stop; rows = f(); time.sleep(.3)
    if s.tripped: raise RuntimeError('low-memory watchdog')
    out['conditions'][name] = summ(rows) | dict(resources=s.summary()); out['rows'] += [dict(condition=name, **{k: r.get(k) for k in ('id', 'rep', *KEEP)}) for r in rows]; q = out['conditions'][name]; print(a.model, a.tag, name, 'TTFT', q['ttft_ms'], 'total', q['total_ms'], 'reused', q['reused_share'], 'tps', q['gen_tps']['median'], flush=True)
sess = lambda x, **k: x['state'] | k
def uncached(): return [call([dict(role='system', content=f'Session key {time.time_ns()}.\n' + JSON_SYS), messages(JSON_SYS, sess(x))[1]]) | dict(id=x['id'], rep=r) for r in range(REPS) for x in SUB]
def cached():
    for i in (0, 1): c.chat(messages(JSON_SYS, sess(DATA[i], warmup=i)))
    return [call(messages(JSON_SYS, sess(x, session_id=f"{x['id']}-{r}"))) | dict(id=x['id'], rep=r) for r in range(REPS) for x in SUB]
def conversation():
    rows = []
    for r in range(REPS):
        m = [dict(role='system', content=JSON_SYS)]
        for k, x in enumerate(SUB[:6]): m.append(dict(role='user', content=json.dumps(sess(x, session_id=f'conv{r}'), ensure_ascii=False))); q = call(m); m.append(dict(role='assistant', content=q['text'])); rows.append(q | dict(id=f'turn{k + 1}', rep=r))
    return rows
def graph():
    app = build(c); rows = []; run_turn(app, sess(DATA[0], warmup=1), dict(decision='x', missing_step=None, manual_note=None), P[DATA[0]['procedure_id']])
    for r in range(REPS):
        for x in SUB: g = run_turn(app, sess(x, session_id=f"{x['id']}-g{r}"), dict(decision=x['expected_decision'], missing_step=x['missing_step'], manual_note=x['manual_note']), P[x['procedure_id']]); l = g['calls'][0]; rows.append({k: l.get(k) for k in KEEP} | dict(total_ms=g['total_ms'], total_with_validation_ms=g['total_ms'], evaluated_tokens=None, cached_tokens=l.get('cached_tokens'), valid=g['decision'] is not None, llm_calls=len(g['calls']), id=x['id'], rep=r))
    return rows
try:
    with Sampler() as whole:
        whole.on_low = c.stop
        if c.cfg['runtime'] == 'ollama': c.serve()
        for mode in ('cold_files', 'cached_files') if not a.quick else ('cached_files',):
            for r in range(REPS):
                c.stop(); time.sleep(1.5)
                if mode == 'cold_files': evict()
                d = psutil.disk_io_counters().read_bytes; s = c.start(); t = time.perf_counter(); c.chat(messages(JSON_SYS, sess(DATA[0], first=r)), max_tokens=1); out['load'].append(dict(mode=mode, rep=r, load_s=round(s, 2), first_request_s=round(time.perf_counter() - t, 2), disk_read_gib=round((psutil.disk_io_counters().read_bytes - d) / 2**30, 2))); print(out['load'][-1], flush=True)
        out['model_file_gib'] = round(sum(os.path.getsize(f) for f in files()) / 2**30, 2); out['info'] = c.info()
        block('uncached_prompt', uncached); block('cached_prefix', cached); block('growing_conversation', conversation)
        if not a.quick: block('langgraph_turn', graph)
        q = out['conditions']; out['verified'] = dict(uncached=q['uncached_prompt']['reused_share'] < .05, cached=q['cached_prefix']['reused_share'] > .4, conversation=q['growing_conversation']['reused_share'] > .4)
except Exception as e: out['failure'] = repr(e)[:300]; print('FAILED', out['failure'])
finally: c.stop()
out['resources'] = whole.summary(); D = ROOT / 'results/performance' / ('sweep' if a.quick else ''); D.mkdir(parents=True, exist_ok=True); (D / f"{a.model}{'_' + a.tag if a.tag else ''}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), 'utf8'); print(out.get('verified'), out['resources'])
