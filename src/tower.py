"""The power-source megastructure. All dimensions were solved from the reference image."""
import math
import random

from geo import Mesh, polar, rect_section, lerp3, add3, mul3

RING_Z, RING_R = 370.0, 200.0
RIM_Z, RIM_R = 156.0, 202.0
BEAM_X, CRING_Z = 155.0, 488.0
EMIT_R, EMIT_Z = 147.0, 237.0


def _catmull(pts, n):
    out = []
    ext = [pts[0]] + pts + [pts[-1]]
    for s in range(len(pts) - 1):
        p0, p1, p2, p3 = ext[s:s + 4]
        for i in range(n):
            t = i / n
            out.append(tuple(0.5 * (2 * p1[k] + (p2[k] - p0[k]) * t
                                    + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t * t
                                    + (3 * p1[k] - p0[k] - 3 * p2[k] + p3[k]) * t ** 3) for k in range(3)))
    out.append(pts[-1])
    return out


def crown():
    m = Mesh()
    rot = math.pi / 8
    tiers = [  # z0, z1, radius, material
        (362, 384, 74, 'dark'), (384, 390, 67, 'wincy'), (390, 436, 63, 'hullwin'),
        (436, 442, 70, 'trim'), (442, 447, 60, 'wincy'), (447, 490, 59, 'hullwin'),
        (490, 497, 66, 'hull'), (497, 502, 53, 'wincy'), (502, 532, 48, 'hullwin'),
        (532, 540, 54, 'trim'), (540, 556, 36, 'hull'), (556, 562, 29, 'glow')]
    for z0, z1, r, mat in tiers:
        m.frustum(8, r, r * 0.985, z0, z1, mat, rot=rot, cap_mat='dark')
        if mat == 'hullwin':
            for i in range(16):
                a = i * 22.5 + 11.25
                m.box(polar(r * 0.96, a, (z0 + z1) / 2), (9, 5, (z1 - z0) * 0.94), 'hull2', yaw=math.radians(a))
    # front light column, as in the reference
    for z in range(398, 488, 7):
        m.box((0, -62.0, z), (11, 3, 3.6), 'violet' if z % 14 else 'wincy')

    # six blade pylons
    for az, top, rad in [(180, 632, 58), (0, 628, 57), (-116, 634, 60), (-64, 626, 60), (116, 606, 58), (64, 602, 58)]:
        radial = polar(1, az)
        ctrl = [polar(rad + 14, az, 366), polar(rad + 16, az, 448), polar(rad + 8, az, 478),
                polar(rad + 7, az, top - 55), polar(rad + 2, az, top)]
        path = _catmull(ctrl, 7)

        def prof(i, t, w0=30.0, d0=36.0):
            w = w0 * (1 - 0.35 * t) if t < 0.82 else w0 * 0.71 * max(0.12, (1 - t) / 0.18)
            d = d0 * (1 - 0.45 * t) if t < 0.82 else d0 * 0.63 * max(0.1, (1 - t) / 0.18)
            return rect_section(w, d, min(w, d) * 0.22)

        m.sweep(path, prof, 'hull', up=radial)
        # raised spine and light slots on the outer face
        outer = []
        for i, p in enumerate(path):
            t = i / (len(path) - 1)
            d = 34 * (1 - 0.45 * t) if t < 0.82 else 34 * 0.63 * max(0.1, (1 - t) / 0.18)
            outer.append(add3(p, mul3(radial, d / 2 + 0.8)))
        m.sweep(outer[1:-3], lambda i, t: rect_section(10 * (1 - 0.5 * t), 3), 'hull2', up=radial)
        for i in range(2, len(path) - 4, 2):
            m.box(add3(outer[i], mul3(radial, 2.0)), (1.6, 3.2, 7.5), 'wincy', yaw=math.radians(az))
        m.sweep(path[3:-6], lambda i, t: [(a + 27 * (1 - 0.35 * t) * 0.56, b) for a, b in rect_section(2.0, 4)],
                'wincy' if az in (-116, -64) else 'trim', up=radial)
        # root block and shoulder
        m.box(polar(rad + 20, az, 390), (24, 28, 42), 'hull2', yaw=math.radians(az))
        m.box(polar(rad + 30, az, 470), (12, 22, 16), 'dark', yaw=math.radians(az))
    return m


