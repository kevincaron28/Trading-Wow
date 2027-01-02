"""The goblin graphics kit (media/ROADMAP.md Phase 10, V3): one look for the top strip, the ticker, the story strap and the
chart card frame, so the graphics belong to the 3D goblin newsroom (brass, riveted iron, dark navy, gold) instead of reading
as flat app boxes.

Everything is drawn here with Pillow and numpy: brass frame edges with a brushed sheen, a dark-navy panel with a faint grain,
rivets on the frame. No downloaded images. Headings and big figures use Cinzel (SIL Open Font License, from
github.com/google/fonts ofl/cinzel, committed with its OFL.txt in media/assets/fonts/cinzel/); small figures and body text
stay in Inter. Without the font file the kit falls back to Inter Black.

Every element moves the same way: slide() brings it in with a small overshoot and settle in about 0.35 s, slide_out() takes
it away. Both are built on broadcast_v2.ease.

Switch: GOLDCANDLE_GRAPHICS_KIT, on unless set to off (then every overlay is drawn as it was on Dec 22).
"""
from __future__ import annotations
import functools, math, os, pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import broadcast_v2 as v2

FONT_FILE = pathlib.Path(__file__).resolve().parent / "assets" / "fonts" / "cinzel" / "Cinzel-wght.ttf"

BRASS = (204, 158, 78); BRASS_HI = (255, 228, 160); BRASS_LO = (128, 88, 36); BRASS_DK = (52, 34, 12)
NAVY = (12, 20, 34); NAVY_HI = (26, 40, 62); EDGE = (6, 8, 12)
ENAMEL_RED = (196, 34, 40)

MOVE_S = 0.35      # the shared in move: slide, small overshoot, settle
OUT_S = 0.25       # the shared out move


def on() -> bool:
    """The kit is on unless GOLDCANDLE_GRAPHICS_KIT=off (or 0, false, no)."""
    return os.environ.get("GOLDCANDLE_GRAPHICS_KIT", "on").strip().lower() not in ("off", "0", "false", "no", "classic")


_display: dict = {}
def display(size: int, weight: int = 900) -> ImageFont.FreeTypeFont:
    """Cinzel at `weight` (400 to 900) for headings and big figures; Inter Black when the font file is missing."""
    key = (size, weight)
    if key not in _display:
        try:
            f = ImageFont.truetype(str(FONT_FILE), size)
            try: f.set_variation_by_axes([weight])
            except Exception: pass   # a FreeType without variations draws the regular weight
            _display[key] = f
        except OSError:
            _display[key] = v2.font(size, "Black")
    return _display[key]


def fit_display(d, text, size, maxw, minsize=20, weight=900):
    while size > minsize and d.textlength(text, font=display(size, weight)) > maxw: size -= 2
    return display(size, weight)


# ----------------------------------------------------------------------------- the shared move
def _bump(u):
    """The overshoot: zero until the slide is mostly done, then a small push past the mark that settles back."""
    return math.sin(math.pi * (u - 0.45) / 0.55) if 0.45 < u < 1 else 0.0


def slide(t: float, dist: float, dur: float = MOVE_S, over: float | None = None) -> tuple[int, float]:
    """(x offset, alpha) of an element sliding in from the left over `dist` px, t seconds after it starts. The offset runs
    from -dist to a few px past 0 and settles at exactly 0 at `dur`; alpha reaches 1 in the first 0.12 s. For an element
    that comes in from the right, use the negated offset."""
    if t >= dur: return 0, 1.0
    u = max(0.0, t / dur)
    over = min(18.0, dist * 0.12) if over is None else over
    return int(round(-dist * (1 - v2.ease(u)) + over * _bump(u))), min(1.0, max(0.0, t / 0.12))


def slide_out(left: float, dist: float, dur: float = OUT_S) -> tuple[int, float]:
    """(x offset, alpha) of an element leaving to the left, `left` seconds before it is gone (no overshoot)."""
    if left >= dur: return 0, 1.0
    u = max(0.0, left / dur)
    return int(round(-dist * (1 - v2.ease(u)))), min(1.0, max(0.0, left / 0.1))


def fade(im: Image.Image, a: float) -> Image.Image:
    """The layer with its alpha scaled by a (0..1)."""
    if a >= 1: return im
    im = im.copy(); im.putalpha(im.getchannel("A").point(lambda q: int(q * max(0.0, a)))); return im


