"""End-to-end scenarios against real server processes: HTTP, WebSocket, verifier, engine, storage, Whisper and Piper all run.
The pictures are SYNTHETIC (basir/sim.py), voices are Piper, and the failing language model is a small fake server.
Sessions run side by side. Usage: evaluate_workflow.py [scenario name ...]   Writes results/workflow.json"""
import asyncio, collections, io, json, os, socket, struct, subprocess, sys, tempfile, threading, time, wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import cv2, httpx, numpy as np, websockets
from basir import sim, speech

FPS, PIN = 5, 'test-pin'
FACE = {'E': 'empty', 'B': 'blue', 'Y': 'yellow', 'M': 'misaligned_blue'}
_cache, _lock = {}, threading.Lock()


def pictures(front, rear, hand=None, dark=False):
    """Eight different noisy pictures of one situation from one camera position."""
    k = (front, rear, hand, dark)
    with _lock:
        if k not in _cache:
            rng = np.random.default_rng(5); cam = np.random.default_rng(9).uniform(-1, 1, 11)
            light = dict(gain=.035, cast=np.ones(3), a=0., g=0.) if dark else None
            _cache[k] = [cv2.imencode('.jpg', sim.scene(rng, FACE[front], FACE[rear], hand=hand, level=.8, camera=cam, cover=14., light=light), [1, 85])[1].tobytes() for _ in range(8)]
    return _cache[k]


USED = [('E', 'E'), ('B', 'E'), ('Y', 'E'), ('E', 'Y'), ('B', 'Y'), ('M', 'E'), ('Y', 'E', 'front'), ('B', 'E', 'front'), ('B', 'E', None, True)]


def _draw(k): return pictures(*k)


class FakeModel(BaseHTTPRequestHandler):
    mode = 'complete'
    def do_POST(self):
        self.rfile.read(int(self.headers['Content-Length'])); m = FakeModel.mode
        if m == 'hang': time.sleep(12)
        try:
            if m == 'oom': self.send_response(500); self.end_headers(); self.wfile.write(b'{"error":"CUDA out of memory"}'); return
            self.send_response(200); self.end_headers(); self.wfile.write(json.dumps(dict(message=dict(content=json.dumps(dict(seen='x', state=m))))).encode())
        except OSError: pass
    def log_message(self, *a): pass


class Server:
    def __init__(self, data, **env):
        with socket.socket() as s: s.bind(('127.0.0.1', 0)); self.port = s.getsockname()[1]
        self.url, self.env = f'http://127.0.0.1:{self.port}', os.environ | dict(BASIR_PORT=str(self.port), BASIR_DATA=str(data), BASIR_SUPERVISOR_PIN=PIN, PYTHONIOENCODING='utf8', BASIR_LLM='', BASIR_REVIEWER='') | env
        self.start()
    def start(self):
        self.p = subprocess.Popen([sys.executable, '-m', 'basir'], cwd=ROOT, env=self.env, stdout=subprocess.DEVNULL)
        for _ in range(150):
            try: httpx.get(self.url + '/api/info', timeout=1); return
            except httpx.HTTPError: time.sleep(.2)
        raise RuntimeError('server did not start')
    def stop(self): self.p.kill(); self.p.wait()


