"""Mat verifier: one camera frame -> what is visible at each target.

Labels: blue, yellow, empty, misaligned, occluded, unclear. Every label except the last two needs positive
evidence. Anything the checks cannot explain is occluded or unclear, never "correct". No trained model is used.
"""
import os
os.environ.setdefault('OPENCV_IO_MAX_IMAGE_PIXELS', str(1 << 24))
from dataclasses import dataclass, field
import cv2
import numpy as np
from . import mat

PX = 2
SIZE = 2 * mat.RING_OUT + 2
X, Y, R, SEG = mat.grid(SIZE, PX)
# Sample the middle of each ring segment, away from the edges, to tolerate small alignment errors.
_ang = (np.arctan2(Y, X) % (2 * np.pi)) / (2 * np.pi / mat.SEGMENTS) % 1
_f = np.flatnonzero                                                    # index lists are much faster than boolean masks
RING = [_f((SEG == s) & (R > mat.RING_IN + 1.8) & (R < mat.RING_OUT - 1.8) & (_ang > .25) & (_ang < .75)) for s in range(mat.SEGMENTS)]
INNER = _f(R < mat.DISC_R - 6)                 # covered by a disc that is anywhere inside the ring
FULL = _f(R < mat.DISC_R - 1)
_c = mat.checker(X, Y).astype(np.float32)
_fx, _fy = (X / mat.CHECK) % 1, (Y / mat.CHECK) % 1
CHECK_OK = _f((R < mat.DISC_R - 1) & (_fx > .2) & (_fx < .8) & (_fy > .2) & (_fy < .8))
CHECK_DARK = _c.ravel()[CHECK_OK]


