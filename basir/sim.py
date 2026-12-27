"""SYNTHETIC camera pictures of the mat. Used by simulation mode and tests only; never evidence about a real camera."""
import cv2
import numpy as np
from . import mat

PX = 4
BASE = mat.draw(PX)
SKIN = [(236, 188, 153), (198, 134, 95), (141, 85, 54), (88, 56, 38), (224, 172, 125), (60, 90, 160), (40, 40, 40), (230, 230, 235)]  # last three: gloves and sleeves


def scene(rng, front='empty', rear='empty', hand=None, level=1., offset=None, camera=None, light=None, skin=None, cover=None, info=None):
    """front/rear: empty | blue | yellow | misaligned_blue | misaligned_yellow. hand: None | front | rear. level 0..1.5 scales disturbance."""
    im = BASE.copy()
    for t, s in dict(front=front, rear=rear).items():
        if s == 'empty': continue
        cx, cy = mat.TARGETS[t]
        a = rng.uniform(0, 2 * np.pi)
        d = rng.uniform(13, 24) if s.startswith('misaligned') else rng.uniform(0, 3.5)
        if offset is not None and not s.startswith('misaligned'): a, d = offset
        c = np.array(mat.RGB[s.split('_')[-1]], float) * rng.uniform(.92, 1.06, 3)
        p = (int((cx + d * np.cos(a)) * PX), int((cy + d * np.sin(a)) * PX))
        cv2.circle(im, p, mat.DISC_R * PX, tuple(int(v) for v in np.clip(c, 0, 255)), -1, cv2.LINE_AA)
    if hand:
        before = im.copy()
        cx, cy = mat.TARGETS[hand]
        col = np.array(SKIN[rng.integers(len(SKIN)) if skin is None else skin], float) * rng.uniform(.85, 1.1)
        col = tuple(int(v) for v in np.clip(col, 0, 255))
        a = rng.uniform(np.pi * .15, np.pi * .85)
        reach = rng.uniform(-10, 22) if cover is None else cover
        tip = np.array([cx - reach * np.cos(a) + rng.uniform(-8, 8), cy - reach * np.sin(a)])
        far = tip + 260 * np.array([np.cos(a), np.sin(a)])
        n = np.array([-np.sin(a), np.cos(a)])
        cv2.line(im, tuple(((tip + 25 * (far - tip) / 260) * PX).astype(int).tolist()), tuple((far * PX).astype(int).tolist()), col, int(rng.uniform(45, 70) * PX), cv2.LINE_AA)
        for f in np.linspace(-24, 24, 4):
            q = tip + n * f
            cv2.line(im, tuple((q * PX).astype(int).tolist()), tuple(((q + 60 * (far - tip) / 260) * PX).astype(int).tolist()), col, int(rng.uniform(12, 16) * PX), cv2.LINE_AA)
        if info is not None:                 # how much of the target circle the hand really hides
            yy, xx = np.mgrid[:im.shape[0], :im.shape[1]]
            m = np.hypot(xx / PX - cx, yy / PX - cy) < mat.RING_OUT
            info['covered'] = float((im != before).any(-1)[m].mean())
    w, h = 1280, 720
    if camera is None: camera = rng.uniform(-1, 1, 11)
    k = camera
    s = (.80 + .10 * k[8]) * h / mat.H if level <= 1 else (.70 + .16 * k[8]) * h / mat.H
    q = np.float32([(-mat.W / 2, -mat.H / 2), (mat.W / 2, -mat.H / 2), (mat.W / 2, mat.H / 2), (-mat.W / 2, mat.H / 2)]) * s
    r = np.deg2rad(9 * level * k[9])
    q = q @ np.float32([[np.cos(r), np.sin(r)], [-np.sin(r), np.cos(r)]]) + (w / 2, h / 2)
    q += k[:8].reshape(4, 2) * 34 * level
    src = np.float32([(0, 0), (mat.W * PX, 0), (mat.W * PX, mat.H * PX), (0, mat.H * PX)])
    M = cv2.getPerspectiveTransform(src, np.float32(q))
    table = np.array([(118, 92, 70), (170, 170, 175), (60, 62, 68)][int(abs(k[10]) * 2.99)], float)
    out = cv2.warpPerspective(im, M, (w, h), flags=cv2.INTER_AREA, borderValue=tuple(table)).astype(np.float32)
    if light is None:
        light = dict(gain=rng.uniform(1 - .5 * level, 1.05), cast=1 + rng.uniform(-.16, .16, 3) * level, a=rng.uniform(0, 6.28), g=rng.uniform(0, .4) * level)
    yy, xx = np.mgrid[-1:1:h * 1j, -1:1:w * 1j].astype(np.float32)
    out *= (1 + light['g'] * (np.float32(np.cos(light['a'])) * xx + np.float32(np.sin(light['a'])) * yy))[..., None] * (light['gain'] * light['cast']).astype(np.float32)
    b = rng.uniform(0, 1.6) * level
    if b > .3: out = cv2.GaussianBlur(out, (0, 0), b)
    out += rng.standard_normal(out.shape, np.float32) * np.float32(rng.uniform(1, 7) * max(level, .3))
    ok, j = cv2.imencode('.jpg', np.clip(out, 0, 255).astype(np.uint8)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, int(rng.integers(60, 93))])
    return cv2.imdecode(j, 1)
