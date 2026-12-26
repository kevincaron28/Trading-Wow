"""Watches GoldCandle's scheduled episode renders so a slow or broken render can't quietly miss its slot (Dec 18).

Every 15 minutes (.github/workflows/goldcandle-render-watch.yml) it looks at the scheduled and collector-started runs
of the live show and the 3D episode workflow on main:
  - a render part running longer than PART_LIMIT_MIN, or any job waiting for a runner longer than QUEUE_LIMIT_MIN:
    behind pace or stuck -> alert issue for Kevin;
  - a live show that failed: a new run is started (collector-check), which picks up the finished parts and renders only
    the missing ones (render_resume.py), at most MAX_SHOW_TRIES times in TRIES_WINDOW_H hours;
  - a 3D episode run that failed (not cancelled) on its first attempt: re-run its failed jobs, and tell Kevin; when only render
    parts failed (a GitHub machine that dropped out, Dec 21), a second time if the first retry fails too. A failed
    publish job is never re-run (Dec 19: a TikTok sign-in failure re-ran publish and the Blizzard news episode went up
    on YouTube twice); it gets an alert instead, and media/publish.py also refuses a second upload of an episode;
  - a run whose retry failed too: alert issue (nothing posts).
A re-run waits in the shows' one-at-a-time queue, so newer runs still waiting or just started are cancelled first
(in_the_way): they would make the same show again from scratch.
Alert issues carry the label goldcandle-alert and are assigned to the repository owner, so GitHub notifies him at once.
One issue per run; later problems on the same run are added as comments, each problem once.

It also catches a show that never posted (Dec 21: Kevin asked that no show be missed). Once a show's expected time has
passed (EXPECTED, UTC) and YouTube has no "posted" record for it and no live-show run is going, it starts the show again
once (a collector-check signal, the same one the collector VM sends) and opens an alert issue; if it still hasn't posted
an hour later, the issue gets a second note so Kevin knows it needs a look.

It also answers, before a show renders, whether there is time for one retry before the episode's Post by time
(deadline subcommand, used by the show's plan job).

It closes alert issues that no longer need Kevin (tidy): the show they were about posted after all, the run they were about
never had a show and a later run worked, or they are more than three days old. Each live-show run names its show in a
"Show: <kind> <key> | <title>" job.

A run that stops in its plan job, before any show is made, is started again without an alert the first time (Dec 25: two
stalled downloads, no show due either time, each restart fine a minute later, and both alerts stayed red on Kevin's
dashboard). A second one in a row opens the alert. A show that is due is
still watched by its own time (missed).

Usage:  python studio3d/render_watch.py scan [--dry]    (env GH_TOKEN, GITHUB_REPOSITORY, OWNER)
        python studio3d/render_watch.py tidy [--dry]
        python studio3d/render_watch.py deadline --publication show/publication.json --kind raid --est-minutes 95
"""
import argparse, datetime as dt, json, os, pathlib, re, subprocess, sys, urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "media"))
import french, live_day, release, show_queue_lines as QL   # noqa: E402  the evening shows' and the Tuesday weeklies' times (Kevin, Dec 24)

WATCHED = ("goldcandle-studio3d-show.yml", "goldcandle-studio3d-episode.yml")
NAMES = {"goldcandle-studio3d-show.yml": "live show", "goldcandle-studio3d-episode.yml": "3D episode"}
PART_LIMIT_MIN = 120      # matches render_budget.PART_LIMIT_MIN: no planned part should run this long
STEP_LIMIT_MIN = 60       # any other job (plan, prepare, stage, compose, publish)
PC_WATCH_LIMIT_MIN = 190  # pc-watch waits for the PC's frames (render_split.TOTAL_MIN plus the downloads)
QUEUE_LIMIT_MIN = 45      # waiting for a runner
LOOKBACK_H = 2            # finished runs this recent are checked for failures (the watch runs every 15 min)
MARK = "goldcandle-render-alert"


def ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def mins(a, b):
    return (b - a).total_seconds() / 60.0


