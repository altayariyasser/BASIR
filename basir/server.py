"""Local web server. All session state changes happen on the event loop, one at a time; slow work runs in threads
and comes back with the epoch it belongs to. Start: python -m basir"""
import asyncio, base64, collections, contextlib, hashlib, json, logging, logging.handlers, secrets, struct, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
import cv2
import numpy as np
from fastapi import Cookie, Depends, FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import Literal
from . import config, intents, llm, sim, speech
from .engine import Engine
from .procedure import all_sentences, load_all
from .store import Store
from .verifier import MatVerifier

STATIC = Path(__file__).parent / 'static'
log = logging.getLogger('basir')
MAX_FRAME, FRAME_TIMEOUT = 3_000_000, 2.0


def setup_log():
    d = config.DATA / 'logs'; d.mkdir(parents=True, exist_ok=True)
    h = logging.handlers.RotatingFileHandler(d / 'basir.jsonl', maxBytes=5_000_000, backupCount=3, encoding='utf8')
    h.setFormatter(logging.Formatter('%(message)s')); log.addHandler(h); log.setLevel(logging.INFO)


def note(kind, **k): log.info(json.dumps(dict(at=round(time.time(), 3), kind=kind) | k, ensure_ascii=False))


def key_of(lang, text): return hashlib.sha256(f'{lang}|{text}'.encode()).hexdigest()[:24]


class Live:
    """One open session: engine, browser connection and newest picture (in memory only)."""
    def __init__(self, sid, engine, mode, images):
        self.sid, self.engine, self.mode, self.images = sid, engine, mode, images
        self.ws, self.jpeg, self.verifier, self.last_hash = None, None, MatVerifier(), None
        self.scene, self.sim_task = dict(front='empty', rear='empty', hand=None), None
        self.ms, self.errors, self.failing, self.frozen = collections.deque(maxlen=300), 0, 0, 0


