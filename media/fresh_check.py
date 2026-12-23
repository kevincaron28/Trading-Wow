"""Grix's calls are checked against today's prices before a show goes public (Kevin, Dec 22, audit fix P1).

Why: shows render in the morning and go public in the evening (media/release.py). The daily's data ends at 7 AM Toronto and
it airs at 6 PM, so a call such as "sellers, list now" could be eleven hours old, and nothing looked at the price again.

What it does: just before the first post of a show, it reads the latest hourly snapshot (data.kcaron.top latest/113.json,
the file price alerts already use) and, for every Grix call in the show (the `verdict` beats in timeline.json, which the
show artifact carries), compares the item's price now with the price the story aired:

  * The story's move (before -> after: day start to day end, or the 7-day average to the alert price) is the reason for the
    call. A call is out of date when the price has since given back at least GIVE_BACK of that move AND moved at least
    MIN_SHIFT percent from the aired price. A sell call on a riser that fell back, a buy call on a faller that bounced.
  * A story with no "before" price (a raid shopping item without a move) uses NO_MOVE_SHIFT percent against its call.
  * Only calls that tell the viewer to act now are checked: sell, buy and flip. "Wait" and "skip" can't go stale in a way
    that costs anyone gold, and crafts and the faction gap need prices this snapshot doesn't carry.

When a call is out of date the show is held, not changed: the video stays as rendered, the catch-up job (media/catch_up.py)
opens one issue for Kevin saying which call and both prices, and checks again every half hour. It posts by itself once the
price comes back, or when Kevin closes the issue as completed ("post it anyway"); "close as not planned" skips the show.
If the snapshot can't be read or is more than MAX_AGE_H hours old, nothing is held (shows always go through, Phase 7).
A show that has already gone out on one platform is never held for the others.

The repository variable GOLDCANDLE_FRESH_CHECK=off turns it off.

    python media/fresh_check.py episode/      -> exit 0 (fine or not checkable), 3 (held), prints why
"""
from __future__ import annotations
import datetime as dt, json, os, pathlib, sys

GIVE_BACK = 0.5        # share of the story's move given back
MIN_SHIFT = 10.0       # percent from the aired price, so small moves on a quiet item never hold a show
NO_MOVE_SHIFT = 15.0   # percent, for a call with no "before" price
MAX_AGE_H = 3          # an older snapshot proves nothing either way
CHECKED = ("sell", "buy", "flip")
HELD = 3               # exit code
SIDE_BY_SIDE = ("CHEAPER ON", "THROUGH BLACKWATER")


def on(env=None):
    return (env if env is not None else os.environ).get("GOLDCANDLE_FRESH_CHECK", "on").strip().lower() != "off"


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and x not in (float("inf"), float("-inf"))


def calls(timeline):
    """Grix's calls in a show plan: [(action, item id, title, before, after)], one per item, in airing order."""
    out, seen = [], set()
    for b in (timeline or {}).get("timeline", []):
        if b.get("role") != "verdict" or b.get("verdict") not in CHECKED:
            continue
        s = b.get("scene") or {}
        if str(s.get("label", "")).startswith(SIDE_BY_SIDE):   # faction prices side by side, not a move in time
            continue
        item = s.get("item") or s.get("icon_item")
        after = s.get("after") if _num(s.get("after")) else s.get("price")
        if item is None or not _num(after) or after <= 0 or str(item) in seen:
            continue
        if s.get("label") == "FLIP OF THE DAY":   # its bars are spotted price -> target, not a move in time
            before = None
        else:
            before = s.get("before") if _num(s.get("before")) and s.get("before") > 0 else None
        seen.add(str(item))
        out.append((b["verdict"], str(item), str(s.get("title", item)), before, float(after)))
    return out


