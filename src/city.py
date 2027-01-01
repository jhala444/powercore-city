"""The endless city: a library of building meshes and tens of thousands of instances."""
import math
import random

import config as C
import layout
import shots
from geo import Mesh, polar, rect_section

FACADES = ['fac0', 'fac1', 'fac2']
NEON = ['neonC', 'neonC', 'neonW', 'neonW', 'neonP']


def _roof_clutter(m, rng, w, d, z, n):
    m.box((0, -d / 2 + 0.6, z + 1.2), (w, 1.2, 2.4), 'trim')
    m.box((0, d / 2 - 0.6, z + 1.2), (w, 1.2, 2.4), 'trim')
    m.box((-w / 2 + 0.6, 0, z + 1.2), (1.2, d, 2.4), 'trim')
    m.box((w / 2 - 0.6, 0, z + 1.2), (1.2, d, 2.4), 'trim')
    for _ in range(n):
        sx, sy = rng.uniform(0.08, 0.28) * w, rng.uniform(0.08, 0.28) * d
        h = rng.uniform(1.5, 6)
        m.box((rng.uniform(-0.34, 0.34) * w, rng.uniform(-0.34, 0.34) * d, z + h / 2), (sx, sy, h),
              rng.choice(['roof', 'roof', 'trim', 'fac2']))


def _antenna(m, rng, z, hmax):
    h = rng.uniform(0.35, 1.0) * hmax
    m.frustum(4, 1.3, 0.35, z, z + h, 'trim')
    m.box((0, 0, z + h), (1.8, 1.8, 1.8), 'red')


def setback(rng, w, d, h, fac):
    m = Mesh()
    z, cw, cd = 0.0, w, d
    steps = rng.choice([1, 2, 3, 3, 4]) if h > 60 else 1
    for i in range(steps):
        z1 = h * ((i + 1) / steps) ** 0.8
        m.box((0, 0, (z + z1) / 2), (cw, cd, z1 - z), fac)
        m.box((0, 0, z1 + 0.5), (cw + 0.8, cd + 0.8, 1.0), 'trim')
        if h > 70:  # piers break up the flat faces
            for k in (-0.5, -0.17, 0.17, 0.5):
                m.box((k * cw * 0.94, 0, (z + z1) / 2), (1.3, cd + 1.6, z1 - z), 'trim' if fac != 'fac0' else 'roof')
        if rng.random() < 0.16:
            col = rng.choice(NEON)
            for sx in (-1, 1):
                m.box((sx * (cw / 2 + 0.3), cd / 2 + 0.3, (z + z1) / 2), (0.9, 0.9, (z1 - z) * 0.9), col)
        if rng.random() < 0.10:
            m.box((0, -cd / 2 - 0.4, z1 - 5), (cw * 0.7, 0.5, 3.5), rng.choice(NEON))
        z, cw, cd = z1, cw * rng.uniform(0.68, 0.86), cd * rng.uniform(0.68, 0.86)
    lw, ld = cw / 0.78, cd / 0.78
    _roof_clutter(m, rng, min(lw, w) * 0.86, min(ld, d) * 0.86, z + 1, rng.randint(3, 8))
    if h > 110 and rng.random() < 0.6:
        _antenna(m, rng, z + 1, h * 0.18)
    return m


def round_tower(rng, w, h, fac):
    m = Mesh()
    n = rng.choice([8, 12, 16])
    r = w / 2
    m.frustum(n, r, r * 0.95, 0, h * 0.8, fac, cap_mat='roof')
    m.frustum(n, r * 1.05, r * 1.05, h * 0.8, h * 0.815, 'trim')
    m.frustum(n, r * 0.8, r * 0.75, h * 0.815, h * 0.95, fac, cap_mat='roof')
    m.frustum(n, r * 0.55, r * 0.5, h * 0.95, h, 'roof')
    for k in range(1, 9):
        m.frustum(n, r * 1.015, r * 1.015, h * 0.09 * k, h * 0.09 * k + 1.0, 'trim', cap=False)
    if rng.random() < 0.3:
        m.frustum(n, r * 0.83, r * 0.83, h * 0.93, h * 0.94, rng.choice(NEON), cap=False)
    _antenna(m, rng, h, h * 0.14)
    return m


