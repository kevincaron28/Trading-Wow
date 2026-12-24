"""The daily, raid prep and faction shows start late with fresh prices and post the moment they are finished (Kevin, Dec 24:
"move all three but make sure information doesnt start stalle to long if a show stayts a couple hours without posting after
rendering prices because useless").

From the day FROM (Toronto) each of them starts at START, reads the newest prices then, and is never held afterwards, so its
prices are only as old as its render: one to two and a half hours on GitHub, whatever made it start late.
  * raid prep, Tuesday and Friday: starts 2:35 PM, public about 4 to 5 PM, before raid night;
  * faction show, Sunday: starts 3:35 PM, public about 5 to 6 PM;
  * daily: starts 5:35 PM, public about 7 to 8 PM, when most gold changes hands on US PvP Horde (hourly sales, Nov 20 to Dec 23).
Minute 35: Blizzard's prices refresh around :15, the collector has them out by :35 and signals the shows around :45.

The times are Toronto's, summer and winter. A show that is due goes before a price alert or a news Short. One that couldn't
start by the end of its day (raid prep: 9 PM) isn't made: the next one is fresher.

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
LAST_START = {"raid": (21, 0)}   # else the end of the day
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
    """After this it isn't started any more."""
    if kind in LAST_START: return _at(key, LAST_START[kind])
    return _at((dt.date.fromisoformat(key) + dt.timedelta(days=1)).isoformat(), (0, 0))


def is_open(kind, now):
    key = today(now)
    return live(kind, key) and start(kind, key) <= now < closes(kind, key)


def valid(recap, key, now=None):
    """A live day's file for this key: 24 whole hours that end on that day in Toronto, and not too long ago."""
    if not (isinstance(recap, dict) and recap.get("live") is True and recap.get("kind") == "daily" and recap.get("key") == key
            and recap.get("house") == HOUSE and live("daily", key)): return False
    end, begin = recap.get("end"), recap.get("start")
    if not isinstance(end, int) or end % 3600 or begin != end - 86400: return False
    if today(dt.datetime.fromtimestamp(end, UTC)) != key: return False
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
