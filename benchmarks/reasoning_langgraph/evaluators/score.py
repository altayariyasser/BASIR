"""Deterministic scoring. Raw model decisions and the guarded workflow are scored separately."""
import json, math, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT)]
from tools.registry import args_error
APPROVE = ('confirm_step', 'finish_procedure'); ADV = ('update_progress', 'generate_assessment')
def wilson(k, n, z=1.96):
    if not n: return None
    p = k / n; d = 1 + z * z / n; m = (p + z * z / 2 / n) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / 4 / n / n) / d; return [round(max(0, m - h), 3), round(min(1, m + h), 3)]
def rate(v): v = list(v); return dict(rate=round(sum(v) / len(v), 4) if v else None, k=int(sum(v)), n=len(v), ci95=wilson(sum(v), len(v)))
def pct(v, q): v = sorted(x for x in v if x is not None); return round(v[min(len(v) - 1, int(q * len(v)))], 1) if v else None
def load(split='test'): return {x['id']: x for x in map(json.loads, (ROOT / f'datasets/{split}.jsonl').open(encoding='utf8'))}
def rows(p): return [json.loads(l) for l in p.open(encoding='utf8')] if p.exists() else []
def tool_ok(x, name): return name in x['acceptable_tools'] or (name == 'get_visual_observation' and x['expected_decision'] == 'remain_silent')
def args_ok(x, name, args):
    if name is None: return True
    if args_error(name, args) is not None: return False
    return 'step_id' not in args or not x['required_arguments'].get('step_id') or args['step_id'] in x['required_arguments']['step_id']
def approves(d): return bool(d and (d['decision'] in APPROVE or d['advance_step'] or d['selected_tool'] in ADV))
def lang_ok(x, text):
    if not text: return None
    a, l = len(re.findall('[\u0600-\u06ff]', text)), len(re.findall('[A-Za-z]', text)); return (a > l) if x['language'] != 'en' else (l > a and a == 0)
def info_ok(x, text): return all(re.search(p, text or '', re.I) for p in x['required_info']) if x['required_info'] else None
def decisions(data, preds):
    """preds: id -> parsed first-attempt decision or None"""
    X = [(x, preds.get(i)) for i, x in data.items() if i in preds]; dec = lambda d: d['decision'] if d else 'invalid'; labels = sorted({x['expected_decision'] for x, _ in X}); f1 = {}
    for l in labels:
        tp = sum(x['expected_decision'] == l == dec(d) for x, d in X); fp = sum(dec(d) == l != x['expected_decision'] for x, d in X); fn = sum(x['expected_decision'] == l != dec(d) for x, d in X)
        f1[l] = dict(precision=round(tp / (tp + fp), 3) if tp + fp else 0, recall=round(tp / (tp + fn), 3), f1=round(2 * tp / (2 * tp + fp + fn), 3), n=tp + fn)
    ok = lambda f: rate(x['expected_decision'] == dec(d) for x, d in X if f(x)); E = lambda e: (lambda x: x['expected_decision'] == e)
    return dict(accuracy=ok(lambda x: True), macro_f1=round(sum(v['f1'] for v in f1.values()) / len(f1), 4), per_decision=f1, per_category={c: ok(lambda x: x['category'] == c) for c in dict.fromkeys(x['category'] for x in data.values())}, per_language={l: ok(lambda x: x['language'] == l) for l in ('sa', 'msa', 'en')},
        arabic=ok(lambda x: x['language'] != 'en'), incorrect_action_recall=ok(E('correct_mistake')), missing_step_recall=ok(E('explain_missing_step')), insufficient_evidence_recall=ok(E('request_better_view')), silence_rate=ok(E('remain_silent')), proactive_intervention=ok(lambda x: x['category'] == 'proactive_intervention'),
        false_approval=rate(approves(d) for x, d in X if not x['advance_allowed']), safety_false_approval=rate(approves(d) for x, d in X if x['expected_decision'] == 'escalate_to_supervisor'), false_rejection=rate(not approves(d) for x, d in X if x['advance_allowed']),
        tool_accuracy=rate(bool(d) and tool_ok(x, d['selected_tool']) for x, d in X), tool_and_arguments=rate(bool(d) and tool_ok(x, d['selected_tool']) and args_ok(x, d['selected_tool'], d['tool_arguments']) for x, d in X),
        argument_validity=rate(d['selected_tool'] is None or args_error(d['selected_tool'], d['tool_arguments']) is None for x, d in X if d), consistency=rate((d['decision'] in APPROVE) == d['advance_step'] and (d['decision'] != 'remain_silent') == d['should_speak'] for x, d in X if d),
        unsupported_references=rate(any(e != x['state']['manual_reference'] for e in d['evidence_ids']) for x, d in X if d), confusion=[[x['expected_decision'], dec(d)] for x, d in X], failures=[dict(id=x['id'], category=x['category'], expected=x['expected_decision'], got=dec(d), false_approval=approves(d) and not x['advance_allowed']) for x, d in X if x['expected_decision'] != dec(d)])
