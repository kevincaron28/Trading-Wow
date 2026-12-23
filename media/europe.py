"""Europe in the shows (media/ROADMAP.md F6): one EUROPE card in the daily, the biggest 24-hour move on the EU PvP Horde house.

EU prices are collected every hour (collector/publish-region.sh) but every show read the US. This card adds the EU
house that matches the daily's own (PvP, Horde: house 113 under eu/ on R2) with the busy item that moved most in 24 hours.
No EU recap exists yet (recaps are US only), so the card is built from eu/latest/113.json and checked against
eu/h64/113/<k>.json, which R2 gets every few hours (REGION_HISTORY_EVERY_H, default 3), not every hour.

What makes a move good enough to say out loud:
  * the EU snapshot is recent (5 hours at most);
  * the item sells: 1 gold or more, 10+ listed, 10+ sold a day, 500+ gold a day (the daily's movers rule);
  * the 24-hour move is 20% or more, and the price sits on the same side of the item's 7-day average by 10% or more;
  * the move has held: the history's newest hour is at most 4 hours old and within 15% of today's price, and the
    history's newest price at least 24 hours before the snapshot agrees with the snapshot's 24-hour reference within 2%.
"""
HOUSE = 113                  # EU PvP Horde: the same ruleset and side as the daily's US house
PREFIX = "eu/"
MAX_AGE, HIST_LAG = 5 * 3600, 4 * 3600
MIN_MOVE, MIN_WEEK, HELD, REF_MATCH = 0.20, 0.10, 0.15, 0.02
LABEL = "EUROPE"


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) != float("inf")


def selling(row):
    return (isinstance(row, list) and len(row) >= 7 and all(_num(x) for x in row[:7]) and row[1] >= 10000 and row[4] > 0
            and row[5] > 0 and row[2] >= 10 and row[6] >= 10 and row[6] * row[1] >= 5_000_000)


def held(row, hours, t):
    """The move is in the history too (see the module note)."""
    rows = [h for h in hours or [] if isinstance(h, list) and len(h) >= 3 and all(_num(x) for x in h[:3]) and h[2] > 0]
    if not rows: return False
    last = rows[-1]
    if not 0 <= t // 3600 - last[0] <= HIST_LAG // 3600 or abs(last[2] / row[1] - 1) > HELD: return False
    ref = [h for h in rows if h[0] <= t // 3600 - 24]   # the snapshot's own 24-hour reference hour
    return bool(ref) and abs(ref[-1][2] / row[4] - 1) <= REF_MATCH


def scene(latest, history, catalog, now, fmt, skip=()):
    """The card's scene, or None. latest: eu/latest/113.json. history(item) -> its hourly rows in that house.
    fmt: produce.py's name, gold, speech_gold, speech_pct. skip: item ids already in the episode."""
    if not isinstance(latest, dict): return None
    t = latest.get("t")
    if not _num(t) or not 0 <= now.timestamp() - t <= MAX_AGE: return None
    name, gold, speech_gold = fmt["name"], fmt["gold"], fmt["speech_gold"]
    cands = []
    for item, row in (latest.get("items") or {}).items():
        if str(item) in skip or not name(catalog, item) or not selling(row): continue
        c = row[1] / row[4] - 1; w = row[1] / row[5] - 1
        if abs(c) >= MIN_MOVE and abs(w) >= MIN_WEEK and (c > 0) == (w > 0): cands.append((abs(c), item, row, c))
    for _, item, row, c in sorted(cands, key=lambda x: (-x[0], x[1]))[:10]:
        if not held(row, history(item), int(t)): continue
        nm = name(catalog, item); pc = round(c * 100)
        verb = "more than doubled" if pc > 100 else "doubled" if pc == 100 else f"{'rose' if pc > 0 else 'fell'} {abs(pc)} percent"
        return dict(label=LABEL, title=nm, metric=f"{'+' if pc > 0 else ''}{pc}%", tone="up" if pc > 0 else "down",
                    before=row[4], after=row[1], before_label=gold(row[4]), after_label=gold(row[1]),
                    before_key="24H AGO", after_key="NOW", icon_item=item,
                    note="EU PvP • Horde market price • 24 hours", strap_title=f"{nm}, in Europe",
                    voice=f"Over in Europe, PvP Horde side: {nm} {verb} in 24 hours, to {speech_gold(row[1])}.")
    return None
