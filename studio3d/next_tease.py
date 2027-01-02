"""The "Next" line (media/ROADMAP.md P30h; Bloomberg's "Coming up"; Kevin, Jan 2, 2027: "do the show"): while one story is on,
a small tag under the market wire names the story after it, so a viewer about to swipe knows what he would miss. No voice, no
added second.

Only the show's own later beats are read (spans), so it never promises a story that isn't in the video, and it says what the
next card is about, never its figure: the figure is the reason to stay. Nothing shows before the first story (the hook sells
that one itself), on the last story or on the sign-off. Pure Python and Pillow; show3d.compose draws it.

Where it sits: y 1398 to 1444, from x 64: under the ticker (it ends at 1390), over the line where the apps' own text begins
(1450, broadcast_v2), left of their buttons (x 880). Only the subscribe card uses that place, on the sign-off. The corner
countdown (P30i) has the row under the top strip, so both can be on together.

Switch: GOLDCANDLE_NEXT=off. Any trouble draws nothing; it can never stop a show.
"""
from __future__ import annotations
import functools, os, re, sys, pathlib
from PIL import Image, ImageDraw

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "media"))
import broadcast_v2 as v2  # noqa: E402

TOP, HIGH = 1398, 46       # the tag's row on screen
IN, OUT = 1.0, 0.25        # it comes in this long after a story starts (the card's own slide first) and is gone as the next one starts
LEAST = 2.0                # shorter than this on screen it can't be read: left out
SIZE, SMALLEST = 30, 26    # its letters; a text that needs smaller ones is said shorter
WORD = {"en": "NEXT", "fr": "À SUIVRE"}

# What the next card is about, by its label; {t} is the card's own title (the item). A label missing here is said by its own
# name and title. Figures never: "The whole market" for "GoldCandle 100", a question where the card's point is its figure.
WHAT = {"en": {
    "TOP GAINER": "Top gainer: {t}", "TOP FALLER": "Top faller: {t}", "BIG MONEY": "Big money: {t}", "RECORD HIGH": "Record high: {t}",
    "MARKET INDEX": "The whole market", "INDEX BOARD": "The whole market", "SECTOR INDEX": "Sector indexes",
    "FLIP OF THE DAY": "Flip of the day: {t}", "DOCKSIDE FLIP": "Flip of the day: {t}", "FLIP SCORECARD": "How the flips did",
    "TOP CRAFT": "Top craft: {t}", "COOLDOWN PICK": "Cooldown pick: {t}", "ALL RULESETS": "{t} on every ruleset",
    "HARDCORE WEEK": "Hardcore: {t}", "EUROPE": "In Europe: {t}", "NEW THIS WEEK": "New this week: {t}",
    "AFTER THE PATCH": "Prices after the patch", "GATHERED MATS": "Gathered mats", "GOLD TRADED": "Gold traded",
    "RAID MARKET": "The raid market", "RAID BILL": "The raid bill", "RAID PREP INDEX": "Raid prep prices",
    "RAID CONSUMABLES": "Raid consumables sold", "RAID SUPPLIES": "Raid supplies", "SHOPPING LIST": "The shopping list",
    "ALCHEMY MATS": "Alchemy mats", "IN-GAME EVENT": "The event calendar", "PRICE TRAIL": "The day's price trail", "MARKET ACTIVITY": "How many sell",
    "PAST JUMPS": "Did it jump before?", "PAST DROPS": "Did it drop before?", "SAME RECIPES": "Same recipes: {t}",
    "WHO'S CHEAPER": "Which side is cheaper?", "THROUGH BLACKWATER": "Through Blackwater: {t}", "YOUR GOLD": "Your gold",
}, "fr": {   # the French weekly's scenes carry the English label in key_label (media/french.py)
    "TOP GAINER": "Plus forte hausse : {t}", "TOP FALLER": "Plus forte baisse : {t}", "RECORD HIGH": "Nouveau sommet : {t}",
    "MARKET INDEX": "Le marché au complet", "INDEX BOARD": "Le marché au complet", "FLIP SCORECARD": "Le bilan des reventes",
    "TOP CRAFT": "Meilleur artisanat : {t}", "GOLD TRADED": "L'or échangé", "RAID MARKET": "Le marché du raid", "IN-GAME EVENT": "Le calendrier du jeu",
}}


def on() -> bool:
    return os.environ.get("GOLDCANDLE_NEXT", "on").strip().lower() not in ("off", "0", "false", "no")


