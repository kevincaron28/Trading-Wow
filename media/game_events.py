"""In-game events in the shows (Kevin, Dec 23: "we should also mention in game wow events? like winter veil etc in episodes
when they start when they end important things to do in the event or things not to miss").

Every event fact comes from the shared calendar src/data/events.json (the app's event strip reads it too), and only from
entries that carry a Blizzard source link: an event's dates from its spans, and what to do, who sells what and the dated
moments from its `highlights`, short plain facts taken from the WoW: Forever part of Blizzard's own post (Winter Veil:
https://worldofwarcraft.blizzard.com/news/24315750, re-read Dec 23). No fan site, no claim Blizzard didn't make: the post
says the holiday runs December 15 to January 2 and names no hours, so the shows say the days only ("the last day on
Blizzard's dates"), and never that something can only be had during the event, since the post doesn't say so.

Prices: the event basket (the items the post names, and what the recipes using its event-only reagents make, as
src/lib/events.ts eventBasket) and its biggest move, from our own snapshot of the daily's house (latest/113.json) checked
against the item's hourly history, as media/europe.py does. Figures only, never a cause, never advice.

Three places:
  * daily_scene: an IN-GAME EVENT card on the event's first day, on the two days before its last, and on its last day,
    with the basket's biggest 24-hour move when one holds. Optional and the first card cut when the daily runs long
    (produce.py rank), never instead of a story.
  * weekly_scene: one fuller line in the weekly Short when an event runs, starts or ends in the week the Short opens (the
    reset day and the six days after it), with its dates and one or two highlights.
  * podcast_segment: the podcast's event segment when an event runs in that week or starts within seven days: Fenwick
    reads Blizzard's dates and highlights and the thing not to miss before it ends, Zip reacts, Mags reads the basket's
    seven-day moves.

Dates are said in words ("Saturday, January second"). Every event sentence passes line_ok (show_lines' refusals for
later-expansion names, advice and money, plus no name outside show_lines.VOCAB, the event's own name and its Blizzard
highlights), every talk line show_lines.vet. GOLDCANDLE_EVENTS=off turns all three off.
"""
from __future__ import annotations
import datetime as dt, hashlib, json, os, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT / "studio3d") not in sys.path: sys.path.append(str(ROOT / "studio3d"))
CALENDAR = ROOT / "src" / "data" / "events.json"
RECIPES = ROOT / "src" / "data" / "recipes.json"
HOUSE = 113
LABEL = "IN-GAME EVENT"
BLIZZARD = re.compile(r"^https://(worldofwarcraft|news)\.blizzard\.com/")
MAX_AGE, HIST_LAG = 5 * 3600, 4 * 3600          # snapshot at most 5 h old, history's newest hour at most 4 h old
HELD, REF_MATCH = 0.15, 0.02                     # the history agrees with today's price and the 24 h reference
MIN_MOVE, MIN_PRICE, MIN_LISTED, MIN_SOLD = 0.10, 100, 5, 5   # 10%+, 1 silver+, 5+ listed, 5+ sold a day
ENDING_DAYS = (2, 3)                             # days left (the last day counts 1) on which "ends Saturday" airs
SOON_DAYS = 7                                    # the podcast talks about an event that starts within this many days


def on():
    return str(os.environ.get("GOLDCANDLE_EVENTS", "on")).strip().lower() not in ("0", "off", "no", "false")


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) != float("inf")


def calendar(path=None):
    """The calendar's events, [] when the file is missing or broken (the shows never depend on it)."""
    try: events = json.loads(pathlib.Path(path or CALENDAR).read_text(encoding="utf-8")).get("events") or []
    except (OSError, ValueError, AttributeError): return []
    return [e for e in events if isinstance(e, dict) and isinstance((e.get("name") or {}).get("en"), str)]


def sourced(x):
    return isinstance(x, dict) and bool(BLIZZARD.match(str(x.get("source") or "")))


def spans(event):
    """(first day, last day, source) for each Blizzard-sourced span."""
    out = []
    for s in event.get("spans") or []:
        if not sourced(s): continue
        try: a, b = dt.date.fromisoformat(s["start"]), dt.date.fromisoformat(s["end"])
        except (KeyError, TypeError, ValueError): continue
        if a <= b: out.append((a, b, s["source"]))
    return out


