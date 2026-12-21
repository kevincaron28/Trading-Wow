"""The weekly faction gap episode (Kevin, Dec 19 2026): one US ruleset, its three auction houses side by side.

Zip stands at the wall and answers two questions: what is cheaper on the other side, and what is worth moving through
Blackwater, the neutral house. Built from the three latest/<house>.json snapshots the collector already publishes.

What makes a price good enough to say out loud:
  * all three snapshots are recent and from the same hour;
  * the item passes the daily's own rule in each faction house (1 gold or more, 10+ sold a day, 500+ gold a day);
  * each price is near that house's own 7-day average, and the gap is there in the 7-day averages too. One odd listing
    can't make a story (Dec 19: Scale of Onyxia read 4g on Alliance and 29g on Horde, with a 13% gap over the week);
  * the item is really in this snapshot: its price is re-read from the hourly history, like the alerts.
Blackwater profit is always after its 15% cut, and the card says the deposit isn't in it.
"""
HOUSES = {"pvp": dict(name="PvP", alliance=110, horde=113, blackwater=116)}
CUT = 0.15                  # Blackwater's auction house cut (src/data/help.ts)
MAX_AGE, SAME_HOUR = 5 * 3600, 3600
MIN_GAP, MIN_OTHER = 0.10, 0.05   # smallest gap worth leading with; smallest "the other way" story
SIDE = {"alliance": "Alliance", "horde": "Horde"}
WEEKDAY = 6                 # Sunday (UTC): the only day without a weekly, or a raid show, to render


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) != float("inf")


def _steady(row):
    return abs(row[1] / row[5] - 1) <= 0.35


def good(row):
    """The daily's movers rule (produce.valid_movers) on a latest row, plus a price near its own week."""
    return (isinstance(row, list) and len(row) >= 7 and all(_num(x) for x in row[:7]) and min(row[1], row[5]) >= 10000
            and row[2] >= 10 and row[6] >= 10 and row[6] * row[1] >= 5_000_000 and _steady(row))


def good_blackwater(row):
    """Blackwater is a smaller house: fewer sales are enough, but it must sell every hour or so."""
    return (isinstance(row, list) and len(row) >= 7 and all(_num(x) for x in row[:7]) and min(row[1], row[5]) >= 10000
            and row[2] >= 10 and row[6] >= 20 and _steady(row))


def gaps(a, h):
    """[(gap, item, cheaper side, cheap row, dear row)], biggest first. gap = how much less the cheaper side asks, the
    smaller of today's and the week's."""
    out = []
    for item, ra in a.items():
        rh = h.get(item)
        if not (good(ra) and good(rh)) or ra[1] == rh[1]: continue
        side, lo, hi = ("alliance", ra, rh) if ra[1] < rh[1] else ("horde", rh, ra)
        out.append((min(1 - lo[1] / hi[1], 1 - lo[5] / hi[5]), item, side, lo, hi))
    return sorted(out, key=lambda x: (-x[0], x[1]))


def moves(a, h, b):
    """[(return, item, side, faction row, Blackwater row)]: bought on the cheaper faction, sold at Blackwater after the
    cut. return = the smaller of today's and the week's profit per gold spent."""
    out = []
    for item, rb in b.items():
        if not good_blackwater(rb): continue
        sides = [(r[1], s, r) for s, r in (("alliance", a.get(item)), ("horde", h.get(item))) if good(r)]
        if not sides: continue
        _, side, r = min(sides, key=lambda x: x[:2])
        back = min(rb[1] * (1 - CUT) / r[1], rb[5] * (1 - CUT) / r[5]) - 1
        if back > 0.05: out.append((back, item, side, r, rb))
    return sorted(out, key=lambda x: (-x[0], x[1]))