def sculpted(rng, w, h, fac, neon='neonC'):
    """Waisted octagonal spire, the sleek towers that frame the reference."""
    m = Mesh()
    a, b = rng.uniform(0.06, 0.2), rng.uniform(1.2, 2.6)
    rings = []
    for i in range(13):
        t = i / 12
        r = w / 2 * (1 - 0.42 * t + a * math.sin(t * math.pi * b))
        rings.append([(r * math.cos(math.pi / 8 + k * math.pi / 4), r * math.sin(math.pi / 8 + k * math.pi / 4) * 0.82,
                       h * 0.86 * t) for k in range(8)])
    m.loft(rings, fac, True, 'roof')
    for k in (1, 2, 5, 6):
        path = [(rings[i][k][0] * 1.03, rings[i][k][1] * 1.03, rings[i][k][2]) for i in range(13)]
        m.sweep(path, lambda i, t: rect_section(1.7, 1.7), neon if k in (5, 6) else 'trim')
    top = w / 2 * (1 - 0.42 + a * math.sin(math.pi * b))
    for s in (-1, 1):
        m.frustum(4, top * 0.42, 0.5, h * 0.86, h * (1.0 if s > 0 else 0.95), fac, center=(s * top * 0.45, 0))
    for k in range(1, 12):
        rr = rings[k]
        m.loft([[(x * 1.02, y * 1.02, z) for x, y, z in rr], [(x * 1.02, y * 1.02, z + 1.0) for x, y, z in rr]],
               'trim', False)
    _antenna(m, rng, h * 0.9, h * 0.16)
    return m


def lowblock(rng, w, d, h, fac):
    m = Mesh()
    m.box((0, 0, h / 2), (w, d, h), fac)
    if rng.random() < 0.4:
        m.box((w * 0.2, d * 0.15, h + 4), (w * 0.45, d * 0.55, 8), fac)
    _roof_clutter(m, rng, w, d, h, rng.randint(4, 9))
    if rng.random() < 0.12:
        m.box((0, -d / 2 - 0.3, h * 0.72), (w * 0.8, 0.5, 2.2), rng.choice(NEON))
    return m


def build_library(rng):
    """Returns (meshes, dims) where dims = (w, d, h) of each archetype."""
    meshes, dims = [], []

    def add(mesh):
        xs = [v[0] for v in mesh.v]
        ys = [v[1] for v in mesh.v]
        zs = [v[2] for v in mesh.v]
        meshes.append(mesh)
        dims.append((max(xs) - min(xs), max(ys) - min(ys), max(zs)))
        return len(meshes) - 1

    cls = {'low': [], 'mid': [], 'high': [], 'super': [], 'far': []}
    for i in range(12):
        cls['low'].append(add(lowblock(rng, rng.uniform(26, 36), rng.uniform(26, 36), rng.uniform(16, 44), FACADES[i % 3])))
    for i in range(18):
        w, d, h = rng.uniform(26, 36), rng.uniform(24, 36), rng.uniform(50, 118)
        cls['mid'].append(add(setback(rng, w, d, h, FACADES[i % 3]) if i % 5 else round_tower(rng, w, h, FACADES[i % 3])))
    for i in range(14):
        h = rng.uniform(125, 215)
        kind = i % 4
        if kind == 0:
            mesh = round_tower(rng, rng.uniform(34, 46), h, FACADES[i % 3])
        elif kind == 1:
            mesh = sculpted(rng, rng.uniform(40, 52), h, FACADES[(i + 1) % 3])
        else:
            mesh = setback(rng, rng.uniform(38, 54), rng.uniform(34, 50), h, FACADES[i % 3])
        cls['high'].append(add(mesh))
    for i in range(8):
        h = rng.uniform(235, 320)
        mesh = sculpted(rng, rng.uniform(48, 62), h, FACADES[i % 3]) if i % 2 else \
            setback(rng, rng.uniform(46, 60), rng.uniform(44, 56), h, FACADES[i % 3])
        cls['super'].append(add(mesh))
    for i in range(8):
        m = Mesh()
        w, d, h = rng.uniform(34, 60), rng.uniform(34, 60), rng.uniform(22, 90) * (1.9 if i > 5 else 1)
        m.box((0, 0, h / 2), (w, d, h), 'facfar')
        m.box((0, 0, h + 2), (w * 0.5, d * 0.5, 4), 'roof')
        cls['far'].append(add(m))
    return meshes, dims, cls


CLUSTERS = [(-2100, 3300, 700, 1.0), (2500, 2900, 800, 1.0), (700, 5600, 1300, 0.9), (-3400, 900, 800, 0.7),
            (3200, -200, 800, 0.7), (1150, 650, 420, 0.8), (-1000, 450, 420, 0.8), (-4200, 6500, 1400, 0.8),
            (5200, 6200, 1600, 0.8), (-300, 1500, 500, 0.5)]

