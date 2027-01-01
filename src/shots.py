"""Shot table. Cuts sit on bar lines of the 140 BPM track (see studio/SHOTS.md)."""
import math

import config as C
from geo import lerp3, polar

HERO_TGT = (0.0, C.CAM_HERO[1] + 1100.0 * math.cos(C.CAM_PITCH), C.CAM_HERO[2] - 1100.0 * math.sin(C.CAM_PITCH))
HERO_LENS = 36.0 / (2.0 * math.tan(C.CAM_HFOV / 2))   # horizontal sensor 36 mm


def _push(k):
    return lerp3(C.CAM_HERO, HERO_TGT, k)


# name, first frame, last frame, ease, camera path(t) -> (pos, target, lens_mm)
def s1(t):
    return lerp3((-980, -3350, 930), (-690, -2700, 820), t), lerp3((0, 100, 270), (0, 0, 300), t), 29.0


def s2(t):
    return lerp3((-600, -1540, 262), (-400, -1090, 275), t), lerp3((30, 0, 300), (0, 0, 325), t), 24.0


def s3(t):
    az = -94 + 3 * t
    return polar(940 - 330 * t, az, 84 - 8 * t), lerp3((0, 0, 185), (0, 0, 205), t), 21.0


def s4(t):
    return lerp3((300, -585, 245), (262, -545, 275), t), lerp3((0, 0, 120), (0, 0, 365), t), 20.0


def s5(t):
    return _push(0.075 * t), HERO_TGT, HERO_LENS


def s6(t):
    az = -68 + 26 * t
    return polar(520 - 30 * t, az, 505 - 15 * t), (0.0, 0.0, 385.0), 34.0


def s7(t):
    return lerp3((40, -1210, 650), (150, -2350, 1190), t), lerp3((0, 0, 285), (0, 250, 190), t), 25.0


SHOTS = [
    ('S1_endless_city', 0, 95, False, s1),
    ('S2_canyon_glide', 96, 177, False, s2),
    ('S3_bridge_skim', 178, 260, False, s3),
    ('S4_leg_tilt', 261, 342, False, s4),
    ('S5_hero_drop', 343, 506, False, s5),
    ('S6_ring_orbit', 507, 589, False, s6),
    ('S7_pull_back', 590, 719, True, s7),
]
HERO_FRAME = 343
STILL_FRAMES = [48, 137, 220, 320, 373, 548, 660]   # 373 = hero framing, after the drop flash


def shot_of(frame):
    for s in SHOTS:
        if s[1] <= frame <= s[2]:
            return s
    return SHOTS[-1]


def camera(frame):
    _, a, b, ease, path = shot_of(frame)
    t = (frame - a) / max(b - a, 1)
    if ease:
        t = 1 - (1 - t) ** 1.7
    return path(t)
