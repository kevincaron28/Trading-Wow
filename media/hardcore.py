"""Hardcore from day one (media/ROADMAP.md F1): a HARDCORE WEEK card in the daily during Hardcore's launch week.

Blizzard opens Hardcore in WoW Forever on February 4, 2027 at 3 PM PST (23:00 UTC) as its own ruleset. Its market starts
from nothing, so for its first week the daily show adds one card: the Hardcore item that moved most since the doors
opened, from its first hour on the auction house to now. The collector starts on its houses by itself the hour Blizzard
lists them (collector/regions.ts hardcoreHouses); until then, or if Blizzard gives Hardcore no auction house of its own,
there is no card and the show is as before.

What makes a price good enough to say out loud (the daily's movers rule, with a market that is only days old):
  * the Hardcore house's snapshot is recent (5 hours at most);
  * the item sells: 1 gold or more, 10+ listed, 10+ sold in the last 24 hours, 500+ gold traded a day;
  * its opening price is its first hour in the history, within the first 6 hours after the doors opened, with 5+ listed;
  * today's price is really in this snapshot: the latest row matches the last hour of the history;
  * the move is 25% or more either way. The biggest move leads; up and down count the same.
"""
import datetime as dt

OPENS = dt.datetime(2027, 2, 4, 23, tzinfo=dt.timezone.utc)   # 3 PM PST (Blizzard, WoW Forever Hardcore)
DAYS = 7                     # the launch week: day 1 to day 7
OPEN_WINDOW = 6 * 3600       # the opening price must come from this long after the doors opened
MAX_AGE = 5 * 3600
MIN_MOVE = 25                # percent
LABEL = "HARDCORE WEEK"
SIDES = ("horde", "alliance", "blackwater")   # the daily reads the Horde side, so the Horde house comes first
WORDS = ("one", "two", "three", "four", "five", "six", "seven")


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) != float("inf")


def day(now):
    """Day 1 to 7 of the launch week at `now`, or None outside it."""
    secs = (now - OPENS).total_seconds()
    if secs < 0: return None
    n = int(secs // 86400) + 1
    return n if n <= DAYS else None


def house(meta):
    """(house id, faction) of the US Hardcore house the card reads, from meta.json, or None while there is none."""
    hc = [h for h in (meta or {}).get("houses") or [] if isinstance(h, dict) and h.get("realm") == "hc" and isinstance(h.get("id"), int)]
    for side in SIDES:
        for h in hc:
            if h.get("faction") == side: return h["id"], side
    return None


def selling(row):
    return (isinstance(row, list) and len(row) >= 7 and all(_num(x) for x in row[:7]) and row[1] >= 10000
            and row[2] >= 10 and row[6] >= 10 and row[6] * row[1] >= 5_000_000)


def opening(hours):
    """The first hourly market price after the doors opened, if it came within OPEN_WINDOW with 5+ listed."""
    start = int(OPENS.timestamp()) // 3600
    for h in hours or []:
        if not (isinstance(h, list) and len(h) >= 4 and all(_num(x) for x in h[:4])): continue
        if h[0] < start: continue
        if h[0] > start + OPEN_WINDOW // 3600: return None
        return h[2] if h[2] > 0 and h[3] >= 5 else None
    return None


def scene(latest, history, catalog, now, fmt, skip=()):
    """The card's scene, or None. latest: latest/<hc house>.json. history(item) -> the item's hourly rows ("h") in that
    house. fmt: produce.py's name, gold, speech_gold. skip: item ids already in the episode."""
    n = day(now)
    if not n or not isinstance(latest, dict): return None
    t = latest.get("t")
    if not _num(t) or not 0 <= now.timestamp() - t <= MAX_AGE: return None
    name, gold, speech_gold = fmt["name"], fmt["gold"], fmt["speech_gold"]
    picks = []
    for item, row in (latest.get("items") or {}).items():
        if str(item) in skip or not name(catalog, item) or not selling(row): continue
        picks.append((row[1] * row[6], item, row))
    best = None
    for _, item, row in sorted(picks, key=lambda x: (-x[0], x[1]))[:200]:   # the busiest items only
        hours = history(item)
        last = hours[-1] if hours else None
        if not (isinstance(last, list) and len(last) >= 3 and last[0] == int(t) // 3600 and last[2] == row[1]): continue
        first = opening(hours)
        if not first: continue
        change = round((row[1] / first - 1) * 100, 1)
        if abs(change) < MIN_MOVE: continue
        if best is None or abs(change) > abs(best[0]) or (abs(change) == abs(best[0]) and str(item) < str(best[1])):
            best = (change, item, first, row[1])
    if not best: return None
    change, item, first, now_price = best
    nm = name(catalog, item)
    if change >= 100: move = "more than doubled" if change > 100 else "doubled"
    elif change > 0: move = f"is up {round(change)} percent"
    elif change < -50: move = f"lost more than half its price, down {round(-change)} percent"
    else: move = f"is down {round(-change)} percent"
    return dict(label=LABEL, title=nm, metric=f"{'+' if change > 0 else ''}{round(change)}%", tone="up" if change > 0 else "down",
                before=first, after=now_price, before_label=gold(first), after_label=gold(now_price),
                before_key="OPENING HOUR", after_key="NOW", icon_item=item, hardcore_day=n,
                note=f"US Hardcore market price • first hour vs now", strap_title=f"{nm}, Hardcore day {n}",
                voice=f"Hardcore, day {WORDS[n - 1]}. {nm} opened at {speech_gold(first)}. "
                      f"Now it's {speech_gold(now_price)}. It {move} since the doors opened.")