def problems(run, jobs, now):
    """What is wrong with one run, as (code, sentence) pairs. Pure: no network."""
    out = []
    if run["status"] != "completed":
        # A show's parts wait in line for its 15 runners, so one that waits is only stuck when the line itself stands still.
        ours = [j for j in jobs if j["name"].startswith("render") and "goldcandle-render" not in (j.get("labels") or [])]
        moving = any(j["status"] == "in_progress" for j in ours) or any(
            j["status"] == "completed" and j.get("completed_at") and mins(ts(j["completed_at"]), now) < QUEUE_LIMIT_MIN for j in ours)
        for j in jobs:
            name = j["name"]
            if j["status"] == "in_progress" and j.get("started_at"):
                limit = PART_LIMIT_MIN if name.startswith("render") else PC_WATCH_LIMIT_MIN if name == "pc-watch" else STEP_LIMIT_MIN
                m = mins(ts(j["started_at"]), now)
                if m > limit:
                    out.append((f"slow:{name}", f"{name} has been running {m:.0f} min (limit {limit} min), so it is behind pace."))
            elif j["status"] in ("queued", "waiting", "pending") and j.get("created_at"):
                m = mins(ts(j["created_at"]), now)
                if m > QUEUE_LIMIT_MIN and not (moving and j in ours):
                    where = "Kevin's PC" if "goldcandle-render" in (j.get("labels") or []) else "a runner"
                    out.append((f"stuck:{name}", f"{name} has waited {m:.0f} min for {where}."))
    elif run.get("conclusion") == "failure":
        failed = [j["name"] for j in jobs if j.get("conclusion") == "failure"]
        if failed:
            out.append((f"failed:{run.get('run_attempt', 1)}", "Failed: " + ", ".join(failed[:6]) + ("" if len(failed) <= 6 else f" and {len(failed) - 6} more") + "."))
    return out


def decide(run, jobs, now):
    """{'problems': [...], 'rerun': bool} for one run."""
    # A show that posted is done, whatever else in the run failed (Dec 22: a render machine that dropped out after the
    # same run had rendered that part again). Restarting it would only make the show a second time.
    if run["status"] == "completed" and any(j["name"] == "publish" and j.get("conclusion") == "success" for j in jobs):
        return {"problems": [], "rerun": False}
    p = problems(run, jobs, now)
    attempt = int(run.get("run_attempt", 1))
    failed = [j["name"] for j in jobs if j.get("conclusion") == "failure"]
    # A second retry only when nothing but render parts failed: on Dec 21 one GitHub machine dropped out mid-part
    # ("lost communication with the server"), which says nothing about the show itself.
    parts_only = bool(failed) and all(n.startswith("render") for n in failed)
    rerun = run["status"] == "completed" and run.get("conclusion") == "failure" and bool(p) and (attempt == 1 or (attempt == 2 and parts_only))
    # Never re-run a publish job: it may already have posted on one platform before another one failed.
    if any(j.get("conclusion") == "failure" and j["name"].startswith("publish") for j in jobs):
        rerun = False
        p = p + [("publish-failed", "Publishing hit a problem; the job log says which platform failed.")]
    return {"problems": p, "rerun": rerun}


def watched(run, now):
    """Only Kevin's real episodes: scheduled or collector-started runs on main, recent enough to matter."""
    if run.get("head_branch") != "main" or run.get("event") not in ("schedule", "repository_dispatch"):
        return False
    if run["status"] != "completed":
        return True
    return run.get("conclusion") == "failure" and mins(ts(run["updated_at"]), now) < LOOKBACK_H * 60


# From Dec 25 the daily and raid prep are evening shows: media/live_day.py START plus LATE_MIN. Until then:
# When each show should be up on YouTube, in UTC (Toronto winter time + 5 h). The daily needs the day's recap, which is
# ready around 12:30 UTC (13:30 UTC until Dec 21), and usually posts about two hours later; raid prep (Tuesday and Friday) and the weekly (Tuesday) likewise.
EXPECTED = {"daily": (16, 0), "raid": (21, 0), "weekly": (20, 0)}
SHOW_DAYS = {"daily": range(7), "raid": (1, 4), "weekly": (1,)}
RETRY_AFTER_MIN = 60
# From Dec 29 the weekly is public at 9:50 AM Toronto on Tuesday and Semaine en Or at noon (media/release.py), so each is late
# this many minutes after its time. Semaine en Or is watched too (Kevin, Dec 24: "make sure shows are not skipped").
WEEKLY_LATE_MIN = 20