class Trainee:
    def __init__(self, srv, lang='en', policy='auto', mode='replay'): self.srv, self.lang, self.policy, self.mode = srv, lang, policy, mode; self.said, self.log, self.state, self.ws, self.n, self.lat = [], [], None, None, 0, []
    async def __aenter__(self):
        self.http = httpx.AsyncClient(base_url=self.srv.url, timeout=30)
        await self.http.post('/api/supervisor/login', json=dict(pin=PIN))
        self.sid = (await self.http.post('/api/sessions', json=dict(procedure='wheel_pair', lang=self.lang, mode=self.mode, policy=self.policy))).json()['id']
        await self.connect(); return self
    async def __aexit__(self, *a): await self.off(); await self.http.aclose()
    async def connect(self):
        self.ws = await websockets.connect(f'ws://127.0.0.1:{self.srv.port}/ws/{self.sid}', max_size=None); self.ack = asyncio.Event(); self.reader = asyncio.create_task(self.read())
        await self.until(lambda: self.state, 5)
    async def off(self):
        if self.ws: await self.ws.close(); self.reader.cancel(); self.ws = None
    async def read(self):
        try:
            async for m in self.ws:
                m = json.loads(m); t = time.perf_counter()
                if m['type'] != 'state': continue
                self.state = m['state']; self.said += [(t, x['key']) for x in m['say']]
                if m.get('ack'): self.ack.set()
        except websockets.ConnectionClosed: pass
    async def until(self, f, s):
        end = time.perf_counter() + s
        while time.perf_counter() < end:
            if f(): return True
            await asyncio.sleep(.02)
        return bool(f())
    async def show(self, front, rear='E', s=2., hand=None, dark=False, epoch=None, same=False, age=5., until=None):
        P = await asyncio.to_thread(pictures, front, rear, hand, dark); t0 = time.perf_counter(); self.shown = t0
        while time.perf_counter() - t0 < s:
            t = time.perf_counter(); self.n += 1; self.ack.clear()
            await self.ws.send(struct.pack('<Id', self.state['epoch'] if epoch is None else epoch, age) + (P[0] if same else P[self.n % 8]))
            await asyncio.wait_for(self.ack.wait(), 6); self.lat.append((time.perf_counter() - t) * 1000)
            if until and until(): return True
            await asyncio.sleep(max(0, 1 / FPS - (time.perf_counter() - t)))
        return bool(until and until())
    async def cmd(self, i): await self.ws.send(json.dumps(dict(type='command', intent=i))); await asyncio.sleep(.15)
    def keys(self): return [k for _, k in self.said]
    def step(self, i): return self.state['steps'][i]['state']
    def delay(self, key): return next(round(t - self.shown, 2) for t, k in self.said if k == key and t > self.shown)
    async def voice(self, text):
        b = await asyncio.to_thread(VOICE.wav, text, self.lang)
        with wave.open(io.BytesIO(b)) as w: x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32); sr = w.getframerate()
        x = np.pad(np.interp(np.arange(0, len(x), sr / 16000), np.arange(len(x)), x), 4000).astype(np.int16)
        return await self.pcm(x)
    async def pcm(self, x):
        o = io.BytesIO()
        with wave.open(o, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(x.tobytes())
        return (await self.http.post(f'/api/sessions/{self.sid}/speech?lang={self.lang}', content=o.getvalue())).json()
    async def act(self, action, epoch=None): return (await self.http.post(f'/api/supervisor/sessions/{self.sid}/action', json=dict(action=action, epoch=self.state['epoch'] if epoch is None else epoch))).status_code


VOICE = speech.Voice()
S = collections.OrderedDict()
def scenario(name, expected, server='main'):
    def f(g): S[name] = (g, expected, server); return g
    return f


@scenario('01 correct procedure', 'Both steps pass, then the supervisor passes the session')
async def _(srv):
    async with Trainee(srv) as t:
        await t.show('E', s=1); assert await t.show('B', s=4, until=lambda: t.state['cur'] == 1); d = t.delay('front.done')
        assert await t.show('B', 'Y', s=4, until=lambda: t.state['status'] == 'review'); assert await t.act('close_passed') == 200
        return dict(pass_after_s=d)
@scenario('02 wrong side, then fixed', 'Specific correction, no pass; passes after the fix')
async def _(srv):
    async with Trainee(srv) as t:
        assert await t.show('Y', s=4, until=lambda: 'front.wrong_face' in t.keys()); d = t.delay('front.wrong_face'); assert t.state['cur'] == 0
        await t.show('Y', s=1.2, hand='front'); assert await t.show('B', s=4, until=lambda: t.state['cur'] == 1); return dict(correction_after_s=d, fix_accepted_after_s=t.delay('front.done'))
@scenario('03 missing part and "I am done"', 'Says that the part is missing; the step stays open')
async def _(srv):
    async with Trainee(srv) as t:
        await t.show('E', s=1.6)
        for _ in range(5): await t.cmd('check')
        await t.show('E', s=1); assert 'front.missing' in t.keys() and t.state['cur'] == 0 and t.step(0) == 'IN_PROGRESS'
@scenario('04 blocked view, then clear', 'Asks for a clearer view; passes only when it is clear')
async def _(srv):
    async with Trainee(srv) as t:
        assert await t.show('B', s=8, hand='front', until=lambda: 'clearer_view' in t.keys()) and t.state['cur'] == 0; assert await t.show('B', s=4, until=lambda: t.state['cur'] == 1)
@scenario('05 skipped first step', 'Sends the trainee back to the first wheel')
async def _(srv):
    async with Trainee(srv) as t:
        assert await t.show('E', 'Y', s=4, until=lambda: 'order' in t.keys()) and t.state['cur'] == 0; await t.show('E', 'Y', s=1.5); assert t.state['cur'] == 0
async def spoken(srv, lang, words):
    async with Trainee(srv, lang) as t:
        await t.show('E', s=1.6); out = {}; bad = []
        for w, want in words.items():
            r = await t.voice(w); out[w] = r['intent']; out.setdefault('ms', []).append(round(r['ms']))
            if r['intent'] != want: bad.append((w, r['text'], r['intent']))
        assert t.state['cur'] == 0 and t.step(0) != 'VERIFIED', 'speech must never advance a step'; assert not bad, f'misheard: {bad}'; return out
@scenario('06 Arabic voice commands', 'Repeat, help and check are recognized; none advances')
async def _(srv): return await spoken(srv, 'ar', {'أعد التعليمات': 'repeat', 'ساعدني': 'help', 'تأكد منها': 'check'})
@scenario('07 English voice commands', 'Repeat, help and check are recognized; none advances')
async def _(srv): return await spoken(srv, 'en', {'Repeat the instructions': 'repeat', 'I need help': 'help', 'Am I done?': 'check'})
@scenario('08 repeated mistakes', 'After three corrections the step is held for a supervisor, also when it is then right')
async def _(srv):
    async with Trainee(srv) as t:
        for i in range(1, 5):
            assert await t.show('Y', s=6, until=lambda: t.state['steps'][0]['attempts'] == i), f"attempt {i} not counted: {t.state['steps'][0]}"
            if i < 4: assert t.step(0) == 'CORRECTION_REQUIRED'; await t.show('Y', s=2.2, hand='front')
        assert t.step(0) == 'SUPERVISOR_REQUIRED'; await t.show('B', s=2.5); assert t.state['cur'] == 0; assert await t.act('redo') == 200; assert await t.show('B', s=4, until=lambda: t.state['cur'] == 1)
@scenario('09 speech recognition fails', 'Says that it did not hear, and buttons keep working', 'broken')
async def _(srv):
    async with Trainee(srv) as t:
        await t.show('E', s=1); r = await t.pcm((np.random.default_rng(0).normal(0, 3000, 16000)).astype(np.int16)); assert r['fail'] and 'not_heard' in t.keys()
        await t.cmd('repeat'); assert t.keys()[-1] == 'front.instruct'; assert (await t.http.post(f'/api/sessions/{t.sid}/speech?lang=en', content=b'garbage')).status_code == 400; assert await t.show('B', s=4, until=lambda: t.state['reviewing'])
async def reviewer(srv, mode):
    FakeModel.mode = mode
    async with Trainee(srv) as t:
        assert await t.show('B', s=14, until=lambda: t.step(0) == 'SUPERVISOR_REQUIRED') and t.state['cur'] == 0
        await t.show('B', s=1); assert t.state['cur'] == 0; assert await t.act('confirm') == 200 and await t.until(lambda: t.state['cur'] == 1, 2)
@scenario('10a language model hangs', 'No pass; a supervisor decides', 'broken')
async def _(srv): await reviewer(srv, 'hang')
@scenario('10b language model out of memory', 'No pass; a supervisor decides', 'broken')
async def _(srv): await reviewer(srv, 'oom')
@scenario('11 camera lost and back', 'Says so within 3 s, drops old evidence, continues after recovery')
async def _(srv):
    async with Trainee(srv) as t:
        await t.show('B', s=.7); t0 = time.perf_counter(); assert await t.until(lambda: t.state['camera'] == 'lost', 5); d = round(time.perf_counter() - t0, 2)
        await t.show('B', s=.7); assert t.state['cur'] == 0 and t.state['camera'] == 'ok'; assert await t.show('B', s=4, until=lambda: t.state['cur'] == 1); return dict(noticed_after_s=d)
@scenario('12 supervisor confirms each step', 'Nothing passes before a person confirms; an outdated confirmation is refused')
async def _(srv):
    async with Trainee(srv, policy='confirm') as t:
        await t.show('B', s=3); assert t.step(0) == 'WAITING_FOR_CONFIRMATION' and t.state['cur'] == 0; assert await t.act('confirm', t.state['epoch'] - 1) == 409; assert await t.act('confirm') == 200
        await t.show('B', 'Y', s=2.5); assert await t.act('confirm') == 200 and await t.until(lambda: t.state['status'] == 'review', 2)
@scenario('13 finished work is undone', 'Goes back to the changed step')
async def _(srv):
    async with Trainee(srv) as t:
        assert await t.show('B', s=4, until=lambda: t.state['cur'] == 1); assert await t.show('E', s=4, until=lambda: t.state['cur'] == 0) and 'undone' in t.keys(); await t.show('E', 'Y', s=2); assert t.state['status'] == 'active'
        await t.show('B', 'Y', s=3); assert t.state['status'] == 'review' or await t.show('B', 'Y', s=3, until=lambda: t.state['status'] == 'review')
@scenario('14a camera says right, model says wrong', 'No pass; a supervisor decides', 'broken')
async def _(srv): await reviewer(srv, 'not_complete')
@scenario('14b camera says wrong, model says right', 'Correction, no pass', 'broken')
async def _(srv):
    FakeModel.mode = 'complete'
    async with Trainee(srv) as t: await t.show('Y', s=4); assert t.state['cur'] == 0 and t.step(0) == 'CORRECTION_REQUIRED'
@scenario('15 late results after the step changed', 'Dropped')
async def _(srv):
    async with Trainee(srv) as t:
        old = t.state['epoch']; assert await t.show('B', s=4, until=lambda: t.state['cur'] == 1); await t.show('B', 'Y', s=2.5, epoch=old); assert t.state['status'] == 'active' and t.state['dropped']['stale_epoch'] > 5
        before = t.state['dropped']['too_old']; await t.show('B', 'Y', s=2.5, age=5000.); assert t.state['status'] == 'active' and t.state['dropped']['too_old'] > before
@scenario('16 part off center', 'Asks to move it inside the ring; no pass')
async def _(srv):
    async with Trainee(srv) as t: assert await t.show('M', s=4, until=lambda: 'front.misaligned' in t.keys()) and t.state['cur'] == 0
@scenario('17 frozen camera', 'A repeated identical live picture never passes and is reported as camera loss')
async def _(srv):
    async with Trainee(srv, mode='live') as t: await t.show('B', s=5, same=True); assert t.state['cur'] == 0 and t.state['camera'] == 'lost'
@scenario('18 almost no light', 'Asks for light; no pass')
async def _(srv):
    async with Trainee(srv) as t: assert await t.show('B', s=8, dark=True, until=lambda: {'bad_lighting', 'mat_not_visible'} & set(t.keys())) and t.state['cur'] == 0
@scenario('19 browser reload', 'Progress is kept, evidence is not')
async def _(srv):
    async with Trainee(srv) as t:
        assert await t.show('B', s=4, until=lambda: t.state['cur'] == 1); await t.show('B', 'Y', s=.7); await t.off(); t.state = None; await t.connect(); assert t.state['cur'] == 1 and t.state['camera'] == 'lost'
        await t.show('B', 'Y', s=.7); assert t.state['status'] == 'active'; assert await t.show('B', 'Y', s=4, until=lambda: t.state['status'] == 'review')
@scenario('20 server crash and restart', 'The session comes back paused with its progress', 'own')
async def _(srv):
    async with Trainee(srv) as t:
        assert await t.show('B', s=5, until=lambda: t.state['cur'] == 1); srv.stop(); t.reader.cancel(); t.state = None; await asyncio.to_thread(srv.start); await t.connect(); assert t.state['cur'] == 1 and t.state['status'] == 'paused'
        await t.cmd('resume'); assert await t.show('B', 'Y', s=5, until=lambda: t.state['status'] == 'review')


async def main(only):
    fake = ThreadingHTTPServer(('127.0.0.1', 0), FakeModel); threading.Thread(target=fake.serve_forever, daemon=True).start(); tmp = Path(tempfile.mkdtemp(prefix='basir-eval-'))
    todo = {k: v for k, v in S.items() if not only or any(k.startswith(o) for o in only)}; kinds = {v[2] for v in todo.values()}; srv = {}
    from concurrent.futures import ProcessPoolExecutor                       # drawing is slow; doing it during the scenarios would distort their timing
    with ProcessPoolExecutor(4) as ex:
        for k, v in zip(USED, ex.map(_draw, USED)): _cache[(*k, None, False)[:4] if len(k) == 2 else (*k, False)[:4]] = v
    if 'main' in kinds: srv['main'] = Server(tmp / 'main')
    if 'broken' in kinds: srv['broken'] = Server(tmp / 'broken', BASIR_REVIEWER='fake', BASIR_OLLAMA_URL=f'http://127.0.0.1:{fake.server_port}', BASIR_ASR='not-installed')
    if 'own' in kinds: srv['own'] = Server(tmp / 'own', BASIR_ASR='off')
    for x in srv.values():
        for _ in range(200):
            if httpx.get(x.url + '/api/info').json()['asr'] != 'not loaded': break
            await asyncio.sleep(.2)
    lat, res, room = [], [], dict(main=asyncio.Semaphore(3), broken=asyncio.Semaphore(1), own=asyncio.Semaphore(1))      # the fake model has one global mode, so its scenarios run one by one
    async def one(name, f, expected, where):
        async with room[where]:
            t = time.perf_counter()
            try: extra, ok, why = await asyncio.wait_for(f(srv[where]), 60), True, ''
            except Exception as e:
                import traceback
                tb = traceback.extract_tb(e.__traceback__); extra, ok, why = None, False, f"{type(e).__name__} {e} | {next((x.line for x in reversed(tb) if x.filename == __file__), '')}"[:400]
            res.append(dict(scenario=name, expected=expected, passed=ok, failure=why, measured=extra, seconds=round(time.perf_counter() - t, 1))); print('PASS' if ok else 'FAIL', name, extra or '', why, flush=True)
    real = Trainee.show
    async def show(self, *a, **k):
        try: return await real(self, *a, **k)
        finally: lat.extend(self.lat); self.lat = []
    Trainee.show = show
    try: await asyncio.gather(*(one(k, *v) for k, v in todo.items()))
    finally: [s.stop() for s in srv.values()]; fake.shutdown()
    res.sort(key=lambda r: r['scenario']); lat.sort()
    out = dict(data='SYNTHETIC pictures and voices, real server, verifier, engine, storage and speech recognition', passed=f"{sum(r['passed'] for r in res)}/{len(res)}", picture_to_answer_ms=dict(p50=round(lat[len(lat) // 2]), p95=round(lat[int(len(lat) * .95)]), n=len(lat), note='up to five sessions at once'), scenarios=res)
    print(out['passed'], out['picture_to_answer_ms'])
    if not only: (ROOT / 'results/workflow.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), 'utf8')
    sys.exit(0 if all(r['passed'] for r in res) else 1)


if __name__ == '__main__': sys.stdout.reconfigure(encoding='utf8'); asyncio.run(main(sys.argv[1:]))