# ----------------------------------------------------------------------------- textures
def _noise(w, h, seed, streak=1):
    """Deterministic grain in -1..1; streak > 1 stretches it sideways like brushed metal."""
    rng = np.random.default_rng(seed)
    n = rng.standard_normal((h, max(1, w // streak) + 1)).astype(np.float32)
    if streak > 1:
        n = np.repeat(n, streak, axis=1)
    return np.clip(n[:, :w] / 2.5, -1, 1)


def _vgrad(w, h, top, bottom):
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    return np.asarray(top, np.float32) * (1 - y) + np.asarray(bottom, np.float32) * y + np.zeros((1, w, 1), np.float32)


def _brass(w, h, seed=3):
    """Brushed brass: a light band near the top, darker below, fine sideways streaks."""
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    shine = np.clip(1 - np.abs(y - 0.28) * 2.4, 0, 1) ** 1.5
    base = np.asarray(BRASS_LO, np.float32) + (np.asarray(BRASS, np.float32) - BRASS_LO) * np.clip(1.25 - y, 0, 1)[..., None]
    base = base + (np.asarray(BRASS_HI, np.float32) - BRASS) * (shine[..., None] * 0.75)
    base = base + _noise(w, h, seed, 9)[..., None] * 14
    return base * np.ones((1, w, 1), np.float32)


def _navy(w, h, seed=7, top=NAVY_HI, bottom=NAVY):
    return _vgrad(w, h, top, bottom) + _noise(w, h, seed)[..., None] * 4


def _chamfer(x0, y0, x1, y1, c):
    return [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c)]


def rivet(d, x, y, r):
    """A domed brass rivet: dark ring, brass head, a small highlight up and left."""
    d.ellipse((x - r - 1, y - r - 1, x + r + 1, y + r + 1), fill=BRASS_DK)
    d.ellipse((x - r, y - r, x + r, y + r), fill=BRASS)
    q = max(1, r // 2); d.ellipse((x - r * .6, y - r * .6, x - r * .6 + q * 1.3, y - r * .6 + q * 1.3), fill=BRASS_HI)


def gear(d, cx, cy, r, teeth=8, fill=BRASS, hole=EDGE):
    """A small cog: teeth on a ring, a hole in the middle."""
    pts = []
    for k in range(teeth * 2):
        a = math.pi * k / teeth; rr = r if k % 2 == 0 else r * 0.74
        for da in (-0.32, 0.32):
            pts.append((cx + rr * math.cos(a + da * math.pi / teeth), cy + rr * math.sin(a + da * math.pi / teeth)))
    d.polygon(pts, fill=fill, outline=BRASS_DK)
    d.ellipse((cx - r * .32, cy - r * .32, cx + r * .32, cy + r * .32), fill=hole)


@functools.lru_cache(maxsize=64)
def plate(w: int, h: int, frame: int = 8, chamfer: int = 14, rivets: bool = True, inner: str = "navy",
          alpha: int = 246, seed: int = 11) -> Image.Image:
    """A riveted brass-framed panel, w x h, RGBA: chamfered corners, brushed brass frame `frame` px wide with a bevel, a
    dark-navy (or "red" enamel, or "brass") face with a faint grain, rivets on the frame. Cached: the same size is drawn once."""
    w, h = int(w), int(h)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    outer = Image.new("L", (w, h), 0); ImageDraw.Draw(outer).polygon(_chamfer(0, 0, w - 1, h - 1, chamfer), fill=255)
    ci = max(2, chamfer - frame // 2)
    face = Image.new("L", (w, h), 0); ImageDraw.Draw(face).polygon(_chamfer(frame, frame, w - 1 - frame, h - 1 - frame, ci), fill=255)
    brass = Image.fromarray(np.clip(_brass(w, h, seed), 0, 255).astype(np.uint8), "RGB")
    out.paste(brass, (0, 0), outer)
    if inner == "red":
        fill = _vgrad(w, h, (226, 58, 60), (150, 20, 28)) + _noise(w, h, seed + 1)[..., None] * 3
    elif inner == "brass":
        fill = _brass(w, h, seed + 2) * 1.05
    else:
        fill = _navy(w, h, seed + 1)
    out.paste(Image.fromarray(np.clip(fill, 0, 255).astype(np.uint8), "RGB"), (0, 0), face)
    d = ImageDraw.Draw(out)
    d.polygon(_chamfer(0, 0, w - 1, h - 1, chamfer), outline=EDGE)                                  # dark outer edge
    if frame >= 4:
        d.line(_chamfer(1, 1, w - 2, h - 2, chamfer)[7:] + _chamfer(1, 1, w - 2, h - 2, chamfer)[:3], fill=BRASS_HI, width=1)   # bevel light
        d.polygon(_chamfer(frame - 1, frame - 1, w - frame, h - frame, ci + 1), outline=BRASS_DK)  # step down to the face
        if inner == "navy":   # a soft shadow inside the top of the face, so the face sits under the frame
            sh = Image.new("RGBA", (w, h), (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
            for k in range(5): sd.line((frame + ci, frame + 1 + k, w - frame - ci, frame + 1 + k), fill=(0, 0, 0, 70 - k * 14))
            out.alpha_composite(sh); d = ImageDraw.Draw(out)
    if rivets and frame >= 6:
        r = max(2, frame // 2 - 1); m = frame / 2 + 0.5
        spots = [(chamfer + r + 4, m), (w - chamfer - r - 4, m), (chamfer + r + 4, h - m), (w - chamfer - r - 4, h - m)]
        if h - 2 * chamfer > 6 * r: spots += [(m, h / 2), (w - m, h / 2)]
        n = int((w - 2 * chamfer) // 150)
        for k in range(1, n):
            x = chamfer + (w - 2 * chamfer) * k / n; spots += [(x, m), (x, h - m)]
        for x, y in spots: rivet(d, x, y, r)
    if alpha < 255:
        out.putalpha(out.getchannel("A").point(lambda q: min(q, alpha)))
    return out


def engraved(d, xy, text, font, fill=v2.INK, light=(255, 236, 180, 150), anchor="la"):
    """Text stamped into brass: a light edge one px under dark letters."""
    d.text((xy[0], xy[1] + 1), text, font=font, fill=light, anchor=anchor)
    d.text(xy, text, font=font, fill=fill, anchor=anchor)


def tab(text: str, size: int, h: int, red: bool = False, pad: int = 22) -> Image.Image:
    """A small label plate: brass with engraved Cinzel letters, or red enamel in a brass frame with white letters."""
    f = display(size); probe = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    w = int(probe.textlength(text, font=f)) + 2 * pad
    im = plate(w, h, 4 if red else 3, 8, False, "red" if red else "brass", 255).copy(); d = ImageDraw.Draw(im)
    if red: d.text((w / 2, h / 2 + 2), text, font=f, fill=v2.WHITE, anchor="mm", stroke_width=2, stroke_fill=(90, 10, 14))
    else: engraved(d, (w / 2, h / 2 + 2), text, f, anchor="mm")
    return im


# ----------------------------------------------------------------------------- the four elements
def top_strip(w: int, top: int, bottom: int, logo, brand: str, name: str) -> Image.Image:
    """The top strip, w x (bottom + 4): brass rails top and bottom with rivets, a dark-navy iron band between, the logo and
    GOLDCANDLE in Cinzel gold, the show's name on a brass tab. Rows above `top` are clear."""
    im = Image.new("RGBA", (w, bottom + 4), (0, 0, 0, 0))
    band = Image.fromarray(np.clip(_navy(w, bottom - top, 21, (28, 42, 64), (10, 16, 28)), 0, 255).astype(np.uint8), "RGB")
    im.paste(band, (0, top)); im.putalpha(Image.new("L", im.size, 0)); a = im.getchannel("A")
    ImageDraw.Draw(a).rectangle((0, top, w, bottom + 3), fill=240); im.putalpha(a)
    rail_t = Image.fromarray(np.clip(_brass(w, 6, 5), 0, 255).astype(np.uint8), "RGB")
    rail_b = Image.fromarray(np.clip(_brass(w, 7, 6), 0, 255).astype(np.uint8), "RGB")
    im.paste(rail_t, (0, top)); im.paste(rail_b, (0, bottom - 3))
    d = ImageDraw.Draw(im)
    d.line((0, top + 6, w, top + 6), fill=BRASS_DK); d.line((0, bottom - 4, w, bottom - 4), fill=BRASS_DK)
    d.line((0, bottom + 4, w, bottom + 4), fill=(0, 0, 0, 120))
    for x in range(22, w, 108):
        rivet(d, x, top + 3, 2); rivet(d, x + 54, bottom, 2)
    logo(d, v2.SAFE_L, top + 18, 0.82)
    f = display(50); cy = (top + bottom) // 2 + 2; x = v2.SAFE_L + 56
    d.text((x, cy), brand, font=f, fill=v2.GOLD, anchor="lm", stroke_width=2, stroke_fill=EDGE)
    if name:
        x += d.textlength(brand, font=f) + 18
        t = tab(name, 24, 38); im.alpha_composite(t, (int(x), cy - 19))
    return im


def on_air(now: float, label: str) -> Image.Image:
    """ON AIR on a red enamel plate in a brass bezel with a pulsing lamp, and the AI label under it (YouTube's rules)."""
    im = Image.new("RGBA", (330, 110), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    f = v2.font(28, "Black"); onair = v2.FR.tr("ON AIR"); tw = d.textlength(onair, font=f); x1 = 326; x0 = int(x1 - tw - 76)
    im.alpha_composite(plate(x1 - x0, 42, 4, 8, False, "red", 255), (x0, 0)); d = ImageDraw.Draw(im)
    a = 0.55 + 0.45 * (0.5 + 0.5 * math.sin(now * 2 * math.pi / 1.1))
    d.ellipse((x0 + 14, 9, x0 + 38, 33), fill=BRASS_DK); d.ellipse((x0 + 17, 12, x0 + 35, 30), fill=(255, 250, 235, int(255 * a)))
    d.text((x0 + 48, 21), onair, font=f, fill=v2.WHITE, anchor="lm", stroke_width=2, stroke_fill=(90, 10, 14))
    f2 = v2.font(19, "SemiBold"); d.text((x1, 43), label, font=f2, fill=v2.WHITE, anchor="ra", stroke_width=2, stroke_fill=EDGE)
    return im


def small_tag(text: str, w_max: int) -> Image.Image:
    """The date tag under the strip: a slim navy plate in a brass frame, white Inter text."""
    probe = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    f = v2.fit(probe, text, 25, w_max - 40, "SemiBold"); w = int(probe.textlength(text, font=f)) + 40
    im = plate(w, 46, 4, 8, False, "navy", 240).copy(); d = ImageDraw.Draw(im)
    d.text((20, 23), text, font=f, fill=v2.WHITE, anchor="lm")
    return im


@functools.lru_cache(maxsize=4)
def _ticker_base(w, h, label_w):
    im = Image.new("RGB", (w, h))
    im.paste(Image.fromarray(np.clip(_navy(w, h, 31, (22, 32, 48), (8, 12, 20)), 0, 255).astype(np.uint8), "RGB"))
    im.paste(Image.fromarray(np.clip(_brass(w, 4, 8), 0, 255).astype(np.uint8), "RGB"), (0, 0))
    im.paste(Image.fromarray(np.clip(_brass(w, 4, 9) * 0.8, 0, 255).astype(np.uint8), "RGB"), (0, h - 4))
    d = ImageDraw.Draw(im); d.line((0, 4, w, 4), fill=BRASS_DK); d.line((0, h - 5, w, h - 5), fill=BRASS_DK)
    return im


def ticker_label(h: int, label_w: int, text: str) -> Image.Image:
    """The MARKET WIRE plate at the left of the ticker: brass, pointed on the right, engraved Cinzel letters, two rivets."""
    im = Image.new("RGBA", (label_w + 18, h), (0, 0, 0, 0))
    shape = [(0, 0), (label_w, 0), (label_w + 16, h // 2), (label_w, h - 1), (0, h - 1)]
    m = Image.new("L", im.size, 0); ImageDraw.Draw(m).polygon(shape, fill=255)
    im.paste(Image.fromarray(np.clip(_brass(im.width, h, 12), 0, 255).astype(np.uint8), "RGB"), (0, 0), m)
    d = ImageDraw.Draw(im); d.line(shape + [shape[0]], fill=EDGE, width=2); d.line((2, 2, label_w - 1, 2), fill=BRASS_HI)
    f = fit_display(d, text, 28, label_w - 22, 18)
    engraved(d, (8 + (label_w - 10) / 2, h // 2 + 2), text, f, anchor="mm")
    return im


def ticker(items, t, w, h, label_w, speed, text_x, tone) -> Image.Image:
    """The market wire: an iron bar between brass rails, the items in Inter Bold with a brass diamond between them, the
    MARKET WIRE plate on the left. Same size and scroll as the old strip."""
    im = _ticker_base(w, h, label_w).copy(); d = ImageDraw.Draw(im)
    f = v2.font(29, "Bold"); L = label_w
    seq = items or [("GOLDCANDLE MARKET NEWS", "gold")]
    widths = [d.textlength(txt, font=f) + 70 for txt, _ in seq]; loop = sum(widths)
    x = -((t * speed) % loop) + L
    while x < w:
        for (txt, tn), wdt in zip(seq, widths):
            if x + wdt > L and x < w:
                d.text((x, h // 2 + 1), txt, font=f, fill=tone.get(tn, v2.WHITE), anchor="lm")
                cx, cy = x + wdt - 37, h // 2 + 1
                d.polygon([(cx, cy - 7), (cx + 6, cy), (cx, cy + 7), (cx - 6, cy)], fill=BRASS, outline=BRASS_DK)
            x += wdt
    lab = ticker_label(h, L - 14, v2.FR.tr("MARKET WIRE")); im.paste(lab, (0, 0), lab)
    return im


def card_frame(im: Image.Image, col) -> None:
    """The chart card's frame on its own (transparent) card image: brass edges with rivets on a navy face, and the card's
    colour as an enamel bar set into the top edge (where the old colour strip was, so the sheen still runs along it)."""
    w, h = im.size
    im.alpha_composite(plate(w, h, 11, 24, True, "navy", 248))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((44, 2, w - 45, 12), 4, fill=col, outline=EDGE, width=1)
    d.line((48, 4, w - 49, 4), fill=tuple(min(255, c + 60) for c in col), width=1)


def label_badge(d, x, y, text, col, size=30) -> int:
    """The card's label (TOP GAINER, MARKET INDEX...) as an enamel badge with a coloured edge and Cinzel letters; returns its
    right edge. Same place and height as the old pill."""
    f = display(size); lw = d.textlength(text, font=f)
    d.polygon(_chamfer(x, y, x + lw + 32, y + 54, 8), fill=EDGE + (255,))
    d.polygon(_chamfer(x + 2, y + 2, x + lw + 30, y + 52, 7), fill=col + (255,))
    d.line((x + 9, y + 4, x + lw + 23, y + 4), fill=tuple(min(255, c + 70) for c in col), width=1)
    d.text((x + 16, y + 29), text, font=f, fill=v2.INK, anchor="lm")
    return int(x + lw + 32)


def strap_full(w, x0, right, dy, tag, who, metric, title, tone, red, stamp=None) -> Image.Image:
    """The story strap at full size on a w x 330 layer: the desk tab (red enamel for BREAKING), the anchor's name, then a
    riveted plate with the figure in big Cinzel and the item's name in Inter."""
    im = Image.new("RGBA", (w, 330), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    t = tab(tag, 32, 58, red); im.alpha_composite(t, (x0, dy)); d = ImageDraw.Draw(im)
    f_w = v2.fit(d, who, 27, right - (x0 + t.width + 22), "SemiBold", minsize=18)
    d.text((x0 + t.width + 16, dy + 29), who, font=f_w, fill=v2.WHITE, anchor="lm", stroke_width=3, stroke_fill=EDGE)
    top = 68 + dy; ph = 252 - top
    im.alpha_composite(plate(right - x0, ph, 9, 18, True, "navy", 244), (x0, top)); d = ImageDraw.Draw(im)
    d.rectangle((x0 + 9, top + 22, x0 + 17, 252 - 22), fill=tone)                         # the story's colour, a lamp on the edge
    f_m = fit_display(d, metric, 88, v2.SAFE_R - x0 - 70, 40)
    rise = -d.textbbox((0, 0), metric, font=f_m, anchor="ls")[1]   # the figure's height above its baseline
    if not _figure(im, (x0 + 34, top + 26 + rise), "ls", metric, f_m, tone, stamp, v2.SAFE_R - x0 - 70, 3):
        d.text((x0 + 34, top + 26 + rise), metric, font=f_m, fill=tone, anchor="ls", stroke_width=3, stroke_fill=EDGE)
    d = ImageDraw.Draw(im)
    f_t = v2.fit(d, title, 44, v2.SAFE_R - x0 - 64, "ExtraBold", minsize=26)
    d.text((x0 + 34, 252 - 24), title, font=f_t, fill=v2.WHITE, anchor="ls", stroke_width=2, stroke_fill=EDGE)
    return im


def strap_score(im, x0, right, dy, metric, score) -> None:
    """Grix's running score on the full strap, right of the follow-up's figure (media/track_record.py tally, ROADMAP P30f): "LAST
    7 CALLS JUDGED" over the count, each with its word, so nothing hangs on the colour. Right and wrong always stand there, a
    zero too; only a flat count of zero is left out. A figure too wide to leave it room keeps the strap to itself."""
    d = ImageDraw.Draw(im); f_m = fit_display(d, metric, 88, v2.SAFE_R - x0 - 70, 40)   # the figure as strap_full drew it
    left = x0 + 34 + d.textlength(metric, font=f_m) + 34; x1 = right - 30
    parts = [(str(score[k]), word, tone) for k, word, tone in (("right", "RIGHT", v2.GREEN), ("wrong", "WRONG", v2.RED), ("flat", "FLAT", v2.GOLD)) if score[k] or k != "flat"]
    for num, wrd, gap in ((54, 28, 24), (48, 26, 20), (42, 24, 16)):
        fn, fw = v2.font(num, "Black"), v2.font(wrd, "Bold")
        wide = sum(d.textlength(n, font=fn) + 8 + d.textlength(w, font=fw) for n, w, _ in parts) + gap * (len(parts) - 1)
        if wide <= x1 - left - 24: break
    else: return
    head = f"LAST {score['n']} CALLS JUDGED"; fh = v2.fit(d, head, 26, x1 - left - 24, "SemiBold", minsize=22); x = x1 - max(wide, d.textlength(head, font=fh))
    d.line((x - 24, dy + 88, x - 24, dy + 178), fill=(*BRASS, 200), width=2)
    d.text((x, dy + 88), head, font=fh, fill=v2.MUTED)
    for n, w, tone in parts:
        d.text((x, dy + 172), n, font=fn, fill=tone, anchor="ls", stroke_width=2, stroke_fill=EDGE); x += d.textlength(n, font=fn) + 8
        d.text((x, dy + 172), w, font=fw, fill=tone, anchor="ls", stroke_width=2, stroke_fill=EDGE); x += d.textlength(w, font=fw) + gap


SLIM_SIZE = 26   # the folded strap's name is read on a phone: below this the item's name alone goes there, bigger


def slim_name(d, name, item, room):
    """(lines, font) of the folded strap's label. The whole label when it reads well, else the item's name alone, else the
    item's name on two lines, else the same smaller still: never nothing (Dec 26: "Elixir of Wicked Regeneration, vs its
    7-day average" was too long, so the bar said "BREAKING +72%" and no item, the fault Kevin had pointed out that morning)."""
    for text in dict.fromkeys(x for x in (name, item) if x):
        f = v2.fit(d, text, 32, room, "Bold", minsize=SLIM_SIZE)
        if d.textlength(text, font=f) <= room: return [text], f
    text = item or name; words = text.split()
    cuts = [[" ".join(words[:k]), " ".join(words[k:])] for k in range(1, len(words))] or [[text]]
    lines = min(cuts, key=lambda c: max(d.textlength(x, font=v2.font(24, "Bold")) for x in c))
    size = next((z for z in range(26, 15, -2) if max(d.textlength(x, font=v2.font(z, "Bold")) for x in lines) <= room), 16)
    return lines, v2.font(size, "Bold")


def strap_slim(w, x0, right, tag, metric, tone, red, stamp=None, name=None, item=None) -> Image.Image:
    """The strap folded to a slim riveted bar over the ticker: the desk tab, the figure and what it is about (slim_name).
    item: the item's own name, for when the full label ("..., vs its 7-day average") doesn't fit."""
    im = Image.new("RGBA", (w, 330), (0, 0, 0, 0)); y0 = 184
    im.alpha_composite(plate(right - x0, 252 - y0, 6, 12, True, "navy", 240), (x0, y0)); d = ImageDraw.Draw(im)
    t = tab(tag, 25, 46, red, 14); im.alpha_composite(t, (x0 + 10, y0 + 11)); d = ImageDraw.Draw(im)
    mx = x0 + t.width + 26
    f_m = fit_display(d, metric, 44, right - mx - 20, 24)
    if not _figure(im, (mx, y0 + 34), "lm", metric, f_m, tone, stamp, right - mx - 20, 2):
        d.text((mx, y0 + 34), metric, font=f_m, fill=tone, anchor="lm", stroke_width=2, stroke_fill=EDGE)
    if name:
        nx = mx + d.textlength(metric, font=f_m) + 18
        lines, f_n = slim_name(d, name, item, right - nx - 20)
        for k, line in enumerate(lines):
            d.text((nx, y0 + 34 + (0 if len(lines) == 1 else (k * 2 - 1) * 14)), line, font=f_n, fill=v2.WHITE, anchor="lm", stroke_width=2, stroke_fill=EDGE)
    return im


def _figure(im, xy, anchor, metric, font, tone, stamp, max_w, stroke):
    """Draw the kit's stroked figure through the figure stamp (media/figure_stamp.py, ROADMAP V5), which punches it on the
    spoken word and otherwise draws it exactly as ImageDraw.text would. Returns False when the stamp module is missing."""
    try:
        import figure_stamp as FS
    except ImportError:
        return False
    FS.draw(im, xy, metric, font, tuple(tone), stamp, max_w, anchor=anchor, stroke_width=stroke, stroke_fill=EDGE)
    return True


# ----------------------------------------------------------------------------- the cut (audit P4)
# Kevin's audit, Dec 22 (P4): the flat gold diagonal swipe between shots read as an app, not the goblin world. A brass
# shutter replaces it: two ribbed brass leaves close from the top and bottom, meet on the cut with a small cog at the seam,
# and open again. SHUTTER_S long in all, centred on the cut, so it hides the cut and costs no render time.
SHUTTER_S = 0.20   # 6 frames at 30 fps; only the cut frame itself is fully shut


@functools.lru_cache(maxsize=4)
def _leaf(w: int, h: int, top: bool) -> Image.Image:
    """One shutter leaf, w x h: brushed brass, a dark lip and a row of rivets along the edge that meets the other leaf."""
    face = _brass(w, h, 21 if top else 23)
    if not top: face = face[::-1]                             # the shine sits away from the seam on both leaves
    im = Image.fromarray(np.clip(face, 0, 255).astype(np.uint8), "RGB").convert("RGBA"); d = ImageDraw.Draw(im)
    lip = h - 18 if top else 0
    d.rectangle((0, lip, w, lip + 18), fill=BRASS_DK); d.line((0, lip + (0 if top else 17), w, lip + (0 if top else 17)), fill=BRASS_HI, width=2)
    for k in range(9):                                        # raised ribs, like a roller shutter's slats
        y = int(h * (k + 1) / 10); d.line((0, y, w, y), fill=BRASS_LO + (150,), width=3); d.line((0, y + 3, w, y + 3), fill=BRASS_HI + (90,), width=1)
    ry = lip + 9
    for x in range(40, w, 120): rivet(d, x, ry, 6)
    return im


def shutter(im: Image.Image, t: float) -> None:
    """Draw the brass shutter on im for time t from the cut (closing before 0, open again after)."""
    half = SHUTTER_S / 2
    if not -half <= t < half: return
    w, h = im.size; hh = h // 2 + 12
    u = 1 - abs(t) / half                                   # 0 open .. 1 shut on the cut
    c = u ** 0.85                                            # nearly even, so the frames either side stay mostly open
    y = int(-hh + c * hh)
    top, bot = _leaf(w, hh, True), _leaf(w, hh, False)      # paste with a mask: the composed frame may be RGB
    im.paste(top, (0, y), top); im.paste(bot, (0, h - hh - y), bot)
    if c > 0.85:                                             # the cog on the seam while it is shut
        d = ImageDraw.Draw(im); gear(d, w // 2, h // 2, 46, teeth=10); d.ellipse((w // 2 - 10, h // 2 - 10, w // 2 + 10, h // 2 + 10), fill=BRASS_HI)