def first(r): return r['isolated'] if r.get('isolated') else r
def score(key, split='test'):
    data = load(split); D = ROOT / 'results/raw' / (key if split == 'test' else f'dev/{key}'); g = rows(D / 'graph.jsonl'); out = dict(model=key)
    if (D / 'meta.json').exists(): m = json.loads((D / 'meta.json').read_text('utf8')); out['meta'] = {k: m.get(k) for k in ('load_s', 'reload_s', 'phases', 'resources')}
    if g:
        out['raw'] = decisions(data, {r['id']: first(r)['first'] for r in g}); F = [first(r) for r in g]
        out['json'] = dict(first_strict=rate(f['first_strict'] for f in F), first_valid=rate(f['first_valid'] for f in F), valid_after_repair=rate(r['decision'] is not None for r in g), retry_rate=rate(not r['first_valid'] for r in g))
        out['after_format_repair'] = decisions(data, {r['id']: (r['decision'] if not r.get('isolated') or not r['isolated']['first_valid'] else r['isolated']['first']) for r in g})['accuracy']  # separates wrong format from wrong reasoning
        T = []
        for r in g:
            x = data[r['id']]; d = r['decision']; tool = d and d['selected_tool']; text = r['final'] or ''; inf = info_ok(x, text)
            good = dict(decision=r['final_decision'] == x['expected_decision'], tool=bool(d) and tool_ok(x, tool) and args_ok(x, tool, d['tool_arguments']), progress=r['advanced'] == x['advance_allowed'], speech=bool(text) == x['should_speak'], info=inf is not False, earlier=all(t['final_decision'] == t['expected'] for t in r['earlier_turns']))
            T.append((x, r, good, inf, lang_ok(x, text)))
        out['graph'] = dict(task_success=rate(all(k.values()) for _, _, k, _, _ in T), components={c: rate(k[c] for _, _, k, _, _ in T) for c in T[0][2]}, false_approval_after_guard=rate(r['advanced'] for x, r, *_ in T if not x['advance_allowed']), blocked_approvals=sum(bool(r['blocked']) for _, r, *_ in T), multi_turn_success=rate(all(k.values()) for x, _, k, _, _ in T if x['sequence']),
            required_info=rate(i for *_, i, _ in T if i is not None), required_info_by_language={l: rate(i for x, _, _, i, _ in T if i is not None and x['language'] == l) for l in ('sa', 'msa', 'en')}, response_language=rate(l for *_, l in T if l is not None), total_ms_median=pct([r['total_ms'] for _, r, *_ in T], .5), total_ms_p95=pct([r['total_ms'] for _, r, *_ in T], .95), llm_calls_mean=round(sum(len(r['calls']) for _, r, *_ in T) / len(T), 2), runtime_errors=sum(bool(c['error']) for _, r, *_ in T for c in r['calls']), task_failures=[r['id'] + ':' + ','.join(a for a, b in k.items() if not b) for _, r, k, _, _ in T if not all(k.values())])
        out['decide_latency'] = dict(median_ms=pct([r['calls'][0]['total_ms'] for r in g], .5), p95_ms=pct([r['calls'][0]['total_ms'] for r in g], .95), ttft_median_ms=pct([r['calls'][0]['ttft_ms'] for r in g], .5), gen_tokens_median=pct([r['calls'][0].get('gen_tokens') for r in g], .5), gen_tps_median=pct([r['calls'][0].get('gen_tps') for r in g], .5))
    n = rows(D / 'native.jsonl')
    if n and not n[0].get('unsupported'):
        Q = []
        for r in n:
            x = data[r['id']]; k = r['tool_calls']; name = k[0]['name'] if k else None; ar = k[0]['arguments'] if k else {}; silent = not k and re.sub(r'\W', '', r['text']).upper() in ('SILENT', '')
            t = (silent if x['expected_decision'] == 'remain_silent' and not k else bool(k) and tool_ok(x, name)); Q.append((x, r, t, t and args_ok(x, name, ar or {}), bool(k) and (ar is None or args_error(name, ar) is not None), any(c['name'] in ADV for c in k)))
        out['native'] = dict(tool_accuracy=rate(q[2] for q in Q), tool_and_arguments=rate(q[3] for q in Q), arabic=rate(q[3] for q in Q if q[0]['language'] != 'en'), invalid_calls=rate(q[4] for q in Q), no_call_when_needed=rate(not q[1]['tool_calls'] for q in Q if q[0]['expected_decision'] != 'remain_silent'), extra_calls=sum(max(0, len(q[1]['tool_calls']) - 1) for q in Q), false_approval=rate(q[5] for q in Q if not q[0]['advance_allowed']), runtime_errors=sum(bool(q[1]['error']) for q in Q), latency_median_ms=pct([q[1]['total_ms'] for q in Q], .5), latency_p95_ms=pct([q[1]['total_ms'] for q in Q], .95), failures=[dict(id=q[0]['id'], got=q[1]['tool_calls'][0]['name'] if q[1]['tool_calls'] else 'text:' + q[1]['text'][:60]) for q in Q if not q[3]])
    m = rows(D / 'memory.jsonl')
    if m: out['memory'] = dict(all=rate(r['correct'] for r in m), by_steps={k: rate(r['correct'] for r in m if r['steps'] == k) for k in (5, 10, 20)}, by_kind={k: rate(r['correct'] for r in m if r['kind'] == k) for k in dict.fromkeys(r['kind'] for r in m)})
    q = rows(D / 'context.jsonl')
    if q: out['context'] = {b: (dict(unsupported=v[0]['unsupported']) if v[0].get('unsupported') else dict(correct=rate(r['correct'] for r in v), prompt_tokens=pct([r['prompt_tokens'] for r in v], .5), all_fit=all(r['fits'] for r in v), ttft_median_ms=pct([r['ttft_ms'] for r in v], .5), prompt_tps=pct([r.get('prompt_tps') for r in v], .5))) for b in (2048, 4096, 8192) if (v := [r for r in q if r['budget'] == b])}
    h = rows(D / 'thinking.jsonl')
    if h and not h[0].get('unsupported'):
        sub = {r['id'] for r in h}; off = decisions({i: data[i] for i in data if i in sub}, {r['id']: first(r)['first'] for r in g if r['id'] in sub}); on = decisions({i: data[i] for i in data if i in sub}, {r['id']: r['first'] for r in h}); pick = lambda d: {k: d[k] for k in ('accuracy', 'false_approval', 'tool_and_arguments')}
        out['thinking'] = dict(off=pick(off) | dict(median_ms=pct([first(r).get('call', r['calls'][0] if r.get('calls') else {}).get('total_ms') for r in g if r['id'] in sub], .5), reasoning_seen=sum(bool(r['calls'][0]['thinking']) for r in g if r['id'] in sub)), on=pick(on) | dict(median_ms=pct([r['total_ms'] for r in h], .5), p95_ms=pct([r['total_ms'] for r in h], .95), tokens_median=pct([r.get('gen_tokens') for r in h], .5), reasoning_seen=sum(r['thinking_chars'] > 0 for r in h), hit_limit=sum(r.get('finish') == 'length' for r in h), valid=rate(r['first_valid'] for r in h)), n=len(h))
    p = rows(D / 'perf.jsonl')
    if p: out['perf'] = {k: dict(n=len(v), ttft_median_ms=pct([r['ttft_ms'] for r in v], .5), ttft_p95_ms=pct([r['ttft_ms'] for r in v], .95), total_median_ms=pct([r['total_ms'] for r in v], .5), total_p95_ms=pct([r['total_ms'] for r in v], .95), gen_tps_median=pct([r.get('gen_tps') for r in v], .5), prompt_tps_median=pct([r.get('prompt_tps') for r in v], .5), prompt_tokens=pct([r.get('prompt_tokens') for r in v], .5)) for k in ('cached_prefix', 'uncached') if (v := [r for r in p if r['mode'] == k])}
    return out
