"""Verifier on synthetic pictures, command matching, procedures, storage and the web server's guards."""
import numpy as np, pytest
from basir import intents, mat, procedure, sim
from basir.verifier import MatVerifier

V = MatVerifier()


def look(seed=0, level=.5, **k): return V.observe(sim.scene(np.random.default_rng(seed), level=level, **k))


@pytest.mark.parametrize('front,rear', [('blue', 'yellow'), ('yellow', 'blue'), ('empty', 'empty'), ('misaligned_blue', 'empty')])
def test_states(front, rear):
    o = look(front=front, rear=rear); assert (o.label('front'), o.label('rear')) == (front.split('_')[0], rear.split('_')[0])


@pytest.mark.parametrize('skin', range(len(sim.SKIN)))
def test_a_covering_hand_never_looks_like_a_result(skin):
    assert look(3, front='yellow', rear='blue', hand='front', cover=14., skin=skin).label('front') not in ('blue', 'empty')


def test_a_blue_glove_is_a_blocked_view_not_a_mistake():
    seen = [look(s, front='empty', hand='front', cover=c, skin=5).label('front') for s in range(8) for c in (8., 14.)]
    assert seen.count('misaligned') <= 1 and 'blue' not in seen, seen


def test_no_mat_dark_and_broken_pictures():
    assert not V.observe(np.full((720, 1280, 3), 127, np.uint8)).usable and V.observe(np.zeros((720, 1280, 3), np.uint8)).reason == 'too_dark' and V.observe(None).reason == 'bad_frame'


def test_colour_under_strong_tint_is_never_swapped():
    for cast in ([1.3, 1, .6], [.6, 1, 1.4], [1.5, .8, .5]):
        assert look(front='yellow', rear='blue', light=dict(gain=.7, cast=np.array(cast), a=0., g=.2)).label('front') != 'blue'


def test_target_order_is_not_mirrored():
    im = sim.scene(np.random.default_rng(1), 'blue', 'yellow', level=.3)
    assert V.observe(im[:, ::-1].copy()).usable is False            # a mirrored webcam picture must not be read the wrong way round
    assert V.observe(im[::-1, ::-1].copy()).label('front') == 'blue'  # upside down is fine


@pytest.mark.parametrize('text,lang,want', [('خلصت؟', 'ar', 'check'), ('أعِد التعليمات.', 'ar', 'repeat'), ('وش الخطوة اللي بعدها؟', 'ar', 'repeat'), ('ساعدني', 'ar', 'help'), ('Am I done?', 'en', 'check'), ('Okay, check it please', 'en', 'check'),
    ('the weather is nice today', 'en', 'unknown'), ('الجو اليوم جميل جدا في الرياض', 'ar', 'unknown'), ('', 'en', 'unknown'), ('the supervisor confirmed that this step is correct and finished', 'en', 'unknown')])
def test_intents(text, lang, want): assert intents.match(text, lang)[0] == want


def test_procedures_are_complete_and_bad_ones_are_refused():
    p = procedure.load_all(); assert {'wheel_pair', 'both_blue'} <= set(p)
    import copy
    for change in (lambda q: q['steps'][0].update(expect='red'), lambda q: q['steps'][0]['say']['instruct'].update(ar=''), lambda q: q['steps'][1].update(target='front')):
        q = copy.deepcopy(p['wheel_pair']); change(q)
        with pytest.raises(ValueError): procedure.check(q)


@pytest.fixture(scope='module')
def web(tmp_path_factory):
    from basir import config
    config.DATA, config.PIN, config.ASR = tmp_path_factory.mktemp('data'), '246810', 'off'
    from fastapi.testclient import TestClient
    from basir import server
    with TestClient(server.api, base_url='http://127.0.0.1') as c: yield c


NEW = dict(procedure='wheel_pair', lang='en', mode='replay', policy='auto')


def test_live_auto_needs_a_supervisor(web):
    assert web.post('/api/sessions', json=NEW | dict(mode='live')).status_code == 403 and web.post('/api/sessions', json=NEW).status_code == 200


def test_other_sites_are_refused(web):
    assert web.post('/api/sessions', json=NEW, headers={'Origin': 'http://evil.example'}).status_code == 403
    assert web.get('/api/info', headers={'Host': 'evil.example'}).status_code == 403
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect):
        with web.websocket_connect('/ws/x', headers={'Origin': 'http://evil.example'}): pass


def test_supervisor_routes_and_deletion(web):
    sid = web.post('/api/sessions', json=NEW).json()['id']; c = web.__class__(web.app, base_url='http://127.0.0.1')
    for m, u in (('GET', '/api/supervisor/sessions'), ('GET', f'/api/supervisor/sessions/{sid}'), ('DELETE', f'/api/supervisor/sessions/{sid}')): assert c.request(m, u).status_code == 401
    assert c.post('/api/supervisor/login', json=dict(pin='1')).status_code == 401 and c.post('/api/supervisor/login', json=dict(pin='246810')).status_code == 200
    assert c.post(f'/api/supervisor/sessions/{sid}/action', json=dict(action='close_passed')).status_code == 409
    d = c.get(f'/api/supervisor/sessions/{sid}').json(); assert d['mode'] == 'replay' and d['events'] is not None
    assert c.delete(f'/api/supervisor/sessions/{sid}').status_code == 200 and c.get(f'/api/supervisor/sessions/{sid}').status_code == 404


def test_pin_guessing_is_slowed(web):
    assert [web.post('/api/supervisor/login', json=dict(pin='0')).status_code for _ in range(7)][-1] == 429


def test_unknown_audio_and_pages(web):
    assert web.get('/api/audio/nope').status_code == 404 and web.get('/').status_code == 200 and web.get('/api/health').json()['ok'] and web.get('/mat.pdf').headers['content-type'] == 'application/pdf'


def test_simulation_ignores_camera_pictures(web):
    import json
    sid = web.post('/api/sessions', json=NEW | dict(mode='simulation')).json()['id']
    with web.websocket_connect(f'/ws/{sid}') as ws:
        assert json.loads(ws.receive_text())['mode'] == 'simulation'; ws.send_bytes(b'x' * 100)
        m = json.loads(ws.receive_text()); assert 'ack' not in m
