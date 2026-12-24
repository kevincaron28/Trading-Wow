"""Starts each podcast's weekly run on time (Dec 24).

GitHub runs a cron only when it can: in this repository the half-hourly catch-up cron ran 4 times in 20 hours on Dec 23-24,
so a podcast with one weekly cron could air hours late or not at all. The collector VM's signal (collector-check, sent at
the end of every collector run) arrives two or three times an hour, so .github/workflows/goldcandle-podcast-start.yml runs this on it
(and on a cron as well), and a show's run is started when all of these hold:

  * its switch file is in the repository (Kevin's yes);
  * its hour has come (GoldCandle Weekly: Tuesday 17:00 UTC, from Dec 29 on; Semaine en Or: Wednesday 10:00 UTC, from Dec 30 on) and less than six days ago (a late week is still made);
  * this week's verified recap is out, and this week's episode is not in the show's feed;
  * no run of it is waiting or in progress on main, and fewer than TRIES have ended since its hour (a failing episode
    isn't started again and again).

So an episode starts once, from this week's recap only. A read that fails starts nothing: the next signal looks again.

Usage: python podcast_start.py [--dry-run]
"""
from __future__ import annotations
import datetime as dt, json, os, pathlib, subprocess as sp, sys, urllib.error

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import podcast_feed as F, podcast_publish as PP  # noqa: E402

UTC = dt.timezone.utc
# Late is still made (Kevin, Dec 24: "make sure shows are not skipped even if they dont start on time"), up to the day before the
# next week's.
WINDOW = dt.timedelta(days=6)
TRIES = 2
# hours after the reset day's midnight UTC; the workflow; its inputs besides the week
# first: the show's first public week (Kevin, Dec 23: GoldCandle Weekly goes public on Tuesday Dec 29; Semaine en Or on
# Wednesday Dec 30, the same week); no earlier one starts.
SHOWS = {"en": dict(after=17, first="2026-12-29", workflow="goldcandle-podcast.yml", inputs={"shorts_sample": "no"}),
         "fr": dict(after=24 + 10, first="2026-12-29", workflow="goldcandle-podcast-fr.yml", inputs={})}


def due(lang, now):
    """(the week's key, when its episode is due) if the show's hour has come within WINDOW, else None."""
    reset = now.date() - dt.timedelta(days=(now.weekday() - 1) % 7)     # the latest Tuesday, today included
    at = dt.datetime.combine(reset, dt.time(0), UTC) + dt.timedelta(hours=SHOWS[lang]["after"])
    return (reset.isoformat(), at) if at <= now < at + WINDOW and reset.isoformat() >= SHOWS[lang]["first"] else None


def missing(e): return isinstance(e, urllib.error.HTTPError) and e.code == 404


def decide(lang, now, on, fetch, runs):
    """(start?, the week, why). fetch(path) reads a public JSON file; runs(workflow, since) lists its runs on main."""
    if not on: return False, None, "switched off"
    d = due(lang, now)
    if not d: return False, None, "not its hour"
    key, at = d
    try: fetch(f"recap/113/weekly-{key}.json")
    except Exception as e: return False, key, f"this week's recap is not out ({type(e).__name__})"  # noqa: BLE001
    try: episodes = fetch(F.SHOWS[lang]["folder"] + "episodes.json")
    except Exception as e:  # noqa: BLE001
        if not missing(e): return False, key, f"the feed could not be read ({type(e).__name__})"
        episodes = []
    if any(x.get("key") == key for x in episodes): return False, key, "already in the feed"
    try: past = runs(SHOWS[lang]["workflow"], at)
    except (sp.SubprocessError, OSError, ValueError, KeyError) as e: return False, key, f"its runs could not be read ({type(e).__name__})"
    if any(x["status"] != "completed" for x in past): return False, key, "a run is under way"
    ended = [x for x in past if x.get("conclusion") != "cancelled"]
    if len(ended) >= TRIES: return False, key, f"{len(ended)} runs ended without an episode; needs a look"
    return True, key, "due"


def gh(*a, body=None):
    return sp.run(["gh", "api", *a], input=body, capture_output=True, text=True, check=True, timeout=60).stdout


def main_runs(workflow, since):
    out = gh(f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/workflows/{workflow}/runs?branch=main&per_page=20")
    at = lambda x: dt.datetime.fromisoformat(x["created_at"].replace("Z", "+00:00"))
    return [x for x in json.loads(out)["workflow_runs"] if at(x) >= since or x["status"] != "completed"]


def start(workflow, inputs, ref="main"):
    gh("-X", "POST", f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/workflows/{workflow}/dispatches", "--input", "-",
       body=json.dumps(dict(ref=ref, inputs=inputs)))


def fetch(path):
    import urllib.request
    req = urllib.request.Request(PP.BASE + path, headers={"User-Agent": "GoldCandle podcast", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=30) as r: return json.loads(r.read())


def main(dry=False):
    now = dt.datetime.now(UTC); bad = 0
    for lang in SHOWS:
        go, key, why = decide(lang, now, PP.switch(lang).exists(), fetch, main_runs)
        print(f"{F.SHOWS[lang]['show']} {key or ''}: {why}" + (" -> starting" if go and not dry else ""), flush=True)
        if "needs a look" in why: print(f"::warning::{F.SHOWS[lang]['show']} {key}: {why}")
        if go and not dry:
            try: start(SHOWS[lang]["workflow"], dict(SHOWS[lang]["inputs"], key=key))
            except sp.CalledProcessError as e: print("::error::could not start:", e.stderr[-300:]); bad = 1
    return bad


if __name__ == "__main__":
    sys.exit(main("--dry-run" in sys.argv[1:]))
