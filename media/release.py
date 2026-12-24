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
From Dec 29 the English weekly (Week in Gold) goes public on Tuesday at 9:50 AM Toronto (Kevin, Dec 24: "in
best world we get them during patch server downtime"): the US servers go down for the weekly maintenance at 7 AM Pacific, 10 AM
Toronto, for an hour and longer in a big patch week. The French one (Semaine en Or) goes public at noon that day (Kevin,
Dec 24: "semaine en or fix so it airs at an optimal time tuesday noonish"). Both are made in the night from a week that
closes at 05:00 UTC (weekly_early.py) and held until then; one that is finished later goes public at once.
From Dec 25 the daily, raid prep and the faction show start in the afternoon and evening with the newest prices (media/live_day.py;
Kevin, Dec 24: "move all three but make sure information doesnt start stalle to long") and are never held, not even at night.
The publish job skips a show that is held for the morning; the catch-up job (media/catch_up.py, every 30 minutes) posts
it once 7 AM has passed.

The repository variable GOLDCANDLE_RELEASE_TIMES=off drops the night hold too (every show posts the moment it is ready).

    python media/release.py episode/publication.json   -> prints the release time (or "now") and exits 0
"""
from __future__ import annotations
import datetime as dt, json, os, re, sys
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_day   # noqa: E402  the daily, raid prep and faction show from Dec 25: late start, fresh prices, never held

TORONTO = ZoneInfo("America/Toronto")
REGULAR = ("daily", "raid", "weekly", "gap")   # alert and news: always at once
HOLD = (7, 0)   # Toronto: a regular show finished before 7 AM goes public at 7 AM
# Minutes from a show's start to its finished video when recent runs say nothing (show_status.py render_minutes).
MINUTES = {"daily": 150, "raid": 150, "weekly": 180, "gap": 150}
# The weeklies at the Tuesday maintenance (see above): from this reset day on, the week the shows tell ends at this UTC hour on
# the reset day (collector/weekly-early.ts EARLY_HOUR_UTC), is ready half an hour later, and goes public at WEEKLY_PUBLIC.
WEEKLY_EARLY_FROM = "2026-12-29"
WEEKLY_END_HOUR = 5
WEEKLY_READY = (5, 30)      # UTC: earliest start of the English weekly
WEEKLY_START_BY = (12, 0)   # UTC: starting later, even a slow render (3 hours) would miss the maintenance
WEEKLY_PUBLIC = (9, 50)     # Toronto: posting takes a few minutes, so it is up when the servers go down
WEEKLY_PUBLIC_FR = (12, 0)  # Toronto: Semaine en Or
EP = re.compile(r"^goldcandle-\d+-([a-z]+)-(\d{4}-\d{2}-\d{2}(?:-fr)?)")


def on(env=None):
    return (env if env is not None else os.environ).get("GOLDCANDLE_RELEASE_TIMES", "on").strip().lower() != "off"


def early_weekly(key):
    """True for a weekly key (the reset day, with or without the French -fr) whose shows are made for the maintenance."""
    try:
        day = dt.date.fromisoformat(str(key)[:10])
    except ValueError:
        return False
    return day.weekday() == 1 and day.isoformat() >= WEEKLY_EARLY_FROM


def weekly_early_end(key):
    """When the early week keyed `key` ends (aware datetime, UTC)."""
    return dt.datetime.combine(dt.date.fromisoformat(key[:10]), dt.time(WEEKLY_END_HOUR), dt.timezone.utc)


def weekly_public(key):
    """When the weekly of this key goes public (aware datetime, UTC), summer and winter: 9:50 AM Toronto on its reset day,
    the French one (key ending in -fr) at noon."""
    at = WEEKLY_PUBLIC_FR if key.endswith("-fr") else WEEKLY_PUBLIC
    return dt.datetime.combine(dt.date.fromisoformat(key[:10]), dt.time(*at), TORONTO).astimezone(dt.timezone.utc)


def release_at(kind, made_at, env=None, key=""):
    """When a show of this kind, finished at made_at (aware datetime), goes public; None means at once. A regular show
    finished between midnight and 7 AM Toronto waits until 7 AM that morning; any other time it goes out at once. A weekly
    (key: its reset day) finished before its Tuesday time waits for it."""
    if not on(env) or kind not in REGULAR or live_day.live(kind, key):
        return None
    if kind == "weekly" and early_weekly(key) and made_at < weekly_public(key):
        return weekly_public(key)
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
    at = release_at(m.group(1), stamp, env, m.group(2))
    return at if at and now < at else None


# When each regular show may start, in UTC (studio3d/show_pick.py: START and the recap times in candidates), and on which
# weekdays (0 = Monday). Until Dec 24 for the daily, raid prep and the faction show (then media/live_day.py START). The daily and the weekly start when their recap is ready (the French weekly right after the English).
STARTS = {"daily": ((12, 30), range(7)), "weekly": (WEEKLY_READY, (1,)), "raid": ((14, 30), (1, 4)), "gap": ((21, 30), (6,))}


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
            start = live_day.start(kind, day.isoformat()) if live_day.live(kind, day.isoformat()) else dt.datetime.combine(day, dt.time(h, m), dt.timezone.utc)
            if day.weekday() in days and start > now:
                done = start + dt.timedelta(minutes=minutes[kind])
                out.append({"kind": kind, "start": iso(start), "release": iso(release_at(kind, done, key=day.isoformat()) or done)})
                break
    return sorted(out, key=lambda x: x["start"])


if __name__ == "__main__":
    md = json.load(open(sys.argv[1], encoding="utf-8"))
    w = waiting(md, dt.datetime.now(dt.timezone.utc), made_at=dt.datetime.now(dt.timezone.utc))
    print(w.isoformat() if w else "now")
