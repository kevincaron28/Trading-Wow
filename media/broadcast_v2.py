"""GoldCandle Market News, broadcast template v2 (default since Dec 17 2026).

A motion-graphics news broadcast built for Shorts/TikTok retention research (see AI_HANDOFF.md):
payoff in the first frame, a visual change every 1-3 seconds (number pops, chart draw, slide-ins,
market wire ticker), word-by-word captions in 2-3 word chunks inside the platform safe zone, an original
synthesized music bed with transition sounds, ducking under the voice and loudness normalised to
-14 LUFS. Every number drawn comes from the verified episode; nothing animates a fake price move: the
chart reveals the real recap sparkline left to right and a headline number is only ever the published one.

Presenter (opt-in, GOLDCANDLE_TEMPLATE=broadcast-v2-anchor): the original goblin anchor appears as a
small picture-in-picture beside the captions, its mouth driven by the voice amplitude, as researched
for faceless-first formats (a constant talking head lowers retention).
"""
from __future__ import annotations
import math, pathlib, re, subprocess as sp, tempfile, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import figure_stamp
import french as FR   # the French weekly's words and numbers while it is composed (FR.ACTIVE)
import spoken_money as SM   # rounded prices in the voice (script research idea 3, Dec 23)

W, H, FPS, SR = 1080, 1920, 30, 48000
TEMPLATE = "broadcast-v2"
GOLD = (241, 196, 93); WHITE = (246, 248, 252); MUTED = (165, 180, 199); GREEN = (70, 226, 163); RED = (255, 107, 112)
INK = (12, 18, 28); PANEL = (22, 34, 50); LINE = (52, 70, 92)
TONE = {"up": GREEN, "down": RED, "gold": GOLD}
# Safe zone for both YouTube Shorts and TikTok UI (top bar, right action rail, bottom caption/description):
# all story content stays inside x 64..880 and y 230..1450.
SAFE_L, SAFE_R = 64, 880
CARD = (64, 428, 880, 1128)
CAPTION_Y = 1150
TICKER = (0, 1334, W, 1390)
KIND_TAG = {"daily": "DAILY MARKET", "weekly": "WEEKLY MARKET", "alert": "MARKET ALERT", "raid": "RAID PREP", "news": "BLIZZARD NEWS", "gap": "FACTION GAP"}

_fonts: dict = {}
def font(size: int, weight: str = "Bold") -> ImageFont.FreeTypeFont:
    key = (size, weight)
    if key not in _fonts:
        path = None
        for root in (pathlib.Path("/usr/share/fonts/opentype/inter"), pathlib.Path("/usr/share/fonts")):
            hits = sorted(root.rglob(f"Inter-{weight}.otf")) if root.exists() else []
            if hits: path = hits[0]; break
        if path is None:
            from render import font as base_font
            _fonts[key] = base_font(size, weight not in ("Regular", "Medium")); return _fonts[key]
        _fonts[key] = ImageFont.truetype(str(path), size)
    return _fonts[key]

def fit(d, text, size, maxw, weight="Bold", minsize=16):
    while size > minsize and d.textlength(text, font=font(size, weight)) > maxw: size -= 2
    return font(size, weight)

def ease(t: float) -> float:
    t = min(1.0, max(0.0, t)); return 1 - (1 - t) ** 3

def kit():
    """The goblin graphics kit (goblin_kit.py, ROADMAP V3), or None when GOLDCANDLE_GRAPHICS_KIT=off."""
    import goblin_kit
    return goblin_kit if goblin_kit.on() else None

# ---------------------------------------------------------------- audio
def read_wav(path) -> np.ndarray:
    raw = sp.check_output(["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"])
    return np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0

