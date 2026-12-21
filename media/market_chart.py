"""Trading-terminal price chart for an episode's item card (Kevin, Dec 19: charts "more like tradingview" and like the app's).

Same candles as the GoldCandle app (src/lib/candles.ts): each hour opens at the hour before's price and closes at its own;
the wick is that hour's real range of listings, clipped to half and one and a half times the price. Nothing is estimated: an
hour without a snapshot has no candle. A recap speaks the middle price of the period's last 7 hours (collector/weekly.ts), an
alert the last hour's. The chart marks that spoken price with a gold line, and a story gets no candles unless these same
hourly rows give exactly that price (rule 1).
MA 20 is the plain average of the last 20 closes; it stays in the data (as does the quantity listed) but the video chart draws
neither since Dec 21 (roadmap item 34): on a phone a card shows the candles, the dates and the spoken price on the scale."""
from __future__ import annotations
import math

HOURS = {"daily": (1, 30), "raid": (1, 30), "weekly": (4, 45), "alert": (4, 45), "gap": (1, 30)}   # hours per candle, candles shown
MA = 20
BG, GRID, AXIS, MUTE = (15, 18, 24), (33, 40, 54), (164, 172, 188), (139, 146, 161)                 # the app's dark theme, axis text lighter for phones
UP, DOWN, MA_COL = (47, 191, 113), (239, 95, 87), (111, 182, 255)
AXIS_W = 142                                                                                         # the price scale: room for a 30 px tag
TEXT = 28                                                                                            # smallest chart text (about 10 px on a phone)


def number(x): return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def candles(hours, end, size=1):
    """[[start hour, open, high, low, close, listed]] from an item's hourly rows [hour, min, market, listed, auctions, sold, high]."""
    out, cur, prev = [], None, None
    for r in sorted((r for r in hours if len(r) >= 4 and all(number(x) for x in r[:4]) and r[2] > 0 and r[0] * 3600 <= end), key=lambda r: r[0]):
        h, low, price, listed = r[:4]; top = r[6] if len(r) > 6 and number(r[6]) else price
        lo = min(price, max(low, round(price * .5))); hi = max(price, min(top, round(price * 1.5)))
        # Larger candles end at the story's own cutoff, so the last one is never half empty.
        start = h if size == 1 else end // 3600 - ((end // 3600 - h) // size) * size - size + 1
        if cur is None or cur[0] != start:
            if cur: out.append(cur); prev = cur[4]
            o = prev if prev is not None else price
            cur = [start, o, max(o, hi), min(o, lo), price, [listed]]
        else:
            cur[2] = max(cur[2], hi); cur[3] = min(cur[3], lo); cur[4] = price; cur[5].append(listed)
    if cur: out.append(cur)
    return [c[:5] + [round(sum(c[5]) / len(c[5]))] for c in out]


