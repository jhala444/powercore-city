"""Ground, pit, spoke bridges, highways and everything that drives or flies."""
import math
import random

import config as C
import layout
from geo import Mesh, polar, rect_section, add3

SEG = 96
MAIN_SPOKES = (-90, -135, -45, 180, 0)


def ground():
    m = Mesh()
    radii = [C.PIT_R, 560, 800, 1200, 1900, 3000, 5000, 9000, 16000, 30000]
    loops = [[polar(r, i * 360 / SEG) for i in range(SEG)] for r in radii]
    m.loft(loops, 'ground', cap=False)
    return m


def pit():
    m = Mesh()
    R, D = C.PIT_R, C.PIT_DEPTH
    m.loft([[polar(R, i * 360 / SEG, -D) for i in range(SEG)], [polar(R, i * 360 / SEG, 0) for i in range(SEG)]],
           'pitwall', cap=False)
    m.add([polar(R, i * 360 / SEG, -D) for i in range(SEG)], [tuple(range(SEG))], 'pitfloor')
    for z, w in ((-128, 16), (-66, 12), (-8, 9)):
        m.arc(R - w / 2, z, 0, 360, rect_section(w, 5), SEG, 'hull')
        m.arc(R - w - 0.4, z, 0, 360, rect_section(0.8, 1.6), SEG, 'wincy' if z < -50 else 'winww')
    m.arc(R + 8, 2.5, 0, 360, rect_section(18, 5, 2), SEG, 'hull2')
    m.arc(R + 1, 6, 0, 360, rect_section(1.2, 1.2), SEG, 'wincy')
    for k in range(72):
        a = k * 5.0
        m.box(polar(R - 4, a, -D / 2), (9, 4 if k % 2 else 7, D), 'dark' if k % 2 else 'hull', yaw=math.radians(a))
    for r, z in ((262, -174), (330, -173)):
        m.arc(r, z, 0, 360, rect_section(3, 1.5), SEG, 'wincy')
    return m


def _deck(m, a, b, width, z, lamp_every, pylon_every, pylons=True):
    ax, ay = a
    bx, by = b
    length = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / length, (by - ay) / length
    nx, ny = -uy, ux
    yaw = math.atan2(uy, ux)
    mid = ((ax + bx) / 2, (ay + by) / 2)
    m.box((mid[0], mid[1], z - 2), (length, width, 3.0), 'road', yaw=yaw)
    m.box((mid[0], mid[1], z - 6), (length, width * 0.5, 5), 'dark', yaw=yaw)
    for s in (-1, 1):
        ox, oy = nx * s * width / 2, ny * s * width / 2
        m.box((mid[0] + ox, mid[1] + oy, z + 0.2), (length, 1.4, 2.6), 'hull2', yaw=yaw)
        m.box((mid[0] + ox * 1.07, mid[1] + oy * 1.07, z - 2.6), (length, 0.5, 0.7), 'winww' if s > 0 else 'wincy', yaw=yaw)
        d = 6.0
        while d < length:
            m.box((ax + ux * d + ox, ay + uy * d + oy, z + 2.2), (1.3, 1.3, 1.3), 'lamp', yaw=yaw)
            d += lamp_every
    if pylons:
        d = 40.0
        while d < length:
            x, y = ax + ux * d, ay + uy * d
            r = math.hypot(x, y)
            if r > 215:
                foot = -C.PIT_DEPTH if r < C.PIT_R else 0.0
                m.box((x, y, (foot + z - 8) / 2), (7, width * 0.55, z - 8 - foot), 'hull', yaw=yaw)
                m.box((x, y, z - 10), (11, width * 0.85, 4), 'hull2', yaw=yaw)
            d += pylon_every


def spoke_end(az):
    return 1500.0 if az in MAIN_SPOKES else 900.0 if az in (90, 120, 60, 160, 20) else C.RING_ROAD_R


def roads():
    m = Mesh()
    for az in C.SPOKE_AZ:
        a = polar(196, az)[:2]
        b = polar(spoke_end(az), az)[:2]
        _deck(m, a, b, 25 if az in MAIN_SPOKES else 18, C.SPOKE_Z, 17, 105)
    for az in (-108, -72, -158, -22, 140, 40):
        _deck(m, polar(196, az)[:2], polar(C.PIT_R, az)[:2], 14, -52, 19, 80)
    # ring road
    R = C.RING_ROAD_R
    m.arc(R, 24, 0, 360, rect_section(28, 3.5), 180, 'road')
    m.arc(R, 19, 0, 360, rect_section(14, 5), 180, 'dark')
    for s in (-1, 1):
        m.arc(R + s * 14, 26.5, 0, 360, rect_section(1.4, 2.4), 180, 'hull2')
        for k in range(200):
            m.box(polar(R + s * 14, k * 1.8, 29), (1.3, 1.3, 1.3), 'lamp')
    for k in range(36):
        m.box(polar(R, k * 10 + 4, 10), (12, 7, 22), 'hull', yaw=math.radians(k * 10 + 4))
    # the two big highways seen in the reference
    pts = arc_points(90)
    for i in range(len(pts) - 1):
        _deck(m, pts[i], pts[i + 1], 30, 34, 16, 70)
    _deck(m, layout.HWY_A, layout.HWY_B, 44, 32, 13, 120)
    return m


