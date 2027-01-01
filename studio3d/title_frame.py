"""The title frame: the first second of every GoldCandle Live Short (Kevin, Dec 21: "Build the title frame").

YouTube didn't take a custom cover for a Short on Dec 20 (set_thumbnail.py got 403); since the channel was verified it
does (Dec 22: "Thumbnail set"), and since Dec 23 the cover it gets is this frame (show3d.py saves it as title-frame.jpg,
media/thumbnail.py sends it), so YouTube matches TikTok and Instagram, which pick their cover at 0.5 s. So the video opens on a full-screen title card, held still
for TITLE_SECONDS, then cuts straight to Grix saying the hook figure. Frame 0 is the title card (no fade from black).

What it says (rule 1 of media/AI_HANDOFF.md: every figure copied, nothing rounded or added):
  the show's name (media/shows.py), the story (the hook card's item or post, show_script.hook), the hook card's own
  figure, huge (the same string the strap shows a second later), the hook card's own span ("in a day", "vs its 7-day
  average", "on Alliance") and the day the numbers are from (show3d.header_date).

Layout (1080x1920): every word inside x 64..880 (YouTube's buttons sit on the right) and y 230..1390 (the bottom 530 px
are under the Short's title and channel name). Sizes are picked to still read on a phone feed tile about 360 px wide
(the smallest text, the date, is 42 px here, 14 px there).

Background, first one found:
  1. media/title-art/<the show's card>  Kevin's title-card art. Any of the names in ART_NAMES (any case, spaces, dashes or
     underscores, .png .jpg .jpeg .webp), or any file whose name holds the show's name ("GoldCandle Gold News card v2.png").
     Best at 1080x1920 (9:16); any other size is scaled to fill and cut from the middle (ChatGPT's 1024x1536 loses
     about 12% on each side). Keep the art's own lettering out of y 230..1390 x 64..880, or set LETTERED below.
  2. the card of the show that shares its desk (SHARE: Week in Gold uses Gold News's, Faction Gap uses Price Alert's).
  3. media/thumb-art/<look>.jpg (the painted Grix portrait the thumbnail uses), moved down so the words sit above him.
  4. a navy and gold gradient with the GoldCandle candle.

  python studio3d/title_frame.py --episode plan/episode.json --out title-frame-daily.png
"""
from __future__ import annotations
import pathlib, re, sys

from PIL import Image, ImageDraw, ImageFilter

HERE = pathlib.Path(__file__).resolve().parent
MEDIA = HERE.parent / "media"
sys.path.insert(0, str(MEDIA))
import broadcast_v2 as v2, shows  # noqa: E402

TITLE_SECONDS = 1.0           # the hold; counts inside show_script.SHORT_MAX (show3d.plan plans the rest in what is left)
W, H = v2.W, v2.H
SAFE = (64, 230, 880, 1390)   # x0, y0, x1, y1: where words may go
ART_DIR = MEDIA / "title-art"
THUMB_DIR = MEDIA / "thumb-art"
EXTS = (".png", ".jpg", ".jpeg", ".webp")
# File names tried for each show's card, before the looser "name holds the show's name" match. A PC session can copy
# Kevin's cards in under any of these names, or under their own names if those say the show ("Gold News title card.png").
ART_NAMES = {
    "daily": ["daily", "gold-news", "goldnews", "gold-news-title", "daily-gold-news"],
    "weekly": ["weekly", "week-in-gold", "weekingold", "weekly-week-in-gold"],
    "raid": ["raid", "raid-prep", "raidprep"],
    "alert": ["alert", "price-alert", "pricealert", "breaking"],
    "news": ["news", "blizzard-news", "blizzardnews", "blizzard"],
    "gap": ["gap", "faction-gap", "factiongap", "faction"],
}
# Four cards, six shows: a show without its own card takes the card of the show on the same desk (show_script.DESK:
# Grix has the daily and the weekly, Zip the alerts and the faction gap). Set an entry to None to stop sharing (do that
# if the cards carry their show's name in their own lettering).
SHARE = {"weekly": "daily", "daily": "weekly", "gap": "alert", "alert": "gap"}
LETTERED = set()              # shows whose card already says the show's name in its art: the frame doesn't draw it again