def stale(action, before, after, now):
    """Why this call no longer holds at price `now`, else None."""
    if not _num(now) or now <= 0:
        return None
    shift = (now / after - 1) * 100
    if before is None or before == after:
        if action == "sell" and shift <= -NO_MOVE_SHIFT: return f"down {abs(shift):.0f}% since the show's data"
        if action in ("buy", "flip") and shift >= NO_MOVE_SHIFT: return f"up {shift:.0f}% since the show's data"
        return None
    move = after - before
    given = (after - now) / move          # 1.0 = all the way back to where the story started
    if given >= GIVE_BACK and abs(shift) >= MIN_SHIFT:
        # A sell call came from a rise (or a price above its average), a buy call from a fall; either way the reason is gone.
        if (action == "sell" and move > 0) or (action in ("buy", "flip") and move < 0):
            return f"{'down' if shift < 0 else 'up'} {abs(shift):.0f}% since the show's data, {given * 100:.0f}% of its move gone"
    return None


def check(timeline, latest, now):
    """(held, lines). latest: the snapshot {"t": unix seconds, "items": {id: [_, market, ...]}}; None if unreadable."""
    todo = calls(timeline)
    if not todo:
        return False, ["no buy, sell or flip call in this show"]
    if not latest or not _num(latest.get("t")):
        return False, ["prices could not be read, so the calls were not checked (posted anyway)"]
    age = now.timestamp() - latest["t"]
    if not 0 <= age <= MAX_AGE_H * 3600:
        return False, [f"the latest prices are {age / 3600:.1f} h old, so the calls were not checked (posted anyway)"]
    items, lines, held = latest.get("items") or {}, [], False
    for action, item, title, before, after in todo:
        row = items.get(item)
        price = row[1] if isinstance(row, list) and len(row) > 1 else None
        why = stale(action, before, after, price)
        if why:
            held = True
            lines.append(f"{title}: Grix says {action}, aired at {_gold(after)}, now {_gold(price)} ({why})")
        else:
            lines.append(f"{title}: {action} still holds" + (f" ({_gold(after)} aired, {_gold(price)} now)" if _num(price) else " (no price now)"))
    return held, lines


def _gold(copper):
    if not _num(copper): return "?"
    g, s, c = int(copper // 10000), int(copper // 100 % 100), int(copper % 100)
    return f"{g}g {s:02d}s" if g else f"{s}s {c:02d}c"


# The same data file produce.py reads (produce.BASE, produce.HOUSE). Read here with the standard library only: the publish
# and catch-up jobs install no Pillow, and importing produce (which imports render, which needs Pillow) failed there on
# Dec 23 with ModuleNotFoundError, so no call was checked.
DATA_BASE, HOUSE = "https://data.kcaron.top/", 113
MAX_BYTES = 24 * 1024 * 1024


def _fetch(path):
    import time, urllib.request
    for i in range(3):
        try:
            req = urllib.request.Request(DATA_BASE + path + "?t=" + str(int(time.time()) // 60),
                                         headers={"User-Agent": "GoldCandleMedia/1.0", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=35) as res:
                data = res.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES: raise ValueError("data file too large")
            return json.loads(data)
        except (OSError, ValueError):
            if i == 2: raise
            time.sleep(2 ** i)


def latest_prices():
    try:
        return _fetch(f"latest/{HOUSE}.json")
    except Exception as e:   # network, JSON or size: post anyway, say why
        print(f"::warning::Could not read the latest prices ({type(e).__name__}); calls not checked.")
        return None


def check_folder(folder, now=None, latest=None, env=None):
    """(held, lines) for a downloaded show artifact (publication.json + timeline.json)."""
    if not on(env):
        return False, ["fresh check is off (GOLDCANDLE_FRESH_CHECK=off)"]
    tl = pathlib.Path(folder) / "timeline.json"
    if not tl.exists():
        return False, ["no timeline.json in the show, so the calls were not checked"]
    timeline = json.loads(tl.read_text())
    if not calls(timeline):
        return False, ["no buy, sell or flip call in this show"]
    return check(timeline, latest if latest is not None else latest_prices(), now or dt.datetime.now(dt.timezone.utc))


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else "episode"
    held, lines = check_folder(folder)
    print(("HELD: a call is out of date." if held else "Calls checked.") + "\n" + "\n".join("- " + l for l in lines))
    sys.exit(HELD if held else 0)


if __name__ == "__main__":
    main()
