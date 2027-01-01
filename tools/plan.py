"""Split the film into render jobs: prints  matrix=["0-11", ...]"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import config as C  # noqa: E402

chunk = max(int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] else 12, math.ceil(C.FRAMES / 256))
print('matrix=' + json.dumps([f'{a}-{min(a + chunk, C.FRAMES) - 1}' for a in range(0, C.FRAMES, chunk)]))
