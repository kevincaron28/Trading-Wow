"""The daily, raid prep and faction shows start late with fresh prices and post the moment they are finished (Kevin, Dec 24:
"move all three but make sure information doesnt start stalle to long if a show stayts a couple hours without posting after
rendering prices because useless").

From the day FROM (Toronto) each of them starts at START, reads the newest prices then, and is never held afterwards, so its
prices are only as old as its render: one to two and a half hours on GitHub, whatever made it start late.
  * raid prep, Tuesday and Friday: starts 2:35 PM, public about 4 to 5 PM, before raid night;
  * faction show, Sunday: starts 3:35 PM, public about 5 to 6 PM;
  * daily: starts 5:35 PM, public about 7 to 8 PM, when most gold changes hands on US PvP Horde (hourly sales, Nov 20 to Dec 23).
Minute 35: Blizzard's prices refresh around :15, the collector has them out by :35 and signals the shows around :45.

The times are Toronto's, summer and winter. A show that is due goes before a price alert or a news Short.

No show is skipped for starting late (Kevin, Dec 24: "make sure shows are not skipped even if they dont start on time"). It
stays due, past midnight too, until the next show of its kind may start (is_open): the daily for 24 hours, raid prep until the
next raid day's, the faction show for a week. Whenever it does start, it reads the prices of that moment. Its key stays its own
day, so it is made and posted once and the next one is still made. Only a show that nothing could make all that time is
replaced by the next; Kevin has had an alert about it since two hours after its start (studio3d/show_pick.py skip_alert,
studio3d/render_watch.py missed).

The published daily recap ends at 7 AM Toronto, so the daily and raid prep read their own 24 hours up to the newest snapshot
(collector/live-day.ts, the published recap's own rules), built on the show's runner. The faction show already reads the latest
prices. The app, Discord and the podcasts keep the published recap, so their figures differ from the evening show's.
"""
from __future__ import annotations
import datetime as dt, json, pathlib
from zoneinfo import ZoneInfo

UTC, TORONTO = dt.timezone.utc, ZoneInfo("America/Toronto")
FROM = "2026-12-25"
START = {"raid": (14, 35), "gap": (15, 35), "daily": (17, 35)}
DAYS = {"raid": (1, 4), "gap": (6,), "daily": range(7)}   # 0 = Monday
RAID_ON = (19, 0)   # Toronto: raid prep with prices from here on is up when the raid is on or over, so it doesn't say "tonight"
MAX_AGE_H = 3       # hours: older prices never start a show (collector/live-day.ts MAX_AGE_H)
RESUME_H = 2        # a stopped show older than this starts over with fresh prices (studio3d/render_resume.py)
LATE_MIN = 195      # minutes from the start after which a show that isn't up is late (studio3d/render_watch.py)
HOUSE = 113


def live(kind, key):
    """True for a show of this kind and day that is made this way."""
    try:
        day = dt.date.fromisoformat(str(key))
    except ValueError:
        return False
    return kind in START and day.isoformat() >= FROM and day.weekday() in DAYS[kind]


def today(now):
    """The day in Toronto, YYYY-MM-DD: the key of a show started now."""
    return now.astimezone(TORONTO).date().isoformat()


def on(now):
    """Whether the shows run on these times yet."""
    return today(now) >= FROM


def _at(key, hm):
    return dt.datetime.combine(dt.date.fromisoformat(key), dt.time(*hm), TORONTO).astimezone(UTC)


def start(kind, key):
    """When this show may start (aware datetime, UTC)."""
    return _at(key, START[kind])


def closes(kind, key):
    """When the next show of this kind may start, and takes this one's place if it still isn't made."""
    day = dt.date.fromisoformat(key)
    return start(kind, next(d.isoformat() for d in (day + dt.timedelta(days=i) for i in range(1, 9)) if d.weekday() in DAYS[kind]))


def is_open(kind, key, now):
    """Whether this show may be made now: from its start until the next one's, however late."""
    return live(kind, key) and start(kind, key) <= now < closes(kind, key)


def current(kind, now):
    """The day (key) of the show of this kind that may be made now, today's or an earlier one's, or None before the first."""
    day = dt.date.fromisoformat(today(now))
    return next((k for k in ((day - dt.timedelta(days=i)).isoformat() for i in range(8)) if is_open(kind, k, now)), None)


def show_date(end):
    """The date on screen and in the title: the Toronto day the prices (end, unix time) are from, as "Prices as of" says, also for
    a show made after midnight (studio3d/show3d.py header_date and media/thumbnail.py data_day go by the same day)."""
    return dt.datetime.fromtimestamp(end, UTC).astimezone(TORONTO).date()


def raid_on(key, end):
    """True for a raid prep whose prices (end, unix time) are from raid time or later."""
    return live("raid", key) and end >= _at(key, RAID_ON).timestamp()


def valid(recap, key, now=None):
    """A live day's file for this key: 24 whole hours up to the newest prices, read while
    that day's shows may be made, and not too long ago."""
    if not (isinstance(recap, dict) and recap.get("live") is True and recap.get("kind") == "daily" and recap.get("key") == key
            and recap.get("house") == HOUSE and live("daily", key)): return False
    end, begin = recap.get("end"), recap.get("start")
    if not isinstance(end, int) or end % 3600 or begin != end - 86400: return False
    at = dt.datetime.fromtimestamp(end, UTC)   # raid prep starts first that day and may be made longest
    raid = live("raid", key)
    if not start("raid" if raid else "daily", key) - dt.timedelta(hours=MAX_AGE_H + 0.5) <= at < closes("raid" if raid else "daily", key): return False
    return now is None or 0 <= now.timestamp() - end <= (MAX_AGE_H + 0.5) * 3600   # half an hour for the plan itself


def build(key, out, now):
    """Builds the live day into `out`. Returns "" or why not."""
    import weekly_early
    why = weekly_early.from_data("live-day.ts", key, out, now)
    if why: return why
    try: ok = valid(json.loads(pathlib.Path(out).read_text()), key, now)
    except (OSError, ValueError): ok = False
    return "" if ok else "the built day isn't the one asked for"


def recap_file(key, folder, now, make=build):
    """(path or None, reason): the last 24 hours for this day's shows, built once per run."""
    folder = pathlib.Path(folder); folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"live-{key}.json"
    if out.is_file(): return out, ""
    why = make(key, out, now)
    if why:
        out.unlink(missing_ok=True); return None, why
    return out, ""
