"""Frames -> H.264, then cut and master the music bed onto it.

  python tools/encode.py --frames frames --out powercore.mp4 --music track.mp3
  python tools/encode.py --mux-only silent.mp4 --music track.mp3 --out final.mp4
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import config as C  # noqa: E402


def run(cmd):
    print(' '.join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def has_audio(path):
    if not path or not os.path.exists(path):
        return False
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=codec_name',
                        '-of', 'csv=p=0', path], capture_output=True, text=True)
    return r.returncode == 0 and bool(r.stdout.strip())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--frames', default='frames')
    ap.add_argument('--out', default='out/powercore.mp4')
    ap.add_argument('--music')
    ap.add_argument('--mux-only')
    a = ap.parse_args()
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)

    silent = a.mux_only
    if not silent:
        missing = [i for i in range(C.FRAMES) if not os.path.exists(os.path.join(a.frames, f'frame_{i:04d}.jpg'))]
        if missing:
            sys.exit(f'{len(missing)} frames missing, first ones: {missing[:20]}. Re-run the failed render jobs.')
        silent = os.path.splitext(a.out)[0] + '_silent.mp4'
        run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(C.FPS), '-i',
             os.path.join(a.frames, 'frame_%04d.jpg'), '-vf',
             'scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p', '-c:v', 'libx264', '-preset',
             'slow', '-crf', '17', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
             '-movflags', '+faststart', silent])

    if not has_audio(a.music):
        print('::warning::No usable music file, writing the film without sound.')
        if os.path.abspath(silent) != os.path.abspath(a.out):
            shutil.copy(silent, a.out)
        return
    seconds = C.FRAMES / C.FPS
    length = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                   a.music], capture_output=True, text=True, check=True).stdout)
    start = 0.0 if length < 40 else C.MUSIC_START       # an already-cut 30 s file starts at zero
    fades = f'afade=t=in:st=0:d=0.12,afade=t=out:st={seconds - 1.3}:d=1.3'
    target = 'loudnorm=I=-14:TP=-1.5:LRA=11'
    probe = subprocess.run(['ffmpeg', '-hide_banner', '-ss', str(start), '-t', str(seconds), '-i', a.music,
                            '-af', f'{fades},{target}:print_format=json', '-f', 'null', '-'],
                           capture_output=True, text=True, check=True).stderr
    m = json.loads(probe[probe.rindex('{'):probe.rindex('}') + 1])
    measured = (f":measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
                f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    chain = f'[1:a]{fades},{target}{measured},aresample=48000[a]'
    run(['ffmpeg', '-y', '-loglevel', 'error', '-i', silent, '-ss', str(start), '-t', str(seconds), '-i',
         a.music, '-filter_complex', chain, '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a',
         '256k', '-shortest', '-movflags', '+faststart', a.out])


if __name__ == '__main__':
    main()
