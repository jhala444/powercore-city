"""Command line renderer.

  python src/render.py --smoke                         fast check that everything builds and renders
  python src/render.py --calibrate calib.json          exposure + colour match against the reference
  python src/render.py --stills --out out/stills       one frame per shot
  python src/render.py --frames 0-11 --out frames      a range (resumes: finished frames are skipped)
"""
import argparse
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy          # noqa: E402
import numpy as np  # noqa: E402

import config as C  # noqa: E402
import post         # noqa: E402
import shots        # noqa: E402
from scene import Stage  # noqa: E402

REFERENCE = os.path.join(HERE, '..', 'reference', 'reference.png')


def log(*a):
    print('[render]', *a, flush=True)


def configure(scene, width, height, samples, threads=0):
    r, cy = scene.render, scene.cycles
    r.engine = 'CYCLES'
    cy.device = 'CPU'
    r.resolution_x, r.resolution_y, r.resolution_percentage = width, height, 100
    cy.samples = samples
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.025
    cy.adaptive_min_samples = min(16, samples)
    cy.use_denoising = True
    cy.denoiser = 'OPENIMAGEDENOISE'
    cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    cy.max_bounces = 4
    cy.diffuse_bounces = 2
    cy.glossy_bounces = 2
    cy.transmission_bounces = 2
    cy.volume_bounces = 0
    cy.transparent_max_bounces = 40
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.sample_clamp_indirect = 4.0
    cy.filter_width = 1.5
    r.use_persistent_data = True            # keep the BVH between frames
    if threads:
        r.threads_mode, r.threads = 'FIXED', threads
    im = r.image_settings
    im.file_format, im.color_mode, im.color_depth, im.exr_codec = 'OPEN_EXR', 'RGB', '16', 'ZIP'


def load_linear(path):
    img = bpy.data.images.load(path)
    w, h = img.size
    ch = img.channels
    buf = np.empty(w * h * ch, np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    return np.nan_to_num(buf.reshape(h, w, ch)[::-1, :, :3].copy(), nan=0.0, posinf=1000.0, neginf=0.0)


def render_linear(stage, frame, exr):
    stage.apply(frame)
    stage.scene.frame_set(1)
    stage.scene.render.filepath = exr
    bpy.ops.render.render(write_still=True)
    return load_linear(exr)


def parse_frames(text):
    out = []
    for part in text.split(','):
        if '-' in part:
            a, b = part.split('-')
            out += range(int(a), int(b) + 1)
        elif part:
            out.append(int(part))
    return out


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument('--frames')
    ap.add_argument('--stills', action='store_true')
    ap.add_argument('--smoke', action='store_true')
    ap.add_argument('--calibrate')
    ap.add_argument('--calib')
    ap.add_argument('--out', default='out')
    ap.add_argument('--res', default='1920x1080')
    ap.add_argument('--samples', type=int, default=64)
    ap.add_argument('--threads', type=int, default=0)
    ap.add_argument('--keep-exr', action='store_true')
    a = ap.parse_args(argv)
    width, height = (int(v) for v in a.res.lower().split('x'))
    if a.smoke:
        width, height, a.samples = 480, 270, 8
    elif a.calibrate:
        width, height, a.samples = 960, 540, 32

    t0 = time.time()
    stage = Stage(log)
    configure(stage.scene, width, height, a.samples, a.threads)
    log(f'scene built in {time.time() - t0:.0f}s')
    os.makedirs(a.out, exist_ok=True)
    tmp = tempfile.mkdtemp()

    if a.calibrate:
        hdr = render_linear(stage, shots.HERO_FRAME + 30, os.path.join(tmp, 'cal.exr'))
        calib = post.calibrate(hdr, REFERENCE)
        os.makedirs(os.path.dirname(os.path.abspath(a.calibrate)), exist_ok=True)
        with open(a.calibrate, 'w') as fh:
            json.dump(calib, fh)
        log('calibration', {'exposure': round(calib['exposure'], 3)})
        return

    calib = json.load(open(a.calib)) if a.calib and os.path.exists(a.calib) else None
    if a.smoke:
        frames = [shots.HERO_FRAME + 30]
    elif a.stills:
        frames = shots.STILL_FRAMES
    else:
        frames = parse_frames(a.frames or f'0-{C.FRAMES - 1}')

    times = []
    for f in frames:
        jpg = os.path.join(a.out, f'frame_{f:04d}.jpg')
        if os.path.exists(jpg):
            log(f'frame {f} exists, skipped')
            continue
        t = time.time()
        exr = os.path.join(a.out if a.keep_exr else tmp, f'frame_{f:04d}.exr')
        hdr = render_linear(stage, f, exr)
        post.save(post.process(hdr, f, calib, fades=not (a.stills or a.smoke)), jpg)
        if not a.keep_exr and os.path.exists(exr):
            os.remove(exr)
        times.append(time.time() - t)
        log(f'frame {f} ({shots.shot_of(f)[0]}) {times[-1]:.0f}s  mean={hdr.mean():.4f} max={hdr.max():.1f}')
    if times:
        mean = sum(times) / len(times)
        info = {'resolution': f'{width}x{height}', 'samples': a.samples, 'seconds_per_frame': round(mean, 1),
                'full_film_runner_hours': round(mean * C.FRAMES / 3600, 1)}
        with open(os.path.join(a.out, 'timing.json'), 'w') as fh:
            json.dump(info, fh, indent=1)
        log('timing', info)


if __name__ == '__main__':
    main()