def expected(kind, key):
    """When this show should be up (aware datetime, UTC)."""
    if live_day.live(kind, key): return live_day.start(kind, key) + dt.timedelta(minutes=live_day.LATE_MIN)
    if kind == "weekly" and release.early_weekly(key): return release.weekly_public(key) + dt.timedelta(minutes=WEEKLY_LATE_MIN)
    return dt.datetime.combine(dt.date.fromisoformat(key), dt.time(*EXPECTED[kind]), dt.timezone.utc)


# Kevin, Dec 23 ("make sure nothing gets bug/frozen stopped"): a show that slips past midnight UTC stays watched. The
# weekly recap of Dec 22 was still unposted on Dec 23 and this check, which looked at today only, no longer saw it. The
# weekly stays watched two days after its reset day, the daily and raid prep one day.
LOOKBACK_D = {"daily": 1, "raid": 4, "weekly": 2}   # raid: an evening one stays due until the next raid day's


def due_shows(now):
    """[(kind, key)] whose expected time has passed: today's, and the last LOOKBACK_D days' that are still watched."""
    out = []
    for kind in EXPECTED:
        for back in range(LOOKBACK_D[kind] + 1):
            day = now.date() - dt.timedelta(days=back)
            # an evening show stays due, and watched, until the next of its kind may start
            if live_day.live(kind, day.isoformat()):
                if now >= live_day.closes(kind, day.isoformat()): continue
            elif back > 1 and kind == "raid": continue
            if day.weekday() in SHOW_DAYS[kind] and now >= expected(kind, day.isoformat()):
                out.append((kind, day.isoformat()))  # the weekly's key is the reset day itself (show_pick.py)
            fr = day.isoformat() + french.SUFFIX
            if kind == "weekly" and release.early_weekly(fr) and french.on() and now >= expected(kind, fr): out.append((kind, fr))
    return out


SHOW = "goldcandle-studio3d-show.yml"
MAX_SHOW_TRIES = 4       # failed live-show runs in TRIES_WINDOW_H before the watch stops starting it again
TRIES_WINDOW_H = 6


def too_many_tries(runs, now):
    """True when the live show keeps failing, so a new run would only fail again (each one resumes the last)."""
    failed = [r for r in runs if r.get("conclusion") == "failure" and r.get("event") in ("schedule", "repository_dispatch")
              and ts(r.get("created_at")) and mins(ts(r["created_at"]), now) < TRIES_WINDOW_H * 60]
    return len(failed) >= MAX_SHOW_TRIES


def in_the_way(failed, runs, now):
    """Newer runs of the same workflow that would hold up the re-run (Dec 21: a re-run waited behind a newer show run in
    the one-at-a-time queue and was then dropped for a still newer one). Only runs still waiting, or started in the last
    10 minutes, so still planning: they would only make the same show again from scratch, and the collector starts
    another run within half an hour for anything else that is due."""
    out = []
    for r in runs:
        if r["id"] <= failed["id"] or r["status"] == "completed" or r.get("head_branch") != "main":
            continue
        started = ts(r.get("run_started_at"))
        if r["status"] in ("queued", "pending", "waiting", "requested") or (started and mins(started, now) < 10):
            out.append(r)
    return out


def missed_step(posted, running, nudged_at, now):
    """What to do about one show past its expected time: ok, wait, nudge (start it again and alert) or alert again."""
    if posted:
        return "ok"
    if running:
        return "wait"
    if nudged_at is None:
        return "nudge"
    return "alert" if mins(nudged_at, now) >= RETRY_AFTER_MIN else "wait"


def time_for_retry(deadline, now, est_minutes, margin_min=30):
    """True when the render, one full retry and a margin all fit before the Post by time."""
    return now + dt.timedelta(minutes=2 * est_minutes + margin_min) <= deadline


AUTO_EVENTS = ("schedule", "repository_dispatch")


def never_had_a_show(jobs):
    """True when a run did nothing past its plan job, so no show, part or post of it is missing."""
    return any(j["name"] == "plan" for j in jobs) and all(j["name"] == "plan" or j.get("conclusion") == "skipped" for j in jobs)


def auto_runs(runs):
    """The automatic runs on main: hand-started and branch runs say nothing about the shows."""
    return [r for r in runs if r.get("event") in AUTO_EVENTS and r.get("head_branch") == "main"]


def first_plan_stop(run, jobs, runs):
    """True when this run stopped in its plan job and the run before it didn't fail: the restart is all it needs."""
    if run["status"] != "completed" or not never_had_a_show(jobs):
        return False
    before = [r for r in auto_runs(runs) if r["run_number"] < run["run_number"] and r["status"] == "completed" and r.get("conclusion") in ("success", "failure")]
    return bool(before) and max(before, key=lambda r: r["run_number"])["conclusion"] == "success"