def arc_points(n):
    a0, a1 = layout.ARC_A0, layout.ARC_A1
    if a1 - a0 > 180:
        a1 -= 360
    if a0 - a1 > 180:
        a1 += 360
    cx, cy = layout.ARC_C
    return [(cx + layout.ARC_R * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + layout.ARC_R * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def car_mesh(kind):
    m = Mesh()
    m.box((0, 0, 0.9), (8.5, 3.2, 1.6), 'dark')
    m.box((3.9 if kind == 'carW' else -3.9, 0, 1.5), (1.6, 3.0, 1.0), kind)
    m.box((0, 0, 1.9), (4.0, 2.6, 0.5), 'trim')
    return m


def craft_mesh():
    m = Mesh()
    m.loft([[(9, 0, 0), (9, 0.2, 0.4), (9, 0, 0.8), (9, -0.2, 0.4)],
            [(-1, 4.2, -0.4), (-1, 0, 2.2), (-1, -4.2, -0.4), (-1, 0, -1.4)],
            [(-7, 2.2, 0), (-7, 0, 1.2), (-7, -2.2, 0), (-7, 0, -0.6)]], 'hull2')
    m.box((-7.6, 0, 0.3), (1.2, 3.4, 0.8), 'glow')
    m.box((1.5, 0, 1.9), (2.4, 1.6, 0.5), 'wincy')
    m.box((-4, 0, -0.9), (9, 0.6, 0.5), 'carR')
    return m


class Path:
    """Polyline sampled by distance."""

    def __init__(self, pts, z, loop=False):
        self.pts = pts + ([pts[0]] if loop else [])
        self.z = z
        self.acc = [0.0]
        for a, b in zip(self.pts, self.pts[1:]):
            self.acc.append(self.acc[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        self.length = self.acc[-1]

    def at(self, s, lateral):
        lo, hi = 0, len(self.acc) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if self.acc[mid] <= s:
                lo = mid
            else:
                hi = mid
        a, b = self.pts[lo], self.pts[hi]
        seg = self.acc[hi] - self.acc[lo] or 1.0
        t = (s - self.acc[lo]) / seg
        ux, uy = (b[0] - a[0]) / seg, (b[1] - a[1]) / seg
        return (a[0] + (b[0] - a[0]) * t - uy * lateral, a[1] + (b[1] - a[1]) * t + ux * lateral, self.z,
                math.atan2(uy, ux))


def traffic(seed=C.SEED):
    """List of cars: (path, start, speed, lateral, direction)."""
    rng = random.Random(seed + 5)
    cars = []

    def fill(path, lanes, gap):
        for lat, direction in lanes:
            s = rng.uniform(0, gap)
            while s < path.length:
                cars.append((path, s, rng.uniform(24, 44), lat + rng.uniform(-0.6, 0.6), direction))
                s += rng.uniform(0.35, 1.8) * gap

    for az in C.SPOKE_AZ:
        fill(Path([polar(205, az)[:2], polar(spoke_end(az), az)[:2]], C.SPOKE_Z + 0.3),
             [(-7.5, 1), (-3, 1), (3, -1), (7.5, -1)] if az in MAIN_SPOKES else [(-4, 1), (4, -1)], 58)
    fill(Path([polar(C.RING_ROAD_R, i * 3)[:2] for i in range(120)], 26.3, True),
         [(-8, 1), (-3, 1), (3, -1), (8, -1)], 60)
    fill(Path(arc_points(90), 34.3), [(-9, 1), (-4, 1), (4, -1), (9, -1)], 62)
    fill(Path([layout.HWY_A, layout.HWY_B], 32.3), [(-15, 1), (-10, 1), (-5, 1), (5, -1), (10, -1), (15, -1)], 70)
    for k in range(-11, 12):          # surface streets near the centre
        for horizontal in (False, True):
            c = k * 90.0
            a, b = ((-1400, c), (1400, c)) if horizontal else ((c, -1400), (c, 1400))
            path = Path([a, b], 0.4)
            for lat, direction in ((-3.0, 1), (3.0, -1)):
                s = rng.uniform(0, 160)
                while s < path.length:
                    x, y = path.at(s, lat)[:2]
                    if math.hypot(x, y) > C.PIT_R + 60:
                        cars.append((path, s, rng.uniform(9, 16), lat, direction))
                    s += rng.uniform(60, 250)
    return cars


def car_pose(car, t):
    path, start, speed, lateral, direction = car
    s = (start + direction * speed * t) % path.length
    x, y, z, yaw = path.at(s, lateral)
    if direction < 0:
        yaw += math.pi
    hidden = path.z < 1 and math.hypot(x, y) < C.PIT_R + 20     # surface cars never cross the pit
    return (x, y, z if not hidden else -500.0), yaw


def flyers(seed=C.SEED):
    rng = random.Random(seed + 9)
    return [(rng.uniform(270, 1000), rng.uniform(150, 420), rng.uniform(0, 360),
             rng.choice([-1, 1]) * rng.uniform(3.0, 7.5), rng.uniform(1.0, 1.9)) for _ in range(46)]


def flyer_pose(f, t):
    r, z, a0, w, scale = f
    a = a0 + w * t
    return polar(r, a, z), math.radians(a + (90 if w > 0 else -90)), scale
