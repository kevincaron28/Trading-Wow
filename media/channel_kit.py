"""GoldCandle channel kit for the dedicated YouTube channel and TikTok account (Kevin, Dec 17 2026).

  python media/channel_kit.py --render CLOSE_RENDER.png --out media/channel-kit [--face-box x0,y0,x1,y1]

CLOSE_RENDER is a 1080x1920 studio still of Grix (the look-dev workflow writes newsroom-presenter-close.png).
Writes:
  profile-800.png        square profile picture (YouTube and TikTok crop it to a circle; face kept inside it)
  youtube-banner.png     2560x1440 banner; all text and Grix sit in the 1546x423 area every device shows
  banner-safe-check.png  the banner with the safe area outlined (for review only, don't upload)
Fonts: Inter (free, OFL). Uses the broadcast's own colours and candle logo.
"""
import argparse, pathlib, sys
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from broadcast_v2 import GOLD, WHITE, MUTED, font, fit, logo  # noqa: E402

NAVY0, NAVY1 = (8, 13, 22), (20, 34, 52)


def gradient(w, h):
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        k = y / max(h - 1, 1)
        d.line((0, y, w, y), fill=tuple(int(a + (b - a) * k) for a, b in zip(NAVY1, NAVY0)))
    return im


def face_box(render, box):
    if box:
        return tuple(int(v) for v in box.split(","))
    w, h = render.size  # default: the close camera frames Grix's head in the upper middle
    return (int(w * .19), int(h * .245), int(w * .81), int(h * .245 + w * .62))


def profile(render, box, out):
    S = 800
    im = gradient(S, S)
    head = render.crop(box).resize((S, S), Image.Resampling.LANCZOS)
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).ellipse((40, 40, S - 40, S - 40), fill=255)
    im.paste(head, (0, 0), mask.filter(ImageFilter.GaussianBlur(2)))
    d = ImageDraw.Draw(im)
    d.ellipse((34, 34, S - 34, S - 34), outline=GOLD, width=14)
    im.save(out / "profile-800.png")


def banner(render, box, out):
    W, H = 2560, 1440
    sx0, sy0, sx1, sy1 = (W - 1546) // 2, (H - 423) // 2, (W + 1546) // 2, (H + 423) // 2
    im = gradient(W, H)
    d = ImageDraw.Draw(im)
    # Faint market chart across the whole banner (only decoration outside the safe area).
    pts, y = [], H * .62
    for i in range(0, W + 1, 64):
        y += ((i * 7919) % 97 - 46) * .9
        y = min(max(y, H * .35), H * .85)
        pts.append((i, y))
    d.line(pts, fill=(36, 62, 74), width=6)
    d.rectangle((0, 0, W, 16), fill=GOLD)
    # Grix inside the safe area, right side, in a gold-ringed circle.
    side = sy1 - sy0 - 20
    head = render.crop(box).resize((side, side), Image.Resampling.LANCZOS)
    mask = Image.new("L", (side, side), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, side, side), fill=255)
    hx, hy = sx1 - side - 10, sy0 + 10
    im.paste(head, (hx, hy), mask)
    d.ellipse((hx - 6, hy - 6, hx + side + 6, hy + side + 6), outline=GOLD, width=10)
    # Text block on the left of the safe area.
    tx, maxw = sx0 + 20, hx - sx0 - 80
    logo(d, tx, sy0 + 34, 1.55)
    d.text((tx + 100, sy0 + 26), "GOLDCANDLE", font=fit(d, "GOLDCANDLE", 112, maxw - 100, "Black"), fill=WHITE)
    d.text((tx + 104, sy0 + 146), "MARKET NEWS", font=font(44, "Bold"), fill=GOLD)
    line1 = "Daily auction house prices for WoW gold makers"
    d.text((tx, sy0 + 236), line1, font=fit(d, line1, 50, maxw, "SemiBold"), fill=WHITE)
    line2 = "Daily  \u2022  Weekly  \u2022  Raid nights  \u2022  Price alerts  \u2022  Hosted by Grix"
    d.text((tx, sy0 + 312), line2, font=fit(d, line2, 36, maxw, "Medium"), fill=MUTED)
    im.save(out / "youtube-banner.png")
    chk = im.copy()
    ImageDraw.Draw(chk).rectangle((sx0, sy0, sx1, sy1), outline=(255, 80, 80), width=6)
    chk.save(out / "banner-safe-check.png")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--render", required=True, type=pathlib.Path)
    p.add_argument("--out", required=True, type=pathlib.Path)
    p.add_argument("--face-box")
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    render = Image.open(a.render).convert("RGB")
    if render.size != (1080, 1920):
        render = render.resize((1080, 1920), Image.Resampling.LANCZOS)
    box = face_box(render, a.face_box)
    profile(render, box, a.out)
    banner(render, box, a.out)
    print("channel kit written to", a.out)


if __name__ == "__main__":
    main()
