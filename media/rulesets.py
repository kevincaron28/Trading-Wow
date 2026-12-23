"""Same item, four rulesets: one card in the daily show (Kevin, Dec 21 2026: "yes for cross rulset card").

The daily show covers the US PvP Horde house. This card adds one item's price in the Horde house of each US ruleset
(PvP, Normal, RP, RP-PvP), so players outside PvP see their own number too. It is built from the four latest/<house>.json
snapshots the collector already publishes every hour; no new data, no extra render.

What makes an item good enough to say out loud (the faction gap show's rules, media/faction_gap.py):
  * all four snapshots are recent and from the same hour;
  * the item passes the daily's own rule in every one of the four houses (1 gold or more, 10+ sold a day, 500+ gold a
    day, price near that house's own 7-day average);
  * the cheapest and dearest rulesets agree with their 7-day averages, and the spread is there in both;
  * every price is really in this snapshot: it is re-read from the hourly history, like the alerts.
"""
from faction_gap import good, _num

# (key, name on screen and in the voice, US Horde house). Houses: collector/regions.ts (pvp 113, b 114, c 120, d 124).
RULESETS = (("pvp", "PvP", 113), ("normal", "Normal", 114), ("rp", "RP", 120), ("rppvp", "RP-PvP", 124))
LABEL = "ALL RULESETS"
MAX_AGE, SAME_HOUR = 5 * 3600, 3600
MIN_SPREAD = 0.15           # smallest gap between the cheapest and dearest ruleset worth a card


def candidates(snaps, catalog_name, skip=()):
    """[(spread, item, rows)] for items that pass in every ruleset, biggest spread first. rows: key -> latest row.
    spread = how much less the cheapest ruleset asks than the dearest, the smaller of today's and the week's."""
    keys = [k for k, _, _ in RULESETS]
    items = [s.get("items", {}) for s in (snaps[k] for k in keys)]
    out = []
    for item in set(items[0]).intersection(*items[1:]):
        if str(item) in skip or not catalog_name(item): continue
        rows = {k: it[item] for k, it in zip(keys, items)}
        if not all(good(r) for r in rows.values()): continue
        lo = min(keys, key=lambda k: (rows[k][1], k)); hi = max(keys, key=lambda k: (rows[k][1], k))
        if rows[lo][5] >= rows[hi][5]: continue   # the week says the other way round: one odd hour, not a story
        spread = min(1 - rows[lo][1] / rows[hi][1], 1 - rows[lo][5] / rows[hi][5])
        if spread >= MIN_SPREAD: out.append((spread, item, rows))
    return sorted(out, key=lambda x: (-x[0], x[1]))


def scene(snaps, catalog, now, fmt, in_snapshot=None, skip=()):
    """The card's scene, or None. snaps: ruleset key -> latest/<house>.json. fmt: produce.py's name, gold, speech_gold.
    in_snapshot(key, item, row) re-reads a price from the hourly history. skip: item ids already in the episode."""
    name, gold, speech_gold = fmt["name"], fmt["gold"], fmt["speech_gold"]
    if any(k not in snaps for k, _, _ in RULESETS): return None
    stamps = [snaps[k].get("t") for k, _, _ in RULESETS]
    if not all(_num(t) and 0 <= now.timestamp() - t <= MAX_AGE for t in stamps) or max(stamps) - min(stamps) >= SAME_HOUR:
        return None
    real = in_snapshot or (lambda key, item, row: True)
    title = {k: t for k, t, _ in RULESETS}
    for spread, item, rows in candidates(snaps, lambda i: name(catalog, i), skip)[:6]:
        if not all(real(k, item, rows[k]) for k, _, _ in RULESETS): continue
        nm = name(catalog, item)
        lo = min(rows, key=lambda k: (rows[k][1], k)); hi = max(rows, key=lambda k: (rows[k][1], k))
        less = round((1 - rows[lo][1] / rows[hi][1]) * 100)
        return dict(label=LABEL, title=nm, metric=f"{less}% LESS", tone="gold", ruleset_item=item,
                    rows=[dict(key=title[k], value=rows[k][1], label=gold(rows[k][1]), best=k == lo) for k, _, _ in RULESETS],
                    strap_title=f"{nm}, on every ruleset",
                    note=f"Horde market price, same hour • {title[lo]} is cheapest",
                    # Script research idea 8: the line said "four rulesets" and named two; it now says which two it names.
                    voice=f"One item across the rulesets, Horde side. Cheapest is {title[lo]}, where {nm} costs {speech_gold(rows[lo][1])}. "
                          f"Priciest is {title[hi]}, at {speech_gold(rows[hi][1])}. That's {less} percent less on {title[lo]}.")
    return None