# (u, v_base, v_top, width_px, style) measured on the reference
HEROES = [(305, 450, 150, 60, 's'), (112, 470, 215, 62, 'b'), (262, 690, 450, 54, 'r'), (168, 425, 232, 38, 'b'),
          (268, 240, 72, 20, 's'), (452, 335, 192, 30, 's'), (415, 270, 146, 20, 'b'), (962, 425, 148, 46, 's'),
          (1166, 505, 285, 48, 'c'), (1038, 565, 300, 56, 'b'), (905, 405, 240, 34, 'b'), (1215, 640, 438, 66, 'r'),
          (1070, 715, 598, 58, 'b'), (405, 720, 560, 46, 'b'), (1292, 560, 350, 40, 's'), (1105, 190, 68, 22, 's'),
          (770, 185, 92, 18, 'b'), (856, 200, 100, 18, 's'), (985, 270, 112, 26, 'b'), (62, 365, 192, 36, 'b'),
          (184, 575, 362, 48, 'b'), (78, 660, 430, 56, 'r'), (540, 215, 122, 16, 's'), (1215, 305, 196, 34, 's')]


def camera_samples():
    pts = []
    for _, a, b, _, _ in shots.SHOTS:
        for i in range(25):
            pos = shots.camera(int(a + (b - a) * i / 24))[0]
            pts.append(pos)
    return pts