class App:
    def __init__(self):
        self.procedures, self.live, self.tokens, self.fails = load_all(), {}, {}, collections.deque(maxlen=20)
        self.store, self.voice, self.ears = Store(), speech.Voice(), speech.Recognizer()
        self.texts = {key_of(l, t): (l, t) for l, t in all_sentences()}
        self.vision_pool, self.ear_pool, self.model_pool, self.voice_pool = (ThreadPoolExecutor(n) for n in (3, 1, 2, 1))
        self.tasks = set()

    def spawn(self, coro):
        t = asyncio.create_task(coro); self.tasks.add(t)
        def done(t):
            self.tasks.discard(t)
            if not t.cancelled() and t.exception(): note('task_error', error=repr(t.exception()))
        t.add_done_callback(done); return t

    def open(self, sid):
        if sid in self.live: return self.live[sid]
        r = self.store.get(sid)
        if not r: raise HTTPException(404, 'no such session')
        try: e = Engine.restore(self.procedures[r['snapshot']['procedure']], r['snapshot'], time.monotonic())
        except (KeyError, ValueError) as x: raise HTTPException(409, f'this session cannot be continued: {x}')
        self.live[sid] = Live(sid, e, r['mode'], bool(r['images'])); return self.live[sid]

    async def flush(self, s, extra=None):
        """Save what happened, then tell the browser. Nothing is announced before it is stored."""
        ev = s.engine.drain()
        if ev:
            self.store.save(s.sid, s.engine.snapshot(), ev)
            for e in ev:
                note('session', session=s.sid, event=e['kind'], step=e.get('step'), epoch=e.get('epoch'))
                if e['kind'] in ('verified', 'mistake', 'visually_correct') and s.images and config.KEEP_IMAGES and s.jpeg:
                    self.store.picture(s.sid, f"{int(time.time() * 1000)}-{e['step']}-{e['kind']}.jpg", s.jpeg)
                if e['kind'] == 'second_opinion_wanted': self.spawn(self.second_opinion(s, e['token'], s.jpeg))
        if s.ws:
            say = [dict(text=e['text'], lang=e['lang'], key=e['key'], audio=f"/api/audio/{key_of(e['lang'], e['text'])}") for e in ev if e['kind'] == 'say']
            with contextlib.suppress(Exception): await s.ws.send_text(json.dumps(dict(type='state', state=s.engine.view(), say=say, mode=s.mode) | (extra or {}), ensure_ascii=False))

    async def frame(self, s, jpeg, epoch, age_s):
        """Verify one picture. Returns after the engine has seen it, so a slow machine lowers the frame rate instead of building a queue."""
        now = time.monotonic(); captured = now - max(0., age_s)
        h = hashlib.sha1(jpeg).digest()
        if s.mode == 'live' and h == s.last_hash: s.frozen += 1; return             # a real sensor never repeats itself: treat as no picture
        s.last_hash = h; s.engine.frame_arrived(now)
        def work():
            im = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
            return s.verifier.observe(im)
        try: o = await asyncio.wait_for(asyncio.get_running_loop().run_in_executor(self.vision_pool, work), FRAME_TIMEOUT)
        except Exception as e:
            s.errors += 1; s.failing += 1; s.verifier = MatVerifier(); note('vision_error', session=s.sid, error=type(e).__name__)
            if s.failing >= 3: s.engine.camera_failed('the picture check is not working', time.monotonic())
            return
        s.failing = 0; s.jpeg = jpeg; done = time.monotonic(); s.ms.append((done - now) * 1000)
        s.engine.observe({t: x.label for t, x in o.targets.items()}, epoch, captured, done, o.reason)

    async def second_opinion(self, s, token, jpeg):
        step = s.engine.step
        v = await asyncio.get_running_loop().run_in_executor(self.model_pool, llm.second_opinion, jpeg, step['target'], step['expect']) if jpeg else 'error'
        s.engine.second_opinion_result(token, v, time.monotonic()); await self.flush(s)

    async def simulate(self, s):
        rng = np.random.default_rng(); cam = rng.uniform(-1, 1, 11); off = (0., 1.)
        while s.ws and s.engine.status != 'closed':
            t = time.monotonic(); ep = s.engine.epoch
            if not s.scene.get('off'):
                a = {k: s.scene[k] for k in ('front', 'rear', 'hand')}
                im = await asyncio.get_running_loop().run_in_executor(self.vision_pool, lambda: cv2.imencode('.jpg', sim.scene(rng, **a, level=.4, camera=cam, offset=off, cover=12., skin=0))[1].tobytes())
                await self.frame(s, im, ep, time.monotonic() - t)
                await self.flush(s, dict(picture=base64.b64encode(im).decode()))
            await asyncio.sleep(max(.02, .2 - (time.monotonic() - t)))

    async def clock(self):
        n = 0
        while True:
            await asyncio.sleep(.5); n += 1
            for s in list(self.live.values()):
                try:
                    s.engine.tick(time.monotonic())
                    if s.engine.events: await self.flush(s)
                    if not s.ws and s.engine.status in ('closed', 'review') and not s.engine.events: self.live.pop(s.sid, None)
                except Exception as e: note('tick_error', session=s.sid, error=repr(e))
            if n % 7200 == 1: note('expired', sessions=self.store.expire(config.RETENTION_DAYS))


A: App = None


@contextlib.asynccontextmanager
async def life(app):
    global A
    setup_log(); A = App(); c = asyncio.create_task(A.clock())
    MatVerifier().observe(sim.scene(np.random.default_rng(0), 'blue', 'yellow', level=.3))       # the first call is slow; do it before anyone waits
    A.ear_pool.submit(A.ears.load)                # loads and warms up in the background
    note('started'); yield
    c.cancel(); note('stopped')


api = FastAPI(title='BASIR', lifespan=life, docs_url=None, redoc_url=None, openapi_url=None)
LOCAL = {'127.0.0.1', 'localhost', '[::1]', 'testserver'}


def host_ok(h): return h.rsplit(':', 1)[0] in LOCAL | {config.HOST} if not h.endswith(']') else h in LOCAL
def origin_ok(o, h): return o is None or urlsplit(o).netloc == h


@api.middleware('http')
async def guard(r: Request, call):
    """Refuses requests that other web sites could trigger in this browser."""
    if not host_ok(r.headers.get('host', '')) or (r.method != 'GET' and not origin_ok(r.headers.get('origin'), r.headers['host'])): return JSONResponse(dict(detail='refused'), 403)
    if int(r.headers.get('content-length') or 0) > 1_000_000: return JSONResponse(dict(detail='too large'), 413)
    x = await call(r)
    x.headers.update({'Content-Security-Policy': "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'", 'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer', 'Cache-Control': 'no-store'})
    return x