def _key(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def own_art(kind, art_dir=ART_DIR):
    """Kevin's card for this show, or None."""
    d = pathlib.Path(art_dir)
    if not d.is_dir(): return None
    files = sorted(p for p in d.iterdir() if p.suffix.lower() in EXTS and p.is_file())
    wanted = [_key(n) for n in ART_NAMES.get(kind, [kind])]
    for w in wanted:                       # exact names first, in the order above
        for p in files:
            if _key(p.stem) == w: return p
    show = _key(shows.name(kind))          # then any name that holds the show's name
    for p in files:
        if show and show in _key(p.stem): return p
    return None


def pick_art(kind, look, art_dir=ART_DIR, thumb_dir=THUMB_DIR):
    """(path or None, source): source is "title-art", "shared:<kind>", "thumb-art" or "gradient"."""
    p = own_art(kind, art_dir)
    if p: return p, "title-art"
    other = SHARE.get(kind)
    p = own_art(other, art_dir) if other else None
    if p: return p, f"shared:{other}"
    for name in (look, f"{kind}-up", kind):
        p = pathlib.Path(thumb_dir) / f"{name}.jpg"
        if name and p.is_file(): return p, "thumb-art"
    return None, "gradient"


def facts(show, date):
    """What the frame says, from the planned show (show_script.build): its host show and its hook beat (beats[0])."""
    b = next((b for b in show["beats"][:2] if b.get("role") != "callback"), {})   # (Grix's track record comes before it)
    if b.get("role") != "hook": raise ValueError("the show's first beat is not the hook")
    s = b["scene"] or {}; kind = show.get("host") or b["kind"]
    title = str(s.get("title", "")).rstrip("….").strip(); strap = str(s.get("strap_title") or title).strip()
    story, span = (title, strap[len(title) + 2:]) if title and strap.startswith(title + ", ") else (strap, "")
    span = s.get("span") or span   # "in a day, sales tripled" (media/reason.py), when the strap only has room for the second half
    way = "down" if s.get("tone") == "down" else "up"
    look = {"raid": "raid", "news": "news", "gap": "daily-up"}.get(kind, f"{kind}-{way}")
    french = show.get("lang") == "fr"   # the French weekly (media/french.py): its own show name and the French ruleset names
    import french as FR
    pills = [] if show.get("player_news") else realm(show.get("house", ""))   # our auction house, not the guild's side
    if french: pills = [(FR.RULESETS.get(l, l), c) for l, c in pills]
    return dict(kind=kind, show=(FR.SHOW_NAME if french else shows.name(shows.kind_of(dict(show, kind=kind)))).upper(), story=story, span=span.upper(), big=str(s.get("metric", "")).strip(),
                tone=s.get("tone", "gold"), date=f"WOW FOREVER  •  {date}" if date else "WOW FOREVER", look=look,
                realm=pills)


# ---------------------------------------------------------------- ruleset and faction (Kevin, Dec 22: "add the ruleset and
# faction to the thumbnails"). From the show's own house line ("US • PVP HORDE"; the faction gap's "US • PVP • HORDE,
# ALLIANCE, BLACKWATER"), so the cover says exactly which auction house the numbers are from. GOLDCANDLE_COVER_REALM=off
# leaves it out.
RULESETS = {"PVP": "PvP", "RP-PVP": "RP-PvP", "RPPVP": "RP-PvP", "RP": "RP", "NORMAL": "Normal", "PVE": "Normal",
            "HARDCORE": "Hardcore", "HC": "Hardcore"}
FACTIONS = {"HORDE": ("Horde", (150, 22, 28)), "ALLIANCE": ("Alliance", (28, 72, 168))}


def realm(house):
    """[(label, fill)] pills for the cover: the ruleset, then each faction, in the house line's order. [] if unknown."""
    import os
    if os.environ.get("GOLDCANDLE_COVER_REALM", "on").strip().lower() in ("0", "off", "false", "no"):
        return []
    words = [w for w in re.split(r"[\s•,/]+", str(house).upper()) if w]
    out = []
    for w in words:
        if w in RULESETS and not any(l == RULESETS[w] for l, _ in out): out.append((RULESETS[w], v2.GOLD))
    for w in words:
        if w in FACTIONS and FACTIONS[w][0] not in [l for l, _ in out]: out.append(FACTIONS[w])
    return out


def _pills(d, pills, x, y, font):
    """Draw the realm pills left to right from (x, y); returns their box."""
    pad_x, pad_y, gap = 26, 12, 16; x1 = x; top = y
    for label, fill in pills:
        b = d.textbbox((0, 0), label, font=font); w, h = b[2] - b[0], b[3] - b[1]
        dark = fill == v2.GOLD
        d.rounded_rectangle((x1, top, x1 + w + 2 * pad_x, top + h + 2 * pad_y), 14, fill=fill,
                            outline=(10, 6, 3), width=3)
        d.text((x1 + pad_x - b[0], top + pad_y - b[1]), label, font=font, fill=v2.INK if dark else v2.WHITE)
        x1 += w + 2 * pad_x + gap
    return (x, top, x1 - gap, top + h + 2 * pad_y)


# ---------------------------------------------------------------- drawing
def _cover(path):
    im = Image.open(path).convert("RGB"); k = max(W / im.width, H / im.height)
    im = im.resize((max(W, round(im.width * k)), max(H, round(im.height * k))), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2
    return im.crop((x, y, x + W, y + H))


def _ramp(top, bottom, a0, a1):
    """A full-frame alpha mask going from a0 at y=top to a1 at y=bottom (held outside)."""
    m = Image.new("L", (1, H)); span = max(1, bottom - top)
    m.putdata([int(a0 + (a1 - a0) * min(1.0, max(0.0, (y - top) / span))) for y in range(H)])
    return m.resize((W, H))


def background(f, art_dir=ART_DIR, thumb_dir=THUMB_DIR):
    """(picture, source, text_bottom): text_bottom is the lowest y the words may reach on this picture."""
    path, source = pick_art(f["kind"], f["look"], art_dir, thumb_dir)
    if source == "title-art" or source.startswith("shared:"):
        # Kevin's ChatGPT cards (Dec 21) have Grix in the middle of the picture, right where the words go, so the first
        # look covered his face. The card moves down 480 px: his face sits under the words, the wall above him fades
        # into the warm dark, and the desk and coins drop below the frame (that bottom zone stays free of text anyway).
        art = _cover(path); drop = 480
        base = Image.new("RGB", (W, H), (14, 10, 6))
        shade = Image.new("L", (1, H)); shade.putdata([int(255 * y / H) for y in range(H)])
        base = Image.composite(Image.new("RGB", (W, H), (6, 4, 3)), base, shade.resize((W, H)))
        layer = Image.new("RGB", (W, H)); layer.paste(art, (0, drop))
        base = Image.composite(layer, base, _ramp(drop, drop + 360, 0, 255))
        base = Image.composite(Image.new("RGB", (W, H), (6, 5, 4)), base, _ramp(drop + 260, 1140, 130, 0))   # calm the wall behind the words
        return base, source, 1100
    base = Image.new("RGB", (W, H), (10, 14, 24))
    shade = Image.new("L", (1, H)); shade.putdata([int(255 * y / H) for y in range(H)])
    base = Image.composite(Image.new("RGB", (W, H), (4, 6, 10)), base, shade.resize((W, H)))
    if source == "thumb-art":
        # Grix's portrait moved down 430 px: his head sits under the words (hair at about 1170), the desk below the frame
        art = Image.open(path).convert("RGB").resize((W, H), Image.LANCZOS); drop = 430
        layer = Image.new("RGB", (W, H)); layer.paste(art, (0, drop))
        base = Image.composite(layer, base, _ramp(drop, drop + 420, 0, 255))   # the ceiling fades into the navy
        base = Image.composite(Image.new("RGB", (W, H), (6, 5, 4)), base, _ramp(drop + 300, 1160, 140, 0))   # calm the set behind the words
        return base, source, 1120
    glow = Image.new("L", (W, H), 0); ImageDraw.Draw(glow).ellipse((W // 2 - 420, 1180, W // 2 + 420, 1900), fill=120)
    base = Image.composite(Image.new("RGB", (W, H), v2.GOLD), base, glow.filter(ImageFilter.GaussianBlur(160)).point(lambda a: a // 3))
    d = ImageDraw.Draw(base); v2.logo(d, W // 2 - 120, 1330, 5.0)
    return base, source, SAFE[3]


def _lines(d, text, font, width):
    out, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if cur and d.textlength(t, font=font) > width: out.append(cur); cur = w
        else: cur = t
    return out + [cur] if cur else out


def _block(d, f, sizes, width, lettered):
    """Rows (text, font, colour, stroke, gap after) for one set of sizes."""
    show, story, big, span, date = sizes
    rows = [("GOLDCANDLE", v2.font(44, "Black"), v2.GOLD, 5, 26, "brand")]
    if not lettered: rows.append((f["show"], v2.fit(d, f["show"], show, width, "Black", 72), v2.GOLD, 9, 30, "show"))
    sf = v2.font(story, "Black")
    lines = _lines(d, f["story"], sf, width)
    # Dec 23 (Kevin: "make sure we see full item names"): "Major Rejuvenation Potion" took three lines and ended in "…" on the
    # title card. A name gets a smaller size (down to 70%) before it is ever cut; only a longer post title still ends in "…".
    size = story
    while len(lines) > 2 and size > story * 0.7:
        size -= 4; sf = v2.font(size, "Black"); lines = _lines(d, f["story"], sf, width)
    if len(lines) > 2:   # two lines at most; a longer post title ends in "…" (words only, never a figure cut short)
        last = " ".join(lines[1:])
        while last and d.textlength(last + "…", font=sf) > width: last = last[:last.rfind(" ")] if " " in last else last[:-1]
        lines = [lines[0], last.rstrip(" ,:;-") + "…"]
    for line in lines: rows.append((line, sf, v2.WHITE, 7, 16, "story"))
    if f["span"]: rows.append((f["span"], v2.fit(d, f["span"], span, width, "Bold", 30), v2.GOLD, 5, 14, "span"))
    col = v2.GREEN if f["big"].startswith("+") else v2.RED if f["big"][:1] in ("−", "-") else v2.TONE.get(f["tone"], v2.GOLD)
    rows.append((f["big"], v2.fit(d, f["big"], big, width, "Black", 90), col, 11, 26, "big"))
    if f.get("realm"):   # the ruleset and faction pills; the text here only sizes the row (with the pills' padding in the gap)
        rows.append(("   ".join(l for l, _ in f["realm"]), v2.font(max(30, int(date * 1.35)), "Black"), v2.WHITE, 0, 60, "realm"))
    rows.append((f["date"], v2.fit(d, f["date"], date, width, "SemiBold", 30), v2.WHITE, 4, 0, "date"))
    return rows


def _height(d, rows):
    return sum((d.textbbox((0, 0), t, font=fo)[3] - d.textbbox((0, 0), t, font=fo)[1]) + gap for t, fo, *_x, gap, _k in rows)


def draw(f, art_dir=ART_DIR, thumb_dir=THUMB_DIR):
    """The title frame, 1080x1920 RGB, and a little report of where everything went (for tests and the sheet)."""
    im, source, bottom = background(f, art_dir, thumb_dir)
    x0, y0, x1, _ = SAFE; width = x1 - x0
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    lettered = f["kind"] in LETTERED and source == "title-art"
    # biggest sizes first; shrink the story, then everything, until the block fits above `bottom`
    for k in range(17):          # down to 60% of the biggest sizes
        s = 1 - 0.025 * k
        rows = _block(d, f, (int(150 * s), int(104 * s), int(300 * s), int(54 * s), 42), width, lettered)
        if y0 + 8 + _height(d, rows) <= bottom: break
    # room left over opens up the block: more air after the show's name, before the figure and before the date
    spare = max(0, bottom - (y0 + 8 + _height(d, rows)))
    before_big = next((i - 1 for i, r in enumerate(rows) if r[5] == "big"), None)
    extra = {i: min(90, int(spare * share)) for i, share in ((1, .3), (before_big, .3), (len(rows) - 2, .2)) if i is not None and i >= 0}
    y = y0 + 8 + min(120, max(0, spare - sum(extra.values())) // 2); placed = []
    for text, fo, col, stroke, gap, kind in rows:
        box = d.textbbox((0, 0), text, font=fo)
        if kind == "story" and placed and placed[-1][0] == "show":   # a thin gold rule between the show and the story
            d.rectangle((x0, y - 16, x0 + 200, y - 8), fill=v2.GOLD)
        if kind == "realm":
            y += 12; box = _pills(d, f["realm"], x0, y, fo); box = (0, 0, box[2] - x0, box[3] - y)
            placed.append((kind, (x0, y, x0 + box[2], y + box[3]), text, fo.size)); y += box[3] + 28 + extra.get(len(placed) - 1, 0)
            continue
        d.text((x0 - box[0], y - box[1]), text, font=fo, fill=col, stroke_width=stroke, stroke_fill=(10, 6, 3))
        placed.append((kind, (x0, y, x0 + box[2] - box[0], y + box[3] - box[1]), text, fo.size))
        y += box[3] - box[1] + gap + extra.get(len(placed) - 1, 0)
    a = layer.getchannel("A").filter(ImageFilter.GaussianBlur(14)).point(lambda q: int(q * .75))
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0)); shadow.putalpha(a)
    out = Image.alpha_composite(Image.alpha_composite(im.convert("RGBA"), shadow), layer).convert("RGB")
    return out, dict(source=source, rows=placed, bottom=bottom)


def sheet(frames, labels, out):
    """All the frames side by side at a third of their size, with a row at phone feed size (360 px wide) under them."""
    from PIL import ImageDraw as D
    big = [fr.resize((360, 640), Image.LANCZOS) for fr in frames]
    small = [fr.resize((180, 320), Image.LANCZOS) for fr in frames]
    pad = 20; cols = len(frames)
    im = Image.new("RGB", (pad + cols * (360 + pad), 60 + 640 + 60 + 320 + 60), v2.INK); d = D.Draw(im)
    for i, (b, s, lab) in enumerate(zip(big, small, labels)):
        x = pad + i * (360 + pad)
        d.text((x, 16), lab, font=v2.font(24, "Bold"), fill=v2.GOLD); im.paste(b, (x, 60)); im.paste(s, (x, 60 + 640 + 50))
    d.text((pad, 60 + 640 + 10), "Phone feed size (tile about 180 px wide on a grid, 360 px full width):", font=v2.font(22, "SemiBold"), fill=v2.MUTED)
    im.save(out); return out


if __name__ == "__main__":
    import argparse, json
    sys.path.insert(0, str(HERE))
    import show3d, show_script as S
    p = argparse.ArgumentParser(); p.add_argument("--episode", type=pathlib.Path, required=True); p.add_argument("--out", type=pathlib.Path, required=True)
    a = p.parse_args(); ep = json.loads(a.episode.read_text(encoding="utf-8"))
    im, rep = show3d.title_card(S.build({ep["kind"]: ep}))
    im.save(a.out); print("TITLE FRAME", a.out, rep["source"], [r[2] for r in rep["rows"]])
