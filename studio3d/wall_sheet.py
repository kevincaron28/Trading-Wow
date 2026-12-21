"""Contact sheet of Zip's wall stills (stand_wall.py place --stills), with each pose's clipping check under it.
  python studio3d/wall_sheet.py --dir $WORK/wall --out $WORK/wall/zip-wall-sheet.jpg
"""
import argparse, json, pathlib
from PIL import Image, ImageDraw, ImageFont

p = argparse.ArgumentParser(); p.add_argument('--dir', required=True, type=pathlib.Path); p.add_argument('--out', required=True, type=pathlib.Path)
a = p.parse_args()
rep = next(a.dir.glob('*-wall-report.json'), None)
checks = json.loads(rep.read_text())['checks'] if rep else {}
shots = sorted(a.dir.glob('*-wall-*-*.png'))
if not shots: raise SystemExit('no stills')
W = 360; ims = []
for f in shots:
    im = Image.open(f).convert('RGB'); im = im.resize((W, round(im.height * W / im.width))); ims.append((f, im))
H = max(im.height for _, im in ims) + 54; cols = 6; rows = (len(ims) + cols - 1) // cols
sheet = Image.new('RGB', (cols * W, rows * H), (12, 14, 20)); d = ImageDraw.Draw(sheet)
try: font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 17)
except Exception: font = ImageFont.load_default()
for i, (f, im) in enumerate(ims):
    x, y = (i % cols) * W, (i // cols) * H; sheet.paste(im, (x, y))
    pose, cam = f.stem.split('-wall-')[1].rsplit('-', 1)
    c = checks.get(pose, {}); ok = c.get('ok')
    d.text((x + 8, y + im.height + 6), f'{pose} / {cam}', fill=(240, 220, 160), font=font)
    d.text((x + 8, y + im.height + 28), (f"{'OK' if ok else 'CHECK'}  floor {c.get('floor_z')}  wall {c.get('wall_gap')}  hands in {c.get('hand_inside')}  elbow {max((c.get('elbow_rise') or {}).values(), default='-')}") if c else '',
           fill=(120, 230, 140) if ok else (255, 120, 110), font=font)
sheet.save(a.out, quality=88); print('sheet', a.out, len(ims))