def speech_span(x: np.ndarray) -> tuple[float, float]:
    """Start and end of audible speech, seconds."""
    hop = SR // 50
    if len(x) < hop: return 0.0, len(x) / SR
    rms = np.sqrt(np.mean(x[: len(x) // hop * hop].reshape(-1, hop) ** 2, axis=1))
    on = np.where(rms > max(0.01, rms.max() * 0.06))[0]
    if not len(on): return 0.0, len(x) / SR
    return on[0] * hop / SR, (on[-1] + 1) * hop / SR

def word_times(text: str, start: float, end: float) -> list[tuple[float, float, str]]:
    """Approximate per-word timing across the measured speech span (no phoneme aligner needed).
    Words get time in proportion to their length; punctuation adds a pause."""
    words = text.split()
    if not words: return []
    weights = [len(re.sub(r"\W", "", w)) + 2 + (3 if w[-1] in ",;:" else 5 if w[-1] in ".!?" else 0) for w in words]
    total = sum(weights); at = start; out = []
    for w, k in zip(words, weights):
        dur = (end - start) * k / total; out.append((at, at + dur, w)); at += dur
    return out

def display_words(times):
    """Captions show figures the way the screen does: '44 percent' -> '44%', 'one hundred' -> '100'; in French
    '44 pour cent' -> '44 %', and a lone ':' (French spacing) stays with the word before it."""
    out = []
    for a, b, w in times:
        bare = w.rstrip(".,;:!?"); tail = w[len(bare):]
        if bare == "percent" and out and re.match(r"^[\d.,]+$", out[-1][2]):
            out[-1] = (out[-1][0], b, out[-1][2] + "%" + tail); continue
        if bare == "cent" and len(out) > 1 and out[-1][2] == "pour" and re.match(r"^[\d.,]+$", out[-2][2]):
            out.pop(); out[-1] = (out[-1][0], b, out[-1][2] + FR.NBSP + "%" + tail); continue
        if not bare and w in (":", ";", "!", "?") and out:
            out[-1] = (out[-1][0], b, out[-1][2] + FR.NBSP + w); continue
        if bare == "hundred" and out and out[-1][2] == "one":
            out[-1] = (out[-1][0], b, "100" + tail); continue
        if bare == "four" and out and out[-1][2] == "twenty":   # "in the last twenty | four hours." read as "four hours" (Dec 27)
            out[-1] = (out[-1][0], b, "24" + tail); continue
        out.append((a, b, w))
    return out

def chunks(times, max_words=3):
    """Caption groups of up to 3 words, breaking after punctuation."""
    groups, cur = [], []
    for t in times:
        cur.append(t)
        if len(cur) >= max_words or t[2][-1] in ".,;:!?":
            groups.append(cur); cur = []
    if cur:
        if groups and len(cur) == 1 and len(groups[-1]) < max_words + 1 and groups[-1][-1][2][-1] not in ".!?":
            groups[-1] += cur
        else: groups.append(cur)
    return groups

def synth_music(seconds: float, seed: int = 0) -> np.ndarray:
    """Original procedural news bed: soft pad chords, a muted pulse and light hats. No samples, no stock."""
    n = int(seconds * SR); t = np.arange(n) / SR
    bpm = 112; beat = 60 / bpm
    progs = [[(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)],   # Am F C G
             [(50, 53, 57), (55, 58, 62), (48, 52, 55), (57, 61, 64)],   # Dm Gm C A
             [(52, 55, 59), (48, 52, 55), (55, 59, 62), (50, 54, 57)]]  # Em C G D
    prog = progs[seed % len(progs)]
    bar = beat * 4
    out = np.zeros(n, np.float32)
    idx = (t // bar).astype(int) % len(prog)
    for voice in range(3):
        notes = np.array([prog[i][voice] for i in range(len(prog))])[idx]
        f = 440 * 2 ** ((notes - 69) / 12)
        phase = 2 * np.pi * np.cumsum(f) / SR
        tone = np.sin(phase) + 0.25 * np.sin(2 * phase) + 0.08 * np.sin(3 * phase)
        out += 0.10 * tone.astype(np.float32)
    within = (t % bar) / bar
    out *= (0.75 + 0.25 * np.minimum(1, within * 8)).astype(np.float32)   # gentle chord swell
    # bass on the root, eighth-note pulse
    root = np.array([prog[i][0] - 24 for i in range(len(prog))])[idx]
    fb = 440 * 2 ** ((root - 69) / 12)
    eighth = (t % (beat / 2)) / (beat / 2)
    out += (0.22 * np.sin(2 * np.pi * np.cumsum(fb) / SR) * np.exp(-eighth * 5)).astype(np.float32)
    # kick on beats
    kt = t % beat
    out += (0.35 * np.sin(2 * np.pi * (50 + 90 * np.exp(-kt * 30)) * kt) * np.exp(-kt * 14)).astype(np.float32)
    # hats on off-beats
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal(n).astype(np.float32)
    noise = noise - np.concatenate([[0], noise[:-1]])            # crude high-pass
    ht = (t + beat / 2) % beat
    out += 0.025 * noise * np.exp(-ht * 60).astype(np.float32)
    fade = np.minimum(1, np.minimum(t / 0.4, (seconds - t) / 0.8)).clip(0, 1)
    return out * fade.astype(np.float32)

def whoosh(seed=1, length=0.42) -> np.ndarray:
    n = int(length * SR); t = np.arange(n) / SR
    rng = np.random.default_rng(seed); x = rng.standard_normal(n).astype(np.float32)
    # moving one-pole low-pass gives the sweep
    a = np.linspace(0.02, 0.35, n) ** 1.5; y = np.zeros(n, np.float32); acc = 0.0
    for i in range(n): acc += a[i] * (x[i] - acc); y[i] = acc
    env = np.sin(np.pi * np.clip(t / length, 0, 1)) ** 2
    return 0.5 * y * env.astype(np.float32)

def hit(freq=1320.0, length=0.16) -> np.ndarray:
    t = np.arange(int(length * SR)) / SR
    return (0.35 * (np.sin(2 * np.pi * freq * t) + 0.5 * np.sin(2 * np.pi * freq * 1.5 * t)) * np.exp(-t * 28)).astype(np.float32)

def place(buf, clip, at, gain=1.0):
    i = int(at * SR)
    if i >= len(buf): return
    j = min(len(buf), i + len(clip)); buf[i:j] += gain * clip[: j - i]

# ---------------------------------------------------------------- pictures
def background(seed=0) -> Image.Image:
    y = np.linspace(0, 1, H)[:, None]; x = np.linspace(0, 1, W)[None, :]
    glow = np.exp(-(((x - 0.82) ** 2) / 0.08 + ((y - 0.18) ** 2) / 0.05))
    r = 10 + 8 * y + 26 * glow; g = 16 + 12 * y + 20 * glow; b = 26 + 22 * y + 8 * glow
    im = Image.fromarray(np.dstack([r + 0 * x, g + 0 * x, b + 0 * x]).clip(0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im)
    for gx in range(SAFE_L, W, 96): d.line((gx, 230, gx, 1450), fill=(24, 36, 52), width=1)
    for gy in range(230, 1450, 96): d.line((0, gy, W, gy), fill=(24, 36, 52), width=1)
    d.rectangle((0, 0, W, 10), fill=GOLD)
    # faint brand mark in the area platforms cover with their own UI
    mark = Image.new("RGBA", (W, 420), (0, 0, 0, 0)); md = ImageDraw.Draw(mark)
    md.text((W / 2 - md.textlength("GOLDCANDLE", font=font(118, "Black")) / 2, 120), "GOLDCANDLE", font=font(118, "Black"), fill=GOLD + (14,))
    im.paste(mark, (0, 1480), mark)
    return im

def logo(d, x, y, s=1.0):
    d.rounded_rectangle((x, y + 18 * s, x + 28 * s, y + 67 * s), radius=int(4 * s), fill=GOLD)
    d.polygon([(x + 14 * s, y), (x + 25 * s, y + 17 * s), (x + 14 * s, y + 27 * s), (x + 4 * s, y + 17 * s)], fill=GOLD)
    d.line((x + 40 * s, y + 29 * s, x + 40 * s, y + 66 * s), fill=GREEN, width=max(2, int(4 * s)))
    d.rectangle((x + 33 * s, y + 38 * s, x + 47 * s, y + 56 * s), fill=GREEN)

def header(im, ep, presenter=False):
    d = ImageDraw.Draw(im)
    logo(d, SAFE_L, 254, 0.9)
    d.text((SAFE_L + 62, 250), "GOLDCANDLE", font=font(46, "Black"), fill=GOLD)
    d.text((SAFE_L + 64, 302), "WOW FOREVER MARKET NEWS", font=font(22, "SemiBold"), fill=WHITE)
    tag = KIND_TAG[ep["kind"]]; col = RED if ep["kind"] == "alert" else GOLD
    f = font(26, "Black"); tw = d.textlength(tag, font=f)
    d.rounded_rectangle((SAFE_R - tw - 36, 258, SAFE_R, 304), radius=10, fill=col)
    d.text((SAFE_R - tw - 18, 266), tag, font=f, fill=INK)
    sub = f"{ep['date']}  •  {ep['house']}  •  {ep['period']}"
    d.text((SAFE_L, 364), sub, font=fit(d, sub, 25, SAFE_R - SAFE_L, "SemiBold"), fill=MUTED)

def footer(im, ep, n, total, presenter):
    d = ImageDraw.Draw(im)
    seg = (SAFE_R - SAFE_L) / total
    for i in range(total):
        d.rounded_rectangle((SAFE_L + i * seg, 1404, SAFE_L + (i + 1) * seg - 10, 1412), radius=4, fill=GOLD if i <= n else (52, 70, 92))
    d.text((SAFE_L, 1424), ("AI host & AI voice" if presenter else "AI voice") + "  •  GoldCandle auction data  •  estimates, verify in game",
           font=fit(d, "AI host & AI voice  •  GoldCandle auction data  •  estimates, verify in game", 25, SAFE_R - SAFE_L, "Medium"), fill=MUTED)

def range_bounds(spark, price=None):
    """Lowest and highest price for a card's range line: the chart's points, plus the headline price when it has one."""
    vals = [v for v in spark if isinstance(v, (int, float)) and math.isfinite(v) and v > 0]
    if isinstance(price, (int, float)) and not isinstance(price, bool) and math.isfinite(price) and price > 0: vals.append(price)
    return min(vals), max(vals)

def range_gold(copper, up):
    """A range end in the card's own price style, to the silver: '20g 40s', '268g', '45s'. The low end rounds down and
    the high end up, so the range always contains the prices shown with it (1g 90s 89c sits in '1g 90s – 4g 51s')."""
    silver = math.ceil(copper / 100) if up else math.floor(copper / 100)
    silver = max(1, silver)
    g, s = divmod(silver, 100)
    if g >= 100: return f"{(math.ceil if up else math.floor)(copper / 10000):,}g"
    if not g: return f"{s}s"
    return f"{g}g {s}s" if s else f"{g}g"

# Phone legibility (Dec 21 2026, roadmap item 34): a 1080 wide frame is about 360 px wide on a phone, so card text is never
# drawn below SMALL px (about 10 px on the phone). Small print that can't fit at that size is wrapped or cut at a " • ", never
# shrunk. Every card: the item (icon + name), one big number, and a chart or bars that read at a glance.
SMALL = 30
MIN_TEXT = 28
INDEX_LABELS = ("MARKET INDEX", "RAID PREP INDEX", "ALCHEMY MATS")

def lines_for(d, text, size, maxw, weight="SemiBold", max_lines=1):
    """[(line, font)] of `text` at `size` (down to MIN_TEXT), wrapped onto at most `max_lines` lines. When it still doesn't
    fit, whole " • " parts are left off the end first, then the last words, with an ellipsis."""
    text = str(text or "").strip()
    if not text: return []
    def wrap(t, f):
        out, cur = [], ""
        tokens = []
        for word in t.split(" "):   # a price ('4g 57s 8c') never breaks across lines
            if tokens and re.fullmatch(r"\d+[sc][.,;:]?", word) and re.search(r"\d[gs]$", tokens[-1]): tokens[-1] += " " + word
            else: tokens.append(word)
        if " • " in t and d.textlength(t, font=f) > maxw and all(d.textlength(x, font=f) <= maxw for x in t.split(" • ")):
            whole = []   # break between whole parts, rather than inside one or after a dot
            for part in t.split(" • "):
                if whole and d.textlength(whole[-1] + " • " + part, font=f) <= maxw: whole[-1] += " • " + part
                else: whole.append(part)
            if len(whole) <= max_lines: return whole
        for word in tokens:
            test = (cur + " " + word).strip()
            if cur and d.textlength(test, font=f) > maxw:
                out.append(cur); cur = word
            else: cur = test
        if cur: out.append(cur)
        return out
    parts = text.split(" • ")
    for keep in range(len(parts), 0, -1):
        t = " • ".join(parts[:keep])
        for sz in range(size, MIN_TEXT - 1, -2):
            f = font(sz, weight); ls = wrap(t, f)
            if len(ls) <= max_lines and all(d.textlength(x, font=f) <= maxw for x in ls): return [(x, f) for x in ls]
    f = font(MIN_TEXT, weight); ls = wrap(parts[0], f)[:max_lines]
    while ls and d.textlength(ls[-1] + "…", font=f) > maxw and " " in ls[-1]: ls[-1] = ls[-1].rsplit(" ", 1)[0]
    if ls: ls[-1] += "…"
    return [(x, f) for x in ls]

def draw_lines(d, x, y, lines, fill, gap=6):
    """Draws lines_for() output from top y; returns the box (x0, y0, x1, y1) it took."""
    if not lines: return (x, y, x, y)
    top, right = y, x
    for text, f in lines:
        d.text((x, y), text, font=f, fill=fill); right = max(right, x + d.textlength(text, font=f)); y += f.size + gap
    return (x, top, right, y - gap + 8)

def item_icon(im, s, x, y, size):
    """The item's in-game icon in a thin gold frame (media/item_info.py); returns the width it took, 0 without one."""
    if not s.get("icon"): return 0
    import item_info
    pic = item_info.icon(s["icon"], size)
    if pic is None: return 0
    d = ImageDraw.Draw(im); d.rounded_rectangle((x - 3, y - 3, x + size + 2, y + size + 2), radius=8, fill=INK, outline=GOLD, width=2)
    mask = Image.new("L", (size, size), 0); ImageDraw.Draw(mask).rounded_rectangle((0, 0, size - 1, size - 1), radius=6, fill=255)
    im.paste(pic, (x, y), mask)
    return size + 18

def label_pill(d, s, col):
    """The card's label (TOP GAINER, MARKET INDEX...) top left; returns its right edge."""
    if kit(): return kit().label_badge(d, 32, 36, s["label"], col, SMALL)
    f = font(SMALL, "Black"); lw = d.textlength(s["label"], font=f)
    d.rounded_rectangle((32, 36, 32 + lw + 32, 90), radius=10, fill=col + (40,), outline=col, width=2)
    d.text((48, 63), s["label"], font=f, fill=col, anchor="lm")
    return 32 + lw + 32

def balanced_two(d, words, f):
    """Two lines from `words`, split where the longer line is shortest ("Greater Arcane / Protection Potion", not
    "Greater / Arcane Protection Potion"), so neither line needs a smaller size or an ellipsis first (Dec 23 polish)."""
    if len(words) < 2: return [" ".join(words)]
    best = min(range(1, len(words)), key=lambda i: (max(d.textlength(" ".join(words[:i]), font=f),
                                                        d.textlength(" ".join(words[i:]), font=f)), -i))
    return [" ".join(words[:best]), " ".join(words[best:])]

def row_name(d, key, kf, room, step):
    """A row's name whole: ([lines], font). Smaller first (down to MIN_TEXT), then on two lines when the row is tall
    enough, and only a name that fits neither way ends in an ellipsis (Dec 26: "Elixir of M…", "Flask of S…")."""
    size = getattr(kf, "size", SMALL)
    for z in range(int(size), MIN_TEXT - 1, -2):
        f = font(z, "Bold")
        if d.textlength(key, font=f) <= room: return [key], f
    f = font(MIN_TEXT, "Bold")
    if step >= 60 and " " in key:
        two = balanced_two(d, key.split(), f)
        if all(d.textlength(x, font=f) <= room for x in two): return two, f
        out = []
        for x in two:
            while d.textlength(x, font=f) > room and len(x) > 4: x = x[:-2].rstrip() + "…"
            out.append(x)
        return out, f
    while d.textlength(key, font=f) > room and len(key) > 4: key = key[:-2].rstrip() + "…"
    return [key], f

def item_head(im, s, w, size, two_lines):
    """Icon, name and the item's one short line (kind, and what a consumable does) under the name. Returns (bottom y, title
    box, number of title lines)."""
    tx = 32 + item_icon(im, s, 32, 114, 64); d = ImageDraw.Draw(im)
    words, lines, cur = s["title"].split(), [], ""
    tf = font(size, "ExtraBold")
    for word in words:
        t = (cur + " " + word).strip()
        if d.textlength(t, font=tf) > w - 32 - tx and cur: lines.append(cur); cur = word
        else: cur = t
    if cur: lines.append(cur)
    # Kevin, Dec 22: "make sure we see full item names". A one-line title that would still be cut at the smallest size (the
    # narrow card beside the anchor) goes on two lines instead of ending in an ellipsis.
    if not two_lines and d.textlength(" ".join(lines), font=fit(d, " ".join(lines), size, w - 32 - tx, "ExtraBold", minsize=40)) <= w - 32 - tx:
        lines = [" ".join(lines)]
    elif len(lines) > 2 or (len(lines) == 2 and len(words) > 2): lines = balanced_two(d, words, tf)
    y = 104
    # both lines of a name at one size, the longer line's (Dec 27: "Elixir of Wicked" stood smaller than "Regeneration" under it)
    size_f = min([fit(d, line, size, w - 32 - tx, "ExtraBold", minsize=40).size for line in lines] or [size])
    for line in lines:
        f = font(size_f, "ExtraBold")
        # Dec 23: the narrow card with the item's icon still cut "Rejuvenation Potion" at 40 px; a name gets smaller before
        # it is ever cut (down to MIN_TEXT), and only a line that doesn't fit even then ends in an ellipsis.
        if d.textlength(line, font=f) > w - 32 - tx: f = fit(d, line, size, w - 32 - tx, "ExtraBold", minsize=MIN_TEXT)
        while d.textlength(line, font=f) > w - 32 - tx and " " in line: line = line.rsplit(" ", 1)[0].rstrip(",.;:…") + "…"
        d.text((tx, y), line, font=f, fill=WHITE); y += int(size * 1.17)
    box = (22, 100, w - 22, y + 4)
    if s.get("about"):
        ax = tx
        y = draw_lines(d, ax, y + 2, lines_for(d, s["about"], SMALL, w - 34 - ax, "SemiBold"), MUTED)[3] + 2
    return y, box, len(lines)

def prices_as_of(ep, s):
    """'Prices as of 7:00 AM ET' for a card that shows prices, from its episode's snapshot; '' for news, a card without
    prices, or no snapshot. Kevin, Dec 23: WoW Forever prices move fast, so every price card says when its prices are from
    (the posting copy says the same, media/fresh_check.py). GOLDCANDLE_PRICE_STAMP=off leaves it off."""
    import datetime as dt, os
    if os.environ.get("GOLDCANDLE_PRICE_STAMP", "on").strip().lower() == "off": return ""
    if (ep or {}).get("kind") == "news" or not any(k in s for k in ("before", "after", "price", "rows", "market", "index_chart")): return ""
    snap = (ep or {}).get("snapshot")
    if not isinstance(snap, (int, float)) or isinstance(snap, bool) or not math.isfinite(snap) or snap <= 0: return ""
    from zoneinfo import ZoneInfo
    t = dt.datetime.fromtimestamp(snap, dt.timezone.utc).astimezone(ZoneInfo("America/New_York"))
    try:   # the French weekly (media/french.py): "Prix à 10 h 00 HE", as Quebec writes the time
        import french
        if french.ACTIVE: return "Prix à " + french.clock(t)
    except ImportError: pass
    return "Prices as of " + t.strftime("%-I:%M %p") + " ET"

def with_unit(label, unit):
    """'27.60' -> '27.60 pts'; a label that already names its unit (produce.py writes '27.60 pts' since Dec 19) stays as it is."""
    label = str(label)
    return label if not unit or label.endswith(unit.strip()) else label + unit

SHORT_PERIOD = {"VS 7-DAY AVERAGE": "VS 7-DAY AVG", "IN 24 HOURS": "24 HOURS", "IN 7 DAYS": "7 DAYS", "VS A DAY AGO": "VS 1 DAY AGO"}

def day_ago(s):
    """A card measured against a day ago (the alert's PRICE TRAIL), whatever kind of show it is in."""
    return str((s or {}).get("before_key", "")).upper() == "A DAY AGO"

def period_words(kind, s=None):
    """What the big percent covers, in a few big words. Dec 26 (Kevin's polish pick): the alert's second card measures
    against a day ago, not the 7-day average, so it says so; before, "+65%" and "+77%" stood under the same words."""
    if day_ago(s): return FR.tr("VS A DAY AGO")
    if kind == "call": return "SINCE YESTERDAY"   # Grix's follow-up card (track_record.py card)
    return FR.tr("VS 7-DAY AVERAGE" if kind == "alert" else "IN 7 DAYS" if kind == "weekly" else "IN 24 HOURS")

def chart_card(im, d, s, w, h, right, c, unit="", ep=None):
    """Shared layout of the item price-line and index cards: the item, the big number with an arrow, the two figures it is made of
    in one line under it, the chart, and one line of small print. The chart needs no key: its colours are the number's."""
    arrow = 0 if s["tone"] == "gold" else 1 if s["after"] >= s["before"] else -1; col = TONE[s["tone"]]   # a flat move (0%) has no arrow
    pw, room = period_words(c["kind"], s), w - 34 - right - 16
    if d.textlength(pw, font=font(SMALL, "Bold")) > room: pw = SHORT_PERIOD.get(pw, pw)   # a narrow card
    # Dec 26: on the narrow card the short words still ran into the label ("PRICE WATCHVS 7-DAY AVG"): smaller, then left out
    pf = next((font(z, "Bold") for z in range(SMALL, 19, -2) if d.textlength(pw, font=font(z, "Bold")) <= room), None)
    if pf is not None: d.text((w - 34, 63), pw, font=pf, fill=WHITE, anchor="rm")
    y, title_box, _ = item_head(im, s, w, 56, False); d = ImageDraw.Draw(im)
    # Kevin, Dec 23: "Make it bigger" (the card's 24-hour price line). The big number gives up some height, most of all on
    # the narrow card beside the anchor, and the line takes it: about half again as tall there, a quarter on the full card.
    size = 84 if w < 700 else 104; my = y + 2; ly = my + int(size * 1.02) + 4
    # A recap airs hours after its period ended, so only an alert says "now".
    keys = ("a day ago", "now") if day_ago(s) else ("yesterday", "now") if c["kind"] == "call" else ("7-day avg", "now") if c["kind"] == "alert" else (FR.tr("start"), FR.tr("end")) if c["kind"] == "weekly" else ("24h ago", "latest")
    kf, vf, af = font(SMALL, "SemiBold"), font(38, "ExtraBold"), font(34, "Bold")
    parts = [(keys[0].capitalize() + " ", kf, MUTED), (with_unit(s["before_label"], unit), vf, MUTED), ("   →   ", af, MUTED),
             (keys[1].capitalize() + " ", kf, MUTED), (with_unit(s["after_label"], unit), vf, WHITE)]
    for size_v, gap in ((38, "   →   "), (38, "  →  "), (36, "  →  "), (34, "  →  "), (32, " → ")):
        vf, parts[2] = font(size_v, "ExtraBold"), (gap, af, MUTED)
        parts[1], parts[4] = (parts[1][0], vf, MUTED), (parts[4][0], vf, WHITE)
        if sum(d.textlength(t, font=f) for t, f, _ in parts) <= w - 72: break
    else:   # a narrow card: the two figures alone, without their key words
        for size_v in (34, 32, 30, MIN_TEXT):
            vf = font(size_v, "ExtraBold")
            parts = [("", kf, MUTED), (parts[1][0], vf, MUTED), (" → ", af, MUTED), ("", kf, MUTED), (parts[4][0], vf, WHITE)]
            if sum(d.textlength(t, font=f) for t, f, _ in parts) <= w - 72: break
    x = 40; boxes = {"title": title_box}; spans = []
    for t, f, fill in parts:
        d.text((x, ly + 21), t, font=f, fill=fill, anchor="lm"); spans.append((x, x + d.textlength(t, font=f))); x += d.textlength(t, font=f)
    arrow_at = next(k for k, p in enumerate(parts) if "→" in p[0])
    boxes["before"] = (26, ly - 6, spans[arrow_at][0] + 10, ly + 48)
    boxes["after"] = (spans[arrow_at][1] - 10, ly - 6, min(w - 20, x + 14), ly + 48)
    note = lines_for(d, s.get("note"), SMALL, w - 80, "Medium", 2)   # Dec 26: two lines before an ellipsis ("4 h in a row 50%+ above…")
    stamp = lines_for(d, prices_as_of(ep, s), SMALL, w - 80, "Medium")
    lift = (SMALL + 6) * max(0, len(note) + len(stamp) - 1)
    b = draw_lines(d, 40, h - 50 - lift, note + stamp, MUTED); boxes["note"] = (26, b[1] - 8, w - 26, h - 10)
    return {"metric_y": my, "col": col, "metric_size": size, "metric_w": w - 64 - int(36 + size * .5 + 14), "arrow": arrow,
            "chart": False, "line_box": (44, ly + 62, w - 44, h - 60 - lift), "boxes": boxes}

def price_line_static(d, s, w, h, right, im=None, ep=None):
    """A price card that gives its room to the chart (market_chart.py, drawn by line_chart.py). Item, big number, the two
    prices behind it and the real hourly price line; the chart's only words are its times, the start line's name and the
    spoken price on the scale."""
    import market_chart
    return chart_card(im, d, s, w, h, right, market_chart.chart(s), ep=ep)

def index_static(d, s, w, h, right, im=None, ep=None):
    """An index card with the line chart of the index over the period (index_chart.py), laid out like a price card. Index
    levels are points, not gold, and say so."""
    geo = chart_card(im, d, s, w, h, right, s["index_chart"], " pts", ep=ep); geo["index"] = True
    return geo

BAR_STEP = 88   # one before/after bar: its name and price (46 px), the bar (30) and air before the next name


def bars_room(ep, s, w, h, metric_size, y, note_h):
    """(headline size, top, step) for the two before/after bars under a headline that starts at y. The faction show of Dec 27
    gave "Fused / Wiring" on the narrow card 61 px a bar: the first bar covered HORDE, the second one the sales line. A
    headline the card's width already draws smaller only keeps the height it is drawn at, then it shrinks, to 84 at most."""
    d = ImageDraw.Draw(Image.new("RGBA", (8, 8))); drawn = fit(d, s["metric"], metric_size, w - 64, "Black").size
    for size in (metric_size, drawn, *(z for z in (110, 96, 84) if z < drawn)):
        top = y + 2 + int(size * 1.1) + 14; step = min(124, (h - 24 - note_h - top) // 2)
        if step >= BAR_STEP: break
    return size, top, step


def card_static(ep, s, size=None) -> tuple[Image.Image, dict]:
    """The scene's card without its animated parts. Returns the card image and geometry for animation.
    size: (w, h) for a card of another size, like the narrow card beside a goblin (show3d.py, ROADMAP item 13)."""
    w, h = size or (CARD[2] - CARD[0], CARD[3] - CARD[1])
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    col = TONE[s["tone"]]
    if kit(): kit().card_frame(im, col)   # brass and rivets (ROADMAP V3)
    else:
        d.rounded_rectangle((0, 0, w - 1, h - 1), radius=28, fill=PANEL + (246,), outline=LINE, width=2)
        d.rounded_rectangle((0, 0, w - 1, 14), radius=7, fill=col)
    right = label_pill(d, s, col)
    import market_chart
    if market_chart.chart(s): return im, price_line_static(d, s, w, h, right, im, ep)
    if s.get("index_chart"): return im, index_static(d, s, w, h, right, im, ep)
    note = lines_for(d, s.get("note"), SMALL, w - 80, "Medium", 2) + lines_for(d, prices_as_of(ep, s), SMALL, w - 80, "Medium")
    note_h = len(note) * (SMALL + 6) + 6
    spark = [v for v in (s.get("spark") or []) if isinstance(v, (int, float)) and math.isfinite(v) and v > 0]
    chart = len(spark) >= 4 and max(spark) > min(spark)
    msize = lambda lines: (176 if lines == 1 else 140) - (30 if s.get("about") else 0)
    two = True; bars = "before" in s and not chart and not s.get("rows")
    if bars:   # a name that fits on one line gives its second line to the bars when they need it
        y, _, nlines = item_head(im.copy(), s, w, 66, True)
        two = nlines == 1 or bars_room(ep, s, w, h, msize(nlines), y, note_h)[2] >= BAR_STEP
    y, title_box, nlines = item_head(im, s, w, 66, two); d = ImageDraw.Draw(im)
    boxes = {"title": title_box}
    geo = {"metric_y": y + 2, "col": col, "metric_size": msize(nlines), "boxes": boxes, "chart": chart}
    if s.get("rows"): geo["metric_size"] = 112 if nlines == 1 else 96   # room for one line per ruleset
    if bars: geo["metric_size"], top, step = bars_room(ep, s, w, h, geo["metric_size"], y, note_h)
    cy = geo["metric_y"] + int(geo["metric_size"] * 1.1)
    if geo["chart"]:
        bottom = h - 24 - note_h - (62 if "before" in s else 0)
        geo["chart_box"] = (40, cy + 20, w - 40, bottom)
        x0, y0, x1, y1 = geo["chart_box"]
        for yy in (y0, (y0 + y1) // 2, y1): d.line((x0, yy, x1, yy), fill=(46, 64, 84), width=2)
    elif s.get("rows"):
        # One line per ruleset (media/rulesets.py): name, a bar, the price. The cheapest is in the card's colour.
        top = cy + 6; geo["rows"] = (40, top, w - 40, min(70, (h - 24 - note_h - top) // len(s["rows"])))
        x0, top, x1, step = geo["rows"]
        boxes.update({f"row{i}": (x0 - 14, top + i * step + 2, x1 + 14, top + (i + 1) * step - 6) for i in range(len(s["rows"]))})
    elif bars:
        geo["bars"] = (40, top, w - 40, step)
        if s["label"] in INDEX_LABELS and not s.get("before_key"):   # an index card without its line: points, from start to end
            span = "WEEK" if ep.get("kind") == "weekly" else "DAY"
            geo["bar_keys"], geo["unit"] = (FR.tr(f"START OF {span}"), FR.tr(f"END OF {span}")), " pts"
        boxes.update(before=(26, top - 10, w - 26, top + 84), after=(26, top + step - 10, w - 26, top + step + 84))
        if step < BAR_STEP: boxes.update({k: (26, at - 6, w - 26, at + step - 8) for k, at in (("before", top), ("after", top + step))})
    else:
        d.line((40, cy + 30, w - 40, cy + 30), fill=LINE, width=2)
        big = lines_for(d, s.get("note"), 40, w - 80, "SemiBold", 3)
        b = draw_lines(d, 40, cy + 54, big, WHITE, 10); boxes["note"] = (26, b[1] - 10, w - 26, b[3] + 6)
        return im, geo
    if "before" in s and geo["chart"]:
        txt = f"{s.get('before_key', 'BEFORE').title()}  {s['before_label']}   →   {s.get('after_key', 'NOW').title()}  {s['after_label']}" if s.get("before_key") else f"{s['before_label']}   →   {s['after_label']}"
        ty = h - 24 - note_h - 52
        d.text((40, ty), txt, font=fit(d, txt, 40, w - 80, "Bold", minsize=MIN_TEXT), fill=WHITE)
        boxes["before"] = boxes["after"] = (26, ty - 8, w - 26, ty + 54)
    b = draw_lines(d, 40, h - 24 - note_h + 6, note, MUTED); boxes["note"] = (26, b[1] - 8, w - 26, h - 12)
    return im, geo

MONEY = re.compile(r"(?:([\d,\u00a0]+)g)?\s*(?:(\d+)s)?\s*(?:(\d+)c)?")
def _copper(text):
    """Copper in a card label like '3g 12s 99c', '+46s', '19g' or the French '1 234g'; None for anything else."""
    m = MONEY.fullmatch(str(text or "").strip().lstrip("+−-").strip())
    if not m or not any(m.groups()): return None
    g, s, c = (int((x or "0").replace(",", "").replace("\u00a0", "")) for x in m.groups()); return g * 10000 + s * 100 + c

def _fr_num(w):
    """A French spoken number: '81', '4,5' (decimal comma); None for anything else."""
    return float(w.replace(",", ".")) if re.fullmatch(r"\d+(?:,\d{1,2})?", w) else None

def spoken_figures(words):
    """(start, kind, value) for every figure in a line's timed words: money in copper, percent, or a plain number."""
    out, i, n = [], 0, len(words); bare = [w.strip(".,;:!?") for _, _, w in words]
    num = lambda w: float(w.replace(",", "")) if re.fullmatch(r"[\d,]*\.?\d+", w) else None
    while i < n:
        if FR.ACTIVE:   # the French weekly: '81 pour cent', '12 pièces d'or et 40 d'argent', '57 pièces d'argent'
            v = _fr_num(bare[i]); unit = bare[i + 1] if i + 1 < n else ""; nxt = bare[i + 2] if i + 2 < n else ""
            if v is None: i += 1; continue
            if unit == "pour" and nxt == "cent": out.append((words[i][0], "percent", v)); i += 3; continue
            if unit in ("pièce", "pièces") and nxt in ("d'or", "d'argent"):
                copper = v * (10000 if nxt == "d'or" else 100); j = i + 3
                if j + 2 < n and bare[j] == "et" and _fr_num(bare[j + 1]) is not None and bare[j + 2] in ("d'argent", "de"):
                    copper += _fr_num(bare[j + 1]) * (100 if bare[j + 2] == "d'argent" else 1); j += 3 + (bare[j + 2] == "de")
                out.append((words[i][0], "money", copper)); i = j; continue
            out.append((words[i][0], "number", v)); i += 1; continue
        v = num(bare[i]); unit = bare[i + 1] if i + 1 < n else ""
        if v is None: i += 1; continue
        if unit == "and" and i + 4 < n and bare[i + 2] == "a" and bare[i + 3] == "half" and bare[i + 4] == "gold":
            out.append((words[i][0], "money", (v + 0.5) * 10000)); i += 5; continue   # "3 and a half gold" (spoken_money.py)
        if unit in ("gold", "silver"):
            copper = v * (10000 if unit == "gold" else 100); j = i + 2
            if unit == "gold" and j + 1 < n and num(bare[j]) is not None and bare[j + 1] == "silver": copper += num(bare[j]) * 100; j += 2
            out.append((words[i][0], "money", copper)); i = j
        elif unit == "percent": out.append((words[i][0], "percent", v)); i += 2
        else: out.append((words[i][0], "number", v)); i += 1
    return out

def card_cues(s, words):
    """[(second, part)]: when the voice says what a part of the card shows (title, metric, before, after, note), so that part
    lights up. Only an equal figure lights: money to the spoken silver, percents and counts exactly."""
    cues = []; first = re.sub(r"\W", "", str(s.get("title", "")).split(" ")[0]).lower()
    hit = next((a for a, _, w in words if first and re.sub(r"\W", "", w).lower() == first), None)
    if hit is not None: cues.append((hit, "title"))
    parts = [("before", s.get("before_label")), ("after", s.get("after_label")), ("metric", s.get("metric"))]
    parts += [(f"row{i}", r.get("label")) for i, r in enumerate(s.get("rows") or [])]
    bare = {f"row{i}" for i, r in enumerate(s.get("rows") or []) if r.get("bare")}   # "Fire Blast 9": a percent said as a plain number
    parts += [("note", x) for x in re.findall(r"(?:[\d,]+g)?(?: ?\d+s)(?: \d+c)?|[\d,]+g(?![a-z])|[\d.,]*\d%", str(s.get("note", "")))]
    lit = set()   # rows already said: the same figure said again ("Fireball impact 13, ... Arcane Missiles 13") lights the next row
    for at, kind, v in spoken_figures(words):
        for part, label in parts:
            if part in lit: continue
            text = str(label or ""); c = _copper(text); m = re.fullmatch(r"[+−-]?([\d,.]*\d)\u00a0?(%?)(?: LESS| items)?", text.strip())
            val = (lambda x: float(x.replace(",", ".")) if FR.ACTIVE else float(x.replace(",", "")))
            ok = (kind == "money" and c is not None and (abs(c - v) < 100 or (SM.round_copper(c) or (None,))[0] == v)) or \
                 (kind != "money" and m and ((m.group(2) == "%") == (kind == "percent") or (part in bare and kind == "number"))
                  and v in (val(m.group(1)), SM.round_pct(val(m.group(1))) if SM.on() and not FR.ACTIVE else val(m.group(1))))
            if ok:
                cues.append((at, part))
                if part.startswith("row"): lit.add(part)
                break
    return sorted(cues)

LIGHT = 1.3      # seconds a part of the card stays lit after its word
def light_at(dt):
    """0..1 strength of a cue's light, dt seconds after the word starts."""
    return min(1.0, max(0.0, (dt + .08) / .14)) * min(1.0, max(0.0, (LIGHT - dt) / .4))

def _light(im, box, a, r=14):
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).rounded_rectangle(box, r, fill=GOLD + (int(38 * a),), outline=GOLD + (int(235 * a),), width=4)
    im.alpha_composite(layer)

def _sheen(im, box, t, every=2.4):
    """A soft light running along a strip, so a card is never a still picture while the voice goes on."""
    x0, y0, x1, y1 = box; u = (t % every) / every; cx = x0 - 90 + (x1 - x0 + 180) * u
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
    for k in range(-80, 81, 4):
        x = cx + k
        if x0 <= x <= x1 - 4: ld.rectangle((x, y0, x + 3, y1), fill=(255, 255, 255, int(150 * (1 - abs(k) / 84))))
    im.alpha_composite(layer)

def draw_card_dynamic(card, geo, s, t, lead, cues=()):
    """Animated parts on a copy of the static card at scene time t. cues: card_cues(), in the same scene time."""
    im = card.copy(); d = ImageDraw.Draw(im); col = geo["col"]; w, h = im.size
    count = 0.35 if lead else 0.7
    # The headline is the published figure from its first frame (Dec 21): a count-up showed +94% for a spoken 99% and
    # -28% for a spoken 29% for a few frames, and a paused frame is a wrong number. The motion is the pop when it lands.
    text = s["metric"]
    stamp = None if lead or not figure_stamp.on() else t - figure_stamp.card_moment(cues, count)   # ROADMAP V5: it lands on the word
    pop = 1 + 0.12 * math.exp(-max(0, t - count) * 9) if t >= count and stamp is None else 1
    mf = fit(d, s["metric"], int(geo["metric_size"] * pop), geo.get("metric_w", w - 64), "Black")
    mx = 30
    if geo.get("arrow"):   # an up or down arrow, for anyone who doesn't read colours or signs
        a, z = geo["arrow"], geo["metric_size"]; cy = geo["metric_y"] + z * .56; half = z * .25
        d.polygon(((36, cy + half * .9 * a), (36 + 2 * half, cy + half * .9 * a), (36 + half, cy - half * a)), fill=col); mx = int(36 + 2 * half + 14)
    if stamp is None: d.text((mx, geo["metric_y"] - 8), text, font=mf, fill=col)
    else: figure_stamp.draw(im, (mx, geo["metric_y"] - 8), text, mf, col, stamp, w - mx - 16)
    spark = s.get("spark") or []
    chart_lights = {}
    if geo.get("line_box"):
        # The line draws in from the left, then its latest-price dot breathes (never a still card).
        import market_chart, index_chart
        done = 1.0 if lead else ease((t - 0.2) / 1.5)
        pulse = .5 + .5 * math.sin(t * 2.8)
        if geo.get("index"): chart_lights = index_chart.draw(im, geo["line_box"], s["index_chart"], done, font, pulse, s["metric"])
        else: chart_lights = market_chart.draw(im, geo["line_box"], market_chart.chart(s), done, font, pulse, s["metric"])
        d = ImageDraw.Draw(im)
    elif geo.get("chart"):
        x0, y0, x1, y1 = geo["chart_box"]; vals = [v for v in spark if isinstance(v, (int, float)) and math.isfinite(v) and v > 0]
        lo, hi = min(vals), max(vals); reveal = (0.35 + 0.65 * ease(t / 0.9)) if lead else ease((t - 0.25) / 1.3)
        pts = []
        for i, v in enumerate(spark):
            if not (isinstance(v, (int, float)) and math.isfinite(v) and v > 0): continue
            pts.append((x0 + (x1 - x0) * i / (len(spark) - 1), y1 - (v - lo) / (hi - lo) * (y1 - y0)))
        upto = reveal * (x1 - x0) + x0
        shown = [p_ for p_ in pts if p_[0] <= upto]
        if len(shown) >= 2:
            # translucent area under the real price path
            poly = shown + [(shown[-1][0], y1), (shown[0][0], y1)]
            layer = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(layer).polygon(poly, fill=col + (46,))
            im.alpha_composite(layer); d = ImageDraw.Draw(im)
            d.line(shown, fill=col, width=7, joint="curve")
            ex, ey = shown[-1]; pulse = 10 + 4 * math.sin(t * 7)
            d.ellipse((ex - pulse - 6, ey - pulse - 6, ex + pulse + 6, ey + pulse + 6), outline=col + (90,), width=3)
            d.ellipse((ex - 9, ey - 9, ex + 9, ey + 9), fill=col)
    elif geo.get("bars"):
        x0, y, x1, step = geo["bars"]; vals = [s["before"], s["after"]]; m = max(vals) * 1.05
        bar0, bar1 = (46, 76) if step >= BAR_STEP else (max(34, step - 30), step - 12)   # still tight: a thinner bar, clear of the next name
        for i, v in enumerate(vals):
            yy = y + i * step
            key = geo.get("bar_keys", (s.get("before_key", FR.tr("BEFORE")), s.get("after_key", FR.tr("NOW"))))[i]
            val = with_unit([s["before_label"], s["after_label"]][i], geo.get("unit", ""))
            for vs in (42, 38, 34, 30):   # a narrow card (beside a goblin) shrinks the figure before the key overlaps it
                vf = font(vs, "ExtraBold")
                if d.textlength(key, font=font(MIN_TEXT, "SemiBold")) + d.textlength(val, font=vf) + 24 <= x1 - x0: break
            d.text((x1 - d.textlength(val, font=vf), yy - 6 + (42 - vs) // 2), val, font=vf, fill=WHITE)
            kf = fit(d, key, SMALL, x1 - x0 - d.textlength(val, font=vf) - 24, "SemiBold", MIN_TEXT)
            while d.textlength(key, font=kf) > x1 - x0 - d.textlength(val, font=vf) - 24 and len(key) > 4: key = key[:-2].rstrip() + "…"
            d.text((x0, yy), key, font=kf, fill=MUTED)
            d.rounded_rectangle((x0, yy + bar0, x1, yy + bar1), radius=min(14, (bar1 - bar0) // 2), fill=(41, 57, 75))
            grow = 1 if i == 0 else ease((t - 0.3) / 0.9)
            ww = (x1 - x0) * v / m * grow
            if ww > 6: d.rounded_rectangle((x0, yy + bar0, x0 + ww, yy + bar1), radius=min(14, (bar1 - bar0) // 2), fill=col if i else (104, 127, 152))
    elif geo.get("rows"):
        x0, y, x1, step = geo["rows"]; m = max(r["value"] for r in s["rows"]) * 1.05
        vs = 38 if step >= 60 else 32
        kf, vf = font(SMALL if step >= 60 else MIN_TEXT, "Bold"), font(vs, "ExtraBold")
        # the key column fits the longest name (a ruleset, or an ability on a Blizzard change card), at most half the card
        lab_w = max(d.textlength(r["label"], font=vf) for r in s["rows"]) + 24
        wide = x1 - x0 > 600   # the full card; the narrow one beside a goblin gives the bars what the figures don't need
        bx0 = x0 + min(int((x1 - x0) * (.5 if wide else .56)), max(160 if wide else 0, int(max(d.textlength(r["key"], font=kf) for r in s["rows"])) + 20))
        bx1 = max(bx0 + 40, x1 - max(220 if wide else 0, int(lab_w)))
        keyw = max(d.textlength(r["key"], font=kf) for r in s["rows"]) + 20
        bars = wide or (x1 - x0) - keyw - lab_w >= 80   # a narrow card whose names need the room keeps names and figures only
        if all(r.get("nobar") for r in s["rows"]): bars = False   # a list of changes (old values, what's new): names get the room
        if not bars and not wide:
            # Dec 26 (raid prep's shopping list read "Elixir of M…"): the prices give up a little size before a name wraps
            mf = font(MIN_TEXT, "Bold")
            def fits(room, two):
                return all(max(d.textlength(x, font=mf) for x in (balanced_two(d, r["key"].split(), mf) if two else [r["key"]])) <= room
                           for r in s["rows"])
            for two in (False, True):   # one line each if the prices can shrink enough, else two lines each
                for vs_ in (vs, 34, 32, 30):
                    vf = font(vs_, "ExtraBold"); lab_w = max(d.textlength(r["label"], font=vf) for r in s["rows"]) + 24
                    if fits(x1 - lab_w - x0 - 16, two and step >= 60): break
                else: continue
                break
        if not bars: bx0 = bx1 = int(x1 - lab_w)
        bar_h = 13 if step >= 60 else 11
        for i, r in enumerate(s["rows"]):
            yy = y + i * step; cy = yy + step // 2 - 4
            # a row with its own tone (a buff green, a nerf red) keeps it; else the best row takes the card's colour
            own = TONE.get(r.get("tone")) if r.get("tone") else None
            hue = own or (col if r.get("best") else WHITE)
            key = r["key"]; kcol = WHITE if own else col if r.get("best") else MUTED
            if " · " in key and d.textlength(key, font=kf) > bx0 - x0 - 16 and step >= 60:
                # "Arcane Infused Gem · Arcane Detonation": the item over its spell, so neither name is cut
                k1, k2 = key.split(" · ", 1); sf = font(MIN_TEXT, "Bold")
                for kk, ky in ((k1, cy - 15), (k2, cy + 15)):
                    while d.textlength(kk, font=sf) > bx0 - x0 - 16 and len(kk) > 4: kk = kk[:-2].rstrip() + "…"
                    d.text((x0, ky), kk, font=sf, fill=kcol if kk == k1 or own is None else MUTED, anchor="lm")
            else:
                lines, lf = row_name(d, key, kf, bx0 - x0 - 16, step)
                if len(lines) == 1: d.text((x0, cy), lines[0], font=lf, fill=kcol, anchor="lm")
                else:
                    for kk, ky in ((lines[0], cy - 15), (lines[1], cy + 15)): d.text((x0, ky), kk, font=lf, fill=kcol, anchor="lm")
            d.text((x1, cy), r["label"], font=vf, fill=hue, anchor="rm")
            if not bars: continue
            d.rounded_rectangle((bx0, cy - bar_h, bx1, cy + bar_h), radius=bar_h, fill=(41, 57, 75))
            grow = 1 if lead else ease((t - 0.25 - 0.22 * i) / 0.7)
            ww = (bx1 - bx0) * r["value"] / m * grow
            if ww > 6: d.rounded_rectangle((bx0, cy - bar_h, bx0 + ww, cy + bar_h), radius=bar_h, fill=own or (col if r.get("best") else (104, 127, 152)))
    if lead: return im
    _sheen(im, (14, 0, w - 14, 13), t)
    box = dict(geo["boxes"])   # where each part of the card sits (card_static), plus the headline as drawn now
    box["metric"] = (22, geo["metric_y"] + 4, min(w - 22, mx + d.textlength(s["metric"], font=mf) + 18), geo["metric_y"] + int(geo["metric_size"] * 1.02))
    also = {"after": "tag", "before": "start", "metric": "change"}   # a figure said lights its place on the chart too
    for at, part in cues:
        a = light_at(t - at)
        if a > 0 and part in box: _light(im, box[part], a)
        if a > 0 and also.get(part) in chart_lights: _light(im, chart_lights[also[part]], a, 10)
    return im

def cta_card(t) -> Image.Image:
    w, h = CARD[2] - CARD[0], CARD[3] - CARD[1]
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=28, fill=PANEL + (246,), outline=GOLD, width=3)
    logo(d, 40, 60, 1.6)
    d.text((40, 200), "Know the market", font=font(78, "Black"), fill=WHITE)
    d.text((40, 290), "before you trade.", font=font(78, "Black"), fill=GOLD)
    for i, line in enumerate(("Live prices & charts", "Daily and weekly recaps", "Price alerts")):
        y = 410 + i * 58
        d.ellipse((44, y + 12, 64, y + 32), fill=GREEN); d.text((84, y), line, font=font(38, "SemiBold"), fill=WHITE)
    pulse = 1 + 0.03 * math.sin(t * 6)
    bw, bh = (w - 80) * pulse, 92 * pulse; bx = (w - bw) / 2; by = h - 128
    d.rounded_rectangle((bx, by, bx + bw, by + bh), radius=20, fill=GOLD)
    f = font(40, "Black"); txt = "FREE ON GOOGLE PLAY"
    d.text((w / 2 - d.textlength(txt, font=f) / 2, by + bh / 2 - 24), txt, font=f, fill=INK)
    return im

def ticker_strip(items, t, speed=170) -> Image.Image:
    if kit(): return kit().ticker(items, t, W, TICKER[3] - TICKER[1], 236, speed, SAFE_L, TONE)
    im = Image.new("RGB", (W, TICKER[3] - TICKER[1]), (9, 14, 22)); d = ImageDraw.Draw(im)
    f = font(28, "Bold"); L = 236
    seq = items or [("GOLDCANDLE MARKET NEWS", "gold")]
    widths = [d.textlength(txt, font=f) + 70 for txt, _ in seq]; loop = sum(widths)
    x = -((t * speed) % loop) + L
    while x < W:
        for (txt, tone), wdt in zip(seq, widths):
            if x + wdt > L and x < W:
                d.text((x, 12), txt, font=f, fill=TONE.get(tone, WHITE))
                d.ellipse((x + wdt - 42, 24, x + wdt - 32, 34), fill=(70, 90, 112))
            x += wdt
    d.rectangle((0, 0, L - 14, im.height), fill=GOLD)
    d.text((SAFE_L - 40, 14), FR.tr("MARKET WIRE"), font=fit(d, FR.tr("MARKET WIRE"), 25, L - 40, "Black"), fill=INK)
    d.line((0, 0, W, 0), fill=LINE, width=2)
    return im

def caption(im, group, now, presenter):
    """Word-by-word caption: current word gold, the rest white, dark stroke for any background."""
    d = ImageDraw.Draw(im)
    x0 = SAFE_L + (186 if presenter else 0); maxw = SAFE_R - x0
    words = [w for _, _, w in group]; size = 64
    while size > 38:
        f = font(size, "Black")
        if d.textlength(" ".join(words), font=f) <= maxw * 2 - 40 and max(d.textlength(w, font=f) for w in words) <= maxw: break
        size -= 2
    f = font(size, "Black"); lines, cur = [], []
    for item in group:
        test = " ".join(w for _, _, w in cur + [item])
        if cur and d.textlength(test, font=f) > maxw: lines.append(cur); cur = [item]
        else: cur.append(item)
    if cur: lines.append(cur)
    y = CAPTION_Y + (0 if len(lines) > 1 else 36)
    for line in lines[:2]:
        lw = d.textlength(" ".join(w for _, _, w in line), font=f)
        x = x0 + (maxw - lw) / 2
        for a, b, w in line:
            active = a <= now < b + 0.05
            d.text((x, y), w, font=f, fill=GOLD if active else WHITE, stroke_width=5, stroke_fill=(6, 10, 16))
            x += d.textlength(w + " ", font=f)
        y += size + 12

# ---------------------------------------------------------------- caption style (media/ROADMAP.md V6, Dec 22)
# One look for every shot: 2 to 4 words in heavy type with a dark outline on a soft dark backing, the spoken word on a
# lighter pill, item names and figures in gold. Each kind of shot keeps one band (studio3d/show3d.py caption_band), clear
# of the speaker's eyes and mouth (studio3d/test_faces.py), below the top strip and above the ticker.
# GOLDCANDLE_CAPTION_STYLE=classic brings back the plain white captions of caption() above.
CAPTION_BANDS = {"upper": (404, 580),     # singles and the room: between the header and the eyes
                 "lower": (1146, 1318)}   # chart and box shots: under the card, above the ticker (y 1334)
CAP_PRESENTER_X = 250   # beside the chart shot's round picture of the anchor (episode3d.pip: x 58 to 302), not over it
CAP_INK = (6, 10, 16); CAP_PILL = (84, 116, 160); CAP_BACK = 196   # outline, spoken-word pill, backing alpha
_UNITS = {"gold", "silver", "copper", "g", "s", "c"}
_SMALL = {"to", "at", "from", "of", "in", "on", "for", "by", "and", "or", "the", "a", "an", "with", "than", "is", "was"}

def caption_style_on() -> bool:
    import os
    return os.environ.get("GOLDCANDLE_CAPTION_STYLE", "on").strip().lower() != "classic"

def _bare(w):
    return re.sub(r"[^\w%'.-]", "", w).strip(".'-").lower()

def gold_marks(times, scene=None):
    """True for each caption word drawn in gold: figures (digits, %, 41g 50s 11c, and the gold/silver/copper after a
    number) and the story's item name where it is spoken in full (scene["title"])."""
    words = [_bare(w) for _, _, w in times]; out = [False] * len(words)
    for i, w in enumerate(words):
        if re.search(r"\d", w) or w.endswith("%"): out[i] = True
        elif w in _UNITS and i and re.search(r"\d", words[i - 1]): out[i] = True
    title = (scene or {}).get("title") or ""
    name = [_bare(x) for x in title.split() if _bare(x)]
    if name and any(c.isupper() for c in title):
        for i in range(len(words) - len(name) + 1):
            if words[i:i + len(name)] == name:
                for j in range(i, i + len(name)): out[j] = True
    return out

def chunks_styled(times, gold=None, max_words=3):
    """Caption groups of 2 to 4 words as (start, end, word, gold): breaks after punctuation, never splits an item name of
    up to 4 words or a figure from its unit, and moves a small word ("to", "of") that would end a full group to the next
    one ("jumped 93%" / "to 5 gold.")."""
    gold = gold or [False] * len(times)
    items = [(a, b, w, bool(g)) for (a, b, w), g in zip(times, gold)]
    runs = [0] * len(items)                 # length of the gold run starting at i (0 inside a run or outside)
    i = 0
    while i < len(items):
        if items[i][3]:
            j = i
            while j < len(items) and items[j][3] and (j == i or items[j - 1][2][-1] not in ".,;:!?"): j += 1
            runs[i] = j - i; i = j
        else: i += 1
    def bound(k):                           # word k belongs with word k - 1
        if k <= 0 or k >= len(items) or items[k - 1][2][-1] in ".,;:!?": return False
        if items[k][3] and items[k - 1][3] and runs[k] == 0: return True              # inside one gold run
        return _bare(items[k][2]) in _UNITS and bool(re.search(r"\d", items[k - 1][2]))
    groups, cur = [], []
    for k, it in enumerate(items):
        if cur and 1 < runs[k] <= 4 and len(cur) + runs[k] > 4: groups.append(cur); cur = []   # keep the name whole
        cur.append(it)
        nxt = bound(k + 1)
        if it[2][-1] in ".,;:!?" or len(cur) >= 4 or (len(cur) >= max_words and not nxt):
            if (len(cur) >= max_words and it[2][-1] not in ".,;:!?" and not it[3] and _bare(it[2]) in _SMALL
                    and not bound(k) and k + 1 < len(items)):
                groups.append(cur[:-1]); cur = [it]; continue
            groups.append(cur); cur = []
    if cur: groups.append(cur)
    out = []
    for g in groups:                        # a lone word joins the group before it when that one has room ("previous day.")
        if out and len(g) == 1 and len(out[-1]) < 4 and out[-1][-1][2][-1] not in ".,;:!?": out[-1] = out[-1] + g
        else: out.append(g)
    return out

def _cap_layout(d, words, maxw, maxh, padx, pady):
    """(font, lines of word indices): one line as large as fits down to 56 px, else two balanced lines, else one smaller."""
    def try_size(size, two):
        f = font(size, "Black"); sp = d.textlength(" ", font=f); lh = int(size * 1.12)
        ww = [d.textlength(w, font=f) for w in words]
        wid = lambda a, b: sum(ww[a:b]) + sp * (b - a - 1) + 2 * padx
        if not two:
            return [list(range(len(words)))] if wid(0, len(words)) <= maxw and lh + 2 * pady <= maxh else None
        if len(words) < 2 or 2 * lh + 2 * pady > maxh: return None
        k = min(range(1, len(words)), key=lambda k: max(wid(0, k), wid(k, len(words))))
        return [list(range(k)), list(range(k, len(words)))] if max(wid(0, k), wid(k, len(words))) <= maxw else None
    for sizes, two in ((range(74, 55, -2), False), (range(66, 43, -2), True), (range(54, 31, -2), False)):
        for size in sizes:
            lines = try_size(size, two)
            if lines: return font(size, "Black"), lines
    return font(32, "Black"), [list(range(len(words)))]

_cap_cache: dict = {}
def caption_layer(group, now, band, presenter=False) -> tuple[Image.Image, int]:
    """The styled caption as an RGBA strip the width of the frame and the height of the band, and the band's top."""
    y0, y1 = CAPTION_BANDS[band] if isinstance(band, str) else band
    active = max((i for i, (a, b, _, _) in enumerate(group) if a <= now < b + 0.05), default=-1)   # the later word wins
    key = (tuple(group), active, y0, y1, presenter)
    if key in _cap_cache: return _cap_cache[key], y0
    if len(_cap_cache) > 48: _cap_cache.clear()
    bh = y1 - y0; layer = Image.new("RGBA", (W, bh), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    x0 = SAFE_L + (CAP_PRESENTER_X if presenter else 0); maxw = SAFE_R - x0; padx, pady = 22, 12
    words = [w for _, _, w, _ in group]
    f, lines = _cap_layout(d, words, maxw, bh - 4, padx, pady)
    size = f.size; lh = int(size * 1.12); sp = d.textlength(" ", font=f)
    asc, desc = f.getmetrics(); capH = asc - f.getbbox("H")[1]   # height of a capital above the baseline
    block_h = len(lines) * lh + 2 * pady; top = (bh - block_h) // 2
    widths = [sum(d.textlength(words[i], font=f) for i in ln) + sp * (len(ln) - 1) for ln in lines]
    bw = max(widths) + 2 * padx; bx = x0 + (maxw - bw) / 2
    # soft dark backing, one block behind all lines, blurred edges kept inside the band
    m = Image.new("L", (W, bh), 0); ImageDraw.Draw(m).rounded_rectangle((bx, top, bx + bw, top + block_h), 22, fill=CAP_BACK)
    m = m.filter(ImageFilter.GaussianBlur(4))
    layer.paste(Image.new("RGBA", (W, bh), (*CAP_INK, 255)), (0, 0), m)
    for li, ln in enumerate(lines):
        x = x0 + (maxw - widths[li]) / 2; base = top + pady + li * lh + (lh - capH - desc) // 2 + capH
        for i in ln:
            a, b, w, g = group[i]; tw = d.textlength(w, font=f)
            if i == active:
                d.rounded_rectangle((x - 10, base - capH - 12, x + tw + 10, base + desc * 0.6 + 6), 12, fill=(*CAP_PILL, 255))
            d.text((x, base), w, font=f, anchor="ls", fill=GOLD if g else WHITE, stroke_width=max(4, size // 12), stroke_fill=CAP_INK)
            x += tw + sp
    _cap_cache[key] = layer
    return layer, y0

def caption_styled(im, group, now, band, presenter=False):
    """Draw the styled caption (groups from chunks_styled) into its band on im (RGB or RGBA)."""
    layer, y0 = caption_layer(group, now, band, presenter)
    im.paste(layer, (0, y0), layer)

def presenter_bubble(host, level, t) -> Image.Image:
    from broadcast import SHOT
    frame = host.frame(level, t)
    side = 160
    face = frame.crop((frame.width // 2 - 260, 0, frame.width // 2 + 260, 520)).resize((side, side), Image.Resampling.LANCZOS)
    mask = Image.new("L", (side, side), 0); ImageDraw.Draw(mask).ellipse((0, 0, side - 1, side - 1), fill=255)
    out = Image.new("RGBA", (side + 12, side + 12), (0, 0, 0, 0)); d = ImageDraw.Draw(out)
    d.ellipse((0, 0, side + 11, side + 11), fill=GOLD)
    out.paste(face, (6, 6), mask)
    return out

# ---------------------------------------------------------------- render
def render_v2(ep, out, speak, presenter=False):
    """Render the whole episode in one pass. speak(text_path, wav_path) -> engine name."""
    out = pathlib.Path(out); out.parent.mkdir(parents=True, exist_ok=True)
    seed = int.from_bytes(ep.get("key", "0").encode()[-4:].rjust(4, b"0"), "big")
    scenes = ep["scenes"] + [{"voice": ep.get("cta") or "Free on Google Play. Search GoldCandle.", "cta": True}]
    host = None
    if presenter:
        from broadcast import Presenter, audio_levels
        host = Presenter()
    engines = set(); timeline = []; at = 0.0
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        for i, s in enumerate(scenes):
            txt, wav = td / f"{i}.txt", td / f"{i}.wav"
            txt.write_text(s["voice"]); engines.add(speak(txt, wav))
            x = read_wav(wav); a, b = speech_span(x)
            lead_in = 0.0 if i == 0 else 0.2
            length = max(2.4 if not s.get("cta") else 2.6, lead_in + (b - a) + 0.45)
            times = [(at + lead_in + s0, at + lead_in + s1, w) for s0, s1, w in word_times(s["voice"], 0, b - a)]
            timeline.append(dict(scene=s, start=at, length=length, voice=x[int(a * SR): int(b * SR)], vstart=at + lead_in,
                                 words=times, groups=chunks(display_words(times)), wav=wav))
            at += length
        total = at
        if not 10 <= total <= 59:
            # Keep inside the Shorts/TikTok window the validator enforces; pad short episodes with the end card.
            if total < 10: timeline[-1]["length"] += 10 - total; total = 10.0
        # ---- audio mix
        n = int(total * SR) + SR
        voice = np.zeros(n, np.float32); sfx = np.zeros(n, np.float32)
        for k, sc in enumerate(timeline):
            place(voice, sc["voice"], sc["vstart"])
            if k: place(sfx, whoosh(seed + k), sc["start"] - 0.18, 0.55)
            if not sc["scene"].get("cta"): place(sfx, hit(1320 if sc["scene"]["tone"] != "down" else 990), sc["start"] + (0.35 if k == 0 else 0.7), 0.4)
        music = synth_music(total + 1, seed)[:n]
        music = np.pad(music, (0, max(0, n - len(music))))   # float rounding can leave it one sample short
        hop = SR // 50; env = np.abs(voice[: n // hop * hop]).reshape(-1, hop).max(axis=1)
        duck = np.repeat(np.where(env > 0.02, 0.45, 1.0), hop)
        duck = np.convolve(duck, np.ones(2400) / 2400, mode="same")[:n]
        duck = np.pad(duck, (0, max(0, n - len(duck))), constant_values=1.0)[:n]
        peak = max(1e-6, np.abs(voice).max()); voice *= 0.9 / peak
        mix = voice + sfx + 0.16 * music * duck
        mix = np.clip(mix, -1, 1)
        mixwav = td / "mix.wav"
        with wave.open(str(mixwav), "wb") as wv:
            wv.setnchannels(1); wv.setsampwidth(2); wv.setframerate(SR); wv.writeframes((mix * 32000).astype("<i2").tobytes())
        levels = None
        if host:
            levels = []
            for sc in timeline:
                lv = audio_levels(sc["wav"], sc["length"], FPS)
                shift = int((sc["vstart"] - sc["start"]) * FPS)
                levels += ([0] * shift + lv)[: math.ceil(sc["length"] * FPS)]
        # ---- video
        bg = background(seed); header(bg, ep, presenter)
        statics = [None if sc["scene"].get("cta") else card_static(ep, sc["scene"]) for sc in timeline]
        args = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{W}x{H}", "-framerate", str(FPS), "-i", "-",
                "-i", str(mixwav), "-af", "aresample=48000,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000", "-ac", "2", "-t", f"{total:.3f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-threads", "2",
                "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-movflags", "+faststart", str(out)]
        proc = sp.Popen(args, stdin=sp.PIPE)
        try:
            frames = math.ceil(total * FPS)
            for f in range(frames):
                now = f / FPS
                k = next(i for i, sc in enumerate(timeline) if now < sc["start"] + sc["length"] or i == len(timeline) - 1)
                sc = timeline[k]; t = now - sc["start"]; s = sc["scene"]
                im = bg.copy()
                card = cta_card(t) if s.get("cta") else draw_card_dynamic(statics[k][0], statics[k][1], s, t, k == 0)
                if k == 0: slide, alpha = 0, 1.0
                else:
                    e = ease(t / 0.32); slide, alpha = int(90 * (1 - e)), e
                zoom = 1 + 0.018 * min(1, t / max(1, sc["length"]))
                if zoom > 1.0005:
                    cw, ch = card.size; card = card.resize((int(cw * zoom), int(ch * zoom)), Image.Resampling.BILINEAR)
                    ox, oy = (card.width - cw) // 2, (card.height - ch) // 2
                else: ox = oy = 0
                if alpha < 1: card.putalpha(card.getchannel("A").point(lambda v: int(v * alpha)))
                im.paste(card, (CARD[0] + slide - ox, CARD[1] - oy), card)
                im.paste(ticker_strip(ep.get("ticker") or [], now), (0, TICKER[1]))
                group = next((g for g in sc["groups"] if g[0][0] - 0.05 <= now < g[-1][1] + 0.25), None)
                if host:
                    b = presenter_bubble(host, levels[min(f, len(levels) - 1)], now)
                    im.paste(b, (SAFE_L - 4, CAPTION_Y), b)
                if group: caption(im, group, now, bool(host))
                footer(im, ep, k, len(timeline), bool(host))
                proc.stdin.write(im.tobytes())
        finally:
            proc.stdin.close(); rc = proc.wait()
        if rc: raise sp.CalledProcessError(rc, args)
    groups = [g for sc in timeline for g in sc["groups"]]
    subs = []
    for i, g in enumerate(groups):
        nxt = groups[i + 1][0][0] if i + 1 < len(groups) else total
        subs.append((g[0][0], min(g[-1][1] + 0.2, nxt, total), " ".join(w for _, _, w in g)))
    return dict(template=TEMPLATE + ("-anchor" if host else ""), voice_engine=",".join(sorted(engines)), synthetic_presenter=bool(host),
                presenter=host.name if host else None, loudness="-14 LUFS integrated, -1.5 dBTP", subtitles=subs, duration=total)
