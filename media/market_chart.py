"""Price line of an episode's item card (Kevin, Dec 21: "the candle charts are not the best representation i think even
though we want to have the premium trader feel"; candles before that, Dec 19, PR 206).

The points are the item's real hourly market prices over the story's own period (the h64 history rows [hour, min, market,
listed, auctions, sold, high], the same rows the GoldCandle app reads): 24 hours for a daily, raid or faction-gap story, 7
days for a weekly recap and for an alert (whose figure is against the 7-day average). Each point is one hour's market
price as the collector stored it. Nothing is estimated: an hour without a snapshot has no point, and a gap of more than 3
hours breaks the line (line_chart.py draws straight segments between real points and nothing else).

A recap speaks the middle price of the period's last 7 hours (collector/weekly.ts smoothAt), an alert the last hour's. A
story gets the line only when these same hourly rows give exactly the spoken price (rule 1): either the last hour is that
price, or (recaps) the middle of the last 7 hours is, and the chart then marks those 7 hours. The tag on the scale says
the price the way the voice says it (produce.py speech_gold), so the figure seen is the figure heard. The faint dashed
line is the story's own start figure (an alert's: the 7-day average)."""
from __future__ import annotations
import math, os, re

HOURS = {"daily": 24, "raid": 24, "gap": 24, "weekly": 168, "alert": 168}   # the period the line covers
MIN_POINTS = {"daily": 12, "raid": 12, "gap": 12, "weekly": 48, "alert": 48}
SMOOTH = 7                                                                  # hours in a recap's middle price
START_NAME = {"weekly": "START OF WEEK", "alert": "7-DAY AVERAGE"}
# Since Dec 25 the daily and raid prep show the 24 hours up to that moment (media/live_day.py): their line starts at 5 PM the day
# before and ends at 5 PM, so "start of day" and "end of day price" were both untrue (Dec 27).
DAY_START, DAY_END = "24 HOURS AGO", "LATEST PRICE"


def number(x): return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def series(hours, end):
    """[[hour, market price]] of an item's hourly rows up to the story's cutoff, oldest first, one per hour."""
    out = {}
    for r in hours or []:
        if isinstance(r, (list, tuple)) and len(r) >= 3 and number(r[0]) and number(r[2]) and r[2] > 0 and r[0] * 3600 <= end: out[int(r[0])] = r[2]
    return [[h, out[h]] for h in sorted(out)]


