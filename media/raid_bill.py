"""Raid prep opens on tonight's bill in gold (media/ROADMAP.md P30g, after Fox Business's board of plain numbers): one of each
item on tonight's shopping list, added up, against the same three on the last raid night. It takes the place of the raid prep
index's points, which say nothing about a raider's purse. The list card right after it is the bill's detail.

Tonight's price is the list's own. The last raid night's is the middle of that evening's real hours (7 PM to 11 PM Toronto, at
least MIN_HOURS of them, for every item on the list). Without them the show keeps its index. GOLDCANDLE_RAID_BILL=off.
"""
from __future__ import annotations
import datetime as dt, os

import live_day
import market_chart

EVENING, MIN_HOURS = (19, 23), 3
MORE_THAN = 3.0      # times cheaper or dearer than the last raid night: not a bill to compare (a young item, a broken hour)


def on():
    return os.environ.get("GOLDCANDLE_RAID_BILL", "on").strip().lower() not in ("0", "off", "no", "false")


def last_night(key):
    """The raid day before this one (Tuesday's is Friday, Friday's is Tuesday)."""
    day = dt.date.fromisoformat(key)
    return next(d for d in (day - dt.timedelta(days=i) for i in range(1, 8)) if d.weekday() in live_day.DAYS["raid"])


def price_then(hours, day):
    """An item's middle price that raid evening, from its real hours, or None with too few of them."""
    first, last = (int(live_day._at(day.isoformat(), (h, 0)).timestamp()) // 3600 for h in EVENING)
    vals = [v for h, v in market_chart.series(hours, last * 3600) if h >= first]
    return round(market_chart.middle(vals)) if len(vals) >= MIN_HOURS else None


def attach(ep, hours_of, pct, tone, show, short, say, step=0):
    """Puts the bill in the index's place. hours_of(item) -> its hourly rows. Returns whether it did."""
    if not on() or not ep or ep.get("kind") != "raid": return False
    sc = ep["scenes"]; board = next((s for s in sc if s.get("label") == "SHOPPING LIST" and s.get("rows")), None)
    if not board or sc[0].get("label") != "RAID PREP INDEX" or not all(r.get("item") for r in board["rows"]): return False
    day = last_night(ep["key"]); then = [price_then(hours_of(r["item"]), day) for r in board["rows"]]
    if not all(then): return False
    a, b = round(sum(r["value"] for r in board["rows"])), sum(then); c = (a / b - 1) * 100
    if not 1 / MORE_THAN <= a / b <= MORE_THAN: return False
    night = day.strftime("%A"); over = ep.get("raid_on"); flat = abs(c) < 1; way = "more" if a > b else "less"
    lead = sc[0]["voice"].split(". ")[0].rstrip(".") + "."      # "Raid prep report.", the show's own opening words
    told = f"about the same as on {night}" if flat else f"{say(abs(a - b))} {way} than on {night}"
    voice = [f"One of each on tonight's list costs {say(a)}, {told}.", f"Tonight's list, one of each: {say(a)}, {told}."][step % 2]
    sc[0] = dict(label="RAID BILL", title="The raid bill" if over else "Tonight's raid bill", metric=short(a), tone="gold" if flat else tone(c),
                 before=b, after=a, before_label=show(b), after_label=show(a), before_key=f"{night.upper()}'S RAID", after_key="THIS RAID" if over else "TONIGHT",
                 change=round(c, 1), told=told, night=night, voice=f"{lead} {voice}", note=f"One of each on the list • {pct(c)} since {night}'s raid night")
    for r, old in zip(board["rows"], then):
        move = (r["value"] / old - 1) * 100
        r["tone"] = tone(move) if abs(move) >= 1 else None
    board.update(note=f"One of each {pct(c)} since {night} • busiest first", tone="gold" if flat else tone(c))
    return True