# Every place where a badly placed disc could lie, to tell a disc from a glove or sleeve of the same color.
COARSE = _f((np.arange(R.size) % 3 == 0) & (np.arange(R.size) // R.shape[1] % 3 == 0) & (R.ravel() < mat.RING_OUT))
_px, _py = X.ravel()[COARSE], Y.ravel()[COARSE]
DISCS = np.stack([np.hypot(_px - d * np.cos(a), _py - d * np.sin(a)) < mat.DISC_R for d in range(4, 32, 2) for a in np.arange(24) * np.pi / 12]).astype(np.float32)
THIRD = np.full(3, 1 / 3, np.float32)


@dataclass
class Target:
    label: str
    confidence: float = 0.
    detail: dict = field(default_factory=dict)


@dataclass
class Observation:
    usable: bool
    reason: str
    targets: dict
    markers: int = 0

    def label(self, t): return self.targets[t].label if t in self.targets else 'unclear'


def _chroma(rgb):
    return rgb / np.maximum(rgb.sum(-1, keepdims=True), 1e-3)


class MatVerifier:
    name, WIDTH = 'mat_v1', 960                  # larger pictures are reduced: faster, less noise
    MIN_MARKERS, MAX_REPROJ, MIN_CONTRAST, MAX_BAD_SEGMENTS, MIN_FACE, MAX_OTHER_FACE, MIN_DISC_FIT = 3, 2.5, .30, 1, .92, .02, .84

    def __init__(self):
        p = cv2.aruco.DetectorParameters()
        p.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
        self.detector = cv2.aruco.ArucoDetector(mat.DICT, p)

    def _blank(self, reason, n=0, label='unclear'):
        return Observation(False, reason, {t: Target(label) for t in mat.TARGETS}, n)

    def observe(self, bgr):
        if bgr is None or bgr.ndim != 3 or min(bgr.shape[:2]) < 200: return self._blank('bad_frame')
        if bgr.shape[1] > self.WIDTH: bgr = cv2.resize(bgr, None, fx=self.WIDTH / bgr.shape[1], fy=self.WIDTH / bgr.shape[1], interpolation=cv2.INTER_AREA)
        grey = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        if grey.mean() < 12: return self._blank('too_dark')
        corners, ids, _ = self.detector.detectMarkers(grey)
        found = {}
        for c, i in zip(corners, [] if ids is None else ids.ravel()):
            if int(i) in found: return self._blank('two_mats')
            if int(i) in mat.MARKERS: found[int(i)] = c[0]
        if len(found) < self.MIN_MARKERS: return self._blank('mat_not_visible', len(found))
        src = np.concatenate([mat.marker_corners(i) for i in found])
        dst = np.concatenate([found[i] for i in found]).astype(np.float32)
        side = np.linalg.norm(dst[0] - dst[1])
        M, _ = cv2.findHomography(src, dst, cv2.RANSAC, self.MAX_REPROJ)
        if M is None: return self._blank('mat_not_visible', len(found))
        # one badly located corner per marker is tolerated; a bent mat or a wrong marker is not
        near = np.linalg.norm(cv2.perspectiveTransform(src[None], M)[0] - dst, axis=1) < self.MAX_REPROJ
        if (near.reshape(-1, 4).sum(1) >= 3).sum() < self.MIN_MARKERS: return self._blank('mat_not_flat', len(found))
        if side < 22: return self._blank('too_far', len(found))
        self._img, self._M = bgr, M
        ref = self._references()
        if ref is None: return self._blank('bad_lighting', len(found))
        out = {t: self._target(c, ref) for t, c in mat.TARGETS.items()}
        return Observation(True, 'ok', out, len(found))

    def _patch(self, centre, size, px=PX):
        """Rectified RGB float patch around a point given in mat millimetres."""
        n = int(size * px)
        o = np.array([[1 / px, 0, centre[0] - size / 2 + .5 / px], [0, 1 / px, centre[1] - size / 2 + .5 / px], [0, 0, 1]])
        p = cv2.warpPerspective(self._img, self._M @ o, (n, n), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderValue=(0, 0, 0))
        return p[..., ::-1].astype(np.float32)

    def _references(self):
        """Printed colour patches seen under the same light, corrected by the white paper around them."""
        ref = {}
        for name, c in mat.PATCHES.items():
            p = self._patch(c, mat.PATCH + 14, 2)
            n = p.shape[0]
            a = np.abs((np.arange(n) + .5) / 2 - n / 4)
            d = np.maximum(*np.meshgrid(a, a))
            white = np.median(p[(d > mat.PATCH / 2 + 2.5) & (d < mat.PATCH / 2 + 6)], 0)
            inside = p[d < mat.PATCH / 2 - 2]
            if white.min() < 25 or np.linalg.norm(inside.std(0)) > 45: return None
            ref[name] = _chroma(np.median(inside, 0) / white)
        neutral = np.full(3, 1 / 3)
        if min(np.linalg.norm(ref[k] - neutral) for k in ref) < .10 or np.linalg.norm(ref['blue'] - ref['yellow']) < .25: return None
        if ref['blue'][2] < ref['blue'][0] or ref['yellow'][2] > ref['yellow'][0]: return None
        return ref

    def _faces(self, rgb, white, ref):
        q = rgb * (1 / white).astype(np.float32)
        r, g, b = q[:, 0], q[:, 1], q[:, 2]
        s = np.maximum(r + g + b, 1e-3)
        r, g, b, bright = r / s, g / s, b / s, np.maximum(np.maximum(r, g), b) > .08
        masks = {}
        for name, k in ref.items():
            k = k.astype(np.float32); reach = .5 * np.linalg.norm(k - 1 / 3)
            masks[name] = ((r - k[0]) ** 2 + (g - k[1]) ** 2 + (b - k[2]) ** 2 < reach ** 2) & bright
        return masks

    def _target(self, centre, ref):
        p = self._patch(centre, SIZE).reshape(-1, 3)
        lum = p @ THIRD
        seg = np.array([lum[m].mean() for m in RING])
        light, dark = seg[1::2], seg[0::2]
        white_lum = np.percentile(light, 60)
        if white_lum < 30: return Target('unclear', 0, dict(why='too dark'))
        # each segment is compared with its two neighbours, so shadows across the mat are tolerated
        bad = []
        for s in range(mat.SEGMENTS):
            near = (seg[s - 1] + seg[(s + 1) % mat.SEGMENTS]) / 2
            diff = (near - seg[s]) if s % 2 == 0 else (seg[s] - near)
            if diff < self.MIN_CONTRAST * max(white_lum, max(near, seg[s])): bad.append(s)
        white = np.median(np.concatenate([p[RING[s]] for s in range(1, mat.SEGMENTS, 2) if s not in bad] or [p[RING[1]]]), 0)
        if white.min() < 20: return Target('unclear', 0, dict(why='no white reference'))
        faces = self._faces(p, white, ref)
        inner = {k: float(m[INNER].mean()) for k, m in faces.items()}
        full = {k: float(m[FULL].mean()) for k, m in faces.items()}
        detail = dict(bad_segments=len(bad), blue=round(inner['blue'], 3), yellow=round(inner['yellow'], 3))
        if len(bad) > self.MAX_BAD_SEGMENTS:
            m = max(faces.values(), key=lambda f: f[COARSE].sum())[COARSE].astype(np.float32)
            both = DISCS @ m
            fit = float((both / (DISCS.sum(1) + m.sum() - both)).max())      # overlap with the best fitting disc
            detail['disc_shape'] = round(fit, 2)
            if fit > self.MIN_DISC_FIT: return Target('misaligned', fit, detail)
            return Target('occluded', 0, detail)
        g = lum / white.mean()
        a, b = g[CHECK_OK], CHECK_DARK
        corr = float(-np.corrcoef(a, b)[0, 1]) if a.std() > .05 else 0.
        detail['empty_pattern'] = round(corr, 3)
        if corr > .85 and max(inner.values()) < .05: return Target('empty', corr, detail)
        face = max(inner, key=inner.get)
        other = 'yellow' if face == 'blue' else 'blue'
        if inner[face] >= self.MIN_FACE and inner[other] <= self.MAX_OTHER_FACE and full[face] > .80:
            return Target(face, inner[face], detail)
        return Target('unclear', 0, detail)