def generate(seed=C.SEED):
    rng = random.Random(seed)
    meshes, dims, cls = build_library(rng)
    inst = []          # (mesh index, (x, y, z), yaw, (sx, sy, sz))
    cams = camera_samples()
    buckets = {}
    for p in cams:
        buckets.setdefault((int(p[0] // 160), int(p[1] // 160)), []).append(p)

    def cam_cap(x, y, half):
        cap = 1e9
        gx, gy = int(x // 160), int(y // 160)
        for i in (gx - 1, gx, gx + 1):
            for j in (gy - 1, gy, gy + 1):
                for p in buckets.get((i, j), ()):
                    if math.hypot(x - p[0], y - p[1]) < half + 48:
                        cap = min(cap, p[2] - 38)
        return cap

    def sight_cap(x, y):
        """Keep the pit and the reactor visible from the hero camera."""
        ahead = y - C.CAM_HERO[1]
        if ahead <= 0 or ahead > 900:
            return 1e9
        ang = abs(math.degrees(math.atan2(x, ahead)))
        line = 600 * (1 - ahead / (1100 - C.PIT_R))
        if ang < 24:
            return max(22, line - 25)
        if ang < 40:
            return max(40, line + 110)
        return 1e9

    def road_cap(x, y):
        """Low buildings beside the big roads so they read from the air."""
        cap = 1e9
        if x < -350 and -950 < y < 1500 and abs(math.hypot(x - layout.ARC_C[0], y - layout.ARC_C[1]) - layout.ARC_R) < 120:
            cap = 62
        if layout.seg_dist(x, y, layout.HWY_A, layout.HWY_B) < 135:
            cap = min(cap, 78)
        r = math.hypot(x, y)
        if r < 1250:
            for az in (-135, -45, 180, 0):
                a = math.radians(az)
                along = x * math.cos(a) + y * math.sin(a)
                if along > 0 and abs(-x * math.sin(a) + y * math.cos(a)) < 80:
                    cap = min(cap, 72)
        if abs(r - C.RING_ROAD_R) < 75:
            cap = min(cap, 105)
        return cap

    hero_spots = []
    for u, vb, vt, wpx, style in HEROES:
        x, y = layout.ground_point(u, vb)
        r = math.hypot(x, y)
        if r < C.PIT_R + 50:
            x, y = x * (C.PIT_R + 50) / r, y * (C.PIT_R + 50) / r
        h = max(40.0, layout.top_height(x, y, vt))
        w = wpx / layout.F * layout.depth(x, y, h * 0.5)
        h = max(30.0, min(h, cam_cap(x, y, w / 2)))       # never block a camera path
        if style == 's':
            mesh = sculpted(rng, w, h / 1.06, rng.choice(['fac0', 'fac2']))
        elif style == 'r':
            mesh = round_tower(rng, w, h / 1.1, rng.choice(FACADES))
        elif style == 'c':
            mesh = sculpted(rng, w, h / 1.06, 'fac0', 'neonC')
            mesh.box((0, -w * 0.45, h * 0.62), (w * 0.34, 2, h * 0.2), 'neonC')
        else:
            mesh = setback(rng, w, w * 0.9, h / 1.06, rng.choice(FACADES))
        meshes.append(mesh)
        dims.append((w, w, h))
        inst.append((len(meshes) - 1, (x, y, 0.0), 0.0, (1, 1, 1)))
        hero_spots.append((x, y, w * 0.75))

    # towers that carry the ring's service arms
    for az in (180, 2, 148, 32):
        x, y, _ = polar(C.PIT_R + 52, az)
        meshes.append(setback(rng, 46, 46, 368, 'fac0'))
        dims.append((46, 46, 368))
        inst.append((len(meshes) - 1, (x, y, 0.0), math.radians(az), (1, 1, 1)))
        hero_spots.append((x, y, 34))

    def density(x, y):
        return min(1.0, sum(s * math.exp(-((x - cx) ** 2 + (y - cy) ** 2) / rad ** 2) for cx, cy, rad, s in CLUSTERS))

    def place(x, y, lot, kind, z=0.0, limit=1e9):
        for hx, hy, hr in hero_spots:
            if abs(x - hx) < hr + lot * 0.45 and abs(y - hy) < hr + lot * 0.45:
                return
        idx = rng.choice(cls[kind])
        w, d, h = dims[idx]
        s = min(1.0, lot / max(w, d))
        sz = rng.uniform(0.86, 1.16)
        cap = min(limit, cam_cap(x, y, max(w, d) * s / 2), sight_cap(x, y), road_cap(x, y) * rng.uniform(0.75, 1.15))
        if h * sz > cap:
            if cap < 14:
                return
            if h * sz > cap * 1.8:        # too tall to squash: swap for a lower block
                idx = rng.choice(cls['low'])
                w, d, h = dims[idx]
                s = min(1.0, lot / max(w, d))
            sz = min(sz, cap / h)
        inst.append((idx, (x, y, z), rng.randrange(4) * math.pi / 2, (s, s, sz)))

    # near and mid city: full detail
    cell = 90
    for ix in range(-42, 42):
        for iy in range(-42, 42):
            x, y = (ix + 0.5) * cell, (iy + 0.5) * cell
            r = math.hypot(x, y)
            if r < C.PIT_R + 34 or r > 3600:
                continue
            d = density(x, y)
            ring = math.exp(-((r - 800) / 320) ** 2)
            roll = rng.random()
            if roll < 0.012 + 0.16 * d:
                if not layout.on_road(x, y, 30):
                    place(x, y, 68, 'super')
            elif roll < 0.10 + 0.50 * d + 0.20 * ring:
                if not layout.on_road(x, y, 26):
                    place(x, y, 62, 'high')
            else:
                for ox in (-18, 18):
                    for oy in (-18, 18):
                        px, py = x + ox, y + oy
                        if math.hypot(px, py) > C.PIT_R + 24 and not layout.on_road(px, py, 14):
                            place(px, py, 30, 'mid' if rng.random() < 0.42 + 0.3 * ring + 0.3 * d else 'low')

    # far city: simple blocks, out to the haze
    for cell, r0, r1 in ((125, 3600, 6500), (230, 6500, 12500)):
        n = int(r1 // cell) + 1
        for ix in range(-n, n):
            for iy in range(-n, n):
                x = (ix + 0.5) * cell + rng.uniform(-18, 18)
                y = (iy + 0.5) * cell + rng.uniform(-18, 18)
                r = math.hypot(x, y)
                if not r0 <= r < r1 or y < -5600 or layout.on_road(x, y, 40):
                    continue
                d = density(x, y)
                idx = rng.choice(cls['far'])
                s = rng.uniform(0.9, 1.5) * (1.0 if cell < 200 else 1.6)
                sz = rng.uniform(0.6, 1.3) * (1 + 3.2 * d * rng.random() ** 2)
                inst.append((idx, (x, y, 0.0), 0.0, (s, s, sz)))

    # the dense works down inside the pit
    for ix in range(-10, 10):
        for iy in range(-10, 10):
            x, y = (ix + 0.5) * 42, (iy + 0.5) * 42
            r = math.hypot(x, y)
            if 250 < r < C.PIT_R - 30 and not layout.on_road(x, y, 14):
                idx = rng.choice(cls['low'] + cls['mid'])
                w, dd, h = dims[idx]
                s = 34 / max(w, dd)
                top = 175 if (y < -230 and abs(x) < 170) else 118      # foreground machinery
                sz = min(rng.uniform(0.6, 1.5) if top < 150 else rng.uniform(2.0, 4.0), top / h) * (rng.uniform(0.8, 1.0))
                inst.append((idx, (x, y, -C.PIT_DEPTH), rng.randrange(4) * math.pi / 2, (s, s, sz)))
    return meshes, inst
