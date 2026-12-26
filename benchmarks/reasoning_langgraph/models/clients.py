"""Local model clients (Ollama and llama.cpp server) with one interface, streaming timings and a memory watchdog."""
import atexit, glob, json, os, shutil, subprocess, threading, time
from pathlib import Path
import psutil, requests, pynvml as nv
ROOT = Path(__file__).resolve().parents[1]; REPO = ROOT.parents[1]
CONFIG = json.loads((ROOT / 'configs/models.json').read_text('utf8'))
nv.nvmlInit(); GPU = nv.nvmlDeviceGetHandleByIndex(0)
vram = lambda: nv.nvmlDeviceGetMemoryInfo(GPU).used // 2**20
class Sampler:
    """Samples whole-machine load; deltas are against the state before the model was loaded."""
    def __init__(s, limit_gib=1.2): s.rows = []; s.stop = False; s.limit = limit_gib; s.tripped = False; s.on_low = None; psutil.cpu_percent()
    def __enter__(s): s.base = dict(vram=vram(), ram=psutil.virtual_memory().used // 2**20); s.t = threading.Thread(target=s.run, daemon=True); s.t.start(); return s
    def run(s):
        while not s.stop:
            m = psutil.virtual_memory(); s.rows.append((vram(), nv.nvmlDeviceGetUtilizationRates(GPU).gpu, psutil.cpu_percent(), m.used // 2**20, m.available // 2**20))
            if m.available < s.limit * 2**30 and s.on_low and not s.tripped: s.tripped = True; s.on_low()
            time.sleep(.25)
    def __exit__(s, *a): s.stop = True; s.t.join()
    def summary(s):
        c = list(zip(*s.rows)); mean = lambda v: round(sum(v) / len(v), 1)
        return dict(vram_before_mib=s.base['vram'], peak_vram_total_mib=max(c[0]), peak_vram_added_mib=max(c[0]) - s.base['vram'], ram_before_mib=s.base['ram'], peak_ram_total_mib=max(c[3]), peak_ram_added_mib=max(c[3]) - s.base['ram'], lowest_free_ram_mib=min(c[4]), gpu_util_mean=mean(c[1]), cpu_util_mean=mean(c[2]), memory_watchdog_tripped=s.tripped)
class Client:
    def __init__(s, key): s.key = key; s.cfg = CONFIG[key]; s.proc = None; s.ctx = s.cfg.get('ctx', 8192)
    @property
    def tools(s): return s.cfg.get('tools', True)
    @property
    def thinks(s): return s.cfg.get('thinking', False)
class Ollama(Client):
    # A private server on its own port, so the user's Ollama app is not touched. The prompt cache in RAM (8 GiB by default) is off.
    url = 'http://127.0.0.1:11435/api/'; server = None
    def serve(s):
        try: requests.get(s.url + 'version', timeout=1); return
        except requests.RequestException: pass
        env = os.environ | dict(OLLAMA_HOST='127.0.0.1:11435', OLLAMA_NOPRUNE='1', LLAMA_ARG_CACHE_RAM='0')
        Ollama.server = subprocess.Popen([shutil.which('ollama'), 'serve'], env=env, stdout=(REPO / '.cache/logs/ollama_private.log').open('w'), stderr=subprocess.STDOUT); atexit.register(Ollama.server.kill)
        for _ in range(100):
            try: requests.get(s.url + 'version', timeout=1); return
            except requests.RequestException: time.sleep(.2)
        raise RuntimeError('private Ollama server did not start')
    def start(s):
        s.serve(); s.stop(); t = time.perf_counter(); r = requests.post(s.url + 'generate', json=dict(model=s.cfg['name'], keep_alive='30m', options=dict(num_ctx=s.ctx)), timeout=300); r.raise_for_status()
        s.load_s = time.perf_counter() - t; return s.load_s
    def info(s):
        d = requests.post(s.url + 'show', json=dict(model=s.cfg['name'])).json(); p = next((m for m in requests.get(s.url + 'ps').json()['models'] if m['name'] == s.cfg['name']), {}); a = d['model_info'].get('general.architecture')
        dig = next(m['digest'] for m in requests.get(s.url + 'tags').json()['models'] if m['name'] == s.cfg['name'])
        return dict(runtime='ollama ' + requests.get(s.url + 'version').json()['version'], digest=dig, details=d['details'], capabilities=d.get('capabilities'), max_context=d['model_info'].get(f'{a}.context_length'), resident_mib=p.get('size', 0) // 2**20, resident_vram_mib=p.get('size_vram', 0) // 2**20, num_ctx=s.ctx, template_sha=__import__('hashlib').sha256(d.get('template', '').encode()).hexdigest()[:16])
    def stop(s):
        for m in requests.get(s.url + 'ps').json()['models']: requests.post(s.url + 'generate', json=dict(model=m['name'], keep_alive=0))
        for _ in range(60):
            if not requests.get(s.url + 'ps').json()['models']: break
            time.sleep(.25)
    def chat(s, messages, schema=None, tools=None, think=False, max_tokens=400):
        b = dict(model=s.cfg['name'], messages=messages, stream=True, keep_alive='30m', options=dict(temperature=0, seed=42, num_ctx=s.ctx, num_predict=max_tokens))
        if schema: b['format'] = schema
        if tools: b['tools'] = tools
        if s.thinks: b['think'] = think
        o = dict(text='', thinking='', tool_calls=[], ttft_ms=None, first_any_ms=None, error=None); t = time.perf_counter()
        try:
            with requests.post(s.url + 'chat', json=b, stream=True, timeout=300) as r:
                if not r.ok: o['error'] = f'HTTP {r.status_code}: {r.text[:200]}'
                else:
                    for line in r.iter_lines():
                        d = json.loads(line)
                        if d.get('error'): o['error'] = d['error']; break
                        m = d.get('message', {}); now = (time.perf_counter() - t) * 1000; useful = m.get('content') or m.get('tool_calls')
                        if o['first_any_ms'] is None and (useful or m.get('thinking')): o['first_any_ms'] = now
                        if o['ttft_ms'] is None and useful: o['ttft_ms'] = now
                        o['text'] += m.get('content') or ''; o['thinking'] += m.get('thinking') or ''
                        o['tool_calls'] += [dict(name=c['function']['name'], arguments=c['function'].get('arguments') or {}) for c in m.get('tool_calls') or []]
                        if d.get('done'): o.update(prompt_tokens=d.get('prompt_eval_count'), prompt_tps=d['prompt_eval_count'] / d['prompt_eval_duration'] * 1e9 if d.get('prompt_eval_duration') and d.get('prompt_eval_count') else None, gen_tokens=d.get('eval_count'), gen_tps=d['eval_count'] / d['eval_duration'] * 1e9 if d.get('eval_duration') else None, finish=d.get('done_reason'))
        except (requests.RequestException, ValueError) as e: o['error'] = repr(e)[:200]
        o['total_ms'] = (time.perf_counter() - t) * 1000; return o
class LlamaCpp(Client):
    url = 'http://127.0.0.1:8099/'
    def start(s):
        path = os.path.expanduser(s.cfg['path']); model = glob.glob(path if os.path.isabs(path) else str(REPO / path))[0]
        exe = REPO / '.cache/llama/bin/llama-server.exe'; log = REPO / f'.cache/logs/server_{s.key}.log'; t = time.perf_counter()
        s.proc = subprocess.Popen([str(exe), '-m', str(model), '-c', str(s.ctx), '-np', '1', '--port', '8099', '--jinja', '--cache-ram', '0', *s.cfg['args']], stdout=log.open('w'), stderr=subprocess.STDOUT)
        while time.perf_counter() - t < 240:
            if s.proc.poll() is not None: raise RuntimeError('llama-server exited; see ' + log.name)
            try:
                if requests.get(s.url + 'health', timeout=1).ok: break
            except requests.RequestException: pass
            time.sleep(.2)
        s.load_s = time.perf_counter() - t; return s.load_s
    def info(s): return dict(runtime='llama.cpp b13714', args=s.cfg['args'], num_ctx=s.ctx, process_rss_mib=psutil.Process(s.proc.pid).memory_info().rss // 2**20, meta=requests.get(s.url + 'v1/models').json()['data'][0].get('meta'))
    def stop(s):
        if s.proc and s.proc.poll() is None: s.proc.kill(); s.proc.wait()
    def chat(s, messages, schema=None, tools=None, think=False, max_tokens=400):
        b = dict(messages=messages, stream=True, stream_options=dict(include_usage=True), temperature=0, seed=42, max_tokens=max_tokens, cache_prompt=True, timings_per_token=False)
        if s.thinks: b['chat_template_kwargs'] = dict(enable_thinking=think)
        if schema: b['response_format'] = dict(type='json_schema', json_schema=dict(name='decision', strict=True, schema=schema))
        if tools: b['tools'] = tools
        o = dict(text='', thinking='', tool_calls=[], ttft_ms=None, first_any_ms=None, error=None); calls = {}; t = time.perf_counter()
        try:
            with requests.post(s.url + 'v1/chat/completions', json=b, stream=True, timeout=300) as r:
                if not r.ok: o['error'] = f'HTTP {r.status_code}: {r.text[:200]}'
                else:
                    for line in r.iter_lines():
                        if not line.startswith(b'data: ') or line == b'data: [DONE]': continue
                        d = json.loads(line[6:]); now = (time.perf_counter() - t) * 1000
                        if d.get('error'): o['error'] = str(d['error'])[:200]; break
                        for c in d.get('choices', []):
                            m = c['delta']; useful = m.get('content') or m.get('tool_calls')
                            if o['first_any_ms'] is None and (useful or m.get('reasoning_content')): o['first_any_ms'] = now
                            if o['ttft_ms'] is None and useful: o['ttft_ms'] = now
                            o['text'] += m.get('content') or ''; o['thinking'] += m.get('reasoning_content') or ''; o['finish'] = c.get('finish_reason') or o.get('finish')
                            for k in m.get('tool_calls') or []:
                                x = calls.setdefault(k['index'], ['', '']); x[0] += k['function'].get('name') or ''; x[1] += k['function'].get('arguments') or ''
                        if d.get('usage'): o['prompt_tokens'] = d['usage']['prompt_tokens']
                        if d.get('timings'): g = d['timings']; o.update(prompt_tps=g['prompt_per_second'], gen_tokens=g['predicted_n'], gen_tps=g['predicted_per_second'], cached_tokens=g.get('cache_n'))
            for n, a in calls.values():
                try: o['tool_calls'].append(dict(name=n, arguments=json.loads(a or '{}')))
                except ValueError: o['tool_calls'].append(dict(name=n, arguments=None, raw=a))
        except (requests.RequestException, ValueError) as e: o['error'] = repr(e)[:200]
        o['total_ms'] = (time.perf_counter() - t) * 1000; return o
def make(key): return dict(ollama=Ollama, llamacpp=LlamaCpp)[CONFIG[key]['runtime']](key)
