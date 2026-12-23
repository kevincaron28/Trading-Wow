"""New on the auction house (media/ROADMAP.md F5): a NEW THIS WEEK card in the daily.

WoW Forever keeps adding items (over 600 recipes at launch, and a spring 2027 update with new dungeons and raids). The
collector writes new/<house>.json every hour (collector/store.ts newRow): the items first seen on that house in the last
7 days that were listed in the last day, with their first hour and first market price. The daily adds the busiest of
them on its own house (US PvP Horde, 113): first price, today's price and sales.

What makes it good enough to say out loud:
  * both files are recent (5 hours at most) and from the same snapshot;
  * the item sells today by the daily's movers rule (1 gold or more, 10+ listed, 10+ sold a day, 500+ gold a day);
  * today's price is really in this snapshot: the latest row matches the last hour of the item's history;
  * its first sighting is within the last 7 days and has a price.
"""
import datetime as dt
from zoneinfo import ZoneInfo

HOUSE = 113
MAX_AGE, WEEK = 5 * 3600, 7 * 86400
LABEL = "NEW THIS WEEK"
ET = ZoneInfo("America/Toronto")


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) != float("inf")


def selling(row):
    return (isinstance(row, list) and len(row) >= 7 and all(_num(x) for x in row[:7]) and row[1] >= 10000
            and row[2] >= 10 and row[6] >= 10 and row[6] * row[1] >= 5_000_000)


def when(hour, now):
    """'today', 'yesterday' or 'on Monday' (Toronto time) for an hour index."""
    first = dt.datetime.fromtimestamp(hour * 3600, dt.timezone.utc).astimezone(ET).date(); today = now.astimezone(ET).date()
    days = (today - first).days
    return "today" if days == 0 else "yesterday" if days == 1 else f"on {first.strftime('%A')}"


def scene(new, latest, history, catalog, now, fmt, skip=()):
    """The card's scene, or None. new: new/113.json; latest: latest/113.json; history(item) -> its hourly rows.
    fmt: produce.py's name, gold, speech_gold. skip: item ids already in the episode."""
    if not (isinstance(new, dict) and isinstance(latest, dict)): return None
    t = latest.get("t")
    if not _num(t) or new.get("t") != t or not 0 <= now.timestamp() - t <= MAX_AGE: return None
    name, gold, speech_gold = fmt["name"], fmt["gold"], fmt["speech_gold"]
    rows = latest.get("items") or {}; picks = []
    for item, first in (new.get("items") or {}).items():
        row = rows.get(item)
        if str(item) in skip or not name(catalog, item) or not selling(row): continue
        if not (isinstance(first, list) and len(first) >= 2 and _num(first[0]) and _num(first[1]) and first[1] > 0): continue
        if not 0 <= t - first[0] * 3600 <= WEEK: continue
        picks.append((row[1] * row[6], item, row, first))
    for _, item, row, first in sorted(picks, key=lambda x: (-x[0], x[1]))[:10]:
        hours = history(item); last = hours[-1] if hours else None
        if not (isinstance(last, list) and len(last) >= 3 and last[0] == int(t) // 3600 and last[2] == row[1]): continue
        nm = name(catalog, item); pc = round((row[1] / first[1] - 1) * 100)
        sold = int(round(row[6]))
        return dict(label=LABEL, title=nm, metric=gold(row[1]), tone="up" if pc > 0 else "down" if pc < 0 else "gold",
                    before=first[1], after=row[1], before_label=gold(first[1]), after_label=gold(row[1]),
                    before_key="FIRST SEEN", after_key="NOW", icon_item=item,
                    note=f"First seen on this auction house in the last 7 days • {sold:,} sold in 24h", strap_title=f"{nm}, new on the auction house",
                    voice=f"New on the auction house this week: {nm}. It first listed {when(first[0], now)} at {speech_gold(first[1])}. "
                          f"Now it's {speech_gold(row[1])}, with {sold:,} sold in the last day.")
    return None
