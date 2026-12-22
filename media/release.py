"""When each GoldCandle show goes public (Kevin, Dec 22: "optimise release schedule with raid times and popular watch time
periods, calculate the render time", then "some information will be out of date depending on the show and release times").

Shows render as soon as their data is ready (studio3d/show_pick.py START: daily 7:30 AM, raid prep Tuesday and Friday
9:30 AM, weekly Tuesday 10:30 AM, faction show Sunday 4:30 PM, Toronto time), one at a time. Measured Dec 20 to 22, a
short show takes about 60 to 80 minutes from start to finished video with Kevin's PC helping (long ones took 100 to 190).

RELEASE (Toronto time) keeps the figures fresh: the daily at 11 AM and raid prep at noon (both from the recap that ends at
7 AM, so 4 to 5 hours old when they air, and raid prep is out well before raid night); the faction show Sunday 7 PM (its
prices are read at 4:30 PM); the weekly recap Tuesday 8 PM (a reset-to-reset week, nothing in it says "today", so it keeps
the evening, when Shorts are watched most: Buffer's study of 1.8 million YouTube videos puts Shorts' best hours at 6 to 11
PM). Price alerts and Blizzard news are news: they post the moment they are ready. Before Dec 22 the daily aired at 6 PM
(11 hours after its data) and raid prep at 4:30 PM (9 and a half). media/fresh_check.py still holds a show whose buy or
sell call no longer matches the latest prices.
A show whose release time has passed (a late render) posts at once. The publish job skips a show whose time hasn't come;
the catch-up job (media/catch_up.py, every 30 minutes) posts it once its time has passed.

The repository variable GOLDCANDLE_RELEASE_TIMES=off goes back to posting the moment a show is ready.

    python media/release.py episode/publication.json   -> prints the release time (or "now") and exits 0
"""
from __future__ import annotations
import datetime as dt, json, os, re, sys
from zoneinfo import ZoneInfo

TORONTO = ZoneInfo("America/Toronto")
RELEASE = {"raid": (12, 0), "daily": (11, 0), "weekly": (20, 0), "gap": (19, 0)}   # Toronto time; alert and news: at once
EP = re.compile(r"^goldcandle-\d+-([a-z]+)-(\d{4}-\d{2}-\d{2})")


def on(env=None):
    return (env if env is not None else os.environ).get("GOLDCANDLE_RELEASE_TIMES", "on").strip().lower() != "off"


def release_at(kind, made_at, env=None):
    """When a show of this kind, finished (or picked) at made_at (aware datetime), goes public; None means at once.
    It is the first release time at or after the show's start day in Toronto: a daily finished at 8:40 AM goes out at
    11 AM the same day; one finished at noon (a late render) is already past its time and goes out at once."""
    if not on(env) or kind not in RELEASE:
        return None
    local = made_at.astimezone(TORONTO)
    h, m = RELEASE[kind]
    return dt.datetime.combine(local.date(), dt.time(h, m), TORONTO).astimezone(dt.timezone.utc)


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


def schedule(now=None):
    """The next start and release of each regular show, for the owner dashboard (UTC ISO strings), soonest first."""
    now = now or dt.datetime.now(dt.timezone.utc)
    iso = lambda t: t.astimezone(dt.timezone.utc).isoformat().replace("+00:00", "Z")
    out = []
    for kind, ((h, m), days) in STARTS.items():
        for i in range(9):
            day = now.date() + dt.timedelta(days=i)
            start = dt.datetime.combine(day, dt.time(h, m), dt.timezone.utc)
            if day.weekday() in days and start > now:
                out.append({"kind": kind, "start": iso(start), "release": iso(release_at(kind, start) or start)})
                break
    return sorted(out, key=lambda x: x["start"])


if __name__ == "__main__":
    md = json.load(open(sys.argv[1], encoding="utf-8"))
    w = waiting(md, dt.datetime.now(dt.timezone.utc), made_at=dt.datetime.now(dt.timezone.utc))
    print(w.isoformat() if w else "now")