def attach(scene, kind, hours, end):
    """Adds the candles to a price scene when they back its spoken price; returns whether it did."""
    if kind not in HOURS or not number(scene.get("after")): return False
    size, shown = HOURS[kind]; cs = candles(hours, end, size); spoken = scene["after"]; H = end // 3600
    if len(cs) < 12 or cs[-1][0] + size <= H - 2: return False   # too young, or no price near the end
    recent = sorted(r[2] for r in hours if len(r) >= 4 and H - 7 < r[0] <= H)
    middle = (recent[(len(recent) - 1) // 2] + recent[len(recent) // 2]) / 2 if recent else 0
    if abs(cs[-1][4] - spoken) <= spoken * .001: how = None
    elif kind in ("daily", "weekly", "raid") and len(recent) >= 3 and abs(middle - spoken) <= spoken * .001: how = f"END OF {'WEEK' if kind == 'weekly' else 'DAY'} PRICE"
    else: return False
    closes = [c[4] for c in cs]
    ma = [sum(closes[i - MA + 1:i + 1]) / MA if i >= MA - 1 else None for i in range(len(closes))]
    scene["candles"] = dict(kind=kind, size=size, end=end, rows=cs[-shown:], ma=[m and round(m) for m in ma[-shown:]])
    if how: scene["candles"].update(level=spoken, level_name=how)
    elif kind == "alert" and number(scene.get("before")): scene["candles"].update(level=scene["before"], level_name="7-DAY AVERAGE")
    return True


def price(copper):
    g = copper / 10000
    if g >= 1000: return f"{g:,.0f}g"
    if g >= 20: return f"{g:.0f}g"
    whole, silver = divmod(int(copper // 100), 100)   # silver is cut, not rounded, like the prices on the card
    return (f"{whole}g {silver}s" if silver else f"{whole}g") if whole else f"{silver}s"


def fit(d, text, size, maxw, font):
    """A Black face at `size`, down to TEXT, that fits maxw."""
    while size > TEXT and d.textlength(text, font=font(size, "Black")) > maxw: size -= 1
    return font(size, "Black")


def steps(lo, hi, want=5):
    """Round price lines, the way a trading chart places them."""
    raw = (hi - lo) / want; mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    k = math.ceil(lo / step); out = []
    while k * step <= hi: out.append(k * step); k += 1
    return out


def layout(c, box):
    """Where everything goes: the plot, the price scale on the right, the listed bars and the time scale."""
    x0, y0, x1, y1 = box; rows = c["rows"]; axis = AXIS_W; foot = 46
    lo = min(r[3] for r in rows); hi = max(r[2] for r in rows)
    if c.get("level"): lo, hi = min(lo, c["level"]), max(hi, c["level"])
    pad = (hi - lo) * .07 or hi * .02; lo -= pad; hi += pad
    plot = (x0, y0, x1 - axis, y1 - foot); vh = 0; bottom = plot[3] - 8
    first, last = rows[0][0], rows[-1][0]; n = (last - first) // c["size"] + 1; w = (plot[2] - plot[0]) / n
    return dict(plot=plot, bottom=bottom, vh=vh, w=w, lo=lo, hi=hi, n=n, axis=axis,
                x=lambda h: plot[0] + ((h - first) / c["size"] + .5) * w,
                y=lambda p: plot[1] + (hi - p) / (hi - lo) * (bottom - plot[1]))


def clear_spot(d, text, f, y, x0, x1, top, bottom, marks):
    """Where a line's name reads best: at the left or right end of the line, above or below it, wherever the chart's own
    marks ((x, top y, bottom y): a point, or a candle from wick to wick) stay furthest from the words. Returns the text's
    top-left corner."""
    tw = d.textlength(text, font=f); best = None
    for x in (x0 + 8, x1 - 8 - tw):
        for ty in (y - f.size - 10, y + 8):
            if ty < top + 2 or ty + f.size > bottom - 2: continue
            near = [max(a - (ty + f.size), ty - b, 0) for mx, a, b in marks if x - 6 <= mx <= x + tw + 6]
            score = min(near) if near else 999
            if best is None or score > best[0]: best = (score, x, ty)
    return (best[1], best[2]) if best else (x0 + 8, max(top + 2, y - f.size - 10))


def draw(im, box, c, reveal, font, pulse=0.0):
    """The chart onto an RGBA card, `reveal` (0..1) of it drawn from the left."""
    from PIL import Image, ImageDraw
    import datetime as dt
    from zoneinfo import ZoneInfo
    d = ImageDraw.Draw(im); g = layout(c, box); rows = c["rows"]; x0, y0, x1, y1 = box; px0, py0, px1, py1 = g["plot"]
    d.rounded_rectangle((x0 - 12, y0 - 12, x1 + 12, y1 + 10), radius=14, fill=BG, outline=(176, 124, 58), width=3)   # a brass rim, so it belongs in the goblin newsroom
    f = font(TEXT, "SemiBold")
    for p in steps(g["lo"], g["hi"]):   # price lines without numbers: the tags on the scale carry the prices that are spoken
        y = g["y"](p)
        if py0 < y < g["bottom"]: d.line((px0, y, px1, y), fill=GRID, width=2)
    et = ZoneInfo("America/New_York"); prev = None; lastx = -999
    for r in rows:
        t = dt.datetime.fromtimestamp(r[0] * 3600, et); key = t.date()
        new_day = prev is not None and key != prev; prev = key
        x = g["x"](r[0]) - g["w"] / 2
        if not new_day: continue
        d.line((x, py0, x, py1), fill=GRID, width=2)
        if x - lastx > 110 and x < px1 - 80: d.text((x + 8, py1 + 8), f"{t:%b} {t.day}", font=f, fill=AXIS); lastx = x
    upto = px0 + (px1 - px0) * reveal; bw = max(3, g["w"] * .66)
    shown = [r for r in rows if g["x"](r[0]) - g["w"] / 2 <= upto]
    for r in shown:
        x, col = g["x"](r[0]), UP if r[4] >= r[1] else DOWN
        d.line((x, g["y"](r[2]), x, g["y"](r[3])), fill=col, width=3)
        a, b = sorted((g["y"](r[1]), g["y"](r[4]))); d.rectangle((x - bw / 2, a, x + bw / 2, max(b, a + 3)), fill=col)
    tags = []
    if c.get("level"):
        y = g["y"](c["level"])
        for x in range(int(px0), int(px1), 22): d.line((x, y, min(x + 12, px1), y), fill=(242, 198, 92), width=3)
        marks = [(g["x"](r[0]), g["y"](r[2]), g["y"](r[3])) for r in rows]
        nf = font(TEXT, "Bold"); at = clear_spot(d, c["level_name"], nf, y, px0, px1, py0, py1, marks)
        d.text(at, c["level_name"], font=nf, fill=(242, 198, 92), stroke_width=4, stroke_fill=BG)
        tags.append((y, c["level"], (242, 198, 92), (15, 18, 24)))
    if shown and (c["kind"] == "alert" or not c.get("level")):   # one price tag per recap, the spoken one. The last price: dotted line and the filled tag on the scale
        r = shown[-1]; y = g["y"](r[4]); col = UP if r[4] >= r[1] else DOWN
        for x in range(int(px0), int(px1), 12): d.line((x, y, x + 5, y), fill=col, width=2)
        tags.append((y, r[4], col, (255, 255, 255)))
        if pulse: d.ellipse((g["x"](r[0]) - 5 - pulse, y - 5 - pulse, g["x"](r[0]) + 5 + pulse, y + 5 + pulse), outline=col + (150,), width=3)
    if len(tags) == 2 and abs(tags[0][0] - tags[1][0]) < 50:   # two tags too close to read: push them apart
        a, b = sorted(tags); mid = (a[0] + b[0]) / 2; tags = [(mid - 25,) + a[1:], (mid + 25,) + b[1:]]
    for y, p, col, ink in tags:
        d.rounded_rectangle((px1 + 4, y - 24, x1 + 8, y + 24), radius=6, fill=col)
        d.text(((px1 + 4 + x1 + 8) / 2, y), price(p), font=fit(d, price(p), 30, x1 - px1 - 8, font), fill=ink, anchor="mm")
    return im