def middle(vals):
    v = sorted(vals); n = len(v)
    return (v[(n - 1) // 2] + v[n // 2]) / 2 if n else None


def attach(scene, kind, hours, end):
    """Adds the price line to a price scene when the hourly rows back its spoken price; returns whether it did."""
    if kind not in HOURS or not number(scene.get("after")): return False
    H = end // 3600; first = H - HOURS[kind]; pts = series(hours, end); spoken = scene["after"]
    rows = [p for p in pts if p[0] >= first]
    if len(rows) < MIN_POINTS[kind] or rows[-1][0] < H - 2: return False        # too young, or no price near the end
    recent = [v for h, v in pts if H - SMOOTH < h <= H]
    if abs(rows[-1][1] - spoken) <= spoken * .001: end_hours = None
    elif kind in ("daily", "weekly", "raid") and len(recent) >= 3 and abs(middle(recent) - spoken) <= spoken * .001:
        end_hours = [max(first, H - SMOOTH + 1), H]
    else: return False
    c = dict(kind=kind, end=end, span=[first, H], rows=rows, spoken=spoken)
    if end_hours: c.update(end_hours=end_hours, end_name="END OF WEEK PRICE" if kind == "weekly" else DAY_END)
    if number(scene.get("before")) and scene["before"] > 0: c.update(start=scene["before"], start_name=START_NAME.get(kind, DAY_START))
    scene["price_line"] = c
    scene.pop("candles", None)
    return True


BEYOND = .005     # a real hour this much past the spoken price means the period's high or low was somewhere else (it was
                  # .02: on Dec 27 Fel Crystal at 17g 74s was "its daily low" an hour after 17g 40s, a dip the line shows)
TOLD = .10        # and past this much, the line says where it was
EXTREME = re.compile(r" (?:That is its (?:daily|weekly) (high|low)|C'est son plus (haut|bas) de la semaine)\.")


def beyond(scene):
    """{"high": x, "low": y}: the dearest and the cheapest real hour of the period on the card's line, or None without one.
    (A daily's card that draws the week, add_week below, still answers for its own 24 hours: c["day"].)"""
    c = (scene or {}).get("price_line")
    if not c or not c.get("rows"): return None
    first = c["day"] if c.get("day") else c["span"][0] if c.get("span") else c["rows"][0][0]
    vals = [v for h, v in c["rows"] if h >= first]
    return dict(high=max(vals), low=min(vals)) if vals else None


def is_extreme(scene, way):
    """Whether the spoken price really is the period's `way` ("high" or "low"), by the hours on the card's own line. A recap's
    price is the middle of 7 hours and its sparkline is made of such middles, so a one or two hour peak never showed there
    (Dec 26: Flask of Petrification, "11 gold, that is its daily high", under a line that had touched 25). True without a line."""
    peak = beyond(scene); now = scene.get("after")
    if peak is None or not number(now): return True
    return peak["high"] <= now * (1 + BEYOND) if way == "high" else peak["low"] >= now * (1 - BEYOND)


def true_extreme(scene, kind, say_gold):
    """Checks the scene's "That is its daily high." against the line on its card. When the line went clearly past the spoken
    price the sentence goes, and what the line shows is said instead ("It touched 15 gold, 4 silver in those 24 hours.")."""
    m = EXTREME.search(str(scene.get("voice", "")))
    if not m: return False
    way = "high" if m.group(1) == "high" or m.group(2) == "haut" else "low"
    if is_extreme(scene, way): return False
    peak = beyond(scene)[way]; far = abs(peak / scene["after"] - 1) >= TOLD; told = ""
    if far and m.group(1): told = f" It {'touched' if way == 'high' else 'dipped to'} {say_gold(peak)} {'during the week' if kind == 'weekly' else 'in those 24 hours'}."
    scene["voice"] = scene["voice"].replace(m.group(0), told)
    return True


# The week behind a daily's jump (Jan 1, ROADMAP P30a, Kevin: "Build both"). On Dec 31 the day's "biggest gainer" was a bag up
# 55 percent, to 17 gold, that had averaged 16g 60s all week: true, and a wrong picture. A daily's mover draws the whole
# week now, its last 24 hours in the card's colour, with the week's usual price as the dashed line (the 7-day average, the
# same "usual price" a price alert and the app say), and Grix says how the price sits against it. Real hours only; a young item keeps its day. GOLDCANDLE_WEEK_LINE=off.
WEEK, WEEK_MIN = 168, 120      # hours shown, and the fewest real ones among them
USUAL = .08                    # this close to the usual price is "about its usual price"


def week_on():
    return os.environ.get("GOLDCANDLE_WEEK_LINE", "on").strip().lower() not in ("0", "off", "no", "false")


def add_week(scene, hours, end, say_gold, show_gold, step=0, say=True):
    """Widens a daily mover's line (attach came first) to seven days and says its usual price. Returns whether it did.
    say: only the day's lead says it, so the show gets no longer; the other mover's card shows it."""
    c = scene.get("price_line")
    if not week_on() or not c or c["kind"] != "daily" or scene.get("label") not in ("TOP GAINER", "TOP FALLER", "BIG MONEY"): return False
    H = end // 3600; rows = [p for p in series(hours, end) if p[0] >= H - WEEK]
    if len(rows) < WEEK_MIN or rows[0][0] > H - WEEK + 12: return False
    week = [v for h, v in rows if h > H - WEEK]; usual = round(sum(week) / len(week)); now = scene["after"]; off = now / usual - 1; up = scene.get("tone") == "up"
    how = "usual" if abs(off) <= USUAL else "over" if off > 0 else "under"
    if how == "usual": said = [f"That's about its usual price this week, {say_gold(usual)}.", f"Close to its usual {say_gold(usual)} this week."]
    elif (how == "over") == up: said = [f"Its usual price this week is {say_gold(usual)}.", f"This week it usually sells for {say_gold(usual)}."]
    else: said = [f"That's still {how} its usual {say_gold(usual)} this week.", f"Still {how} its usual {say_gold(usual)} this week."]
    c.update(kind="week", day=c["span"][0], span=[H - WEEK, H], rows=rows, start=usual, start_name="USUAL THIS WEEK")
    scene["voice"] = TOUCHED.sub("", scene["voice"]) + (" " + said[step % len(said)] if say else "")
    scene["note"] = f"Usual price this week {show_gold(usual)} • " + re.sub(r"^Estimated sales/day: ([\d,]+)$", r"\1 sold/day", str(scene.get("note", "")))
    scene["week"] = dict(usual=usual, how=how)
    return True


TOUCHED = re.compile(r" It (?:touched|dipped to) [^.]+ in those 24 hours\.")   # the line shows it; the usual price says more


def spoken_price(copper):
    """A price the way the voice says it (produce.py speech_gold), in the card's short style: '7g 78s', '268g', '45s 12c'."""
    c = round(copper)
    if c < 10000:
        s, c = divmod(c, 100)
        return " ".join(v for v in (f"{s}s" if s else "", f"{c}c" if c else "") if v) or "0c"
    if c >= 1_000_000: return f"{round(c / 10000):,}g"
    g, s = divmod(round(c / 100), 100)
    return f"{g}g {s}s" if s else f"{g}g"


def from_candles(c):
    """An older plan (Dec 19 to 21) kept candles: its line is their closes, each one a real hour's price."""
    size = c.get("size", 1); rows = [[r[0] + size - 1, r[4]] for r in c.get("rows", [])]
    name = c.get("level_name") or ""
    out = dict(kind=c["kind"], end=c.get("end", 0), span=[rows[0][0], rows[-1][0]], rows=rows, spoken=c["level"] if name.startswith("END") else rows[-1][1])
    if name.startswith("END"): out.update(end_hours=[rows[-1][0] - SMOOTH + 1, rows[-1][0]], end_name=name)
    if name == "7-DAY AVERAGE": out.update(start=c["level"], start_name=name)
    return out


def chart(scene):
    """The scene's line, from a new plan or an older one with candles; None without either."""
    if scene.get("price_line"): return scene["price_line"]
    if scene.get("candles") and scene["candles"].get("rows"):
        c = from_candles(scene["candles"])
        if "start" not in c and number(scene.get("before")) and scene["before"] > 0: c.update(start=scene["before"], start_name=START_NAME.get(c["kind"], DAY_START))
        return c
    return None


def draw(im, box, c, reveal, font, pulse=0.0, change=None):
    """The line onto an RGBA card (line_chart.py); returns the boxes the voice can light."""
    import line_chart
    return line_chart.draw(im, box, dict(kind=c["kind"], rows=c["rows"], span=c.get("span"), start=c.get("start"), start_name=c.get("start_name"),
                                         end=c["spoken"], end_text=spoken_price(c["spoken"]), end_hours=c.get("end_hours"), end_name=c.get("end_name"),
                                         day=c.get("day"), tone=c.get("day") and change and ("down" if str(change)[:1] in "−-" else "up"),
                                         change=None if c.get("day") else change), reveal, font, pulse)
