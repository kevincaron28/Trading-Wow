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

Kevin, Dec 23: "the post shouldn't hold because price movement is very rapid in WoW Forever". So a call that no longer fits
never holds a show. The show posts on time, and the posting copy says what changed (annotate):

  * every YouTube description and TikTok caption says when the show's prices are from ("Prices as of 7:00 AM ET, Dec 23"),
    the same moment the price cards show (media/broadcast_v2.py prices_as_of);
  * a call whose price has moved adds "Price has moved since this show: <item> is now <price> (the show had <price>)" to the
    description and caption, and the same words as a comment from the channel under the YouTube video (media/publish.py).
    YouTube offers no way for an app to pin a comment, so pinning it stays a tap in YouTube Studio.

A show is held only when the price data itself is bad: the latest snapshot can't be read, or it is more than MAX_AGE_H
hours old. Then the catch-up job (media/catch_up.py) opens one issue for Kevin and checks again every half hour; it posts
by itself once prices can be read again, or when Kevin closes the issue as completed ("post it anyway"); "close as not
planned" skips the show. A show that has already gone out on one platform is never held for the others.

The repository variable GOLDCANDLE_FRESH_CHECK=off turns it off.

    python media/fresh_check.py episode/      -> exit 0 (posts; notes written into publication.json), 3 (held), prints why
"""
from __future__ import annotations
import datetime as dt, json, os, pathlib, sys

GIVE_BACK = 0.5        # share of the story's move given back
MIN_SHIFT = 10.0       # percent from the aired price, so small moves on a quiet item never hold a show
NO_MOVE_SHIFT = 15.0   # percent, for a call with no "before" price
MAX_AGE_H = 6          # older than this, the price data is broken: the show waits (Kevin, Dec 23)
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
    """(held, lines, moved). latest: the snapshot {"t": unix seconds, "items": {id: [_, market, ...]}}; None if unreadable.
    held is True only for bad price data. moved: [(title, action, aired copper, copper now)] for calls that no longer fit."""
    todo = calls(timeline)
    if not todo:   # a show with no call to check (news, or wait and skip calls) never waits for prices
        return False, ["no buy, sell or flip call in this show"], []
    if not latest or not _num(latest.get("t")):
        return True, ["the latest prices could not be read, so the show waits until they can (bad price data)"], []
    age = now.timestamp() - latest["t"]
    if not -600 <= age <= MAX_AGE_H * 3600:
        return True, [f"the latest prices are {age / 3600:.1f} h old, so the show waits for fresh ones (bad price data)"], []
    items, lines, moved = latest.get("items") or {}, [], []
    for action, item, title, before, after in todo:
        row = items.get(item)
        price = row[1] if isinstance(row, list) and len(row) > 1 else None
        why = stale(action, before, after, price)
        if why:
            moved.append((title, action, after, price))
            lines.append(f"{title}: Grix says {action}, aired at {_gold(after)}, now {_gold(price)} ({why}); posted with a price note")
        else:
            lines.append(f"{title}: {action} still holds" + (f" ({_gold(after)} aired, {_gold(price)} now)" if _num(price) else " (no price now)"))
    return False, lines, moved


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


def as_of(md):
    """'Prices as of 7:00 AM ET, Dec 23' from publication.json's data_timestamp_utc, or '' when it has none."""
    if str(md.get("episode_id", "")).split("-")[2:3] == ["news"]:   # Blizzard news has no prices
        return ""
    try:
        from zoneinfo import ZoneInfo
        t = dt.datetime.fromisoformat(md["data_timestamp_utc"]).astimezone(ZoneInfo("America/New_York"))
    except Exception:
        return ""
    if md.get("lang") == "fr" or (md.get("youtube") or {}).get("language") == "fr" or str(md.get("episode_id", "")).endswith("-fr"):
        import french   # the French weekly: "Prix à 10 h 00 HE, 22 déc." (media/french.py)
        return f"Prix à {french.clock(t)}, {french.date(t).rsplit(' ', 1)[0]}"
    return f"Prices as of {t.strftime('%-I:%M %p')} ET, {t.strftime('%b')} {t.day}"


def moved_line(title, after, now):
    return f"Price has moved since this show: {title} is now {_gold(now)} (the show had {_gold(after)})."


MARK = "Prices as of "
MARK_FR = "Prix à "


def annotate(md, moved):
    """Add the posting notes to publication.json's copy (once, so a retry doesn't add them twice). Returns md."""
    notes = [moved_line(t, a, n) for t, _, a, n in moved]
    stamp = as_of(md)
    end = lambda t: t if t.endswith(".") else t + "."   # "22 déc." already ends its sentence
    y, tt = md.get("youtube") or {}, md.get("tiktok") or {}
    if y.get("description") and MARK not in y["description"] and not (MARK_FR in y["description"] and stamp.startswith(MARK_FR)) and (stamp or notes):
        first, _, rest = y["description"].partition("\n")
        y["description"] = "\n".join([first] + notes + ([end(stamp)] if stamp else []) + ([rest] if rest else []))
    if tt.get("caption") and MARK not in tt["caption"] and not (MARK_FR in tt["caption"] and stamp.startswith(MARK_FR)) and (stamp or notes):
        add = " ".join(notes + ([end(stamp)] if stamp else []))
        cap = tt["caption"]; at = cap.find(" #")
        tt["caption"] = (cap[:at] + " " + add + cap[at:]) if at >= 0 else (cap + " " + add)
    if notes:
        y["comment"] = " ".join(notes) + (f" {end(stamp)}" if stamp else "")
    return md


def check_folder(folder, now=None, latest=None, env=None, write=True):
    """(held, lines) for a downloaded show artifact (publication.json + timeline.json). A show that posts gets its notes
    written into its publication.json (annotate) unless write is False; a held one too, so it carries them if it posts
    anyway (Kevin closed the issue, or it went out somewhere else first)."""
    folder = pathlib.Path(folder)
    tl = folder / "timeline.json"
    if not on(env):   # the check is off; the "Prices as of" line still goes in
        held, lines, moved = False, ["fresh check is off (GOLDCANDLE_FRESH_CHECK=off)"], []
    elif not tl.exists():
        held, lines, moved = False, ["no timeline.json in the show, so the calls were not checked"], []
    else:
        held, lines, moved = check(json.loads(tl.read_text()), latest if latest is not None else latest_prices(),
                                   now or dt.datetime.now(dt.timezone.utc))
    pub = folder / "publication.json"
    if write and pub.exists():
        md = json.loads(pub.read_text())
        pub.write_text(json.dumps(annotate(md, moved), indent=2, ensure_ascii=False))
        if as_of(md): lines.append(as_of(md) + " (in the description and caption)")
    return held, lines


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else "episode"
    held, lines = check_folder(folder)
    print(("HELD: the price data is bad." if held else "Calls checked.") + "\n" + "\n".join("- " + l for l in lines))
    sys.exit(HELD if held else 0)


if __name__ == "__main__":
    main()
