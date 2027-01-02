"""The one price-line look of the video cards (Kevin, Dec 21: "the candle charts are not the best representation i think
even though we want to have the premium trader feel"): an item's real hourly prices (market_chart.py) and an index's
published hourly values (index_chart.py) drawn the same way, like a trading app's line chart on a phone.

What it draws, and only that:
* the real points joined by straight segments, nothing between them: no curve fitting, no smoothing, no added values. A gap
  of more than GAP hours without a point breaks the line instead of drawing across it;
* a soft area under the line fading to the bottom, and a soft glow around it, in the card's colour (green up, red down);
* where the period started (or the alert's 7-day average) as a faint dashed line with its name;
* the latest price: a dot on the last point and a tag on the scale with the spoken figure. When a recap speaks the middle
  price of its last 7 hours, that price is a short bar over those hours and the tag stands beside it;
* the change as a bracket from the start line to the tag, with the card's own headline figure beside it.
The line draws in from the left; the dot keeps a slow pulse so the card is never a still picture.

Lines and the area are drawn at twice the size and scaled down, so they are smooth on a phone, and kept for the scene's
later frames (only the reveal, the pulse and the lights change from frame to frame)."""
from __future__ import annotations
import datetime as dt, math
from zoneinfo import ZoneInfo
import french as FR   # its fixed words in French while a French show is composed (FR.ACTIVE)

GAP = 3                                                     # hours: a longer gap breaks the line
TEXT = 28                                                   # smallest chart text at 1080 wide (about 10 px on a phone)
AXIS_W = 142                                                # the scale: room for the tag
FOOT = 48                                                   # the time scale
NAVY, RIM, GRID = (9, 15, 27), (44, 58, 82), (27, 38, 58)
AXIS, MUTE = (164, 176, 196), (128, 142, 164)
UP, DOWN, LEVEL = (70, 226, 163), (255, 107, 112), (242, 198, 92)   # broadcast_v2's GREEN / RED: the chart is the number's colour
INK = (8, 14, 24)
SS = 2                                                      # supersampling of the line and area
NARROW = 420      # a plot narrower than this (the card beside a goblin) has no room for words on the line
CLEAR = 6         # px between a line's name and the line itself; closer than that it is left out on a narrow plot
SHORT = {"7-DAY AVERAGE": "7-DAY AVG", "24 HOURS AGO": "24H AGO", "USUAL THIS WEEK": "USUAL", "YESTERDAY'S PRICE": "YESTERDAY"}
PAST = (124, 140, 166)   # the days before, on a daily's week line (market_chart.add_week)
_cache: dict = {}


def segments(rows, gap=GAP):
    """The line's pieces: consecutive points, broken where more than `gap` hours have no point."""
    out = [[rows[0]]] if rows else []
    for a, b in zip(rows, rows[1:]):
        if b[0] - a[0] > gap: out.append([b])
        else: out[-1].append(b)
    return out


def layout(box, rows, lo_hi_extra, span):
    """Plot box, scales and the x and y of an (hour, value)."""
    x0, y0, x1, y1 = box
    vals = [v for _, v in rows] + [v for v in lo_hi_extra if v is not None]
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * .16 or hi * .03; lo -= pad; hi += pad * 1.15
    plot = (x0, y0, x1 - AXIS_W, y1 - FOOT)
    first, last = span; first = min(first, rows[0][0]); last = max(last, rows[-1][0]); width = max(1, last - first)
    return dict(plot=plot, lo=lo, hi=hi, first=first, last=last,
                x=lambda h: plot[0] + 14 + (h - first) / width * (plot[2] - plot[0] - 28),
                y=lambda v: plot[1] + (hi - v) / (hi - lo) * (plot[3] - plot[1]))


