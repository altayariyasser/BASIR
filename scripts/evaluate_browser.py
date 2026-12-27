"""Drives the real web page in Microsoft Edge with a fake webcam that plays a SYNTHETIC mat video, in Arabic and with a supervisor.
Checks getUserMedia, the picture loop, sound, right-to-left layout and per-step confirmation. Saves screenshots to results/."""
import json, sys, tempfile, time; sys.stdout.reconfigure(encoding='utf8')
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import cv2, evaluate_workflow as W
from playwright.sync_api import sync_playwright

tmp = Path(tempfile.mkdtemp(prefix='basir-browser-')); cam = tmp / 'cam.mjpeg'
parts = [('E', 'E', None, 10), ('Y', 'E', None, 10), ('Y', 'E', 'front', 4), ('B', 'E', None, 22), ('B', 'Y', None, 40)]      # seconds
with cam.open('wb') as f:
    for a, b, h, s in parts:
        P = W.pictures(a, b, h)
        for i in range(s * 10): f.write(P[i % 8])
srv = W.Server(tmp / 'data', BASIR_ASR='off'); out = {}; errors = []
try:
    with sync_playwright() as p:
        b = p.chromium.launch(channel='msedge', args=['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', f'--use-file-for-fake-video-capture={cam}', '--autoplay-policy=no-user-gesture-required'])
        c = b.new_context(viewport=dict(width=1280, height=800)); g = c.new_page(); g.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None); g.on('pageerror', lambda e: errors.append(str(e)))
        g.goto(srv.url); g.wait_for_selector('#procs input'); g.screenshot(path=W.ROOT / 'results/ui_start_ar.png', full_page=True); out['rtl'] = g.evaluate('document.documentElement.dir') == 'rtl'
        g.click('#setup button.main'); s = c.new_page(); s.on('pageerror', lambda e: errors.append(str(e))); s.goto(srv.url + '/supervisor'); s.fill('#pin', W.PIN); s.click('#login button'); s.click('#list button')
        t = time.time(); g.wait_for_selector('#steps li.CORRECTION_REQUIRED', timeout=40000); out['mistake_shown_s'] = round(time.time() - t, 1); g.screenshot(path=W.ROOT / 'results/ui_mistake_ar.png'); out['correction'] = g.inner_text('#now')
        for i in range(2):
            s.wait_for_selector('text=Confirm this step', timeout=45000)
            if not i: s.screenshot(path=W.ROOT / 'results/ui_supervisor.png')
            s.click('text=Confirm this step'); g.wait_for_selector(f'#steps li.VERIFIED >> nth={i}', timeout=8000)
        s.wait_for_selector('text=Pass the session', timeout=8000); s.click('text=Pass the session'); g.wait_for_selector('#again:not([hidden])', timeout=8000); out['finished'] = True
        out['sound_ok'] = g.evaluate("fetch('/api/info').then(r=>r.json()).then(i=>i.voices.ar&&i.voices.en)")
        g.set_viewport_size(dict(width=390, height=800)); out['phone_width_overflow_px'] = g.evaluate('document.documentElement.scrollWidth-innerWidth'); b.close()
finally: srv.stop()
out['console_errors'] = errors; print(json.dumps(out, ensure_ascii=False, indent=1)); (W.ROOT / 'results/browser.json').write_text(json.dumps(out | dict(data='SYNTHETIC video through a fake webcam in Microsoft Edge'), ensure_ascii=False, indent=1), 'utf8')
sys.exit(0 if out.get('finished') and not errors else 1)
