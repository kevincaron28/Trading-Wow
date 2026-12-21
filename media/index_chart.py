"""Line chart of a GoldCandle index over the recap's own period (Kevin, Dec 21: "for the market index cards and other cards
that should use a chart please use one").

The points are the index's published hourly values (index/<house>.json `hourly`, collector/indexes.ts), the same file the
recap read its two numbers from (collector/weekly.ts: the value at or before the period start, and the last value at or
before its end, at most 3 hours old). A card gets the chart only when those same two values come out of today's file
exactly as the recap published them (rule 1), so the line always starts on the card's "start" figure and ends on its
"end" figure. Nothing is estimated: an hour without a value has no point, and a gap of more than 3 hours breaks the line
instead of drawing across it."""
from __future__ import annotations
import math

GAP = 3                                    # hours: a longer gap breaks the line (the recap accepts an end value up to 3 h old)
MIN_POINTS = {"daily": 12, "raid": 12, "weekly": 48}
BG, GRID, AXIS, MUTE = (15, 18, 24), (33, 40, 54), (164, 172, 188), (139, 146, 161)   # market_chart.py's dark theme
UP, DOWN, LEVEL = (47, 191, 113), (239, 95, 87), (242, 198, 92)
AXIS_W, TEXT = 142, 28                     # the scale's width (room for a 30 px tag) and the smallest chart text (Dec 21, item 34)


def number(x): return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def window(hourly, start_h, end_h):
    """[[hour, value]] from the recap's start value to its end value, picked exactly as collector/weekly.ts picks them; None
    when the recap would have had no value."""
    pts = sorted((r[0], r[1]) for r in hourly or [] if isinstance(r, (list, tuple)) and len(r) >= 2 and number(r[0]) and number(r[1]) and r[1] > 0)
    last = next((p for p in reversed(pts) if p[0] <= end_h), None)
    if not last or last[0] < end_h - GAP: return None
    before = next((p for p in reversed(pts) if p[0] <= start_h), None) or next((p for p in pts if start_h < p[0] < end_h), None)
    if not before: return None
    return [[h, v] for h, v in pts if before[0] <= h <= last[0]]