def highlights(event, day=None, kinds=None):
    """The event's Blizzard-sourced highlights that pass line_ok; a dated one only up to its day."""
    out = []
    for h in event.get("highlights") or []:
        if not (sourced(h) and isinstance(h.get("text"), str) and h["text"].strip()): continue
        if kinds and h.get("kind") not in kinds: continue
        if h.get("day") and day is not None:
            try:
                if day > dt.date.fromisoformat(h["day"]): continue
            except ValueError: continue
        if line_ok(h["text"], event, check_words=False): out.append(h)
    return out


# ---------------------------------------------------------------------------------------------- the gate
ORDINAL = ("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth "
           "fifteenth sixteenth seventeenth eighteenth nineteenth twentieth twenty-first twenty-second twenty-third "
           "twenty-fourth twenty-fifth twenty-sixth twenty-seventh twenty-eighth twenty-ninth thirtieth thirty-first").split()
MONTHS = "January February March April May June July August September October November December".split()
WEEKDAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
# The modern game's part of Blizzard's Winter Veil post (housing decor, the Greench's mount and pet, snowflake currency,
# later-expansion places): never in a WoW Forever line, even if a highlight were ever written from it by mistake.
MODERN = re.compile(r"\b(greench|grunch|snowflakes?|decor|neighbou?rhood|razorwind|founder's|dornogal|transmog|achievements?|"
                    r"mount|sweatsuit|wreath|jolli|twinklebright|maxiboom|ula'tek)\b", re.I)
ADVICE = re.compile(r"\b(worth|stock\w*|profit\w*|deal|bargain|cheap\w*|pricey|grab|hurry|last chance|only during|exclusive\w*)\b", re.I)


def _bans():
    """show_lines' own refusals for later-expansion places and people, buy/sell advice, causes, predictions and real money
    (the patterns vet() uses on every banter line), without the digit and number-word rules: an event line says dates in
    words ("January second", "December twenty-fifth")."""
    import show_lines as SL
    return [p for p in SL._BAN if not any(p.search(w) for w in ("7", "twenty", "percent", "%", "one gold"))]


def line_ok(text, event, check_words=True):
    """True when an event sentence may air: none of show_lines' refusals (advice, causes, predictions, later expansions,
    money), nothing from the modern game's part of the post, no advice words, and no capitalised name outside
    show_lines.VOCAB, month and weekday names, the event's own name and the words of its Blizzard-sourced highlights."""
    import show_lines as SL
    t = str(text or "")
    if not t.strip() or any(p.search(t) for p in _bans()) or MODERN.search(t) or ADVICE.search(t): return False
    if not check_words: return True
    ok = set(SL.VOCAB) | set(MONTHS) | set(WEEKDAYS) | set(re.findall(r"[A-Za-z][\w'&-]*", event["name"]["en"]))
    for h in highlights(event):
        ok |= set(re.findall(r"[A-Za-z][\w'&-]*", h["text"]))
    return all(n in ok or re.sub(r"'s$", "", n) in ok for n in SL.proper_names(t))


def say_date(d, weekday=True):
    """'Saturday, January second' (or 'January second')."""
    day = f"{MONTHS[d.month - 1]} {ORDINAL[d.day - 1]}"
    return f"{WEEKDAYS[d.weekday()]}, {day}" if weekday else day


def short_date(d):
    return f"{d:%b} {d.day}"


def title(event):
    return event["name"]["en"]


def the(event):
    return "the " + title(event)


def _cap(s):
    return s[:1].upper() + s[1:]


def _rot(day, slot, n):
    """Which of n lines a day uses: walked one a day from a place fixed per slot (as produce.shape), so two days in a row
    never say the same highlight when there are two or more."""
    return (day.toordinal() + int(hashlib.sha256(slot.encode()).hexdigest(), 16)) % n if n else 0


# ---------------------------------------------------------------------------------------------- the basket and its prices
def basket(event, recipes_path=None):
    """The items Blizzard's post names, then what the recipes using its event-only reagents make (src/lib/events.ts)."""
    out = [int(i) for i in event.get("items") or [] if isinstance(i, int)]
    reagents = set(event.get("reagents") or [])
    if reagents:
        try: rows = json.loads(pathlib.Path(recipes_path or RECIPES).read_text(encoding="utf-8")).get("recipes") or []
        except (OSError, ValueError, AttributeError): rows = []
        for r in rows:
            try: item, mats = r[2], r[5]
            except (IndexError, TypeError): continue
            if any(isinstance(m, list) and m and m[0] in reagents for m in mats) and item not in out: out.append(item)
    return out


