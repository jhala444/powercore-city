"""Beams, vortex discs and lightning."""
import math
import random

from geo import Mesh, polar, lerp3, add3
import tower


def beams():
    """(name, mesh) - smooth-shaded shells with additive materials."""
    out = []
    for name, r, mat in (('beam_core', 6.0, 'beamcore'), ('beam_inner', 15.0, 'beam1'), ('beam_halo', 34.0, 'beam2')):
        m = Mesh()
        m.frustum(32, r, r * 0.9, 136, 2600, mat, cap=False)
        out.append((name, m))
    for side in (-1, 1):
        for name, r, mat in (('core', 2.0, 'beamcore'), ('glow', 7.5, 'beam1'), ('halo', 17.0, 'beam2')):
            m = Mesh()
            m.frustum(16, r, r * 0.7, tower.EMIT_Z + 4, 2200, mat, center=(side * tower.BEAM_X, 0.0), cap=False)
            out.append((f'side{side}_{name}', m))
    m = Mesh()                       # flare where the column leaves the crown
    m.frustum(32, 30, 5, 556, 640, 'beam1', cap=False)
    out.append(('crown_flare', m))
    return out


def disc(r0, r1, z, mat, seg=128, rings=8):
    m = Mesh()
    loops = [[polar(r0 + (r1 - r0) * k / rings, i * 360 / seg, z) for i in range(seg)] for k in range(rings + 1)]
    return m.loft(loops, mat, cap=False)


def discs():
    return [('vortex_a', disc(60, 188, tower.RING_Z - 1, 'vortex_a'), 24.0),
            ('vortex_b', disc(62, 150, tower.RING_Z + 9, 'vortex_b'), -37.0),
            ('pool', disc(2, 186, 131.0, 'pool'), 15.0),
            ('pool_core', disc(2, 92, 143.0, 'vortex_b'), -52.0),
            ('mid_swirl', disc(56, 118, 204.0, 'vortex_b'), 41.0)]


def _bolt(m, a, b, rng, jitter, radius, mat, depth=5):
    pts = [a, b]
    amp = jitter
    for _ in range(depth):
        nxt = [pts[0]]
        for p, q in zip(pts, pts[1:]):
            mid = lerp3(p, q, 0.5)
            mid = add3(mid, (rng.uniform(-amp, amp), rng.uniform(-amp, amp), rng.uniform(-amp, amp) * 0.4))
            nxt += [mid, q]
        pts, amp = nxt, amp * 0.55
    m.tube(pts, lambda t: radius * (1.0 - 0.6 * t), 4, mat)


def lightning(frame, level=1.0):
    """New jagged arcs every second frame."""
    rng = random.Random(1000 + frame // 2)
    m = Mesh()
    for _ in range(int(9 * level) + 2):
        a = rng.uniform(0, 360)
        z0 = rng.uniform(556, 900)
        _bolt(m, polar(rng.uniform(4, 22), a, z0),
              polar(rng.uniform(10, 46), a + rng.uniform(-70, 70), z0 + rng.uniform(180, 620)),
              rng, 24, rng.uniform(0.6, 1.3), 'bolt')
    for side in (-1, 1):
        for _ in range(int(2 * level) + 1):
            z0 = rng.uniform(tower.EMIT_Z + 6, 700)
            x = side * tower.BEAM_X
            _bolt(m, (x, 0, z0), (x + rng.uniform(-9, 9), rng.uniform(-9, 9), z0 + rng.uniform(90, 330)),
                  rng, 11, rng.uniform(0.45, 0.8), 'bolt')
    for _ in range(int(4 * level) + 1):           # ring to crown
        a = rng.uniform(0, 360)
        _bolt(m, polar(tower.RING_R - 18, a, tower.RING_Z + 4), polar(rng.uniform(64, 90), a + rng.uniform(-40, 40),
              rng.uniform(372, 470)), rng, 16, 0.55, 'bolt')
    for _ in range(int(4 * level) + 1):           # pool to mid ring
        a = rng.uniform(0, 360)
        _bolt(m, polar(rng.uniform(10, 40), a, 134), polar(64, a + rng.uniform(-60, 60), 188), rng, 13, 0.7, 'bolt')
    return m