def worked_since(run, runs):
    """The first later automatic run that succeeded, or None."""
    later = [r for r in auto_runs(runs) if r["run_number"] > run["run_number"] and r.get("conclusion") == "success"]
    return min(later, key=lambda r: r["run_number"]) if later else None


def issue_text(run, wf, decision, owner):
    name = NAMES.get(wf, wf)
    lines = [f"@{owner} the GoldCandle {name} render needs attention: {run['html_url']}", ""]
    lines += [f"- {s}" for _, s in decision["problems"]]
    if decision["rerun"] and wf == SHOW:
        lines += ["", "I started the show again. It picks up the parts already rendered and renders only the missing ones."]
    elif decision["rerun"]:
        lines += ["", "I re-ran the failed jobs. If the retry fails too, this issue gets another note."]
    elif any(c == "publish-failed" for c, _ in decision["problems"]):
        lines += ["", "Whatever already posted stays up, and nothing is uploaded a second time. The catch-up job (goldcandle-catch-up.yml) tries the missing platform again twice an hour."]
    elif any(c.startswith("failed:") for c, _ in decision["problems"]):
        lines += ["", "The retry failed too, so nothing from this run will post. The next scheduled run tries again."]
    else:
        lines += ["", "Nothing has failed yet. If a part goes past its job limit, it fails and is retried once."]
    return "\n".join(lines)


# ---- network (gh api) ----

def gh(*args, body=None):
    r = subprocess.run(["gh", "api", *args], input=body, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"gh api {' '.join(args)}: {r.stderr.strip()[:300]}")
    return json.loads(r.stdout) if r.stdout.strip() else None


def alert(repo, owner, run, wf, decision):
    marker = f"<!-- {MARK} run={run['id']} -->"
    issues = gh(f"repos/{repo}/issues?labels={MARK}&state=all&per_page=50") or []
    mine = [i for i in issues if marker in (i.get("body") or "")]
    codes = [c for c, _ in decision["problems"]]
    if not mine:
        try:
            gh(f"repos/{repo}/labels", "-f", f"name={MARK}", "-f", "color=d73a4a", "-f", "description=A GoldCandle render is slow, stuck or failed")
        except RuntimeError:
            pass  # label exists
        body = issue_text(run, wf, decision, owner) + f"\n\n{marker}\n" + "".join(f"<!-- code={c} -->" for c in codes)
        payload = json.dumps({"title": f"GoldCandle render needs attention: {NAMES.get(wf, wf)} run {run['run_number']}",
                              "body": body, "labels": [MARK], "assignees": [owner]})
        gh(f"repos/{repo}/issues", "--input", "-", body=payload)
        return "opened"
    issue = mine[0]
    seen = (issue.get("body") or "") + "".join(c["body"] for c in (gh(f"repos/{repo}/issues/{issue['number']}/comments?per_page=100") or []))
    new = [(c, s) for c, s in decision["problems"] if f"<!-- code={c} -->" not in seen]
    if not new:
        return "already told"
    again = "I started the show again from the parts already rendered." if wf == SHOW else "I re-ran the failed jobs."
    text = "\n".join(f"- {s}" for _, s in new) + ("\n\n" + again if decision["rerun"] else "")
    gh(f"repos/{repo}/issues/{issue['number']}/comments", "-f", "body=" + text + "\n" + "".join(f"<!-- code={c} -->" for c, _ in new))
    if issue["state"] == "closed":
        gh("-X", "PATCH", f"repos/{repo}/issues/{issue['number']}", "-f", "state=open")
    return "commented"