def main_ring():
    m = Mesh()
    R = RING_R
    m.arc(R, RING_Z, 0, 360, rect_section(30, 19, 6), 144, 'hull')
    m.arc(R - 1, RING_Z + 11, 0, 360, rect_section(17, 4, 1), 144, 'hull2')
    m.arc(R - 16.5, RING_Z + 2, 0, 360, rect_section(2.4, 3), 144, 'glow')
    m.arc(R + 15.5, RING_Z - 6, 0, 360, rect_section(1.6, 1.6), 144, 'wincy')
    for k in range(120):
        a = k * 3.0
        if k % 5:
            m.box(polar(R + 15.6, a, RING_Z + 1), (1.4, 6.2, 3.2), 'winww' if k % 7 == 0 else 'wincy',
                  yaw=math.radians(a))
        if k % 3 == 0:
            m.box(polar(R + 2, a, RING_Z + 14), (12, 5, 3), 'dark', yaw=math.radians(a))
    for a in (-124, -56, 0, 62, 118, 180):
        y = math.radians(a)
        m.box(polar(R, a, RING_Z), (48, 26, 40), 'hull2', yaw=y)
        m.box(polar(R, a, RING_Z), (54, 9, 46), 'dark', yaw=y)
        m.box(polar(R + 26, a, RING_Z), (7, 16, 22), 'hull', yaw=y)
        m.box(polar(R + 30, a, RING_Z + 2), (1.5, 9, 4), 'glow', yaw=y)
        for s in (-1, 1):
            m.box(polar(R, a + s * 3.9, RING_Z + 22), (34, 4, 6), 'trim', yaw=y)
    return m


def arms():
    """Horizontal service arms from the ring out to the city, plus their lights."""
    m = Mesh()
    for a in (180, 2, 148, 32):
        y = math.radians(a)
        m.box(polar(RING_R + 135, a, RING_Z - 6), (240, 9, 7), 'hull', yaw=y)
        m.box(polar(RING_R + 135, a, RING_Z - 11), (240, 2, 2), 'winww', yaw=y)
        for r in range(40, 250, 32):
            m.box(polar(RING_R + r, a, RING_Z - 1), (6, 12, 5), 'hull2', yaw=y)
        m.box(polar(RING_R + 265, a, RING_Z - 6), (28, 20, 16), 'dark', yaw=y)
    return m


def c_ring(side):
    m = Mesh()
    cx = side * BEAM_X
    gap = 0 if side < 0 else 180
    a0, a1 = gap + 52, gap + 308
    centre = (cx, 0.0)
    m.arc(40, CRING_Z, a0, a1, rect_section(17, 19, 4), 48, 'hull', center=centre)
    m.arc(30.5, CRING_Z + 1, a0 + 2, a1 - 2, rect_section(2.4, 4), 48, 'glow', center=centre)
    m.arc(48.5, CRING_Z - 4, a0 + 4, a1 - 4, rect_section(1.2, 1.6), 48, 'wincy', center=centre)
    for k in range(9):
        a = a0 + 14 + k * (a1 - a0 - 28) / 8
        p = polar(42, a, CRING_Z)
        m.box((p[0] + cx, p[1], p[2]), (19, 6, 17), 'hull2' if k % 2 else 'dark', yaw=math.radians(a))
    for a in (a0, a1):
        p = polar(40, a, CRING_Z - 2)
        m.box((p[0] + cx, p[1], p[2]), (23, 17, 26), 'hull2', yaw=math.radians(a))
    # tip the near edge down so the ring reads as an ellipse from the hero camera
    m.v = [(x, y, z + y * 0.2) for x, y, z in m.v]
    return m