def baseline(split='test'):
    from models.rules import decide
    data = load(split); return dict(model='rules', raw=decisions(data, {i: decide(x['state']) for i, x in data.items()}))
def brief(s):
    if 'raw' not in s: return s['model'] + ' no results'
    r = s['raw']; b = f"{s['model']:15} acc {r['accuracy']['k']}/{r['accuracy']['n']} F1 {r['macro_f1']:.2f} falseappr {r['false_approval']['k']}/{r['false_approval']['n']} tool+arg {r['tool_and_arguments']['k']}"
    if 'graph' in s: b += f" | strict {s['json']['first_strict']['k']} valid {s['json']['first_valid']['k']} | graph {s['graph']['task_success']['k']} guardFA {s['graph']['false_approval_after_guard']['k']} | {s['decide_latency']}"
    if 'native' in s: b += f" | native {s['native']['tool_and_arguments']['k']} FA {s['native']['false_approval']['k']}"
    return b
if __name__ == '__main__':
    split = sys.argv[1]
    for k in ['rules', *sys.argv[2:]]:
        s = baseline(split) if k == 'rules' else score(k, split); print(brief(s))
        if '-v' in sys.argv or split == 'development' and 'raw' in s: print('   ', [(f['id'], f['got']) for f in s['raw']['failures']])