# ---- trainee
class New(BaseModel):
    procedure: str
    lang: Literal['ar', 'en'] = 'ar'
    mode: Literal['live', 'replay', 'simulation']
    policy: Literal['auto', 'confirm'] = 'confirm'
    trainee: str = Field('', max_length=60)
    images: bool = False


def is_supervisor(basir_sup: str = Cookie('')): return A.tokens.get(basir_sup, 0) > time.time()


@api.get('/api/info')
def info(): return dict(procedures=[{k: p[k] for k in ('id', 'title', 'summary')} | dict(steps=len(p['steps'])) for p in A.procedures.values()], voices=A.voice.available(), asr=A.ears.state, questions=bool(config.LLM), second_opinion=bool(config.REVIEWER), keeps_images=config.KEEP_IMAGES)


@api.post('/api/sessions')
def new(b: New, sup=Depends(is_supervisor)):
    if b.procedure not in A.procedures: raise HTTPException(404, 'unknown procedure')
    if b.mode == 'live' and b.policy == 'auto' and not sup: raise HTTPException(403, 'Only a signed-in supervisor can start a live session without per-step confirmation. It has not been validated with a real camera.')
    sid = secrets.token_urlsafe(12)
    e = Engine(A.procedures[b.procedure], b.lang, b.policy, now=time.monotonic(), second_opinion=bool(config.REVIEWER))
    A.store.create(sid, b.mode, b.trainee.strip(), b.images and config.KEEP_IMAGES, e.snapshot())
    A.live[sid] = Live(sid, e, b.mode, b.images and config.KEEP_IMAGES)
    return dict(id=sid)


@api.websocket('/ws/{sid}')
async def socket(ws: WebSocket, sid: str):
    h = ws.headers.get('host', '')
    if not host_ok(h) or not origin_ok(ws.headers.get('origin'), h): return await ws.close(1008)
    await ws.accept()
    try: s = A.open(sid)
    except HTTPException as e: await ws.send_text(json.dumps(dict(type='error', detail=e.detail))); return await ws.close(4404)
    old, s.ws = s.ws, ws
    if old:
        with contextlib.suppress(Exception): await old.close(4000)                 # the same session in another tab: newest wins
    if s.mode == 'simulation':
        if s.sim_task: s.sim_task.cancel()
        s.sim_task = A.spawn(A.simulate(s))
    await A.flush(s)
    try:
        while True:
            m = await ws.receive()
            if m['type'] == 'websocket.disconnect': break
            if (b := m.get('bytes')) is not None:
                if s.mode == 'simulation' or s.ws is not ws: continue              # simulation never mixes with camera pictures
                if 12 < len(b) <= MAX_FRAME:
                    ep, age = struct.unpack('<Id', b[:12])
                    if 0 <= age < 60_000: await A.frame(s, b[12:], ep, age / 1000)
                await A.flush(s, dict(ack=True)); continue
            try: d = json.loads(m['text']); kind = d['type']
            except (ValueError, KeyError, TypeError): continue
            t = time.monotonic()
            if kind == 'command' and d.get('intent') in (*intents.PHRASES, 'unknown'): s.engine.command(d['intent'], t)
            elif kind == 'camera_failed': s.engine.camera_failed(str(d.get('why', ''))[:80], t)
            elif kind == 'lang' and d.get('lang') in ('ar', 'en'): s.engine.lang = d['lang']
            elif kind == 'scene' and s.mode == 'simulation':
                for k, ok in dict(front=(*FACES,), rear=(*FACES,), hand=(None, 'front', 'rear'), off=(True, False)).items():
                    if k in d and d[k] in ok: s.scene[k] = d[k]
            await A.flush(s)
    except (WebSocketDisconnect, RuntimeError): pass
    finally:
        if s.ws is ws:
            s.ws = None; s.engine.camera_failed('browser disconnected', time.monotonic()); await A.flush(s)


FACES = ('empty', 'blue', 'yellow', 'misaligned_blue', 'misaligned_yellow')