def selling(row):
    return (isinstance(row, list) and len(row) >= 7 and all(_num(x) for x in row[:7]) and row[1] >= MIN_PRICE
            and row[2] >= MIN_LISTED and row[6] >= MIN_SOLD)


def _hours(hours):
    return [h for h in hours or [] if isinstance(h, list) and len(h) >= 3 and all(_num(x) for x in h[:3]) and h[2] > 0]


def _now_held(row, rows, t):
    """The history's newest hour is recent and agrees with today's price."""
    if not rows: return False
    last = rows[-1]
    return 0 <= t // 3600 - last[0] <= HIST_LAG // 3600 and abs(last[2] / row[1] - 1) <= HELD


def movers(latest, history, catalog, items, now, name, hours_back=24, skip=()):
    """[(|change|, item, before, after, change)] for the basket's items that sell and whose move of MIN_MOVE or more holds
    in the history, biggest first. 24 hours: the snapshot's own reference (row[4]) checked against the history; longer: the
    history's price at least `hours_back` hours before the snapshot (and no more than 12 hours earlier than that)."""
    if not isinstance(latest, dict): return []
    t = latest.get("t")
    if not _num(t) or not 0 <= now.timestamp() - t <= MAX_AGE: return []
    t = int(t); rows = latest.get("items") or {}; out = []
    for item in items:
        row = rows.get(str(item))
        if str(item) in skip or not name(catalog, str(item)) or not selling(row): continue
        try: hrs = _hours(history(item))
        except (OSError, ValueError, KeyError, TypeError): continue
        if not _now_held(row, hrs, t): continue
        ref = [h for h in hrs if h[0] <= t // 3600 - hours_back]
        if not ref: continue
        if hours_back == 24:
            if not row[4] > 0 or abs(ref[-1][2] / row[4] - 1) > REF_MATCH: continue
            before = row[4]
        else:
            if t // 3600 - hours_back - ref[-1][0] > 12: continue
            before = ref[-1][2]
        c = row[1] / before - 1
        if abs(c) >= MIN_MOVE: out.append((abs(c), str(item), before, row[1], c))
    return sorted(out, key=lambda x: (-x[0], x[1]))


def move_words(nm, c, after, speech_gold, span):
    pc = round(c * 100)
    verb = "more than doubled" if pc > 100 else "doubled" if pc == 100 else f"{'rose' if pc > 0 else 'fell'} {abs(pc)} percent"
    return f"{nm} {verb} {span}, to {speech_gold(after)}"


# ---------------------------------------------------------------------------------------------- where an event stands
def moment(event, day):
    """(kind, first day, last day, days left) for the daily: 'first' on the first day, 'ending' on the two days before the
    last, 'last' on the last day; None on the other days. Days left counts the last day as 1 (src/lib/events.ts)."""
    for a, b, _ in spans(event):
        if not a <= day <= b: continue
        left = (b - day).days + 1
        if day == b: return ("last", a, b, left)
        if day == a: return ("first", a, b, left)
        if left in ENDING_DAYS: return ("ending", a, b, left)
    return None


def week_moment(event, start):
    """(kind, first day, last day) for the week that opens on `start` (the reset day and the six days after): 'starts',
    'ends', 'both' (starts and ends in it) or 'runs' (on all week); None when the event isn't on in that week."""
    end = start + dt.timedelta(days=6)
    for a, b, _ in spans(event):
        if b < start or a > end: continue
        s_in, e_in = start <= a <= end and a > start, start <= b <= end
        return ("both" if s_in and e_in else "starts" if s_in else "ends" if e_in else "runs", a, b)
    return None


def soon(event, start, days=SOON_DAYS):
    """(first day, last day) of a span that starts after `start` and within `days` days of it, else None."""
    for a, b, _ in spans(event):
        if start < a <= start + dt.timedelta(days=days): return (a, b)
    return None


# ---------------------------------------------------------------------------------------------- 1. the daily card
def daily_scene(day, now, latest, history, catalog, fmt, events=None, skip=()):
    """The daily's IN-GAME EVENT scene, or None. day: the daily's own day (its key); latest: latest/113.json, or a function
    that reads it (read only on an event's day); history(item) -> its hourly rows; fmt: produce.py's name, gold,
    speech_gold; skip: item ids already in the episode."""
    if not on(): return None
    for event in calendar() if events is None else events:
        m = moment(event, day)
        if not m: continue
        kind, a, b, left = m
        hl = highlights(event, day, ("do",)) or highlights(event, day)
        pick = hl[_rot(day, event["id"], len(hl))] if hl else None
        if kind == "first":
            lead = f"{_cap(the(event))} starts today in WoW Forever, and runs to {say_date(b)}, by Blizzard's dates."
            metric, strap = "STARTS TODAY", f"{title(event)} starts today"
        elif kind == "ending":
            lead = f"{['Two', 'Three'][left - 2]} days left of {the(event)}: it ends {say_date(b)}, by Blizzard's dates."
            metric, strap = f"{left} DAYS LEFT", f"{title(event)} ends {b:%A}"
        else:
            lead = f"Today, {say_date(b, False)}, is the last day of {the(event)} on Blizzard's dates."
            metric, strap = "LAST DAY", f"Last day of {title(event)}"
        if not line_ok(lead, event): continue
        voice = lead + (" " + pick["text"] if pick else "")
        note = f"Blizzard's dates: {short_date(a)} to {short_date(b)}" + (f" • {pick['short']}" if pick and pick.get("short") else "")
        sc = dict(label=LABEL, title=title(event), metric=metric, tone="gold", strap_title=strap, event=event["id"],
                  event_source=next(s for x, y, s in spans(event) if x == a and y == b), note=note, voice=voice)
        try:
            snap = latest() if callable(latest) else latest
            mv = movers(snap, history, catalog, basket(event), now, fmt["name"], 24, skip)
        except Exception as e:  # noqa: BLE001 - a price read that fails says no figure; the card stays
            print("no event basket move:", type(e).__name__, e); mv = []
        if mv:
            _, item, before, after, c = mv[0]; nm = fmt["name"](catalog, item)
            sc["voice"] += f" In its basket, {move_words(nm, c, after, fmt['speech_gold'], 'in 24 hours')}."
            sc.update(before=before, after=after, before_label=fmt["gold"](before), after_label=fmt["gold"](after),
                      before_key=f"{nm.upper()} 24H AGO", after_key=f"{nm.upper()} NOW", basket_item=int(item),
                      note=f"Blizzard's dates: {short_date(a)} to {short_date(b)} • {nm} {'+' if c > 0 else '−'}{abs(round(c * 100))}% in 24h")
        return sc
    return None


# ---------------------------------------------------------------------------------------------- 2. the weekly line
def weekly_scene(start, events=None):
    """The weekly Short's IN-GAME EVENT scene for the week that opens on `start` (the reset day), or None."""
    if not on(): return None
    for event in calendar() if events is None else events:
        m = week_moment(event, start)
        if not m: continue
        kind, a, b = m
        when = {"starts": f"starts {say_date(a)}, and runs to {say_date(b)}",
                "both": f"runs this week, from {say_date(a)} to {say_date(b)}",
                "ends": f"ends this week, on {say_date(b)}",
                "runs": f"runs all week, to {say_date(b)}"}[kind]
        lead = f"On the in-game calendar: {the(event)} {when}, by Blizzard's dates."
        if not line_ok(lead, event): continue
        # One thing to do, and a dated moment when the week has one (Dec 25's presents in the week of Dec 22).
        do = highlights(event, start, ("do",)) or highlights(event, start, ("vendor",))
        dated = [h for h in highlights(event, max(start, a), ("date",)) if dt.date.fromisoformat(h["day"]) <= min(b, start + dt.timedelta(days=6))]
        said = ([do[_rot(start, "week-do", len(do))]] if do else []) + dated[:1]
        voice = " ".join([lead] + [h["text"] for h in said[:2]])
        metric = {"starts": f"FROM {a:%a}", "both": f"{a:%a}–{b:%a}", "ends": f"ENDS {b:%a}", "runs": "ALL WEEK"}[kind].upper()
        return dict(label=LABEL, title=title(event), metric=metric, tone="gold", event=event["id"],
                    strap_title=f"{title(event)} this week", voice=voice,
                    note=f"Blizzard's dates: {short_date(a)} to {short_date(b)}" + (f" • {said[0]['short']}" if said and said[0].get("short") else ""))
    return None


# ---------------------------------------------------------------------------------------------- 3. the podcast segment
# Talk with no figures, names or claims (show_lines.vet passes every one; test_game_events.py checks), the same for any event.
TO_EVENT = ["Fenwick, what's on the in-game calendar?", "Now the in-game calendar. Fenwick?",
            "Fenwick, what's going on in the game itself?"]
ZIP_EVENT = ["Ooh, I love event weeks!", "The whole wall is twinkling, boss!", "Event time on the floor, boss!",
             "Ribbons on every crate, boss!"]
TO_BASKET = ["Mags, how did the event goods trade?", "Mags, what moved in the event basket?",
             "And the event goods on the auction house, Mags?"]


def podcast_segment(start, now, latest, history, catalog, fmt, pick, events=None):
    """The podcast's event segment for the week that opens on `start`, or None. latest: latest/113.json or a function that
    reads it; pick(slot, lines) -> a line (podcast.pick with the episode's key and used set). Figures only from the
    snapshot and its history (seven-day moves), event facts only from the calendar's Blizzard-sourced entries."""
    if not on(): return None
    for event in calendar() if events is None else events:
        m = week_moment(event, start)
        later = None if m else soon(event, start)
        if not (m or later): continue
        if m: kind, a, b = m
        else: (a, b), kind = later, "soon"
        if kind in ("runs", "ends") and a <= start:
            dates = f"{_cap(the(event))} is on in WoW Forever. Blizzard's dates run from {say_date(a)} to {say_date(b)}."
        else:
            dates = f"{_cap(the(event))} starts {say_date(a)} in WoW Forever, and runs to {say_date(b)}, by Blizzard's dates."
        if kind in ("ends", "both"): dates += " So it ends this week."
        if not line_ok(dates, event): continue
        lines = [dict(who="grix", text=pick("to-event", TO_EVENT), fact=False), dict(who="fenwick", text=dates, fact=True)]
        # Not to miss: a dated moment still ahead before it ends, else one thing to do, said with its last day.
        ahead = [h for h in highlights(event, max(start, a), ("date",)) if dt.date.fromisoformat(h["day"]) <= b]
        do = highlights(event, start, ("do",))
        miss_h = ahead[0] if ahead else do[_rot(start, "miss", len(do))] if do else None
        miss = None if not miss_h else (f"Not to miss: {miss_h['text']}" if ahead else
                                        f"Before it ends on {say_date(b)}: {miss_h['text']}")
        others = [h for h in highlights(event, start) if h is not miss_h and h["text"] != (miss_h or {}).get("text")
                  and h.get("kind") != "date"]
        if others:
            lines.append(dict(who="fenwick", text="From Blizzard's post: " + " ".join(h["text"] for h in others[:3]), fact=True))
        if miss and line_ok(miss, event): lines.append(dict(who="fenwick", text=miss, fact=True))
        lines.append(dict(who="zip", text=pick("zip-event", ZIP_EVENT), fact=False))
        try:
            snap = latest() if callable(latest) else latest
            mv = movers(snap, history, catalog, basket(event), now, fmt["name"], 7 * 24)
        except Exception as e:  # noqa: BLE001 - a price read that fails says no figure; the segment stays
            print("no event basket moves:", type(e).__name__, e); mv = []
        ups = [x for x in mv if x[4] > 0][:1]; downs = [x for x in mv if x[4] < 0][:1]
        moves = [move_words(fmt["name"](catalog, x[1]), x[4], x[3], fmt["speech_gold"], "over seven days") + "." for x in ups + downs]
        if moves:
            lines += [dict(who="grix", text=pick("to-basket", TO_BASKET), fact=False),
                      dict(who="mags", text=f"In the {title(event)} basket: " + " ".join(moves), fact=True)]
        return dict(name="event calendar", sting="turn", event=event["id"], source=next(s for x, y, s in spans(event) if x == a and y == b),
                    basket=bool(moves), lines=lines)
    return None