def scan(repo, owner, now=None, dry=False):
    now = now or dt.datetime.now(dt.timezone.utc)
    report = []
    for wf in WATCHED:
        runs = (gh(f"repos/{repo}/actions/workflows/{wf}/runs?branch=main&per_page=100") or {}).get("workflow_runs", [])
        for run in runs:
            if not watched(run, now):
                continue
            jobs = (gh(f"repos/{repo}/actions/runs/{run['id']}/jobs?per_page=100") or {}).get("jobs", [])
            d = decide(run, jobs, now)
            line = QL.same(run, runs) if wf == SHOW else runs   # scheduled shows and news each have their own line
            if not d["problems"]:
                continue
            if dry:
                report.append((wf, run["id"], [c for c, _ in d["problems"]], "dry run: would " + ("re-run and " if d["rerun"] else "") + "alert"))
                continue
            if d["rerun"] and int(run.get("run_attempt", 1)) == 1 and first_plan_stop(run, jobs, line):
                if wf != SHOW:
                    gh("-X", "POST", f"repos/{repo}/actions/runs/{run['id']}/rerun-failed-jobs")
                elif any(r["run_number"] > run["run_number"] for r in auto_runs(line)):
                    continue   # already followed by a newer run, which is watched itself
                else:
                    gh("-X", "POST", f"repos/{repo}/dispatches", "-f", "event_type=" + QL.event_for(run))
                report.append((wf, run["id"], [c for c, _ in d["problems"]], "stopped while planning: started again, no alert"))
                continue
            if d["rerun"] and wf == SHOW and too_many_tries(line, now):
                d = {**d, "rerun": False}
                d["problems"] = d["problems"] + [("tries", f"The live show has failed {MAX_SHOW_TRIES} times in {TRIES_WINDOW_H} hours, so it isn't started again until someone looks.")]
            if d["rerun"] and wf == SHOW:
                told = alert(repo, owner, run, wf, d)
                # A new run picks the show up where this one stopped (studio3d/render_resume.py): only the missing frames
                # are rendered. GitHub's "re-run failed jobs" refused on Dec 21 and had to wait in the shows' queue.
                # Once per failed run: the run stays failed, so later checks find it "already told".
                if told != "already told":
                    gh("-X", "POST", f"repos/{repo}/dispatches", "-f", "event_type=" + QL.event_for(run))
                report.append((wf, run["id"], [c for c, _ in d["problems"]], told))
                continue
            if d["rerun"]:
                for other in in_the_way(run, runs, now):
                    gh("-X", "POST", f"repos/{repo}/actions/runs/{other['id']}/cancel")
                gh("-X", "POST", f"repos/{repo}/actions/runs/{run['id']}/rerun-failed-jobs")
            report.append((wf, run["id"], [c for c, _ in d["problems"]], alert(repo, owner, run, wf, d)))
    for r in report:
        print("problem:", *r)
    if not report:
        print("All GoldCandle renders on pace.")
    return report


def made(repo, kind, key):
    """True when a scheduled run on main finished this show (its goldcandle-live-<kind>-<key> artifact exists)."""
    try:
        arts = (gh(f"repos/{repo}/actions/artifacts?name=goldcandle-live-{kind}-{key}&per_page=20") or {}).get("artifacts", [])
    except RuntimeError:
        return False
    return any(not a.get("expired") and (a.get("workflow_run") or {}).get("head_branch") == "main" for a in arts)


