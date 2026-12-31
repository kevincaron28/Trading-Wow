"""What else a price alert can say from counted facts (media/ROADMAP.md A2 and A3; Kevin, Dec 23: "no analysis no stats").

PAST JUMPS: did this item's price jump (or drop) like this before, and how fast was half of it gone? From the item's own
daily closes, which the collector keeps for two years (h64 "d": [day, open, high, low, close, listed, lowest]).
SAME RECIPES: what it is made of, and what is made with it, when that moved the same way in the same 24 hours. From the
game's own recipes (src/data/recipes.json) and each item's hourly rows.
THIS WEEK'S JUMPS: the card before draws the item's last 7 days hour by hour, and a jump of a few hours never shows in the
daily closes. On Dec 27 Essence of Fire had jumped five times that week, plain to see on the line, and the show said "It
jumped like this once before in 40 days". When the hours of the week hold an earlier jump, they are what is said.
Counted, never explained: no cause and no forecast (media/AI_HANDOFF.md rule 1). produce.alert_episode adds the cards;
anything missing or thin leaves a card out. Switch: GOLDCANDLE_ALERT_CONTEXT=off.
"""
import datetime as dt, json, os, pathlib
from zoneinfo import ZoneInfo

RECIPES = pathlib.Path(__file__).resolve().parent.parent / "src" / "data" / "recipes.json"
WEEK = 7
ET = ZoneInfo("America/Toronto")   # the shows' own day, as on the card's line
MIN_DAYS = 14          # daily closes needed before "it jumped like this before" means anything
MAX_JUMPS = 3          # bars on the card, the newest ones
MOVED = 10             # percent in 24 hours, the same way as the alert
SOLD, LISTED, PRICE = 100, 10, 500   # a related item people really trade: a day's sales, listed now, copper each


def on():
    return os.environ.get("GOLDCANDLE_ALERT_CONTEXT", "").strip().lower() != "off"


def past_jumps(daily, hour, move):
    """{"jumps": [(day index, percent, days until half was gone)], "days": closes read} for the times the daily close sat
    `move` percent or more from the average of the seven closes before it, the same way as now. The jump going on now (half of it
    isn't gone yet) isn't a past one. None when the closes don't reach back far enough or have holes."""
    today = hour // 24
    closes = [(r[0], r[4]) for r in daily if isinstance(r, list) and len(r) >= 5 and r[0] <= today and r[4] and r[4] > 0]
    if len(closes) < MIN_DAYS or closes[-1][0] - closes[0][0] > len(closes) + 2: return None
    size, up = abs(move), move > 0
    out, k = [], WEEK
    while k < len(closes):
        base = sum(c for _, c in closes[k - WEEK:k]) / WEEK; day, close = closes[k]
        pc = (close / base - 1) * 100
        if (pc >= size) if up else (pc <= -size):
            half = base * (1 + pc / 200)
            gone = next((j for j in range(k + 1, len(closes)) if (closes[j][1] <= half if up else closes[j][1] >= half)), None)
            if gone is None: break   # still going: this is today's move
            out.append((day, pc, closes[gone][0] - day)); k = gone
        k += 1
    return dict(jumps=out, days=closes[-1][0] - closes[0][0] + 1)


def week_jumps(hourly, hour, move, average):
    """[(hour it peaked, percent at the peak, hours it lasted)] for the earlier times in the last 7 days that the price stood `move`
    percent or more past `average` (the alert's own 7-day average, the dashed line on its card), the same way. Hours in a row are
    one jump; so are two with one ordinary hour between them. The jump going on now isn't an earlier one."""
    if not average or average <= 0: return []
    rows = [(r[0], (r[2] / average - 1) * 100) for r in hourly if isinstance(r, list) and len(r) >= 3 and hour - 24 * WEEK < r[0] <= hour and r[2] and r[2] > 0]
    past = lambda pc: pc >= abs(move) if move > 0 else pc <= -abs(move)
    runs = []
    for i, (h, pc) in enumerate(rows):
        if not past(pc): continue
        end = rows[i + 1][0] if i + 1 < len(rows) else h + 1     # the first hour it was over
        if runs and h - runs[-1]["end"] <= 1: runs[-1]["end"] = end; runs[-1]["top"] = max(runs[-1]["top"], (abs(pc), h))
        else: runs.append(dict(start=h, end=end, top=(abs(pc), h)))
    return [(x["top"][1], x["top"][0] if move > 0 else -x["top"][0], x["end"] - x["start"]) for x in runs if x["end"] <= hour]


