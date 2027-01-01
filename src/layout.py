"""Pixel-to-world helpers for the hero camera, plus road geometry shared by city and infra."""
import math

import config as C

W, H = 1344.0, 756.0
F = (W / 2) / math.tan(C.CAM_HFOV / 2)
_CT, _ST = math.cos(C.CAM_PITCH), math.sin(C.CAM_PITCH)


def ground_point(u, v, z=0.0):
    """World point at height z seen at reference pixel (u, v)."""
    a, b = (u - W / 2) / F, (H / 2 - v) / F
    d = (a, _CT + b * _ST, -_ST + b * _CT)
    t = (z - C.CAM_HERO[2]) / d[2]
    return (C.CAM_HERO[0] + t * d[0], C.CAM_HERO[1] + t * d[1])


def top_height(x, y, v_top):
    """Height of a vertical object at (x, y) whose top is seen at pixel row v_top."""
    k = (H / 2 - v_top) / F
    dy = y - C.CAM_HERO[1]
    return C.CAM_HERO[2] + dy * (k * _CT - _ST) / (_CT + k * _ST)


def depth(x, y, z):
    return (y - C.CAM_HERO[1]) * _CT - (z - C.CAM_HERO[2]) * _ST


def circle3(p1, p2, p3):
    (ax, ay), (bx, by), (cx, cy) = p1, p2, p3
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
    return (ux, uy), math.hypot(ax - ux, ay - uy)


# the big curved highway on the left of the reference and the bright avenue on the right
ARC_C, ARC_R = circle3((-640.0, -350.0), (-890.0, 290.0), (-995.0, 1110.0))
ARC_A0 = math.degrees(math.atan2(-900.0 - ARC_C[1], -500.0 - ARC_C[0]))
ARC_A1 = math.degrees(math.atan2(1900.0 - ARC_C[1], -900.0 - ARC_C[0]))
HWY_A = (470.0, 400.0)
HWY_B = (5200.0, 7400.0)


def seg_dist(px, py, a, b):
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def on_road(x, y, pad):
    r = math.hypot(x, y)
    if abs(r - C.RING_ROAD_R) < 18 + pad:
        return True
    if r < 1700:
        for az in C.SPOKE_AZ:
            a = math.radians(az)
            along = x * math.cos(a) + y * math.sin(a)
            if along > 0 and abs(-x * math.sin(a) + y * math.cos(a)) < 14 + pad:
                return True
    if abs(math.hypot(x - ARC_C[0], y - ARC_C[1]) - ARC_R) < 18 + pad and x < -350 and -950 < y < 2000:
        return True
    return seg_dist(x, y, HWY_A, HWY_B) < 24 + pad