def missed(repo, owner, now=None, dry=False):
    """Starts a show that never posted, once, and tells Kevin (see the module notes)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    report = []
    for kind, key in due_shows(now):
        name = f"posted youtube goldcandle-113-{kind}-{key}"
        try:
            gh(f"repos/{repo}/labels/" + urllib.parse.quote(name, safe="")); posted = True
        except RuntimeError:
            posted = False
        # Made and waiting for its evening release time (media/release.py, Dec 22) counts as on time: the catch-up job posts it.
        posted = posted or made(repo, kind, key)
        runs = (gh(f"repos/{repo}/actions/workflows/goldcandle-studio3d-show.yml/runs?branch=main&per_page=60") or {}).get("workflow_runs", [])
        running = False
        for r in runs:
            if r["status"] != "completed" and QL.of(r) != "news":   # a news Short doesn't hold up a scheduled show
                jobs = (gh(f"repos/{repo}/actions/runs/{r['id']}/jobs?per_page=100") or {}).get("jobs", [])
                running = running or any(j["name"].startswith(("render", "compose", "publish")) and j.get("conclusion") != "skipped" for j in jobs)
        marker = f"<!-- {MARK} missed={kind}-{key} -->"
        issues = gh(f"repos/{repo}/issues?labels={MARK}&state=all&per_page=50") or []
        mine = [i for i in issues if marker in (i.get("body") or "")]
        nudged_at = ts(mine[0]["created_at"]) if mine else None
        step = missed_step(posted, running, nudged_at, now)
        report.append((kind, key, step))
        if dry or step in ("ok", "wait"):
            continue
        show = "Semaine en Or" if key.endswith(french.SUFFIX) else {"daily": "daily market show", "raid": "raid prep show", "weekly": "weekly recap"}[kind]
        if step == "nudge":
            gh(f"repos/{repo}/dispatches", "--input", "-", body=json.dumps({"event_type": "collector-check"}))
            try:
                gh(f"repos/{repo}/labels", "-f", f"name={MARK}", "-f", "color=d73a4a", "-f", "description=A GoldCandle render is slow, stuck or failed")
            except RuntimeError:
                pass
            by = expected(kind, key)
            body = (f"@{owner} the GoldCandle {show} for {key} wasn't on YouTube by {by:%H:%M} UTC, and no show was "
                    f"rendering, so I started the show again. If it still hasn't posted in an hour, this issue gets another note."
                    f"\n\n{marker}\n<!-- code=missed:1 -->")
            gh(f"repos/{repo}/issues", "--input", "-", body=json.dumps({"title": f"GoldCandle {show} for {key} is late",
                                                                     "body": body, "labels": [MARK], "assignees": [owner]}))
        else:
            issue = mine[0]
            seen = "".join(c["body"] for c in (gh(f"repos/{repo}/issues/{issue['number']}/comments?per_page=100") or []))
            if "<!-- code=missed:2 -->" in seen:
                # a show from an earlier day that is still missing: started again once a day, with a note, while watched
                today = f"<!-- code=missed:day-{now.date().isoformat()} -->"
                if key < now.date().isoformat() and today not in seen and not running:
                    gh(f"repos/{repo}/dispatches", "--input", "-", body=json.dumps({"event_type": "collector-check"}))
                    gh(f"repos/{repo}/issues/{issue['number']}/comments", "-f",
                       f"body=The {show} for {key} still hasn't posted on {now.date().isoformat()}, so I started the show again.\n{today}")
                    if issue["state"] == "closed":
                        gh("-X", "PATCH", f"repos/{repo}/issues/{issue['number']}", "-f", "state=open")
                continue
            later = (f"The hourly check keeps trying to make it, with fresh prices, until the next one is due ({live_day.closes(kind, key):%b %d %H:%M} UTC)."
                     if live_day.live(kind, key) else "Nothing else will be retried automatically.")
            gh(f"repos/{repo}/issues/{issue['number']}/comments", "-f",
               f"body=The {show} for {key} still hasn't posted an hour after the restart, so it needs a look. {later}\n<!-- code=missed:2 -->")
            if issue["state"] == "closed":
                gh("-X", "PATCH", f"repos/{repo}/issues/{issue['number']}", "-f", "state=open")
    for r in report:
        print("show:", *r)
    return report


SHOW_JOB = re.compile(r"^Show: ([a-z]+) (\d{4}-\d{2}-\d{2}(?:-[\w-]+)?)\b")
STALE_ALERT_H = 72


def show_of(jobs):
    """The episode a live-show run makes, from its "Show: <kind> <key> | <title>" job (goldcandle-studio3d-show.yml)."""
    for j in jobs:
        m = SHOW_JOB.match(j.get("name", ""))
        if m:
            return f"goldcandle-113-{m.group(1)}-{m.group(2)}"
    return None


def close_reason(issue, episode, posted, now, over=""):
    """Why an open alert issue can be closed now, or None (Dec 22: ten alerts from Dec 18 on were still open, so a new one
    was hard to spot). episode: the show the issue is about (or None); posted(ep): its YouTube record. over: why the run it
    is about is over although it never had a show (no_show_over), or ""."""
    if episode and posted(episode):
        return f"The show posted after all ({episode}), so I'm closing this."
    if not episode and over:
        return over
    if mins(ts(issue["created_at"]), now) > STALE_ALERT_H * 60:
        return f"This alert is more than {STALE_ALERT_H // 24} days old and nothing is left to retry, so I'm closing it to keep the list current."
    return None


def plan_episode(repo, run_id):
    """The episode a run planned, from its show-plan artifact's publication.json, or None (expired, or no plan)."""
    import io, zipfile
    try:
        arts = (gh(f"repos/{repo}/actions/runs/{run_id}/artifacts?per_page=100") or {}).get("artifacts", [])
        plan = next((a for a in arts if a["name"] == "show-plan" and not a.get("expired")), None)
        if not plan:
            return None
        r = subprocess.run(["gh", "api", f"repos/{repo}/actions/artifacts/{plan['id']}/zip"], capture_output=True)
        if r.returncode != 0:
            return None
        z = zipfile.ZipFile(io.BytesIO(r.stdout))
        return json.loads(z.read("publication.json")).get("episode_id") if "publication.json" in z.namelist() else None
    except (RuntimeError, ValueError, KeyError, zipfile.BadZipFile):
        return None


