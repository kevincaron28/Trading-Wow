"""Square cover for GoldCandle Weekly (media/ROADMAP.md item 28): 3000 x 3000 RGB JPEG, no transparency, which fits Apple
Podcasts (1400 to 3000 px square, JPEG or PNG, RGB) and Spotify. Made from the channel's own original Grix art
(media/title-art/week-in-gold.png) with the show name in the channel's Cinzel font (OFL).

Usage: python podcast_cover.py OUT.jpg
"""
import pathlib, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
ART = HERE / "title-art" / "week-in-gold.png"
FONT = HERE / "assets" / "fonts" / "cinzel" / "Cinzel-wght.ttf"
SIZE = 3000
GOLD, DARK = (246, 203, 96), (28, 14, 6)


def font(px, weight=800):
    f = ImageFont.truetype(str(FONT), px)
    try: f.set_variation_by_axes([weight])
    except (OSError, AttributeError): pass
    return f


def make(out):
    art = Image.open(ART).convert("RGB")
    w, h = art.size                                  # 1080 x 1920: Grix, the coin machine and the ledger
    top = int(h * 0.25); crop = art.crop((0, top, w, top + w))
    img = crop.resize((SIZE, SIZE), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2))
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle((0, 0, SIZE, 720), fill=(*DARK, 205))           # a dark band so the name reads at thumbnail size
    d.rectangle((0, 2440, SIZE, SIZE), fill=(*DARK, 205))
    for text, px, y in (("GOLDCANDLE", 330, 90), ("WEEKLY", 250, 420)):
        f = font(px); x = (SIZE - d.textlength(text, font=f)) / 2
        d.text((x + 10, y + 12), text, font=f, fill=(0, 0, 0, 180))
        d.text((x, y), text, font=f, fill=GOLD)
    sub = "WOW FOREVER AUCTION HOUSE NEWS"; f = font(120, 700)
    d.text(((SIZE - d.textlength(sub, font=f)) / 2, 2660), sub, font=f, fill=GOLD)
    img.convert("RGB").save(out, "JPEG", quality=90, optimize=True)
    return out


if __name__ == "__main__":
    print(make(sys.argv[1] if len(sys.argv) > 1 else "goldcandle-weekly-cover.jpg"))
