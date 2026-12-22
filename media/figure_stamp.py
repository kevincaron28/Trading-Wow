"""The figure lands (media/ROADMAP.md V5): a story's big number gets a moment when it is said.

A quick scale punch (up to 1.25x, back to 1.0 in about 0.25 s with a small dip under, settled by 0.45 s), a soft gold
glow and a glint across the glyphs, and a few small gold coins that spin out from the figure and fall away. Everything is
drawn with Pillow from arithmetic: no art files.

The digits are the published figure from the very first frame (ROADMAP item 33): this module only ever draws the text it
is given, at the font it is given, and then scales, lights and decorates that picture. Nothing counts up.

GOLDCANDLE_FIGURE_STAMP=off brings back the look from before (the card's old landing pop, no stamp on the strap, no ding).

  draw(im, xy, text, font, fill, st)   st: seconds since the figure was said (None: no stamp, plain text)
"""
from __future__ import annotations
import hashlib, math, os
from PIL import Image, ImageChops, ImageDraw, ImageFilter

GOLD = (241, 196, 93); GOLD_DARK = (168, 112, 30); GOLD_LIGHT = (255, 236, 170)

PEAK = 1.25        # the punch: this much bigger on the spoken word
PRE = 0.07         # it swells this many seconds before the word starts (two frames), so the peak lands on the word
DOWN = 0.25        # back to (a little under) full size this long after the word starts
UNDER = 0.965      # the small overshoot below 1.0
SETTLE = 0.45      # settled at exactly 1.0 from here on
GLOW = 0.55        # seconds the gold glow behind the figure lasts
GLINT = 0.36       # seconds the glint takes to run across the figure
SPARK_LIFE = 0.62  # seconds the coins fly
SPARKS = 7
END = max(SETTLE, GLOW, GLINT, SPARK_LIFE)   # after this the figure is drawn as plain text again
DING_GAP = 0.3     # no ding within this many seconds of another coin or reveal sound (show3d.figure_dings)


def on():
    return os.environ.get("GOLDCANDLE_FIGURE_STAMP", "on").strip().lower() not in ("off", "0", "false", "no", "classic")


def scale(st):
    """Size of the figure st seconds after it is said: 1.0 before and after, PEAK on the word."""
    if st is None or st < -PRE or st >= SETTLE: return 1.0
    if st < 0:
        u = (st + PRE) / PRE; return 1 + (PEAK - 1) * (1 - (1 - u) ** 2)
    if st < DOWN:
        u = st / DOWN; return PEAK + (UNDER - PEAK) * (1 - (1 - u) ** 3)
    u = (st - DOWN) / (SETTLE - DOWN); return UNDER + (1 - UNDER) * (u * u * (3 - 2 * u))


def active(st):
    return st is not None and on() and -PRE <= st < END


def card_moment(cues, fallback):
    """Card time of the stamp: when the voice says the headline (card_cues part "metric"), else the card's landing time."""
    return next((at for at, part in cues if part == "metric"), fallback)


def _fade(st, life):
    return 0.0 if st < 0 or st >= life else (1 - st / life) ** 1.4


def _coin(layer, cx, cy, r, spin, a):
    """One small gold coin seen edge-on as it spins: an ellipse with a dark rim and a light glint."""
    rx = max(1.2, r * abs(math.cos(spin)))
    d = ImageDraw.Draw(layer)
    d.ellipse((cx - rx, cy - r, cx + rx, cy + r), fill=(*GOLD, int(255 * a)), outline=(*GOLD_DARK, int(255 * a)), width=max(1, int(r / 4)))
    if rx > r * 0.45:
        d.ellipse((cx - rx * 0.45, cy - r * 0.6, cx - rx * 0.05, cy - r * 0.2), fill=(*GOLD_LIGHT, int(230 * a)))


def sparks(text, st, box, size):
    """[(x, y, r, spin, alpha)] for the coins at st. They start just outside the figure's box, never on its digits, and
    fly out to both sides and a little up (not up over a title above), rising at most about half the figure's height before they fall, so
    they stay near the figure (on a strap, clear of the speaker's mouth above it). Seeded by the text: the same figure
    always throws the same coins."""
    if st < 0 or st >= SPARK_LIFE: return []
    x0, y0, x1, y1 = box; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    rx, ry = (x1 - x0) / 2 + size * 0.12, (y1 - y0) / 2 + size * 0.1
    seed = int(hashlib.sha1(text.encode()).hexdigest()[:8], 16)
    out = []; a = _fade(st, SPARK_LIFE)
    for k in range(SPARKS):
        h = ((seed >> (k * 3)) & 0xFF) / 255; h2 = (((seed * 2654435761) & 0xFFFFFFFF) >> (k * 3) & 0xFF) / 255
        th = math.radians(6 + 50 * h if k % 2 == 0 else 124 + 50 * h)   # two low fans, out to the right and the left
        ux, uy = math.cos(th), -math.sin(th)
        v = size * (1.9 + 1.3 * h2)                                    # px per second, scaled to the figure
        x = cx + ux * (rx + v * st * 1.4)
        y = cy + uy * ry + uy * v * st * 0.9 + 0.5 * size * 7.0 * st * st
        r = size * (0.075 + 0.035 * h) * (1 - 0.3 * st / SPARK_LIFE)
        out.append((x, y, r, 8 * st + k * 0.9, a))
    return out