def week_scene(title, jumps, move, change):
    """The card and line for week_jumps, or None without one."""
    if not jumps: return None
    n, up = len(jumps), move > 0
    word, size = ("jumped", "jump") if up else ("dropped", "drop")
    longest = max(j[2] for j in jumps)
    span = (f"{longest} hour" + ("" if longest == 1 else "s")) if longest < 48 else f"{round(longest / 24)} days"
    voice = f"It already {word} like this {_times(n)} this week. " + (f"That {size} was over in {span}." if n == 1 else f"Each {size} was over within {span}.")
    day = lambda h: dt.datetime.fromtimestamp(h * 3600, ET).strftime("%b %-d").upper()
    sign = "+" if up else "−"
    rows = [dict(key=day(h), label=f"{sign}{abs(pc):.0f}%", value=abs(pc)) for h, pc, _ in jumps[-MAX_JUMPS:]]
    rows.append(dict(key="NOW", label=f"{sign}{abs(change):.0f}%", value=abs(change), best=True))
    return dict(label="PAST JUMPS" if up else "PAST DROPS", title=title, metric=f"{n}x this week", tone="gold", voice=voice, rows=rows,
                note=f"Hours {abs(move)}%+ {'above' if up else 'below'} the 7-day average • " + ("Over in " if n == 1 else "Each over within ") + span)


def _times(n): return {1: "once", 2: "twice"}.get(n, f"{n} times")


def jumps_scene(title, past, move, change):
    """The PAST JUMPS card and line, or None. change: the alert's own move now (percent from its 7-day average)."""
    if not past or not past["jumps"]: return None
    jumps, n, up = past["jumps"], len(past["jumps"]), move > 0
    word = "jumped" if up else "dropped"
    lo, hi = min(j[2] for j in jumps), max(j[2] for j in jumps)
    size = "the jump" if up else "the drop"
    took = lambda x: "by the next day" if x == 1 else f"in {x} days"
    # Each time gets its own count. Dec 26 the two had taken 19 days and 1 day, and the show said "gone within 19 days both
    # times": true, but it hid the only figure a seller needed. With more than two, the newest one is named beside the slowest.
    if lo == hi: gone = f"Half {size} was gone {took(hi)}" + ("" if n == 1 else " both times" if n == 2 else " every time"); span = took(hi)
    elif n == 2: gone = f"Half {size} was gone {took(jumps[0][2])} the first time, {took(jumps[1][2])} the second"; span = f"{took(jumps[0][2])}, then {took(jumps[1][2])}"
    else: gone = f"Last time, half {size} was gone {took(jumps[-1][2])}"; span = f"{took(jumps[-1][2])} last time"
    voice = f"It {word} like this {_times(n)} before in {past['days']} days. {gone}."
    show = jumps[-MAX_JUMPS:]
    day = lambda i: (dt.date(1970, 1, 1) + dt.timedelta(days=i)).strftime("%b %-d").upper()
    sign = "+" if up else "−"
    rows = [dict(key=day(d), label=f"{sign}{abs(pc):.0f}%", value=abs(pc)) for d, pc, _ in show]
    rows.append(dict(key="NOW", label=f"{sign}{abs(change):.0f}%", value=abs(change), best=True))
    return dict(label="PAST JUMPS" if up else "PAST DROPS", title=title, metric=f"{n}x before", tone="gold", voice=voice, rows=rows,
                note=f"Days {abs(move)}%+ {'above' if up else 'below'} the week before • Half gone {span}")