def no_show_over(run, jobs, runs):
    """Why an alert about a run that never had a show is over, or "": the run itself ended well, or a later one did (Dec 25:
    alerts 436 and 438 had no show to wait for, so they would have stayed open for three days)."""
    if run["status"] != "completed" or not never_had_a_show(jobs):
        return ""
    if run.get("conclusion") == "success":
        return "The run finished after all and no show was due, so I'm closing this."
    ok = worked_since(run, runs)
    return f"This run stopped while planning, before any show was made, and run {ok['run_number']} after it worked. Closing this; a show that is due is watched by its own time." if ok else ""


def refresh_dashboard(repo):
    """Kevin's dashboard reads the open alerts from the shows feed, so a closed one leaves it in a minute or two and not at
    the feed's next turn. Never stops the watch."""
    try:
        gh("-X", "POST", f"repos/{repo}/actions/workflows/goldcandle-shows-feed.yml/dispatches", "-f", "ref=main")
    except RuntimeError as e:
        print("could not refresh the dashboard's list:", e)


def tidy(repo, now=None, dry=False):
    """Closes alert issues that no longer need Kevin: the show posted, there was no show and a later run worked, or the alert is old."""
    now = now or dt.datetime.now(dt.timezone.utc)
    def posted(ep):
        try:
            gh(f"repos/{repo}/labels/" + urllib.parse.quote(f"posted youtube {ep}", safe="")); return True
        except RuntimeError:
            return False
    out = []
    for issue in gh(f"repos/{repo}/issues?labels={MARK}&state=open&per_page=50") or []:
        body = issue.get("body") or ""
        ep, over = None, ""
        m = re.search(r"<!-- " + MARK + r" missed=([a-z]+)-(\d{4}-\d{2}-\d{2}) -->", body)
        if m:
            ep = f"goldcandle-113-{m.group(1)}-{m.group(2)}"
        else:
            m = re.search(r"<!-- " + MARK + r" run=(\d+) -->", body)
            if m:
                jobs = []
                try:
                    jobs = (gh(f"repos/{repo}/actions/runs/{m.group(1)}/jobs?per_page=100&filter=all") or {}).get("jobs", [])
                    ep = show_of(jobs)
                except RuntimeError:
                    ep = None
                ep = ep or plan_episode(repo, m.group(1))   # runs from before the Show job (Dec 22: alerts 226, 232, 233)
                if not ep and never_had_a_show(jobs):
                    try:
                        run = gh(f"repos/{repo}/actions/runs/{m.group(1)}")
                        runs = (gh(f"repos/{repo}/actions/workflows/{run['workflow_id']}/runs?branch=main&status=success&per_page=60") or {}).get("workflow_runs", [])
                        if str(run.get("path", "")).split("@")[0].endswith(SHOW): runs = QL.same(run, runs)
                        over = no_show_over(run, jobs, runs)
                    except RuntimeError:
                        over = ""
        why = close_reason(issue, ep, posted, now, over)
        out.append((issue["number"], why or "kept open"))
        if why and not dry:
            gh(f"repos/{repo}/issues/{issue['number']}/comments", "-f", "body=" + why)
            gh("-X", "PATCH", f"repos/{repo}/issues/{issue['number']}", "-f", "state=closed", "-f", "state_reason=completed")
    if not dry and any(why != "kept open" for _, why in out):
        refresh_dashboard(repo)
    for r in out:
        print("alert:", *r)
    return out


def pipeline_steps(health, open_issues):
    """[(action, row, issue)]: "open" an alert for a pipeline newly late or stuck, "close" one that works again. The render
    watch itself is left out: a late watch can't report itself (the dashboard shows it, media/show_status.py)."""
    out = []
    for row in health:
        if row["file"] == "goldcandle-render-watch.yml" or row["state"] == "unknown": continue
        marker = f"<!-- pipeline-health file={row['file']} -->"
        mine = [i for i in open_issues if marker in (i.get("body") or "")]
        if row["state"] in ("late", "stuck") and not mine: out.append(("open", row, None))
        elif row["state"] == "ok" and mine: out.append(("close", row, mine[0]))
    return out