def _line_layer(g, rows, col):
    """The area, the glow and the line, at full reveal, as an RGBA picture of the plot (cached by the caller)."""
    from PIL import Image, ImageDraw, ImageFilter
    px0, py0, px1, py1 = g["plot"]; m = 24
    ox, oy = px0 - m, py0 - m; w, h = int(px1 - px0 + 2 * m), int(py1 - py0 + 2 * m)
    S = lambda x, y: ((x - ox) * SS, (y - oy) * SS)
    segs = [[S(g["x"](p[0]), g["y"](p[1])) for p in seg] for seg in segments(rows)]
    big = (w * SS, h * SS)
    # Area: under each piece of line, fading from the line itself down to the plot's floor (so a low stretch keeps its fill).
    import numpy as np
    floor = (py1 - oy) * SS; top = np.full(big[0], np.inf)
    for xy in segs:
        for (ax, ay), (bx, by) in zip(xy, xy[1:]):
            xs = np.arange(int(math.ceil(min(ax, bx))), int(math.floor(max(ax, bx))) + 1)
            xs = xs[(xs >= 0) & (xs < big[0])]
            if bx != ax: top[xs] = np.minimum(top[xs], ay + (by - ay) * (xs - ax) / (bx - ax))
    yy = np.arange(big[1])[:, None]; depth = np.clip((floor - top)[None, :], 1, None)
    u = np.where(np.isfinite(top)[None, :] & (yy >= top[None, :]) & (yy <= floor), (yy - top[None, :]) / depth, np.nan)
    alpha = np.nan_to_num(110 * (1 - np.clip(u, 0, 1)) ** 1.5, nan=0).astype(np.uint8)
    area = Image.new("RGBA", big, col + (0,)); area.putalpha(Image.fromarray(alpha, "L"))
    # Glow: the line, wide and blurred.
    glow = Image.new("RGBA", big, col + (0,)); gd = ImageDraw.Draw(glow)
    for xy in segs:
        if len(xy) > 1: gd.line(xy, fill=col + (150,), width=12 * SS, joint="curve")
    glow = glow.filter(ImageFilter.GaussianBlur(9 * SS))
    line = Image.new("RGBA", big, (0, 0, 0, 0)); ld = ImageDraw.Draw(line)
    for xy in segs:
        if len(xy) > 1: ld.line(xy, fill=col + (255,), width=5 * SS, joint="curve")
        else: ld.ellipse((xy[0][0] - 4 * SS, xy[0][1] - 4 * SS, xy[0][0] + 4 * SS, xy[0][1] + 4 * SS), fill=col + (255,))
    out = Image.alpha_composite(Image.alpha_composite(area, glow), line).resize((w, h), Image.Resampling.LANCZOS)
    return out, (ox, oy)


def _blend(im, draw_fn):
    """Draws translucent shapes on their own layer and lays it over the card (drawing alpha straight onto the card would cut
    holes in it)."""
    from PIL import Image, ImageDraw
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0)); draw_fn(ImageDraw.Draw(layer)); im.alpha_composite(layer)


def clear_spot(d, text, f, y, x0, x1, top, bottom, marks, need=None):
    """Where a line's name reads best: at the left or right end of the line, above or below it, wherever the chart's own
    marks ((x, top y, bottom y)) stay furthest from the words. Returns the text's top-left corner, or None when `need` is
    given and no place keeps the marks that far away."""
    tw = d.textlength(text, font=f); best = None
    for x in (x0 + 12, x1 - 12 - tw):
        for ty in (y - f.size - 12, y + 10):
            if ty < top + 2 or ty + f.size > bottom - 2: continue
            near = [max(a - (ty + f.size), ty - b, 0) for mx, a, b in marks if x - 8 <= mx <= x + tw + 8]
            score = min(near) if near else 999
            if best is None or score > best[0]: best = (score, x, ty)
    if need is not None and (best is None or best[0] < need): return None
    return (best[1], best[2]) if best else (x0 + 12, max(top + 2, y - f.size - 12))


def time_scale(d, g, kind, font):
    """Eastern time: a faint line at each midnight with the date; on a one-day chart 6 AM, noon and 6 PM as well."""
    et = ZoneInfo("America/New_York"); px0, py0, px1, py1 = g["plot"]; f = font(TEXT, "SemiBold"); lastx = -999
    every = 24 if kind in ("weekly", "alert", "week") else 6
    for h in range(int(g["first"]) + 1, int(g["last"]) + 1):
        t = dt.datetime.fromtimestamp(h * 3600, et)
        if t.minute or t.hour % every: continue
        x = g["x"](h)
        for yy in range(int(py0), int(py1), 12): d.line((x, yy, x, yy + 4), fill=GRID, width=2)
        word = FR.chart_time(t, every == 24) if FR.ACTIVE else f"{t:%b} {t.day}" if t.hour == 0 else f"{t.hour % 12 or 12} {'AM' if t.hour < 12 else 'PM'}"
        if x - lastx > 112 and px0 + 50 < x < px1 - 56: d.text((x, py1 + 10), word, font=f, fill=AXIS, anchor="ma"); lastx = x


