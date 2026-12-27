"""Printed work mat: geometry in millimetres (A4 landscape), drawing, and the printable PDF.

The mat is what makes verification tractable. Four ArUco markers locate it from any angle, each target sits
inside a black and white guide ring that must be fully visible, and an empty target shows a checker pattern,
so "empty" and "unobstructed" are both things the camera can positively see.
"""
import cv2
import numpy as np

W, H = 297, 210
MARKER = 28
MARKERS = {0: (10, 10), 1: (W - 10 - MARKER, 10), 2: (W - 10 - MARKER, H - 10 - MARKER), 3: (10, H - 10 - MARKER)}  # top-left corner
TARGETS = {'rear': (100, 118), 'front': (197, 118)}   # centres
DISC_R, RING_IN, RING_OUT, SEGMENTS, CHECK = 28, 33, 41, 24, 7
PATCH = 16
PATCHES = {'blue': (125, 40), 'yellow': (172, 40)}    # centres
RGB = {'blue': (25, 75, 200), 'yellow': (250, 205, 20)}
DICT = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)


def marker_corners(i):
    x, y = MARKERS[i]
    return np.float32([(x, y), (x + MARKER, y), (x + MARKER, y + MARKER), (x, y + MARKER)])


def grid(size_mm, px):
    """Offsets from a target centre in mm for a square patch of size_mm at px pixels per mm: x, y, radius, segment index."""
    n = int(size_mm * px)
    a = (np.arange(n) + .5) / px - size_mm / 2
    x, y = np.meshgrid(a, a)
    seg = np.floor((np.arctan2(y, x) % (2 * np.pi)) / (2 * np.pi / SEGMENTS)).astype(int) % SEGMENTS
    return x, y, np.hypot(x, y), seg


def checker(x, y):
    return (np.floor(x / CHECK) + np.floor(y / CHECK)) % 2 == 0      # True = dark


def draw(px=4, labels=True):
    """RGB picture of the empty mat at px pixels per mm."""
    im = np.full((H * px, W * px, 3), 255, np.uint8)
    for i, (x, y) in MARKERS.items():
        m = cv2.aruco.generateImageMarker(DICT, i, MARKER * px)
        im[y * px:(y + MARKER) * px, x * px:(x + MARKER) * px] = m[..., None]
    grey = (150, 150, 150)
    cv2.rectangle(im, (48 * px, 68 * px), (249 * px, 168 * px), grey, px // 2 + 1)
    cv2.arrowedLine(im, (252 * px, 118 * px), (282 * px, 118 * px), grey, px, tipLength=.35)
    for name, (cx, cy) in PATCHES.items():
        h = PATCH / 2
        cv2.rectangle(im, (int((cx - h) * px), int((cy - h) * px)), (int((cx + h) * px), int((cy + h) * px)), RGB[name], -1)
    for cx, cy in TARGETS.values():
        s = 2 * RING_OUT + 2
        x, y, r, seg = grid(s, px)
        dark = ((r >= RING_IN) & (r < RING_OUT) & (seg % 2 == 0)) | ((r < DISC_R) & checker(x, y))
        a, b = int((cx - s / 2) * px), int((cy - s / 2) * px)
        im[b:b + dark.shape[0], a:a + dark.shape[1]][dark] = 0
    if labels:
        for t, (cx, cy) in TARGETS.items():
            cv2.putText(im, t.upper(), (int((cx - 11) * px), int((cy + 48.5) * px)), cv2.FONT_HERSHEY_SIMPLEX, .2 * px, (90, 90, 90), max(1, px // 3), cv2.LINE_AA)
        cv2.putText(im, 'BASIR mat v1 - print at 100% (A4), marker side = 28 mm', (50 * px, 200 * px), cv2.FONT_HERSHEY_SIMPLEX, .12 * px, (90, 90, 90), max(1, px // 4), cv2.LINE_AA)
    return im


def discs(px=4):
    """Second page: two blue and two yellow faces, to glue back to back on cardboard."""
    im = np.full((H * px, W * px, 3), 255, np.uint8)
    for k, c in enumerate(['blue', 'yellow'] * 2):
        cv2.circle(im, (int((45 + 69 * k) * px), 105 * px), DISC_R * px, RGB[c], -1, cv2.LINE_AA)
    cv2.putText(im, 'Cut out. Glue one blue and one yellow face onto each cardboard disc (56 mm). Matte paper, not glossy.', (20 * px, 180 * px), cv2.FONT_HERSHEY_SIMPLEX, .13 * px, (90, 90, 90), max(1, px // 4), cv2.LINE_AA)
    return im


def save_pdf(path):
    from PIL import Image
    a, b = (Image.fromarray(f(12)) for f in (draw, discs))
    a.save(path, 'PDF', resolution=12 * 25.4, save_all=True, append_images=[b])


if __name__ == '__main__':
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else 'basir-mat.pdf'
    save_pdf(out)
    print(out)
