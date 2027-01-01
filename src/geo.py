"""Pure-Python mesh builders (no bpy) so geometry can be checked without Blender."""
import math


def add3(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def sub3(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def mul3(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def norm(a):
    n = math.sqrt(a[0] ** 2 + a[1] ** 2 + a[2] ** 2) or 1.0
    return (a[0] / n, a[1] / n, a[2] / n)
def lerp3(a, b, t): return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)
def polar(r, deg, z=0.0):
    a = math.radians(deg)
    return (r * math.cos(a), r * math.sin(a), z)


class Mesh:
    def __init__(self):
        self.v, self.f, self.m = [], [], []

    def add(self, verts, faces, mat):
        n = len(self.v)
        self.v.extend(verts)
        for face in faces:
            self.f.append(tuple(i + n for i in face))
            self.m.append(mat)
        return self

    def box(self, c, s, mat, yaw=0.0):
        cx, cy, cz = c
        hx, hy, hz = s[0] / 2, s[1] / 2, s[2] / 2
        co, si = math.cos(yaw), math.sin(yaw)
        pts = []
        for dz in (-hz, hz):
            for dx, dy in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)):
                pts.append((cx + dx * co - dy * si, cy + dx * si + dy * co, cz + dz))
        return self.add(pts, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5),
                              (2, 3, 7, 6), (3, 0, 4, 7)], mat)

    def loft(self, rings, mat, cap=True, cap_mat=None):
        """rings: list of equal-length closed loops."""
        n = len(rings[0])
        pts = [p for ring in rings for p in ring]
        faces = []
        for k in range(len(rings) - 1):
            a, b = k * n, (k + 1) * n
            for i in range(n):
                j = (i + 1) % n
                faces.append((a + i, a + j, b + j, b + i))
        self.add(pts, faces, mat)
        if cap:
            self.add(list(rings[0]), [tuple(reversed(range(n)))], cap_mat or mat)
            self.add(list(rings[-1]), [tuple(range(n))], cap_mat or mat)
        return self

    def frustum(self, n, r0, r1, z0, z1, mat, center=(0.0, 0.0), rot=0.0, cap=True, cap_mat=None):
        def loop(r, z):
            return [(center[0] + r * math.cos(rot + 2 * math.pi * i / n),
                     center[1] + r * math.sin(rot + 2 * math.pi * i / n), z) for i in range(n)]
        return self.loft([loop(r0, z0), loop(r1, z1)], mat, cap, cap_mat)

    def sweep(self, path, profile, mat, cap=True, up=(0, 0, 1)):
        """profile(i, t) -> list of (side, normal) offsets; path: list of points."""
        rings, count = [], len(path)
        for i, p in enumerate(path):
            t = norm(sub3(path[min(i + 1, count - 1)], path[max(i - 1, 0)]))
            side = cross(t, up)
            if sum(c * c for c in side) < 1e-6:
                side = (1, 0, 0)
            side = norm(side)
            nrm = norm(cross(side, t))
            rings.append([add3(p, add3(mul3(side, a), mul3(nrm, b)))
                          for a, b in profile(i, i / max(count - 1, 1))])
        return self.loft(rings, mat, cap)

    def tube(self, path, radius, sides, mat, cap=False):
        def prof(i, t):
            r = radius(t) if callable(radius) else radius
            return [(r * math.cos(2 * math.pi * k / sides), r * math.sin(2 * math.pi * k / sides))
                    for k in range(sides)]
        return self.sweep(path, prof, mat, cap)

    def arc(self, R, z, a0, a1, section, seg, mat, center=(0.0, 0.0), cap=True):
        """Revolve a closed (dr, dz) section from angle a0 to a1 (degrees)."""
        full = abs(a1 - a0) >= 359.9
        rings = []
        for i in range(seg + 1):
            a = math.radians(a0 + (a1 - a0) * i / seg)
            c, s = math.cos(a), math.sin(a)
            rings.append([(center[0] + (R + dr) * c, center[1] + (R + dr) * s, z + dz) for dr, dz in section])
        return self.loft(rings, mat, cap and not full)


def rect_section(w, h, chamfer=0.0):
    w, h = w / 2, h / 2
    if not chamfer:
        return [(-w, -h), (w, -h), (w, h), (-w, h)]
    c = chamfer
    return [(-w + c, -h), (w - c, -h), (w, -h + c), (w, h - c), (w - c, h), (-w + c, h), (-w, h - c), (-w, -h + c)]