def pipelines(repo, owner, now=None, dry=False):
    """Kevin, Dec 23 ("make sure nothing gets bug/frozen stopped"): an alert when an automatic pipeline has had no successful
    run for too long or has a run going far too long (limits in media/show_status.py PIPELINES), closed once it works again."""
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "media"))
    import show_status
    runs = {}
    for f in show_status.PIPELINES:
        try: runs[f] = (gh(f"repos/{repo}/actions/workflows/{f}/runs?branch=main&per_page=60") or {}).get("workflow_runs", [])
        except RuntimeError: runs[f] = None
    health = show_status.pipeline_health(runs, now)
    issues = gh(f"repos/{repo}/issues?labels={MARK}&state=open&per_page=50") or []
    steps = pipeline_steps(health, issues)
    for action, row, issue in steps:
        print("pipeline:", action, row["name"], row["state"], row["note"])
        if dry: continue
        if action == "open":
            try:
                gh(f"repos/{repo}/labels", "-f", f"name={MARK}", "-f", "color=d73a4a", "-f", "description=A GoldCandle render is slow, stuck or failed")
            except RuntimeError:
                pass
            last = f" Its last successful run ended {row['last_ok']}." if row["last_ok"] else ""
            body = (f"@{owner} the GoldCandle pipeline \"{row['name']}\" ({row['file']}) is {row['state']}: {row['note']}.{last} "
                    f"Its runs: https://github.com/{repo}/actions/workflows/{row['file']}\n\nThis issue closes by itself once it "
                    f"has a successful run again.\n\n<!-- pipeline-health file={row['file']} -->")
            gh(f"repos/{repo}/issues", "--input", "-", body=json.dumps({"title": f"GoldCandle {row['name']} is {row['state']}",
                                                                     "body": body, "labels": [MARK], "assignees": [owner]}))
        else:
            gh(f"repos/{repo}/issues/{issue['number']}/comments", "-f", f"body=Working again: it had a successful run ({row['last_ok']}).")
            gh("-X", "PATCH", f"repos/{repo}/issues/{issue['number']}", "-f", "state=closed")
    if not dry and any(action == "close" for action, _, _ in steps):
        refresh_dashboard(repo)
    for row in health:
        print("pipeline health:", row["state"], row["name"])
    return steps


def main():
    p = argparse.ArgumentParser(); sub = p.add_subparsers(dest="cmd", required=True)
    ms = sub.add_parser("missed"); ms.add_argument("--dry", action="store_true", help="only print what it would do")
    sc = sub.add_parser("scan"); sc.add_argument("--dry", action="store_true", help="only print what it would do")
    td = sub.add_parser("tidy"); td.add_argument("--dry", action="store_true", help="only print what it would do")
    pl = sub.add_parser("pipelines"); pl.add_argument("--dry", action="store_true", help="only print what it would do")
    d = sub.add_parser("deadline"); d.add_argument("--publication", required=True); d.add_argument("--kind", required=True)
    d.add_argument("--est-minutes", type=float, required=True)
    a = p.parse_args()
    if a.cmd == "scan":
        scan(os.environ["GITHUB_REPOSITORY"], os.environ.get("OWNER", "kevincaron28"), dry=a.dry)
        return
    if a.cmd == "tidy":
        tidy(os.environ["GITHUB_REPOSITORY"], dry=a.dry)
        return
    if a.cmd == "pipelines":
        pipelines(os.environ["GITHUB_REPOSITORY"], os.environ.get("OWNER", "kevincaron28"), dry=a.dry)
        return
    if a.cmd == "missed":
        missed(os.environ["GITHUB_REPOSITORY"], os.environ.get("OWNER", "kevincaron28"), dry=a.dry)
        return
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "media"))
    import publish
    md = json.loads(pathlib.Path(a.publication).read_text())
    deadline = publish.deadline(md, a.kind)
    now = dt.datetime.now(dt.timezone.utc)
    ok = time_for_retry(deadline, now, a.est_minutes)
    left = mins(now, deadline)
    print(json.dumps({"ok": ok, "minutes_left": round(left), "needed": round(2 * a.est_minutes + 30),
                      "post_by": deadline.isoformat()}))


if __name__ == "__main__":
    main()
