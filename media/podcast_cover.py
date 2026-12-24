"""Square cover for GoldCandle Weekly (media/ROADMAP.md item 28): 3000 x 3000 RGB JPEG, no transparency, which fits Apple
Podcasts (1400 to 3000 px square, JPEG or PNG, RGB) and Spotify. Made from the channel's own original Grix art
(media/title-art/week-in-gold.png) with the show name in the channel's Cinzel font (OFL).

The French show, Semaine en Or (Kevin, Dec 24), has the same Grix on night-blue bands, so the two covers never get mixed up.

Usage: python podcast_cover.py OUT.jpg [fr]
"""
import pathlib, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
ART = HERE / "title-art" / "week-in-gold.png"
FONT = HERE / "assets" / "fonts" / "cinzel" / "Cinzel-wght.ttf"
SIZE = 3000
GOLD, DARK = (246, 203, 96), (28, 14, 6)
WORDS = {"en": ((("GOLDCANDLE", 330, 90), ("WEEKLY", 250, 420)), "WOW FOREVER AUCTION HOUSE NEWS", DARK, 205),
         "fr": ((("SEMAINE", 360, 70), ("EN OR", 270, 410)), "L'HÔTEL DES VENTES DE WOW FOREVER", (9, 22, 58), 228)}


def font(px, weight=800):
    f = ImageFont.truetype(str(FONT), px)
    try: f.set_variation_by_axes([weight])
    except (OSError, AttributeError): pass
    return f


def make(out, lang="en"):
    names, sub, dark, alpha = WORDS[lang]
    art = Image.open(ART).convert("RGB")
    w, h = art.size                                  # 1080 x 1920: Grix, the coin machine and the ledger
    top = int(h * 0.25); crop = art.crop((0, top, w, top + w))
    img = crop.resize((SIZE, SIZE), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2))
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle((0, 0, SIZE, 720), fill=(*dark, alpha))           # a dark band so the name reads at thumbnail size
    d.rectangle((0, 2440, SIZE, SIZE), fill=(*dark, alpha))
    for text, px, y in names:
        f = font(px); x = (SIZE - d.textlength(text, font=f)) / 2
        d.text((x + 10, y + 12), text, font=f, fill=(0, 0, 0, 180))
        d.text((x, y), text, font=f, fill=GOLD)
    if lang == "fr":
        f = font(100, 700); t = "GOLDCANDLE"; d.text(((SIZE - d.textlength(t, font=f)) / 2, 2510), t, font=f, fill=GOLD)
    f = font(120, 700)
    d.text(((SIZE - d.textlength(sub, font=f)) / 2, 2660), sub, font=f, fill=GOLD)
    img.convert("RGB").save(out, "JPEG", quality=90, optimize=True)
    return out


if __name__ == "__main__":
    print(make(sys.argv[1] if len(sys.argv) > 1 else "goldcandle-weekly-cover.jpg", sys.argv[2] if len(sys.argv) > 2 else "en"))
