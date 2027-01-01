"""What else moved with a jump, for the headline (Jan 1, ROADMAP P30c, Kevin: "Build both"). News channels put the reason in the
headline ("shares fall after results"); ours said a percent and a name. This adds one short clause, and only when our own data or
Blizzard's own post shows it:

  hotfix    a Blizzard hotfix, patch or tuning post of the last HOTFIX_H hours names the item   "after a Blizzard hotfix"
  listings  on a rise, the hour's listings are at most half the week's usual; on a fall, at least twice    "as listings halve"
  sales     on a rise, the day's sales are at least twice a normal day this week                 "as sales triple"

Otherwise nothing: most jumps have no such fact and the headline stays as it was. It says two things that happened together, never
that one made the other (rule 1 of media/AI_HANDOFF.md: no causes). Checked on the PvP Horde house, Dec 27 to 31, among
items that sell: 18 of 80 rises of 20 percent or more have one, and 25 of 201 flat days would. "Listings ran dry at some hour" was tried first and dropped: 6 in
10 flat items do that too, so here the listings are the last SMOOTH hours' middle, not one hour's.

It can never hold a show up: any trouble leaves the episode as it was. GOLDCANDLE_REASON=off turns it off.
"""
from __future__ import annotations
import datetime as dt, math, os

HOTFIX_H, SMOOTH, DAY, WEEK = 48, 7, 24, 168
MOVE = 20            # percent: a smaller move needs no reason
MIN_DAYS, MIN_SOLD, MIN_LISTED = 5, 10, 10   # of the week's days, sold in the day, usually listed: too few to compare otherwise
TIMES = {2: "double", 3: "triple", 4: "quadruple"}
LABELS = ("TOP GAINER", "TOP FALLER", "BIG MONEY", "PRICE WATCH")


def on(env=None):
    return (env if env is not None else os.environ).get("GOLDCANDLE_REASON", "on").strip().lower() not in ("off", "0", "no", "false")


def number(x): return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def middle(vals):
    v = sorted(vals); n = len(v)
    return (v[(n - 1) // 2] + v[n // 2]) / 2 if n else None


def times(x):
    """"double" from 1.95 times up, "triple" from 2.9; a word only for what nearly is that many times, else the smaller one."""
    n = math.floor(x + (.05 if x < 2.5 else .1))
    return TIMES.get(n) or ("more than quadruple" if n > 4 else None)


def find(up, hours, hour):
    """The clause and its evidence for an item's hourly rows [hour, low, price, listed, auctions, sold, ...], or None."""
    rows = [r for r in hours or [] if isinstance(r, (list, tuple)) and len(r) >= 6 and number(r[0]) and hour - DAY - WEEK < r[0] <= hour]
    now = [r[3] for r in rows if r[0] > hour - SMOOTH and number(r[3])]
    day = [r for r in rows if r[0] > hour - DAY]; before = [r for r in rows if r[0] <= hour - DAY]
    if len(before) < MIN_DAYS * 24 or len(day) < DAY * 3 // 4 or len(now) < 3: return None
    usual, listed = middle([r[3] for r in before if number(r[3])]), middle(now)
    if usual and usual >= MIN_LISTED and listed is not None:
        if up and listed * 2 <= usual:
            most = listed * 3 <= usual
            return dict(kind="listings", clause="as listings dry up" if most else "as listings halve",
                        short="listings down two thirds" if most else "listings halved", note=f"{round(listed):,} listed, usually {round(usual):,}")
        if not up and listed >= usual * 2: return dict(kind="listings", clause="as listings double", short="listings doubled", note=f"{round(listed):,} listed, usually {round(usual):,}")
    sold = sum(r[5] for r in day if number(r[5])); normal = sum(r[5] for r in before if number(r[5])) / (len(before) / 24)
    if up and sold >= MIN_SOLD and normal > 0:
        w = times(sold / normal)
        if w: return dict(kind="sales", clause=f"as sales {w}", short="sales " + (w + "d" if w.endswith("e") else w), note=f"{round(sold):,} sold, usually {max(1, round(normal)):,} a day")
    return None


def hotfix(title, posts, lines, item_in):
    """The clause when one of Blizzard's posts names the item in a listed change (whole name, media/news.py item_in)."""
    for p in posts:
        for _, text in lines(p.get("cooked", "")):
            if item_in(text, {"x": title}): return dict(kind="hotfix", clause="after a Blizzard hotfix", short="after a hotfix", note="Named in Blizzard's hotfixes")
    return None


def recent_posts(now, fetch, tracker_path, news):
    """Blizzard's hotfix, patch notes and tuning posts of the last HOTFIX_H hours, in full, newest first (at most three)."""
    rows = [r for r in news.forever_posts(fetch(tracker_path), now - dt.timedelta(hours=HOTFIX_H), now)
            if news.label_for(str(r.get("topic_title") or "")) in ("HOTFIXES", "PATCH NOTES", "CLASS TUNING")][:3]
    return [p for p in (news.load_post(r["id"], fetch) for r in rows) if p]


def attach(ep, history, posts=None):
    """Adds scene["why"] to the episode's lead (a daily's top mover, a price alert). history(item) -> its hourly rows; posts() ->
    Blizzard's recent posts. Returns the reason or None; never raises."""
    try:
        s = (ep or {}).get("scenes", [None])[0]
        if not on() or not s or ep.get("kind") not in ("daily", "alert") or s.get("label") not in LABELS or not s.get("item"): return None
        b, a = s.get("before"), s.get("after")
        if not number(b) or not number(a) or b <= 0 or abs(a / b - 1) * 100 < MOVE: return None
        why = None
        if posts:
            import news
            try: why = hotfix(s["title"], posts(), news.lines, news.item_in)
            except Exception as e: print("reason: no Blizzard posts,", type(e).__name__, str(e)[:120])
        why = why or find(a > b, history(s["item"]), int(ep["snapshot"]) // 3600)
        if why:
            s["why"] = why
            if why["kind"] != "hotfix":   # the two counts behind it, first on the wire
                ep["ticker"] = [(f"{str(s['title']).upper()}: {why['note'].upper()}", "gold")] + list(ep.get("ticker") or [])[:7]
        print("reason:", s["title"], why or "nothing stands out")
        return why
    except Exception as e:
        print(f"reason: left out ({type(e).__name__}: {str(e)[:160]})"); return None