def reactor():
    m = Mesh()
    n = 48
    # stepped drum from pit floor to the rim
    tiers = [(-175, -140, 232, 'dark'), (-140, -60, 204, 'pitwall'), (-60, -48, 222, 'trim'),
             (-48, 40, 190, 'pitwall'), (40, 54, 214, 'hull2'), (54, 122, 184, 'hullwin'), (122, 132, 208, 'dark')]
    for z0, z1, r, mat in tiers:
        # open cylinders so the pool stays visible from above
        m.frustum(n, r, r, z0, z1, mat, cap=False)
        m.arc(r - 6, z1, 0, 360, rect_section(14, 2), n, 'hull')
    m.arc(RIM_R, RIM_Z - 14, 0, 360, rect_section(34, 26, 8), 96, 'hull')
    m.arc(RIM_R - 2, RIM_Z + 1, 0, 360, rect_section(18, 5, 1.5), 96, 'hull2')
    m.arc(RIM_R + 17.5, RIM_Z - 14, 0, 360, rect_section(1.5, 3), 96, 'winww')
    m.arc(RIM_R - 18, RIM_Z - 8, 0, 360, rect_section(2.5, 4), 96, 'glow')
    m.arc(150, 134, 0, 360, rect_section(7, 5, 1), 96, 'dark')
    for k in range(36):
        a = k * 10.0
        y = math.radians(a)
        m.box(polar(198, a, 30), (16, 10, 215), 'hull' if k % 3 else 'hull2', yaw=y)
        m.box(polar(207.5, a, 75), (2.0, 2.2, 90), 'wincy' if k % 3 == 0 else 'dark', yaw=y)
        m.box(polar(RIM_R, a + 5, RIM_Z + 4), (26, 11, 9), 'hull2', yaw=math.radians(a + 5))
    rng = random.Random(11)
    for _ in range(520):  # machinery greebles on the drum
        a = rng.uniform(0, 360)
        z = rng.uniform(-135, 120)
        m.box(polar(206 + rng.uniform(0, 7), a, z), (rng.uniform(4, 13), rng.uniform(4, 16), rng.uniform(3, 11)),
              rng.choice(['hull', 'hull2', 'dark', 'dark', 'trim']), yaw=math.radians(a))
    # central pedestal under the pool
    m.frustum(16, 62, 44, -175, 120, 'dark')
    return m


def mid_ring():
    m = Mesh()
    m.arc(74, 186, 0, 360, rect_section(17, 14, 4), 72, 'hull')
    m.arc(83.6, 186, 0, 360, rect_section(1.6, 4), 72, 'wincy')
    m.arc(64, 188, 0, 360, rect_section(2, 4), 72, 'glow')
    for k in range(18):
        m.box(polar(74, k * 20, 196), (15, 8, 5), 'hull2', yaw=math.radians(k * 20))
    return m


def waist():
    m = Mesh()
    for k in range(8):
        az = 22.5 + k * 45
        ctrl = [polar(118, az, 118), polar(78, az, 165), polar(46, az, 232), polar(44, az, 300), polar(66, az, 364)]
        path = _catmull(ctrl, 8)
        m.sweep(path, lambda i, t: rect_section(13 - 3 * math.sin(math.pi * t), 17 - 6 * math.sin(math.pi * t), 3),
                'hull', up=polar(1, az))
        out = [add3(p, mul3(polar(1, az), 9)) for p in path[6:-4]]
        m.sweep(out, lambda i, t: rect_section(2.2, 1.5), 'wincy' if k % 2 else 'trim', up=polar(1, az))
    for z, r in ((236, 50), (300, 49), (342, 62)):
        m.arc(r, z, 0, 360, rect_section(9, 8, 2), 48, 'hull2')
        m.arc(r + 5, z, 0, 360, rect_section(1, 2), 48, 'wincy')
    return m


def _leg(m, pts, w0, w1, az):
    path = _catmull(pts, 10)
    up = polar(1, az)
    side = (-up[1], up[0], 0.0)
    m.sweep(path, lambda i, t: rect_section(w0 + (w1 - w0) * t, (w0 + (w1 - w0) * t) * 0.72, 5), 'hull', up=up)
    for s in (-1, 1):
        flank = [add3(p, mul3(side, s * (w0 + (w1 - w0) * i / len(path)) * 0.52)) for i, p in enumerate(path)]
        m.sweep(flank, lambda i, t: rect_section(3.0, 9.0, 1), 'hull2', up=up)
        inner = [add3(p, (up[0] * 13 + side[0] * s * 7, up[1] * 13 + side[1] * s * 7, 3)) for p in path[2:-3]]
        m.sweep(inner, lambda i, t: rect_section(1.5, 1.5), 'wincy' if s > 0 else 'winww', up=up)
    for i in range(3, len(path) - 2, 3):
        w = w0 + (w1 - w0) * i / len(path)
        m.box(add3(path[i], (up[0] * w * 0.3, up[1] * w * 0.3, w * 0.34)), (w * 0.45, w * 0.55, 7), 'dark',
              yaw=math.radians(az))


