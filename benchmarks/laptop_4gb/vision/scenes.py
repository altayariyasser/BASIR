"""Deterministic SYNTHETIC wheel-on-axle attempts (smoke-test data only).

Each clip is one attempt at "mount the wheel on the axle":
  missing part -> (optionally) incorrect placement -> (optionally) hand obscures view -> correct.
Some clips end early while still incorrect/missing (premature completion claims).
Labels: 0 correct/complete, 1 incorrect placement, 2 part missing, 3 view obscured (unclear).
Splits are by whole clip: clip % 5 in {0,1,2} train, 3 val, 4 test.
"""
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

LABELS = {0: 'correct', 1: 'incorrect', 2: 'missing', 3: 'obscured'}
N_CLIPS = 120


def split_of(clip):
    return {0: 'train', 1: 'train', 2: 'train', 3: 'val', 4: 'test'}[clip % 5]


def clip_states(rng):
    s = [2] * rng.randint(1, 3)
    if rng.random() < 0.65:
        s += [1] * rng.randint(2, 4)
    if rng.random() < 0.4:
        s += [3] * rng.randint(1, 2)
    if rng.random() < 0.15:               # premature claim: attempt ends while still open
        return s
    if rng.random() < 0.3:                # recovery after obscured view may reveal an error again
        s += [1] * rng.randint(1, 2)
    return s + [0] * rng.randint(2, 4)


def draw(rng, scene, state):
    bg, a, b, radius, offset, hub = scene
    im = Image.new('RGB', (224, 224), bg)
    d = ImageDraw.Draw(im)
    x, y = a + rng.randint(-8, 8), b + rng.randint(-8, 8)
    d.rectangle((0, y - 12, 223, y + 12), '#77797d')

    def disc(cx, cy, r, c):
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=c)
    wheel_present = state in (0, 1) or (state == 3 and rng.random() < 0.5)   # obscured: wheel may or may not be there
    if wheel_present:
        cx = x + (offset if state == 1 else 0)
        disc(cx, y, radius, '#24252a'); disc(cx, y, radius - 12, hub); disc(cx, y, 9, '#343846')
    disc(x, y, 6, '#db9630')                                              # axle end
    if state == 3:
        hx = x + rng.randint(-10, 10)
        d.rounded_rectangle((hx - 40, 0, hx + 35, 223), 18, '#cb9871')    # hand over the axle
    im = im.filter(ImageFilter.GaussianBlur(rng.uniform(0, 1.2)))
    arr = np.asarray(im).astype(np.float32) * rng.uniform(0.75, 1.2)
    arr += np.random.default_rng(rng.randint(0, 2**31)).normal(0, 6, arr.shape)
    return np.clip(arr, 0, 255).astype(np.uint8)


def generate(n_clips=N_CLIPS, seed=42):
    """Yields (image uint8 224x224x3, label, clip id, frame index within clip)."""
    rng = random.Random(seed)
    for clip in range(n_clips):
        scene = (tuple(rng.randint(110, 225) for _ in range(3)), rng.randint(80, 144), rng.randint(85, 139),
                 rng.randint(28, 45), rng.choice([-1, 1]) * rng.randint(14, 34),
                 rng.choice(['#c0c8d4', '#d4c0c0', '#c0d4c4']))
        for i, state in enumerate(clip_states(rng)):
            yield draw(rng, scene, state), state, clip, i
