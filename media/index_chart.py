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


def segments(rows):
    """The line's pieces: consecutive points, broken where more than GAP hours have no value."""
    import line_chart
    return line_chart.segments(rows, GAP)


def draw(im, box, c, reveal, font, pulse=0.0, change=None):
    """The chart onto an RGBA card, `reveal` (0..1) of it drawn from the left, in the same look as the item price lines
    (line_chart.py: the period's start as a faint dashed line, the end value on the scale). Returns the boxes the voice can
    light."""
    import line_chart
    rows = c["rows"]
    return line_chart.draw(im, box, dict(kind=c["kind"], rows=rows, span=(rows[0][0], rows[-1][0]), start=rows[0][1],
                                         start_name="START OF WEEK" if c["kind"] == "weekly" else "START OF DAY", end=rows[-1][1],
                                         end_text=pts(rows[-1][1]), change=change), reveal, font, pulse)