def what(scene, kind=None, lang="en"):
    """The ways to name the next story, longest first, or () when it can't be named without a figure. A Blizzard news card is
    named by its heading alone ("Items"): its title is the change itself."""
    scene = scene or {}; label = str(scene.get("key_label") or scene.get("label") or "").strip(); title = str(scene.get("title") or "").strip()
    line = WHAT[lang].get(label)
    if line is None and lang == "en" and label.startswith("CHEAPER ON "): line = f"Cheaper on {label[11:].title()}: {{t}}"
    if line is None:
        name = (str(scene.get("label") or "") if lang == "fr" else label).capitalize()
        if name.lower() in ("", "change", "changes"): return ()
        line = name if kind == "news" or not title else name + (" : {t}" if lang == "fr" else ": {t}")
    says = [line.format(t=title)] if title or "{t}" not in line else []
    if "{t}" in line and title: says += [title]
    says = [t for t in dict.fromkeys(says) if t and "…" not in t and not re.search(r"\d", t)]
    bare = line.split(" {t}")[0].rstrip(" :") if line.endswith(": {t}") else ""
    return tuple(says or ([bare] if bare else []))   # a name with a figure in it: what kind of card it is, without the name


def spans(beats, lang="en"):
    """[(from, to, ways to say it)]: one for each story that another one follows, on the show's clock. A story lasts until the
    next one starts, Grix's call and the handover included. [] when off, or on any trouble."""
    try:
        if not on(): return []
        about = lambda b: (str((b["scene"] or {}).get("label")), str((b["scene"] or {}).get("title")))
        tell = [b for b in beats if b["role"] == "story" and b.get("scene")]; out = []
        for b, nxt in zip(tell, tell[1:]):
            says = what(nxt["scene"], nxt.get("kind"), lang); a, z = b["start"] + IN, nxt["start"]
            if about(b) == about(nxt) or not says or z - a < LEAST: continue
            if nxt.get("kind") == "news" and str(b["scene"].get("label")) == str(nxt["scene"].get("label")): continue   # "Items" after "Items" says nothing
            out.append((round(a, 3), round(z, 3), says))
        return out
    except Exception as e:  # noqa: BLE001 - a tease that fails is only left out
        print("NEXT left out:", type(e).__name__, e, flush=True); return []


@functools.lru_cache(maxsize=16)
def tag(says, lang="en") -> Image.Image:
    """The tag: NEXT on a brass tab, then the story on a slim navy plate, as the graphics kit draws the date tag. The longest
    way to say it that fits at SMALLEST or more; an item's name alone may go smaller, never off the plate."""
    kit = v2.kit(); probe = ImageDraw.Draw(Image.new("RGBA", (4, 4))); word = WORD[lang]; h = HIGH
    lab = kit.tab(word, 24, h, pad=18) if kit else None
    lw = lab.width if kit else int(probe.textlength(word, font=v2.font(24, "Black"))) + 28
    room = v2.SAFE_R - v2.SAFE_L - lw - 36
    for text in says:
        f = v2.fit(probe, text, SIZE, room, "Bold", minsize=SMALLEST)
        if probe.textlength(text, font=f) <= room: break
    else: f = v2.fit(probe, text, SMALLEST, room, "Bold")
    w = lw + int(probe.textlength(text, font=f)) + 36
    if kit:
        im = kit.plate(w, h, 4, 8, False, "navy", 244).copy(); im.alpha_composite(lab, (0, 0))
    else:
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle((0, 0, w - 1, h - 1), 9, fill=(*v2.INK, 232)); d.rounded_rectangle((0, 0, lw, h - 1), 9, fill=v2.GOLD)
        d.text((lw / 2, h / 2), word, font=v2.font(24, "Black"), fill=v2.INK, anchor="mm")
    ImageDraw.Draw(im).text((lw + 15, h / 2 + 1), text, font=f, fill=v2.WHITE, anchor="lm")
    return im


def draw(im, teases, now, lang="en") -> None:
    """The tag on the composed frame at this moment of the show, sliding in and out from the left as the kit's other tags do."""
    try:
        hit = next((t for t in teases if t[0] <= now < t[1]), None)
        if not hit: return
        a, z, says = hit; pic = tag(says, lang); kit = v2.kit(); dx, al = 0, 1.0
        if kit:
            dx, al = kit.slide(now - a, pic.width + v2.SAFE_L)
            if now > z - OUT: dx, al = kit.slide_out(z - now, pic.width + v2.SAFE_L)
            pic = kit.fade(pic, al)
        x = v2.SAFE_L + dx
        if x < 0:
            if -x >= pic.width: return
            pic = pic.crop((-x, 0, pic.width, pic.height)); x = 0
        im.paste(pic, (x, TOP), pic)
    except Exception as e:  # noqa: BLE001 - never stops a show
        teases.clear(); print("NEXT left out:", type(e).__name__, e, flush=True)