@api.post('/api/sessions/{sid}/speech')
async def hear(sid: str, r: Request, lang: Literal['ar', 'en']):
    s = A.open(sid); asked = s.engine.epoch
    try: pcm = speech.read_wav(await r.body())
    except Exception as e: raise HTTPException(400, f'bad recording: {e}')
    text, ms, fail = '', None, None
    try: text, ms = await asyncio.wait_for(asyncio.get_running_loop().run_in_executor(A.ear_pool, A.ears.transcribe, pcm, lang), config.ASR_TIMEOUT)
    except asyncio.TimeoutError: fail = 'timeout'
    except Exception as e: fail = f'{type(e).__name__}: {A.ears.state}'
    intent, score = intents.match(text, lang) if text else ('unknown', 0.)
    note('speech', session=sid, intent=intent, score=round(score, 2), ms=ms and round(ms), fail=fail)      # the words are not logged
    if fail: s.engine.command('unknown', time.monotonic()); await A.flush(s)
    elif text and intent == 'unknown' and len(text.split()) >= 3 and config.LLM: await answer(s, text, lang)
    elif text and not (intent in ('check',) and asked != s.engine.epoch): s.engine.command(intent, time.monotonic()); await A.flush(s)
    return dict(text=text, intent=intent if text else None, ms=ms, fail=fail)


async def answer(s, q, lang):
    """A free question. The reply is an explanation; it is shown as AI text and cannot change the step."""
    step, seen = s.engine.step, s.engine.seen()
    t = await asyncio.get_running_loop().run_in_executor(A.model_pool, llm.explain, q, step, seen.get(step['id']), lang)
    if s.engine.status != 'active' or s.engine.step is not step: return None          # the trainee has moved on
    if not t: s.engine.command('help', time.monotonic()); await A.flush(s); return None
    A.texts[key_of(lang, t)] = (lang, t)
    if len(A.texts) > 1000: A.texts.pop(next(k for k in A.texts if A.texts[k] not in SENTENCES))
    s.engine.emit('ai_answer', time.monotonic(), text=t); await A.flush(s, dict(ai=dict(text=t, lang=lang, audio=f'/api/audio/{key_of(lang, t)}'))); return t


SENTENCES = set(all_sentences())


class Ask(BaseModel): text: str = Field(min_length=1, max_length=300)


@api.post('/api/sessions/{sid}/ask')
async def ask(sid: str, b: Ask):
    s = A.open(sid); lang = 'ar' if any('\u0600' <= c <= '\u06ff' for c in b.text) else 'en'
    i, _ = intents.match(b.text, lang)
    if i != 'unknown': s.engine.command(i, time.monotonic()); await A.flush(s); return dict(intent=i)
    return dict(intent='unknown', answer=await answer(s, b.text, lang))


@api.get('/api/audio/{key}')
async def audio(key: str):
    if key not in A.texts: raise HTTPException(404)
    l, t = A.texts[key]
    try: b = await asyncio.wait_for(asyncio.get_running_loop().run_in_executor(A.voice_pool, A.voice.wav, t, l), 10)
    except Exception as e: note('voice_error', error=type(e).__name__); raise HTTPException(503, 'voice not available')
    return Response(b, media_type='audio/wav')


