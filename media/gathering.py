"""Gathered materials (media/ROADMAP.md F9, docs/LEGACY_SUPPLY.md): a GATHERED MATS card in the daily, read by Fenwick.

WoW: Forever's Legacy talents include Bountiful Harvest, which Blizzard says "helps you find additional Scarce resources
when mining, herbing, or skinning". This card follows what GoldCandle's own indexes show for those three gathered
materials on the US PvP Horde house: Herbs, Ores & Bars and Leather (index/113.json, the file the index cards already
use). It says what moved, never why: the talent is not named on air.

What has to hold:
  * each of the three indexes has a value at most 3 hours old now and one at most 3 hours before the hour 7 days ago;
  * all three moved the same way over those 7 days, each by 5% or more (checked at 12:00 UTC each day from Nov 25,
    the first day with 7 days of our own hourly prices, to Dec 23, 2026: 6 of 29 days). Otherwise there is no card.
The card's small print adds each index's change since our own hourly prices began (OWN_SINCE, Nov 18, 2026 02:00 UTC);
the days before come from the rougher merged early history (docs/INDEXES.md, Limits), so they are never compared.

Switch: GOLDCANDLE_GATHERING=off (environment or repository variable) turns the card off.
"""
import datetime as dt
import os

INDEXES = (("herbs", "herbs"), ("ores", "ore"), ("leather", "leather"))   # (index id, spoken name)
SHORT = {"herbs": "Herbs", "ores": "Ore", "leather": "Leather"}
WEEK_H, GAP, MIN_MOVE = 168, 3, 5.0
OWN_SINCE = int(dt.datetime(2026, 11, 18, 2, tzinfo=dt.timezone.utc).timestamp()) // 3600
LABEL = "GATHERED MATS"


def on(env=None):
    return (env if env is not None else os.environ).get("GOLDCANDLE_GATHERING", "on").strip().lower() not in ("off", "0", "false", "no")


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) != float("inf")


def _points(hourly):
    return sorted((r[0], r[1]) for r in hourly or [] if isinstance(r, (list, tuple)) and len(r) >= 2 and _num(r[0]) and _num(r[1]) and r[1] > 0)


def value_at(hourly, h):
    """The index's value at hour h: the last one at or before it, at most GAP hours old; else None."""
    p = next((p for p in reversed(_points(hourly)) if p[0] <= h), None)
    return p[1] if p and p[0] >= h - GAP else None


def since_own(hourly, now_h):
    """(first own hourly value, value now) or None."""
    pts = _points(hourly)
    first = next((p for p in pts if p[0] >= OWN_SINCE), None)
    now = value_at(hourly, now_h)
    return (first[1], now) if first and now and first[0] < now_h else None


def scene(indexes, now, speech_pct, pct, env=None):
    """The card's scene, or None. indexes: index/113.json's "indexes". speech_pct, pct: produce.py's own."""
    if not on(env) or not isinstance(indexes, dict): return None
    now_h = int(now.timestamp()) // 3600
    moves = []
    for sid, spoken in INDEXES:
        hourly = (indexes.get(sid) or {}).get("hourly")
        b, a = value_at(hourly, now_h - WEEK_H), value_at(hourly, now_h)
        if not b or not a: return None
        moves.append((sid, spoken, b, a, round((a / b - 1) * 100, 1)))
    ups = [m[4] >= MIN_MOVE for m in moves]
    downs = [m[4] <= -MIN_MOVE for m in moves]
    if not (all(ups) or all(downs)): return None
    sid, spoken, b, a, c = max(moves, key=lambda m: (abs(m[4]), m[0]))
    way = "rose" if c > 0 else "fell"
    listed = ", ".join(f"{m[1]} {speech_pct(m[4])}" for m in moves)
    voice = f"Gathered materials all {way} in seven days on our indexes: {listed}."
    own = since_own((indexes.get(sid) or {}).get("hourly"), now_h)
    if own:
        oc = round((own[1] / own[0] - 1) * 100, 1)
        if abs(oc) >= 1: voice += f" Since our hourly prices began on November 18, {spoken} is {'up' if oc > 0 else 'down'} {speech_pct(oc)}."
    small = " • ".join(f"{SHORT[m[0]]} {pct(m[4])}" for m in moves)
    since = []
    for m in moves:
        got = since_own((indexes.get(m[0]) or {}).get("hourly"), now_h)
        if got: since.append(f"{SHORT[m[0]]} {pct(round((got[1] / got[0] - 1) * 100, 1))}")
    note = f"{small} • 7 days" + (f" • since Nov 18: {', '.join(since)}" if since else "") + " • what moved, not why"
    return dict(label=LABEL, title=f"{SHORT[sid]} index, 7 days", metric=pct(c), tone="up" if c > 0 else "down",
                before=b, after=a, before_label=f"{b:.2f} pts", after_label=f"{a:.2f} pts",
                before_key="7 DAYS AGO", after_key="NOW", gathering=dict(index=sid, moves={m[0]: m[4] for m in moves}),
                note=note, voice=voice)
