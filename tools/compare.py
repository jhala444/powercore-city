"""compare.jpg: reference beside the hero still.  sheet.jpg: every shot."""
import os
import sys

from PIL import Image, ImageDraw

root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
out = sys.argv[1] if len(sys.argv) > 1 else 'out'
stills = os.path.join(out, 'stills')
names = sorted(f for f in os.listdir(stills) if f.endswith('.jpg')) if os.path.isdir(stills) else []


def tile(path, label):
    im = Image.open(path).convert('RGB').resize((960, 540), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 12 + 7 * len(label), 20], fill=(0, 0, 0))
    d.text((6, 4), label, fill=(255, 255, 255))
    return im


if names:
    sheet = Image.new('RGB', (1920, 540 * ((len(names) + 1) // 2)))
    for i, n in enumerate(names):
        sheet.paste(tile(os.path.join(stills, n), n), (960 * (i % 2), 540 * (i // 2)))
    sheet.save(os.path.join(out, 'sheet.jpg'), quality=92)
hero = os.path.join(stills, 'frame_0373.jpg')
if os.path.exists(hero):
    pair = Image.new('RGB', (1920, 540))
    pair.paste(tile(os.path.join(root, 'reference', 'reference.png'), 'REFERENCE'), (0, 0))
    pair.paste(tile(hero, 'RENDER'), (960, 0))
    pair.save(os.path.join(out, 'compare.jpg'), quality=94)
