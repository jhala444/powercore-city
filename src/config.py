"""Single source of truth: timing, framing and world constants."""
import math

FPS = 24
FRAMES = 720                      # 30 s
BPM = 140.0
BAR = 4 * 60.0 / BPM              # 1.714 s
MUSIC_START = 16.609              # seconds into the Tunetank track
SEED = 7

# Hero camera, solved from reference/reference.png (1344x756)
CAM_HERO = (0.0, -1100.0, 600.0)
CAM_PITCH = math.radians(17.6)
CAM_HFOV = math.radians(75.0)

PIT_R = 420.0                     # radius of the moat around the power source
PIT_DEPTH = 175.0
RING_ROAD_R = 585.0
SPOKE_AZ = [-90, -135, -45, 180, 0, 160, 20, 90, 120, 60, 215, -35]   # degrees, +X = right of hero view
SPOKE_Z = 28.0

# Low sun to the right of the hero view
SUN_AZ = math.radians(22.0)       # measured from +X toward +Y
SUN_EL = math.radians(7.0)
