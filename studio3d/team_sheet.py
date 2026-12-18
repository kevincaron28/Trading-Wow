"""One lineup picture of the GoldCandle news team (news_team.py): front and three-quarter stills of each
anchor with name and beat underneath. Grix uses his latest look sheet when it is present.
  python studio3d/team_sheet.py --team DIR --out lineup.png
Private R&D preview only.
"""
import argparse, pathlib, sys, textwrap
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import news_team

p = argparse.ArgumentParser(); p.add_argument('--team', required=True, type=pathlib.Path); p.add_argument('--out', required=True, type=pathlib.Path)
a = p.parse_args()
CW, CH = 480, 600  # one cell, 4:5
NAVY, GOLD, CREAM, GREY = (8, 14, 28), (232, 176, 64), (236, 228, 210), (150, 150, 160)


def font(size, bold=False):
    for f in (f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if bold else ''}.ttf",):
        try: return ImageFont.truetype(f, size)
        except OSError: pass
    return ImageFont.load_default()


def cell(path):
    if not path.exists():
        im = Image.new('RGB', (CW, CH), (20, 26, 40)); d = ImageDraw.Draw(im)
        d.text((CW // 2, CH // 2), 'not rendered', fill=GREY, font=font(26), anchor='mm'); return im
    im = Image.open(path).convert('RGB')
    r = max(CW / im.width, CH / im.height); im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    x, y = (im.width - CW) // 2, (im.height - CH) // 2
    return im.crop((x, y, x + CW, y + CH))


ids = list(news_team.ANCHORS)
pad, cap = 24, 150
sheet = Image.new('RGB', (pad + len(ids) * (CW + pad), 110 + 2 * (CH + pad) + cap), NAVY)
d = ImageDraw.Draw(sheet)
d.text((pad, 34), 'GoldCandle News Network: proposed anchor team (private preview)', fill=GOLD, font=font(40, True))
for i, k in enumerate(ids):
    s = news_team.ANCHORS[k]; x = pad + i * (CW + pad); y = 110
    sheet.paste(cell(a.team / k / f'{k}-front.png'), (x, y))
    sheet.paste(cell(a.team / k / f'{k}-three-quarter.png'), (x, y + CH + pad))
    ty = y + 2 * (CH + pad) + 6
    d.text((x, ty), s['name'], fill=GOLD, font=font(30, True))
    d.multiline_text((x, ty + 42), textwrap.fill(s['role'], 38), fill=CREAM, font=font(21), spacing=4)
    kinds = ', '.join(kind for kind, who in news_team.DESK.items() if who == k)
    d.text((x, ty + 104), 'Episodes: ' + kinds, fill=GREY, font=font(19))
a.out.parent.mkdir(parents=True, exist_ok=True); sheet.save(a.out)
print('TEAM sheet', a.out, sheet.size, flush=True)
