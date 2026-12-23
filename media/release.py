"""When each GoldCandle show goes public (Kevin, Dec 22: "optimise release schedule with raid times and popular watch time
periods, calculate the render time", then "some information will be out of date depending on the show and release times",
then "the weekly recap should go out a lot sooner, data will be stale if we push release times far from when videos
finish rendering").

Shows render as soon as their data is ready (studio3d/show_pick.py START: daily 7:30 AM, raid prep Tuesday and Friday
9:30 AM, weekly Tuesday 10:30 AM, faction show Sunday 4:30 PM, Toronto time), one at a time, and go public the moment
they are finished. The one hold is the night: a show finished between midnight and 7 AM Toronto (HOLD) goes public at
7 AM, when people are up. Price alerts and Blizzard news always post the moment they are ready.
Before Dec 23 the regular shows waited for set times (daily 11 AM, raid prep noon, faction show 7 PM, weekly 8 PM); on
Dec 22 the weekly finished around 2 AM and would have waited 18 hours. media/fresh_check.py adds "Prices as of" and any moved
price to the posting copy, and holds a show only while the price data is bad.
The publish job skips a show that is held for the morning; the catch-up job (media/catch_up.py, every 30 minutes) posts
it once 7 AM has passed.

The repository variable GOLDCANDLE_RELEASE_TIMES=off drops the night hold too (every show posts the moment it is ready).

    python media/release.py episode/publication.json   -> prints the release time (or "now") and exits 0
"""
from __future__ import annotations
import datetime as dt, json, os, re, sys
from zoneinfo import ZoneInfo

TORONTO = ZoneInfo("America/Toronto")
REGULAR = ("daily", "raid", "weekly", "gap")   # alert and news: always at once
HOLD = (7, 0)   # Toronto: a regular show finished before 7 AM goes public at 7 AM
# Minutes from a show's start to its finished video when recent runs say nothing (show_status.py render_minutes).
MINUTES = {"daily": 150, "raid": 150, "weekly": 180, "gap": 150}
EP = re.compile(r"^goldcandle-\d+-([a-z]+)-(\d{4}-\d{2}-\d{2})")


def on(env=None):
    return (env if env is not None else os.environ).get("GOLDCANDLE_RELEASE_TIMES", "on").strip().lower() != "off"


def release_at(kind, made_at, env=None):
    """When a show of this kind, finished at made_at (aware datetime), goes public; None means at once. A regular show
    finished between midnight and 7 AM Toronto waits until 7 AM that morning; any other time it goes out at once."""
    if not on(env) or kind not in REGULAR:
        return None
    local = made_at.astimezone(TORONTO)
    if local.time() >= dt.time(*HOLD):
        return None
    return dt.datetime.combine(local.date(), dt.time(*HOLD), TORONTO).astimezone(dt.timezone.utc)


def waiting(md, now, made_at=None, env=None):
    """The release time when this episode must still wait, else None. made_at: when the show was finished (defaults to
    publication.json's render time, else its data time)."""
    m = EP.match(str(md.get("episode_id", "")))
    if not m:
        return None
    stamp = made_at or md.get("rendered_utc") or md.get("data_timestamp_utc")
    if isinstance(stamp, str):
        stamp = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    if stamp is None:
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=dt.timezone.utc)
    at = release_at(m.group(1), stamp, env)
    return at if at and now < at else None


# When each regular show may start, in UTC (studio3d/show_pick.py: START and the recap times in candidates), and on which
# weekdays (0 = Monday). The daily and the weekly start when their recap is ready.
STARTS = {"daily": ((12, 30), range(7)), "weekly": ((15, 30), (1,)), "raid": ((14, 30), (1, 4)), "gap": ((21, 30), (6,))}


def schedule(now=None, minutes=None):
    """The next start and expected public release of each regular show, for the owner dashboard (UTC ISO strings),
    soonest first. The release is the start plus the usual minutes to make it (minutes: median per kind from recent
    runs, else MINUTES), held to 7 AM when that lands in the night."""
    now = now or dt.datetime.now(dt.timezone.utc)
    minutes = {**MINUTES, **(minutes or {})}
    iso = lambda t: t.astimezone(dt.timezone.utc).isoformat().replace("+00:00", "Z")
    out = []
    for kind, ((h, m), days) in STARTS.items():
        for i in range(9):
            day = now.date() + dt.timedelta(days=i)
            start = dt.datetime.combine(day, dt.time(h, m), dt.timezone.utc)
            if day.weekday() in days and start > now:
                done = start + dt.timedelta(minutes=minutes[kind])
                out.append({"kind": kind, "start": iso(start), "release": iso(release_at(kind, done) or done)})
                break
    return sorted(out, key=lambda x: x["start"])


if __name__ == "__main__":
    md = json.load(open(sys.argv[1], encoding="utf-8"))
    w = waiting(md, dt.datetime.now(dt.timezone.utc), made_at=dt.datetime.now(dt.timezone.utc))
    print(w.isoformat() if w else "now")