def draw(im: Image.Image, xy, text, font, fill, st=None, max_w=None, pivot="left", **kw):
    """Draw text at xy exactly as ImageDraw.text would, then the stamp at st seconds after the word (when active).
    max_w: the widest the figure may grow (the punch is smaller for a figure that already fills its space).
    pivot: "left" grows a left-aligned figure to the right (it keeps its place in its panel), "center" about its middle.
    kw: anchor, stroke_width and stroke_fill, passed to ImageDraw.text (the graphics kit draws its figures stroked, from
    the baseline). Returns the scale used (1.0 when there is no stamp)."""
    d = ImageDraw.Draw(im)
    if not active(st):
        d.text(xy, text, font=font, fill=fill, **kw); return 1.0
    fill = tuple(fill); alpha = (fill[3] / 255) if len(fill) == 4 else 1.0
    box_kw = {k: v for k, v in kw.items() if k in ('anchor', 'stroke_width')}
    bx0, by0, bx1, by1 = d.textbbox(xy, text, font=font, **box_kw); bw, bh = bx1 - bx0, by1 - by0
    pad = int(font.size * 0.5)
    lay = Image.new("RGBA", (bw + 2 * pad, bh + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(lay).text((xy[0] - bx0 + pad, xy[1] - by0 + pad), text, font=font, fill=fill, **kw)   # the published figure, as given
    glyphs = lay.getchannel("A")
    peak = PEAK if not max_w or bw * PEAK <= max_w else max(1.0, max_w / max(1, bw))
    s = 1 + (scale(st) - 1) * ((peak - 1) / (PEAK - 1))
    # gold glow behind the glyphs
    g = _fade(max(0.0, st), GLOW) * (1.0 if st >= 0 else (st + PRE) / PRE)
    if g > 0.01:
        halo = glyphs.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(font.size * 0.12))
        glow = Image.new("RGBA", lay.size, (*GOLD, 0)); glow.putalpha(halo.point(lambda q: int(q * 0.85 * g * alpha)))
        lay = Image.alpha_composite(glow, lay)
    # a glint: a slanted band of light running left to right across the glyphs
    if 0 <= st < GLINT:
        u = st / GLINT; w, h = lay.size; cx = -0.3 * w + 1.6 * w * u; band = max(6, int(font.size * 0.28))
        m = Image.new("L", lay.size, 0)
        ImageDraw.Draw(m).polygon([(cx - band, h), (cx, h), (cx + h * 0.45, 0), (cx + h * 0.45 - band, 0)], fill=int(235 * (1 - abs(2 * u - 1) ** 3)))
        m = m.filter(ImageFilter.GaussianBlur(band * 0.25))
        shine = Image.new("RGBA", lay.size, (*GOLD_LIGHT, 0)); shine.putalpha(ImageChops.multiply(m, glyphs))
        lay = Image.alpha_composite(lay, shine)
    if abs(s - 1) > 1e-3:
        lay = lay.resize((max(1, round(lay.width * s)), max(1, round(lay.height * s))), Image.Resampling.BICUBIC)
    cy = (by0 + by1) / 2
    if pivot == "left": _paste(im, lay, round(bx0 - pad * s), round(cy - lay.height / 2))
    else: _paste(im, lay, round((bx0 + bx1) / 2 - lay.width / 2), round(cy - lay.height / 2))
    # the coins start outside the figure at its biggest, so none lands on a digit during the punch
    gx0 = bx0 if pivot == "left" else (bx0 + bx1) / 2 - bw * peak / 2
    coins = sparks(text, st, (gx0, cy - bh * peak / 2, gx0 + bw * peak, cy + bh * peak / 2), font.size)
    if coins:
        layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
        for x, y, r, spin, a in coins: _coin(layer, x, y, r, spin, a * alpha)
        im.alpha_composite(layer)
    return s


def _paste(im, lay, x, y):
    """alpha_composite that clips at the image edges (Pillow's refuses a box outside the image)."""
    sx0, sy0 = max(0, -x), max(0, -y); x, y = max(0, x), max(0, y)
    sx1, sy1 = min(lay.width, sx0 + im.width - x), min(lay.height, sy0 + im.height - y)
    if sx1 > sx0 and sy1 > sy0: im.alpha_composite(lay.crop((sx0, sy0, sx1, sy1)), (x, y))