def episode(snaps, catalog, key, now, base, fmt, ruleset="pvp", in_snapshot=None):
    """snaps: side -> latest/<house>.json. fmt: produce.py's name, gold, short_gold and speech_gold.
    in_snapshot(side, item, row) re-reads a price from the hourly history. None when there's no verified story."""
    name, gold, short_gold, speech_gold = fmt["name"], fmt["gold"], fmt["short_gold"], fmt["speech_gold"]
    stamps = [snaps[s].get("t") for s in ("alliance", "horde", "blackwater")]
    if not all(_num(t) and 0 <= now.timestamp() - t <= MAX_AGE for t in stamps) or max(stamps) - min(stamps) >= SAME_HOUR:
        return None
    a, h, b = ({i: r for i, r in snaps[s].get("items", {}).items() if name(catalog, i)} for s in ("alliance", "horde", "blackwater"))
    real = in_snapshot or (lambda side, item, row: True)
    other = {"alliance": "horde", "horde": "alliance"}
    every = gaps(a, h); used = set()

    def first(rows, least, sides, keep=lambda r: True):
        for r in [x for x in rows if x[0] >= least and x[1] not in used and keep(x)][:6]:
            if all(real(s, r[1], row) for s, row in zip(sides(r), r[3:5])):
                used.add(r[1]); return r
        return None

    pair = lambda r: (r[2], other[r[2]])
    lead = first(every, MIN_GAP, pair)
    if not lead: return None
    back = first(every, MIN_OTHER, pair, lambda r: r[2] != lead[2])
    ep = base("gap", key, min(stamps))

    def gap_scene(r, opener):
        _, item, side, lo, hi = r; nm = name(catalog, item); far = other[side]
        less = round((1 - lo[1] / hi[1]) * 100)
        return dict(label=f"CHEAPER ON {side.upper()}", title=nm, metric=f"{less}% LESS", tone="gold", strap_title=f"{nm}, on {SIDE[side]}", icon_item=item,
                    before=lo[1], after=hi[1], before_label=gold(lo[1]), after_label=gold(hi[1]), before_key=side.upper(), after_key=far.upper(),
                    note=f"Estimated sales a day: {lo[6]:,.0f} {SIDE[side]}, {hi[6]:,.0f} {SIDE[far]}",
                    voice=f"{opener}{nm}: {speech_gold(lo[1])} on {SIDE[side]}, {speech_gold(hi[1])} on {SIDE[far]}. That's {less} percent less on {SIDE[side]}.")

    ep["scenes"].append(gap_scene(lead, ""))
    if back: ep["scenes"].append(gap_scene(back, "And the other way. "))
    sold = 0
    for opener in ("Now Blackwater, the neutral house. ", "Also at Blackwater. "):
        r = first(moves(a, h, b), 0.10, lambda r: (r[2], "blackwater"))
        if not r: break
        _, item, side, row, rb = r; nm = name(catalog, item)
        net = round(rb[1] * (1 - CUT)); left = net - row[1]; sold += 1
        left = round(left / 100) * 100   # to the silver, so the voice and the card say the same
        cut = "After the 15 percent cut, that leaves" if sold == 1 else "After the cut, that leaves"
        ep["scenes"].append(dict(label="THROUGH BLACKWATER", title=nm, metric=f"+{short_gold(left)}", tone="up", icon_item=item,
            before=row[1], after=net, before_label=gold(row[1]), after_label=gold(net),
            before_key=f"{side.upper()} PRICE", after_key="BLACKWATER, AFTER 15% CUT",
            note=f"Sells at {gold(rb[1])} • about {rb[6]:,.0f} a day • deposit not included",
            voice=f"{opener}{nm}: {speech_gold(row[1])} on {SIDE[side]}, {speech_gold(rb[1])} at Blackwater. {cut} {speech_gold(left)} each, if it sells."))
    na = sum(1 for r in every if r[2] == "alliance"); nh = len(every) - na
    ep["scenes"].append(dict(label="WHO'S CHEAPER", title="Items selling well on both sides", metric=f"{na} vs {nh}", tone="gold",
        before=na, after=nh, before_label=f"{na} items", after_label=f"{nh} items", before_key="CHEAPER ON ALLIANCE", after_key="CHEAPER ON HORDE",
        note="1g or more, sold every day in both houses",
        voice=f"Out of {na + nh} items that sell well on both sides, {na} are cheaper on Alliance and {nh} on Horde."))
    rows = [r for r in every if r[1] not in used and r[0] >= MIN_OTHER][:8]
    ep["ticker"] = [(f"{name(catalog, i).upper()} {round((1 - lo[1] / hi[1]) * 100)}% LESS ON {side.upper()}", "gold") for _, i, side, lo, hi in rows]
    return ep