@api.get('/api/health')
def health():
    import psutil
    s = list(A.live.values()); ms = sorted(x for v in s for x in v.ms); gpu = None
    with contextlib.suppress(Exception):
        import subprocess
        gpu = subprocess.run(['nvidia-smi', '--query-gpu=name,memory.used,memory.total', '--format=csv,noheader'], capture_output=True, text=True, timeout=3).stdout.strip()
    return dict(ok=True, asr=A.ears.state, voices=A.voice.available(), questions=config.LLM or 'off', second_opinion=config.REVIEWER or 'off', open_sessions=len(s),
                vision_ms=dict(p50=round(ms[len(ms) // 2], 1), p95=round(ms[int(len(ms) * .95)], 1), n=len(ms)) if ms else None, vision_errors=sum(v.errors for v in s), repeated_frames=sum(v.frozen for v in s),
                dropped={v.sid[:4]: v.engine.dropped for v in s}, ram_free_gib=round(psutil.virtual_memory().available / 2**30, 1), gpu=gpu)


# ---- supervisor
class Login(BaseModel): pin: str = Field(max_length=40)


@api.post('/api/supervisor/login')
def login(b: Login):
    t = time.time()
    if sum(x > t - 60 for x in A.fails) >= 5: raise HTTPException(429, 'Too many attempts. Wait a minute.')
    if not secrets.compare_digest(b.pin.encode(), config.PIN.encode()): A.fails.append(t); raise HTTPException(401, 'Wrong PIN')
    k = secrets.token_urlsafe(24); A.tokens[k] = t + 8 * 3600
    r = JSONResponse(dict(ok=True)); r.set_cookie('basir_sup', k, max_age=8 * 3600, httponly=True, samesite='strict'); return r


def need_supervisor(ok=Depends(is_supervisor)):
    if not ok: raise HTTPException(401, 'sign in first')


sup = dict(dependencies=[Depends(need_supervisor)])


@api.post('/api/supervisor/logout')
def logout(basir_sup: str = Cookie('')): A.tokens.pop(basir_sup, None); return dict(ok=True)


@api.get('/api/supervisor/sessions', **sup)
def sessions(): return [dict(id=r['id'], created=r['created'], mode=r['mode'], trainee=r['trainee'], live=r['id'] in A.live and bool(A.live[r['id']].ws), snapshot=A.live[r['id']].engine.snapshot() if r['id'] in A.live else r['snapshot']) for r in A.store.list()]


@api.get('/api/supervisor/sessions/{sid}', **sup)
def session(sid: str):
    r = A.store.get(sid)
    if not r: raise HTTPException(404)
    ev = A.store.events(sid); s = A.live.get(sid); d = s.engine.snapshot() if s else r['snapshot']
    names = {x['id']: x for x in A.procedures[d['procedure']]['steps']} if d['procedure'] in A.procedures else {}
    return dict(id=sid, mode=r['mode'], trainee=r['trainee'], created=r['created'], live=bool(s and s.ws), snapshot=d, view=s.engine.view() if s else None, titles={k: v['title'] for k, v in names.items()}, events=ev, pictures=A.store.pictures(sid),
                summary=dict(mistakes=sum(e['kind'] == 'mistake' for e in ev), undone=sum(e['kind'] == 'undone' for e in ev), help=sum(e['kind'] == 'command' and e['intent'] == 'help' for e in ev), checks=sum(e['kind'] == 'command' and e['intent'] == 'check' for e in ev),
                             camera_losses=sum(e['kind'] == 'camera' and e['state'] == 'lost' for e in ev), seconds=round(ev[-1]['at'] - r['created']) if ev else 0))


@api.get('/api/supervisor/sessions/{sid}/frame', **sup)
def newest(sid: str):
    s = A.live.get(sid)
    if not s or not s.jpeg: raise HTTPException(404)
    return Response(s.jpeg, media_type='image/jpeg')


@api.get('/api/supervisor/sessions/{sid}/pictures/{name}', **sup)
def picture(sid: str, name: str):
    if name not in A.store.pictures(sid): raise HTTPException(404)
    return FileResponse(A.store.images / sid / name)


class Act(BaseModel):
    action: Literal['confirm', 'redo', 'close_passed', 'close_failed']
    epoch: int | None = None
    note: str = Field('', max_length=300)


@api.post('/api/supervisor/sessions/{sid}/action', **sup)
async def act(sid: str, b: Act):
    s = A.open(sid)
    if not s.engine.supervisor(b.action, time.monotonic(), b.epoch, b.note): raise HTTPException(409, 'The session has changed since you looked. Check it again.')
    await A.flush(s); return s.engine.view()


@api.delete('/api/supervisor/sessions/{sid}', **sup)
async def remove(sid: str):
    s = A.live.pop(sid, None)
    if s and s.ws:
        with contextlib.suppress(Exception): await s.ws.close(4404)
    if not A.store.delete(sid): raise HTTPException(404)
    return dict(ok=True)


@api.get('/mat.pdf')
def pdf():
    f = config.DATA / 'basir-mat.pdf'
    if not f.exists():
        from .mat import save_pdf
        save_pdf(f)
    return FileResponse(f, media_type='application/pdf')


@api.get('/')
def home(): return FileResponse(STATIC / 'index.html')
@api.get('/supervisor')
def boss(): return FileResponse(STATIC / 'supervisor.html')
api.mount('/static', StaticFiles(directory=STATIC), name='static')
