# Powercore City: a 30 s film

An endless city with a power-source megastructure at its heart. Blender 4.5 (Cycles, CPU) on GitHub Actions, 720 frames at 24 fps, cut to a 140 BPM track.

**Status:** the Python logic, camera layout and audio sync were tested without Blender. It has **not** been rendered in real Blender yet, so the preview run is the first true test.

## Run it
1. Create a **public** repo and push everything here to the `main` branch, including the hidden `.github` folder.
2. **Actions** → **1 - Preview stills** → **Run workflow**.
3. Download **preview-stills**. Look at `compare.jpg` (your reference beside the render) and `sheet.jpg`. Send both to Claude, with the timing from the run summary.
4. When the stills look right: **Actions** → **2 - Render film** → **Run workflow**. Download **powercore-film**.

## Music
The MP3 is not in this repo (keep Pixabay tracks out of public repos). Pick one:
- **Phone editor:** render without music, then lay `powercore_music_30s.mp3` over the video from 0:00.
- **In the workflow:** paste a direct download link into `music_url`, or save it as a `MUSIC_URL` secret.
- **Command line:** `python tools/encode.py --mux-only powercore.mp4 --music track.mp3 --out final.mp4`

The track is Content ID registered, so keep the Pixabay licence certificate in case a platform raises a claim.

## If something fails
- **Smoke test fails:** send Claude the log. It stops within the first step, before any long render.
- **A render job fails:** use **Re-run failed jobs**.
- **A job hits the 6 hour limit:** start again with `chunk` = 6 or lower.
- **Too slow:** `samples` 48, or 1280x720.

## Layout
| Path | What |
|---|---|
| `src/tower.py` | the power source |
| `src/city.py`, `src/infra.py` | buildings, pit, bridges, traffic |
| `src/materials.py` | windows, metal, haze, sky, energy |
| `src/shots.py` | the seven camera moves |
| `src/post.py` | glow, colour match, grain, fades |
| `studio/` | brief and shot list |
