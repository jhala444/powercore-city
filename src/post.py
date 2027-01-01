"""Finishing in numpy: exposure, bloom, filmic curve, colour match, grade, vignette, grain, fades."""
import numpy as np
from PIL import Image

import config as C

LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)
PCTS = [0.5, 2, 10, 25, 50, 75, 90, 98, 99.5]


def _resize(a, w, h):
    return np.stack([np.asarray(Image.fromarray(a[..., i].astype(np.float32), 'F').resize((w, h), Image.BILINEAR))
                     for i in range(3)], axis=-1)


def _blur(a, passes=2):
    for _ in range(passes):
        p = np.pad(a, ((1, 1), (0, 0), (0, 0)), mode='edge')
        a = (p[:-2] + 2 * p[1:-1] + p[2:]) * 0.25
        p = np.pad(a, ((0, 0), (1, 1), (0, 0)), mode='edge')
        a = (p[:, :-2] + 2 * p[:, 1:-1] + p[:, 2:]) * 0.25
    return a


def bloom(x, threshold=1.1, strength=0.62):
    """Glow built from real HDR energy, several radii."""
    h, w = x.shape[:2]
    lum = x @ LUMA
    bright = x * (np.maximum(lum - threshold, 0) / np.maximum(lum, 1e-6))[..., None]
    bright = np.minimum(bright, 24.0)
    out = np.zeros_like(x)
    level = bright
    for weight in (0.34, 0.26, 0.2, 0.14, 0.1, 0.07):
        lh, lw = max(level.shape[0] // 2, 2), max(level.shape[1] // 2, 2)
        level = _blur(_resize(level, lw, lh))
        out += weight * _resize(level, w, h)
    return x + strength * out


def tonemap(x):
    y = (x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14)
    y = np.clip(y, 0.0, 1.0)
    return np.where(y <= 0.0031308, y * 12.92, 1.055 * np.power(y, 1 / 2.4) - 0.055)


def calibrate(hdr, reference_path):
    """Exposure by median brightness, then per-channel tone curves toward the reference image."""
    ref = np.asarray(Image.open(reference_path).convert('RGB').resize((hdr.shape[1], hdr.shape[0])), np.float32) / 255
    target = float(np.median(ref @ LUMA))
    lo, hi = 0.15, 16.0
    for _ in range(28):
        mid = (lo * hi) ** 0.5
        if float(np.median(tonemap(bloom(hdr * mid)) @ LUMA)) < target:
            lo = mid
        else:
            hi = mid
    exposure = float(np.clip(mid, 0.3, 8.0))
    img = tonemap(bloom(hdr * exposure))
    curves = []
    for i in range(3):
        src = np.percentile(img[..., i], PCTS)
        dst = np.percentile(ref[..., i], PCTS)
        xs, ys = [0.0], [0.0]
        for s, d in zip(src, dst):
            if s > xs[-1] + 0.004:
                xs.append(float(s))
                ys.append(float(max(d, ys[-1])))
        if xs[-1] < 0.996:
            xs.append(1.0)
            ys.append(1.0)
        curves.append([xs, ys])
    return {'exposure': exposure, 'curves': curves}


def process(hdr, frame, calib=None, fades=True, match=0.6):
    exposure = calib['exposure'] if calib else 1.6
    img = tonemap(bloom(hdr.astype(np.float32) * exposure))
    if calib:
        for i, (xs, ys) in enumerate(calib['curves']):
            mapped = np.interp(img[..., i], xs, ys)
            img[..., i] = img[..., i] * (1 - match) + mapped * match
    lum = (img @ LUMA)[..., None]
    img = img + (1 - lum) ** 3 * np.array([-0.004, 0.003, 0.014], np.float32)    # cool shadows
    img = img + lum ** 2 * np.array([0.016, 0.005, -0.012], np.float32)          # warm highlights
    lum = (img @ LUMA)[..., None]
    img = lum + (img - lum) * 1.07
    soft = _blur(img.astype(np.float32), 1)
    img = img + (img - soft) * 0.35                                              # gentle sharpening
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2) / 1.414
    img = img * (1 - 0.24 * r ** 2.6)[..., None]
    grain = np.random.default_rng(10000 + frame).normal(0.0, 0.009, (h, w)).astype(np.float32)
    img = img + grain[..., None]
    if fades:
        k = 1.0
        if frame < 12:
            k = (frame + 1) / 13
        end = C.FRAMES - 5
        if frame > end - 30:
            k = max(0.0, min(1.0, (end - frame) / 30)) ** 1.4
        img = img * k
    return (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)


def save(array, path):
    Image.fromarray(array).save(path, quality=95, subsampling=0)