def neighbours(item, recipes):
    """(what the item is made of, what is made with it), item ids as text, things vendors sell left out."""
    vendor = set(recipes.get("vendor") or {}); mats, makes = [], []
    for r in recipes.get("recipes") or []:
        parts = [str(m) for m, _ in r[5]]
        if str(r[2]) == str(item): mats += parts
        if str(item) in parts: makes.append(str(r[2]))
    keep = lambda ids: [i for i in dict.fromkeys(ids) if i not in vendor and i != str(item)]
    return keep(mats), keep(makes)


def moved_with(item, up, latest, recipes, hour, history):
    """[(item id, "mat" | "makes", percent in 24 hours, price now)], the biggest moves first: neighbours on the item's recipes
    that moved MOVED percent or more the same way between the same two hours. history(item id) -> hourly rows; both hours
    must be there, so an old price is never compared."""
    out = []
    mats, makes = neighbours(item, recipes)
    rows = latest.get("items", {})
    hint = []
    for i, how in [(i, "mat") for i in mats] + [(i, "makes") for i in makes]:
        r = rows.get(i)
        if not isinstance(r, list) or len(r) < 7 or any(not isinstance(x, (int, float)) for x in (r[1], r[2], r[4], r[6])): continue
        if r[1] < PRICE or r[2] < LISTED or r[6] < SOLD or r[4] <= 0: continue
        c = (r[1] / r[4] - 1) * 100
        if abs(c) >= MOVED and (c > 0) == up: hint.append((abs(c), i, how))
    for _, i, how in sorted(hint, reverse=True)[:6]:   # each may read one more history file, so only the likeliest
        h = {x[0]: x for x in history(i) if isinstance(x, list) and len(x) >= 6}
        if hour not in h or hour - 24 not in h or h[hour][2] != rows[i][1] or not h[hour - 24][2]: continue
        c = (h[hour][2] / h[hour - 24][2] - 1) * 100
        if abs(c) >= MOVED and (c > 0) == up: out.append((i, how, c, h[hour][2]))
    return sorted(out, key=lambda x: -abs(x[2]))


def recipes_scene(title, moved, up, name, spoken_pct):
    """The SAME RECIPES card (up to three items) and its line (up to two), or None."""
    if not moved: return None
    way = "up" if up else "down"; sign = "+" if up else "−"
    lead = moved[0]
    second = next((m for m in moved[1:] if m[1] == lead[1]), None)   # the line stays on one side: its mats, or what it makes
    what = [name(m[0]) for m in (lead, second) if m]
    figure = [spoken_pct(m[2]) for m in (lead, second) if m]
    head = "What it's made of moved too" if lead[1] == "mat" else "What it goes into moved too"
    voice = f"{head}: {what[0]} is {way} {figure[0]} in the same day" + (f", and {what[1]} {figure[1]}." if second else ".")
    rows = [dict(key=name(i), label=f"{sign}{abs(c):.0f}%", value=abs(c), best=k == 0) for k, (i, how, c, _) in enumerate(moved[:3])]
    kinds = {m[1] for m in moved[:3]}
    note = (f"Goes into {title}" if kinds == {"mat"} else f"Made with {title}" if kinds == {"makes"} else f"On the same recipes as {title}") + " • Price change in 24 hours"
    # the card's title is the item its big figure is about, not the alert's own
    return dict(label="SAME RECIPES", title=what[0], metric=f"{sign}{abs(lead[2]):.0f}%", tone="up" if up else "down", voice=voice, rows=rows, note=note)


def scenes(item, title, change, move, latest, hour, daily, history, name, spoken_pct, recipes=None, average=None):
    """The extra cards of one alert, in airing order; any trouble reading one leaves it out, never the alert."""
    if not on(): return []
    out = []
    size = move if change > 0 else -move
    out.append(week_scene(title, week_jumps(history(item), hour, size, average), size, change)
               or jumps_scene(title, past_jumps(daily, hour, size), size, change))
    try:
        r = recipes if recipes is not None else json.loads(RECIPES.read_text(encoding="utf-8"))
        out.append(recipes_scene(title, moved_with(item, change > 0, latest, r, hour, history), change > 0, name, spoken_pct))
    except (OSError, ValueError, KeyError, TypeError) as e:
        print("the alert goes without its recipes card:", type(e).__name__, str(e)[:120])
    return [s for s in out if s]