def legs():
    m = Mesh()
    for az in (-121, -59, 121, 59):
        _leg(m, [polar(46, az, 292), polar(112, az, 262), polar(196, az, 196), polar(240, az, 92),
                 polar(252, az, -10)], 28, 46, az)
        y = math.radians(az)
        m.box(polar(247, az, 62), (62, 62, 34), 'hull2', yaw=y)
        m.box(polar(247, az, 83), (44, 46, 9), 'dark', yaw=y)
        m.box(polar(279, az, 62), (3, 34, 5), 'winww', yaw=y)
        m.box(polar(252, az, -65), (40, 40, 225), 'dark', yaw=y)
        m.box(polar(215, az, 60), (90, 18, 14), 'hull', yaw=y)
    for az in (180, 0):
        _leg(m, [polar(EMIT_R, az, EMIT_Z - 14), polar(215, az, 165), polar(282, az, 80), polar(345, az, 33)],
             38, 31, az)
        _leg(m, [polar(60, az, 268), polar(105, az, 236), polar(EMIT_R, az, EMIT_Z - 12)], 20, 30, az)
        c = polar(EMIT_R, az, 0)[:2]
        m.frustum(8, 31, 24, EMIT_Z - 22, EMIT_Z - 2, 'hull2', center=c, rot=math.pi / 8)
        m.frustum(8, 27, 27, EMIT_Z - 2, EMIT_Z + 3, 'dark', center=c, rot=math.pi / 8)
        m.arc(18, EMIT_Z + 5, 0, 360, rect_section(4, 4), 32, 'glow', center=c)
        m.box(polar(282, az, 70), (46, 46, 24), 'hull2', yaw=0)
        m.box(polar(300, az, -60), (26, 34, 230), 'dark', yaw=0)
    return m


def pool_arcs(radius, z, pieces, width, mat, phase):
    m = Mesh()
    for k in range(pieces):
        a = phase + k * 360 / pieces
        m.arc(radius, z, a, a + 360 / pieces * 0.68, rect_section(width, width * 0.7), 20, mat)
    return m


def build():
    """Returns parts: name, mesh, spin (deg/s about the tower axis or own centre), bob."""
    parts = [
        {'name': 'crown', 'mesh': crown()},
        {'name': 'main_ring', 'mesh': main_ring(), 'spin': 2.2},
        {'name': 'arms', 'mesh': arms()},
        {'name': 'cring_l', 'mesh': c_ring(-1), 'wobble': (7.0, 9.0, 0.0), 'pivot': (-BEAM_X, 0.0)},
        {'name': 'cring_r', 'mesh': c_ring(1), 'wobble': (7.0, 11.0, 2.0), 'pivot': (BEAM_X, 0.0)},
        {'name': 'reactor', 'mesh': reactor()},
        {'name': 'mid_ring', 'mesh': mid_ring(), 'spin': -9.0},
        {'name': 'waist', 'mesh': waist()},
        {'name': 'legs', 'mesh': legs()},
    ]
    for i, (r, pieces, w, spin, mat) in enumerate([(34, 2, 3.0, 46, 'glow'), (58, 3, 2.2, -31, 'glow'),
                                                   (88, 3, 2.6, 22, 'violet'), (116, 4, 2.0, -16, 'glow'),
                                                   (139, 5, 2.4, 11, 'wincy'), (170, 3, 1.6, -8, 'glow')]):
        parts.append({'name': f'pool_arc{i}', 'mesh': pool_arcs(r, 137 + i * 1.6, pieces, w, mat, i * 37),
                      'spin': spin})
    return parts
