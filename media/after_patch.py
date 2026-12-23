"""Did the change move the market? (media/ROADMAP.md F2): an AFTER THE PATCH card in the daily, read by Fenwick.

A day and a week after Blizzard posts hotfixes, patch notes or class tuning for WoW Forever on its forum (the same blue
tracker the news Shorts read, media/news.py), the daily compares GoldCandle's own indexes from the hour of the post to
now: the GoldCandle 100 and the sector index that moved most. Only our own published hourly series (index/113.json, the
file the index cards already use), so every figure is verified. It says what moved since the post, never why: the
voice names the post only as a point in time.

What has to hold:
  * the post is a Blizzard staff row on the tracker in a WoW Forever category or titled Forever, and its title reads as
    hotfixes, patch notes or class tuning (news.label_for);
  * it was posted 20 to 30 hours ago (a day after) or 6.5 to 7.5 days ago (a week after); the newest such post wins;
  * each index has a value at or before the post's hour (at most 3 hours before it) and a value at most 3 hours old now;
  * the sector moved 3% or more. Otherwise there is no card.
"""
import datetime as dt
import news

DAY_AFTER = (20 * 3600, 30 * 3600)
WEEK_AFTER = (int(6.5 * 86400), int(7.5 * 86400))
KINDS = ("HOTFIXES", "PATCH NOTES", "CLASS TUNING")
SPOKEN = {"HOTFIXES": "Blizzard's hotfixes", "PATCH NOTES": "Blizzard's patch notes", "CLASS TUNING": "Blizzard's class tuning"}
GAP, MIN_MOVE = 3, 3.0
LABEL = "AFTER THE PATCH"


def post(tracker, now):
    """(label, title, posted at, 'day'|'week') of the post to look back on, or None."""
    rows = news.forever_posts(tracker, now - dt.timedelta(seconds=WEEK_AFTER[1]), now)
    for r in rows:   # newest first
        label = news.label_for(str(r.get("topic_title") or ""))
        if label not in KINDS: continue
        age = (now - r["_at"]).total_seconds()
        span = "day" if DAY_AFTER[0] <= age <= DAY_AFTER[1] else "week" if WEEK_AFTER[0] <= age <= WEEK_AFTER[1] else None
        if span: return label, str(r.get("topic_title") or ""), r["_at"], span
    return None


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) != float("inf")


def since(hourly, start_h, now_h):
    """(value at the post, value now) from an index's hourly series, or None (see the module note)."""
    pts = sorted((r[0], r[1]) for r in hourly or [] if isinstance(r, (list, tuple)) and len(r) >= 2 and _num(r[0]) and _num(r[1]) and r[1] > 0)
    before = next((p for p in reversed(pts) if p[0] <= start_h), None)
    last = next((p for p in reversed(pts) if p[0] <= now_h), None)
    if not before or not last or before[0] < start_h - GAP or last[0] < now_h - GAP or last[0] <= start_h: return None
    return before[1], last[1]


def scene(tracker, indexes, now, sectors, speech_pct, pct):
    """The card's scene, or None. tracker: the forum's blue tracker; indexes: index/113.json's "indexes"; sectors:
    produce.SECTORS (index id -> spoken name). speech_pct, pct: produce.py's own."""
    found = post(tracker, now)
    if not found or not isinstance(indexes, dict): return None
    label, title, at, span = found
    start_h, now_h = int(at.timestamp()) // 3600, int(now.timestamp()) // 3600
    market = since((indexes.get("gl100") or {}).get("hourly"), start_h, now_h)
    moves = []
    for sid, sname in sectors.items():
        got = since((indexes.get(sid) or {}).get("hourly"), start_h, now_h)
        if got: moves.append((abs(got[1] / got[0] - 1), sid, sname, got))
    if not moves: return None
    _, sid, sname, (b, a) = max(moves, key=lambda m: (m[0], m[1]))
    c = round((a / b - 1) * 100, 1)
    if abs(c) < MIN_MOVE: return None
    when = "A day after" if span == "day" else "A week after"
    voice = f"{when} {SPOKEN[label]}, {sname.lower()} {'rose' if c > 0 else 'fell'} {speech_pct(c)} on our index."
    if market:
        m = round((market[1] / market[0] - 1) * 100, 1)
        voice += f" The GoldCandle 100 {'rose' if m > 0 else 'fell' if m < 0 else 'held'}{' ' + speech_pct(m) if m else ''} in that time."
    return dict(label=LABEL, title=f"{sname} since the {label.lower()}", metric=pct(c), tone="up" if c > 0 else "down",
                before=b, after=a, before_label=f"{b:.2f} pts", after_label=f"{a:.2f} pts",
                before_key="AT THE POST", after_key="NOW", after_patch=dict(post=title, at=int(at.timestamp()), span=span, index=sid),
                note=f"{sname} index • from the post's hour ({at.strftime('%b %d %H:%M UTC')}) to now • what moved, not why",
                voice=voice)