def attach(scene, kind, hourly, start, end):
    """Adds the chart to an index scene when today's series gives the card's own two figures; returns whether it did."""
    if kind not in MIN_POINTS or not (number(scene.get("before")) and number(scene.get("after"))): return False
    rows = window(hourly, start // 3600, end // 3600)
    if not rows or len(rows) < MIN_POINTS[kind]: return False
    if abs(rows[0][1] - scene["before"]) >= .005 or abs(rows[-1][1] - scene["after"]) >= .005: return False
    scene["index_chart"] = dict(kind=kind, start=start, end=end, rows=rows)
    return True


def pts(v):
    """An index level the way the card writes it: 27.60."""
    return f"{v:.2f}"


def steps(lo, hi, want=5):
    raw = (hi - lo) / want; mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    k = math.ceil(lo / step); out = []
    while k * step <= hi + 1e-9: out.append(round(k * step, 6)); k += 1
    return out, step


def layout(c, box):
    x0, y0, x1, y1 = box; rows = c["rows"]; axis = AXIS_W; foot = 46
    vals = [v for _, v in rows]; lo, hi = min(vals), max(vals)
    pad = (hi - lo) * .12 or hi * .02; lo -= pad; hi += pad
    plot = (x0, y0, x1 - axis, y1 - foot)
    first, last = rows[0][0], rows[-1][0]; span = max(1, last - first)
    return dict(plot=plot, lo=lo, hi=hi, first=first, last=last,
                x=lambda h: plot[0] + 10 + (h - first) / span * (plot[2] - plot[0] - 20),
                y=lambda v: plot[1] + (hi - v) / (hi - lo) * (plot[3] - plot[1]))


def segments(rows):
    """The line's pieces: consecutive points, broken where more than GAP hours have no value."""
    out = [[rows[0]]]
    for a, b in zip(rows, rows[1:]):
        if b[0] - a[0] > GAP: out.append([b])
        else: out[-1].append(b)
    return out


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
    start, end = rows[0][1], rows[-1][1]; col = UP if end >= start else DOWN
    d.rounded_rectangle((x0 - 12, y0 - 12, x1 + 12, y1 + 10), radius=14, fill=BG, outline=(176, 124, 58), width=3)
    f = font(TEXT, "SemiBold"); ys = (g["y"](start), g["y"](end))
    lines, step = steps(g["lo"], g["hi"])
    for v in lines:   # level lines without numbers: the two tags on the scale carry the card's start and end figures
        y = g["y"](v)
        d.line((px0, y, px1, y), fill=GRID, width=2)
    # Time scale in Eastern time: a line at each midnight with the date; on a one-day chart also 6 AM, noon and 6 PM.
    et = ZoneInfo("America/New_York"); lastx = -999; every = 24 if c["kind"] == "weekly" else 6
    for h in range(g["first"] + 1, g["last"] + 1):
        t = dt.datetime.fromtimestamp(h * 3600, et)
        if t.minute or t.hour % every: continue
        x = g["x"](h); d.line((x, py0, x, py1), fill=GRID, width=2)
        word = f"{t:%b} {t.day}" if t.hour == 0 else f"{t.hour % 12 or 12} {'AM' if t.hour < 12 else 'PM'}"
        if x - lastx > 110 and x < px1 - 70 and x > px0 + 50: d.text((x, py1 + 8), word, font=f, fill=AXIS, anchor="ma"); lastx = x
    # Where the period started: a dashed gold line, so up or down reads at a glance.
    ys0 = ys[0]
    for x in range(int(px0), int(px1), 22): d.line((x, ys0, min(x + 12, px1), ys0), fill=LEVEL, width=3)
    name = "START OF WEEK" if c["kind"] == "weekly" else "START OF DAY"
    nf = font(TEXT, "Bold")
    # Its name sits at the right end, on the side of the dashed line the index left at the end (the line starts on it).
    marks = [(g["x"](h), g["y"](v), g["y"](v)) for h, v in rows]
    d.text(clear_spot(d, name, nf, ys0, px0, px1, py0, py1, marks), name, font=nf, fill=LEVEL, stroke_width=4, stroke_fill=BG)
    upto = px0 + (px1 - px0) * reveal
    shown = [[p for p in seg if g["x"](p[0]) <= upto] for seg in segments(rows)]
    shown = [seg for seg in shown if seg]
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
    for seg in shown:
        xy = [(g["x"](h), g["y"](v)) for h, v in seg]
        if len(xy) > 1: ld.polygon(xy + [(xy[-1][0], py1), (xy[0][0], py1)], fill=col + (48,))
    im.alpha_composite(layer); d = ImageDraw.Draw(im)
    for seg in shown:
        xy = [(g["x"](h), g["y"](v)) for h, v in seg]
        if len(xy) > 1: d.line(xy, fill=col, width=6, joint="curve")
        else: d.ellipse((xy[0][0] - 4, xy[0][1] - 4, xy[0][0] + 4, xy[0][1] + 4), fill=col)
    tags = [(ys0, start, LEVEL, BG)]
    if shown:
        h, v = shown[-1][-1]; ex, ey = g["x"](h), g["y"](v); p = 7 + pulse
        d.ellipse((ex - p, ey - p, ex + p, ey + p), outline=col + (150,), width=3); d.ellipse((ex - 7, ey - 7, ex + 7, ey + 7), fill=col)
        if reveal >= 1 or h == rows[-1][0]: tags.append((ys[1], end, col, (255, 255, 255)))
    if len(tags) == 2 and abs(tags[0][0] - tags[1][0]) < 50:   # two tags too close to read: push them apart
        a, b = sorted(tags, key=lambda t: t[0]); mid = (a[0] + b[0]) / 2; tags = [(mid - 25,) + a[1:], (mid + 25,) + b[1:]]
    for y, v, fill, ink in tags:
        d.rounded_rectangle((px1 + 4, y - 24, x1 + 8, y + 24), radius=6, fill=fill)
        d.text(((px1 + 4 + x1 + 8) / 2, y), pts(v), font=font(30, "Black"), fill=ink, anchor="mm")
    return im