def draw(im, box, c, reveal, font, pulse=0.0):
    """The chart onto an RGBA card. `c`: kind, rows ([[hour, value]], the real points), span ((first, last) hour of the
    period), start, start_name, end (the spoken figure), end_text (it as the voice says it), end_hours (the hours a middle
    price covers, or None when the last point is the spoken figure), change (the card's headline). `reveal` 0..1 of the line
    is shown from the left; `pulse` 0..1 is the dot's breathing. Returns the boxes the voice can light: tag, start, change."""
    from PIL import ImageDraw
    rows = c["rows"]; x0, y0, x1, y1 = box; d = ImageDraw.Draw(im)
    end = c["end"]; start = c.get("start"); col = UP if start is None or end >= start else DOWN
    day = c.get("day")   # a daily's week (market_chart.add_week): the last 24 hours in the headline's colour, the days before in grey
    if day: col = DOWN if c.get("tone") == "down" else UP
    g = layout(box, rows, (start, end), c.get("span") or (rows[0][0], rows[-1][0])); px0, py0, px1, py1 = g["plot"]
    d.rounded_rectangle((x0 - 14, y0 - 14, x1 + 14, y1 + 10), radius=18, fill=NAVY, outline=RIM, width=2)
    for k in range(1, 5):   # four faint level lines, no numbers: the tag carries the figure that is spoken
        y = py0 + (py1 - py0) * k / 5
        for xx in range(int(px0), int(px1), 10): d.line((xx, y, xx + 3, y), fill=GRID, width=2)
    time_scale(d, g, c["kind"], font)
    boxes = {}; narrow = px1 - px0 < NARROW
    marks = [(g["x"](h), g["y"](v), g["y"](v)) for h, v in rows]
    if start is not None:   # the faint dashed start line
        ys = g["y"](start)
        for xx in range(int(px0), int(px1), 20): d.line((xx, ys, min(xx + 10, px1), ys), fill=MUTE, width=2)
    if day:   # a soft band over the headline's 24 hours
        a, b = g["x"](day), g["x"](g["last"])
        _blend(im, lambda ld: ld.rectangle((a, py0, b, py1), fill=col + (26,)))
    key = (tuple(box), c["kind"], tuple(map(tuple, rows)), start, end, col)
    if key not in _cache:
        from PIL import Image
        if len(_cache) > 24: _cache.clear()
        made = _line_layer(g, rows if not day else [p for p in rows if p[0] <= day] or rows[:1], PAST if day else col)
        if day: made = (Image.alpha_composite(made[0], _line_layer(g, [p for p in rows if p[0] >= day], col)[0]), made[1])
        _cache[key] = made
    layer, (ox, oy) = _cache[key]
    cut = int(min(layer.width, max(0, (px0 + (px1 - px0) * reveal) - ox)))
    if cut > 0: im.alpha_composite(layer.crop((0, 0, cut, layer.height)), dest=(int(ox), int(oy)))
    d = ImageDraw.Draw(im)
    if start is not None:
        nf = font(TEXT, "SemiBold"); name = c.get("start_name") or "START"
        # Dec 26 on air: on the card beside the goblin "START OF DAY" and "END OF DAY PRICE" sat on each other and on the line.
        # There the name is short and goes only where the whole line leaves it room; the two prices above the chart say the rest.
        name = SHORT.get(name, name) if narrow and not FR.ACTIVE else FR.tr(name)
        at = clear_spot(d, name, nf, ys, px0, px1, py0, py1, marks, CLEAR if narrow or day else None)
        if day and not at and not narrow: name = SHORT.get(name, name); at = clear_spot(d, name, nf, ys, px0, px1, py0, py1, marks, CLEAR)
        tw = d.textlength(name, font=nf)
        if at:
            _blend(im, lambda ld: ld.rounded_rectangle((at[0] - 8, at[1] - 3, at[0] + tw + 8, at[1] + nf.size + 7), radius=8, fill=NAVY + (180,)))
            d = ImageDraw.Draw(im); d.text(at, name, font=nf, fill=AXIS)
            boxes["start"] = (at[0] - 10, at[1] - 6, at[0] + tw + 10, at[1] + nf.size + 10)
    if reveal < .985: return boxes
    # The latest price: a dot on the last real point; the spoken figure on the scale.
    lh, lv = rows[-1]; ex, ey = g["x"](lh), g["y"](lv); ye = g["y"](end)
    p = 9 + 9 * pulse
    _blend(im, lambda ld: (ld.ellipse((ex - p - 6, ey - p - 6, ex + p + 6, ey + p + 6), fill=col + (int(70 * (1 - .6 * pulse)),)),
                           ld.ellipse((ex - 15, ey - 15, ex + 15, ey + 15), fill=col + (90,))))
    d = ImageDraw.Draw(im); d.ellipse((ex - 9, ey - 9, ex + 9, ey + 9), fill=col, outline=(255, 255, 255), width=3)
    if c.get("end_hours"):   # a middle price: a bar over the hours it is the middle of, and its name
        a, b = (g["x"](hh) for hh in c["end_hours"])
        _blend(im, lambda ld: ld.rounded_rectangle((a - 4, ye - 6, b + 4, ye + 6), radius=6, fill=LEVEL + (70,)))
        d = ImageDraw.Draw(im); d.line((a, ye, b, ye), fill=LEVEL, width=4); from_x = b
    else: from_x = ex
    if c.get("end_hours") and not narrow and not day:   # (a narrow plot: the tag beside the bar says the price, no words)
        nf = font(TEXT, "Bold"); name = FR.tr(c.get("end_name") or "END PRICE"); tw = d.textlength(name, font=nf)
        # Its name beside its bar: above or below it, or just left of it, wherever the line and the dot stay furthest away.
        spots = [(b - tw, ye - nf.size - 14), (b - tw, ye + 12), (a - 18 - tw, ye - nf.size / 2 - 2), (a - tw / 2, ye + 12),
                 (a - tw / 2, ye - nf.size - 14), (b - tw, ye - 2 * nf.size - 26), (b - tw, ye + nf.size + 24)]
        def room(x, y):
            if x < px0 + 4 or y < py0 + 2 or y + nf.size > py1 - 2: return -1
            near = [max(ta - (y + nf.size), y - tb, 0) for mx, ta, tb in marks if x - 8 <= mx <= x + tw + 8]
            dot = 0 if x - 20 <= ex <= x + tw + 20 and y - 20 <= ey <= y + nf.size + 20 else 999
            sb = boxes.get("start")
            if sb and x - 8 < sb[2] and sb[0] < x + tw + 8 and y - 4 < sb[3] and sb[1] < y + nf.size + 6: return -1
            return min(near + [dot, 24])   # clear by 24 px is enough: then the nearest spot to the bar (listed first) wins
        at = max(spots, key=lambda p: room(*p))
        _blend(im, lambda ld: ld.rounded_rectangle((at[0] - 8, at[1] - 3, at[0] + tw + 8, at[1] + nf.size + 7), radius=8, fill=NAVY + (180,)))
        d = ImageDraw.Draw(im); d.text(at, name, font=nf, fill=LEVEL)
    for xx in range(int(from_x) + 14, int(px1), 10): d.line((xx, ye, xx + 4, ye), fill=col, width=2)   # dotted to the scale
    # The change: a bracket from the start line to the tag, with the headline beside it when there is room.
    if start is not None and not day:   # (on a week line the dashes are the usual price, not where the change began)
        bx = px1 + 16; top, bot = sorted((ys, ye))
        if bot - top > 30:
            _blend(im, lambda ld: ld.line((bx, top, bx, bot), fill=col + (170,), width=3))
            d = ImageDraw.Draw(im); d.line((bx - 7, ys, bx + 7, ys), fill=MUTE, width=3)
        cf = font(TEXT, "Black"); text = c.get("change") or ""; tw = d.textlength(text, font=cf)
        if bot - top >= 126 and text and tw + 20 <= x1 + 8 - (px1 + 6):
            cy = (top + bot) / 2; mid = (px1 + 6 + x1 + 8) / 2
            r = (mid - tw / 2 - 10, cy - 21, mid + tw / 2 + 10, cy + 21)
            d.rounded_rectangle(r, radius=10, fill=NAVY)
            _blend(im, lambda ld: ld.rounded_rectangle(r, radius=10, fill=col + (46,), outline=col + (220,), width=2))
            d = ImageDraw.Draw(im); d.text(((r[0] + r[2]) / 2, cy), text, font=cf, fill=col, anchor="mm")
            boxes["change"] = (r[0] - 6, r[1] - 6, min(im.width - 18, r[2] + 6), r[3] + 6)
    # The tag: the spoken figure, filled in the card's colour, pointing at its level.
    text = c["end_text"]; tf = font(30, "Black")
    if FR.ACTIVE: text = text.replace(".", ",")   # an index level, written the French way (25,67)
    while tf.size > TEXT and d.textlength(text, font=tf) > AXIS_W - 18: tf = font(tf.size - 1, "Black")
    tx0, tx1 = px1 + 6, x1 + 8; ty = min(max(ye, py0 + 4), py1 + 20)
    d.polygon(((tx0 - 11, ty), (tx0 + 2, ty - 12), (tx0 + 2, ty + 12)), fill=col)
    d.rounded_rectangle((tx0, ty - 25, tx1, ty + 25), radius=8, fill=col)
    d.text(((tx0 + tx1) / 2, ty), text, font=tf, fill=INK, anchor="mm")
    boxes["tag"] = (tx0 - 14, ty - 31, min(im.width - 18, tx1 + 6), ty + 31)
    return boxes
