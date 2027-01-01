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
Dec 24: "semaine en or fix so it airs at an optimal time tuesday noonish"). Each starts about three hours before its time
(Kevin, Dec 24: "Start weeklies later"; a finished show that sits for hours has old prices), 6:35 and 8:35 AM, from a week that
closes at 6 AM Toronto (weekly_early.py). Three hours cover the slowest render seen (2 h 50), or a usual one (1 h 20) that
fails and is made again. One that is ready early is held until its time; one that is late goes public the moment it is finished.
From Dec 25 the daily, raid prep and the faction show start in the afternoon and evening with the newest prices (media/live_day.py;
Kevin, Dec 24: "move all three but make sure information doesnt start stalle to long") and are never held, not even at night.
The publish job skips a show that is held for the morning; the catch-up job (media/catch_up.py, every 30 minutes) posts
it once 7 AM has passed.

The repository variable GOLDCANDLE_RELEASE_TIMES=off drops the night hold too (every show posts the moment it is ready).

    python media/release.py episode/publication.json   -> prints the release time (or "now") and exits 0
    python media/release.py episode/publication.json --wait   -> the same, but a show due within SOON_MIN minutes is waited for
"""
from __future__ import annotations
import datetime as dt, json, os, re, sys, time
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_day   # noqa: E402  the daily, raid prep and faction show from Dec 25: late start, fresh prices, never held

TORONTO = ZoneInfo("America/Toronto")
REGULAR = ("daily", "raid", "weekly", "gap")   # alert and news: always at once
HOLD = (7, 0)   # Toronto: a regular show finished before 7 AM goes public at 7 AM
# Minutes from a show's start to its finished video when recent runs say nothing (show_status.py render_minutes).
MINUTES = {"daily": 150, "raid": 150, "weekly": 180, "gap": 150}
# The weeklies at the Tuesday maintenance (see above): from this reset day on, the week the shows tell ends at this hour on the
# reset day (collector/weekly-early.ts EARLY_HOUR). All Toronto times, summer and winter, as the maintenance moves with the clocks.
# Minute 35: the hour's prices are out by :43 and the collector signals the shows around :46.
WEEKLY_EARLY_FROM = "2026-12-29"
WEEKLY_END_HOUR = 6
WEEKLY_START = (6, 35)      # earliest start of the English weekly
WEEKLY_START_FR = (8, 35)   # and of Semaine en Or, which waits for the English one
WEEKLY_PUBLIC = (9, 50)     # posting takes a few minutes, so it is up when the servers go down
WEEKLY_PUBLIC_FR = (12, 0)
SOON_MIN = 8                # a show finished this close to its time waits in its own publish job (soon)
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
    return _tuesday(key, (WEEKLY_END_HOUR, 0))


def _tuesday(key, hm):
    return dt.datetime.combine(dt.date.fromisoformat(key[:10]), dt.time(*hm), TORONTO).astimezone(dt.timezone.utc)


def weekly_start(key):
    """When the weekly of this key may start (aware datetime, UTC): 6:35 AM Toronto on its reset day, the French one 8:35."""
    return _tuesday(key, WEEKLY_START_FR if key.endswith("-fr") else WEEKLY_START)


def weekly_public(key):
    """When the weekly of this key goes public (aware datetime, UTC), summer and winter: 9:50 AM Toronto on its reset day,
    the French one (key ending in -fr) at noon."""
    return _tuesday(key, WEEKLY_PUBLIC_FR if key.endswith("-fr") else WEEKLY_PUBLIC)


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


def soon(at, now):
    """Seconds a show finished just before its time waits in its publish job, else 0: the catch-up job, which posts the held
    ones, starts only every 20 to 40 minutes and could miss the minute."""
    left = (at - now).total_seconds() if at else 0
    return left if 0 < left <= SOON_MIN * 60 else 0


# When each regular show may start, in UTC (studio3d/show_pick.py: START and the recap times in candidates), and on which
# weekdays (0 = Monday). Until Dec 24 for the daily, raid prep and the faction show (then media/live_day.py START). From Dec 29 the weekly: weekly_start.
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
            start = live_day.start(kind, day.isoformat()) if live_day.live(kind, day.isoformat()) else weekly_start(day.isoformat()) if kind == "weekly" and early_weekly(day.isoformat()) else dt.datetime.combine(day, dt.time(h, m), dt.timezone.utc)
            if day.weekday() in days and start > now:
                done = start + dt.timedelta(minutes=minutes[kind])
                out.append({"kind": kind, "start": iso(start), "release": iso(release_at(kind, done, key=day.isoformat()) or done)})
                break
    # Semaine en Or, the French weekly, has its own line: two hours after the English one starts. An older dashboard skips a kind it doesn't know.
    for i in range(9):
        key = (now.date() + dt.timedelta(days=i)).isoformat() + "-fr"
        if early_weekly(key) and weekly_start(key) > now:
            done = weekly_start(key) + dt.timedelta(minutes=minutes["weekly"])
            out.append({"kind": "weekly-fr", "start": iso(weekly_start(key)), "release": iso(release_at("weekly", done, key=key) or done)})
            break
    return sorted(out, key=lambda x: x["start"])


if __name__ == "__main__":
    md = json.load(open(sys.argv[1], encoding="utf-8"))
    now = dt.datetime.now(dt.timezone.utc)
    w = waiting(md, now, made_at=now)
    if "--wait" in sys.argv and soon(w, now):   # a few minutes early: wait here, then it is time
        time.sleep(soon(w, now) + 1); w = None
    print(w.isoformat() if w else "now")
