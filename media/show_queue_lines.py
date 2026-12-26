"""Two lines for the live shows (media/ROADMAP.md F18): scheduled shows in one, price alerts and news in the other, so a
news Short never waits behind the daily and the daily never waits behind a news Short.

goldcandle-studio3d-show.yml puts each automatic run in one line (its own concurrency group) by the signal that started it.
show_pick.py --line picks only that line's kinds, so both lines can never pick the same show. Within a line everything is as
before: one show at a time, the most urgent first. Repository variable GOLDCANDLE_TWO_LINES=off puts them back in one line.

The collector's signal (collector-check) and the hourly schedule start the scheduled line; goldcandle-news-start.yml passes
the signal on as goldcandle-news-check, which starts the news line, and so does goldcandle-alert (a breaking alert is due).
GitHub lists that signal as the run's title, so everything that lists the show workflow's runs can tell the lines apart.

Usage: python media/show_queue_lines.py machines --line news   -> prints how many render machines this run may hold
       (env GH_TOKEN, GITHUB_REPOSITORY, GITHUB_RUN_ID)
"""
import argparse, json, os, subprocess

NEWS_KINDS = ("alert", "news")
NEWS_EVENT, SHOWS_EVENT = "goldcandle-news-check", "collector-check"
NEWS_TITLES = (NEWS_EVENT, "goldcandle-alert")
WORKFLOW = "goldcandle-studio3d-show.yml"
AUTO = ("schedule", "repository_dispatch")
# GitHub Pro runs 40 jobs at once across Kevin's repos. A show alone renders on 30. A news Short that starts while a scheduled
# show still has pictures to render takes the 10 left over, so the scheduled show (set posting time) is never slowed down.
MACHINES, BESIDE_A_SHOW = 30, 10


def on():
    return os.environ.get("GOLDCANDLE_TWO_LINES", "").strip().lower() != "off"


def has(line, kind):
    """Whether this line makes this kind of show; "all" (one line, or a hand-started pick) makes every kind."""
    return line not in ("news", "shows") or (kind in NEWS_KINDS) == (line == "news")


def kind_of(episode):
    """goldcandle-113-<kind>-<key> -> kind."""
    return (str(episode or "").split("-", 3) + ["", "", ""])[2]


def of(run):
    """"news" or "shows" for an automatic run; "all" while the shows are in one line."""
    return "all" if not on() else "news" if run.get("display_title") in NEWS_TITLES else "shows"


def same(run, runs):
    """The runs of this run's own line, so a news run that worked never closes an alert about the daily, and the reverse."""
    return [r for r in runs if of(r) == of(run)]


def event_for(run):
    """The signal that starts this run's line again."""
    return NEWS_EVENT if of(run) == "news" else SHOWS_EVENT


def rendering(jobs):
    """True while a run that has a show still needs render machines: its "Show:" job exists and its video isn't being put
    together yet."""
    live = [j for j in jobs if j.get("conclusion") != "skipped"]
    return any(j["name"].startswith("Show: ") for j in live) and not any(j["name"] == "compose" for j in live)


def machines(line, jobs_of_shows):
    """Render machines for a run of this line; jobs_of_shows: the job lists of the scheduled line's runs going now."""
    return BESIDE_A_SHOW if line == "news" and any(rendering(j) for j in jobs_of_shows) else MACHINES


def _gh(path):
    r = subprocess.run(["gh", "api", path], capture_output=True, text=True)
    if r.returncode != 0: raise RuntimeError(r.stderr.strip()[:200])
    return json.loads(r.stdout)


def main():
    p = argparse.ArgumentParser(); sub = p.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("machines"); m.add_argument("--line", default="all"); a = p.parse_args()
    n = MACHINES
    if a.line == "news":
        repo, me = os.environ["GITHUB_REPOSITORY"], os.environ.get("GITHUB_RUN_ID", "")
        try:
            runs = _gh(f"repos/{repo}/actions/workflows/{WORKFLOW}/runs?status=in_progress&per_page=30")["workflow_runs"]
            going = [r for r in runs if r.get("event") in AUTO and str(r["id"]) != me and of(r) == "shows"]
            n = machines("news", [_gh(f"repos/{repo}/actions/runs/{r['id']}/jobs?per_page=100")["jobs"] for r in going])
        except (RuntimeError, KeyError, ValueError):
            pass   # can't tell: the usual number, and GitHub shares the machines out
    print(n)


if __name__ == "__main__":
    main()
