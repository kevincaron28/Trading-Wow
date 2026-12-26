"""Picks the one episode a scheduled live-show run makes (goldcandle-studio3d-show.yml, GOLDCANDLE_FORMAT=live).

Same calendar and story rules as the 3D episode workflow: media/produce.py (without --manual) decides whether a
daily, weekly, raid or news episode is due and has a verified story. The pause file GOLDCANDLE_EPISODES_PAUSED stops
everything. An episode already made on main (artifact goldcandle-live-<kind>-<key>) is skipped, so each one is made
once. Two lines (media/show_queue_lines.py, --line): scheduled shows in one, alerts and news in the other, so neither waits for
the other. In each line shows render one at a time (Kevin, Dec 19: space the releases out and use the render space better):
whatever is due waits for the running show, then the one whose time runs out first goes next.
Each regular show has its own earliest start (START), so they don't all come due at once.

Writes eps/<kind>/episode.json + publication.json, and to $GITHUB_OUTPUT go=true|false and kind=..., and
SHOW_KEY=<key> to $GITHUB_ENV.
Usage: python studio3d/show_pick.py --out eps [--line shows|news]
"""
import argparse, datetime as d, json, os, pathlib, re, shutil, subprocess, sys
from zoneinfo import ZoneInfo
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "media"))
import show_queue_lines as QL  # noqa: E402  the scheduled line and the news line (ROADMAP F18)
import french  # noqa: E402  the French weekly (media/french.py): switch, key suffix, start window
import live_day, release, weekly_early  # noqa: E402  the weeklies made for the Tuesday maintenance (Kevin, Dec 24)

# Tie-break order when two episodes' data would go stale at the same time (the most urgent one renders first).
ORDER = ("alert", "raid", "weekly", "daily", "news", "gap")
# From Dec 25 the daily, raid prep and the faction show start at media/live_day.py's times, with the newest prices.
# Until then: earliest start in UTC (Toronto winter time is 5 hours behind): daily 7:30 AM, weekly Tuesday 10:30 AM (from Dec 29
# 6:35 AM, to be up when the servers go down at 10 AM: release.WEEKLY_START; set in candidates), raid prep Tuesday
# and Friday 9:30 AM (after the daily, from the same 7 AM recap),
# faction show Sunday 4:30 PM (it reads the latest prices when it starts, so it starts late and airs at 7 PM; Kevin,
# Dec 22: no show airing old information; media/release.py).
START = {"raid": (14, 30), "gap": (21, 30)}
# Alerts go by the Eastern day and start 4 PM to 8 PM Eastern (Kevin, Dec 20; the rule is in media/produce.py).
ET = ZoneInfo("America/Toronto")
ALERT_HOURS = (16, 20)
# These can only be made on their own UTC day, so that day's end is their real limit. The daily has until the next one.
SAME_DAY = ("alert", "raid", "weekly", "news", "gap")


def wowhead_keys():
    """Keys of the Wowhead WoW Forever stories due a Short now (media/wowhead.py due; Kevin, Dec 21). The feed being
    unreadable is reported to Kevin (source_alert) and just leaves them out this hour."""
    r = subprocess.run([sys.executable, "media/wowhead.py", "due"], capture_output=True, text=True)
    print("wowhead due:", r.stdout.strip()[-400:], r.stderr.strip()[-400:])
    day = d.datetime.now(d.timezone.utc).date().isoformat()
    source_alert("news", day, r.stderr, r.stderr, False)   # a SOURCE DOWN line for the forum, if any
    if r.returncode != 0:
        source_alert("news", day, "SOURCE DOWN: wowhead " + (r.stderr.strip().splitlines() or ["no message"])[-1][:300], "", False)
        return []
    try: keys = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError): return []
    return [k for k in keys if isinstance(k, str) and len(k) <= 22]


def player_story(now, out):
    """Player News (Kevin, Dec 26; media/player_news.py): asked only when nothing else is due, so it never takes a show's turn.
    Plans the one story that may be made now in out/news-<key>; returns its key, or None. Any trouble means no story this hour."""
    try:
        r = subprocess.run([sys.executable, "media/player_news.py", "due"], capture_output=True, text=True, timeout=300)
        print("player news due:", r.stdout.strip()[-200:], r.stderr.strip()[-800:])
        keys = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else []
        key = next((k for k in keys if isinstance(k, str) and len(k) <= 22), None)
        if not key or already_made("news", key): return None
        folder = out / f"news-{key}"
        r = subprocess.run([sys.executable, "media/produce.py", "--kind", "news", "--key", key, "--out", str(folder), "--plan-only"], capture_output=True, text=True, timeout=600)
        print("player news", key, r.stdout[-800:], r.stderr[-800:])
        return key if (folder / "episode.json").exists() and (folder / "publication.json").exists() else None
    except (OSError, ValueError, IndexError, RuntimeError, subprocess.TimeoutExpired) as e:
        print("::warning::Player News wasn't checked this hour:", type(e).__name__, str(e)[:200]); return None


def weekly_start(key):
    """When the weekly of this day may start (aware datetime, UTC): 6:35 AM Toronto for a week made for the maintenance
    (from Dec 29), else 15:30 UTC, when the published recap is out."""
    if release.early_weekly(key): return release.weekly_start(key[:10])
    return d.datetime.combine(d.date.fromisoformat(key[:10]), d.time(15, 30), d.timezone.utc)


def weekly_args(key, now, out):
    """(extra produce.py arguments, "") for the weekly of this reset day, or (None, why it waits). A week made for the
    maintenance reads its own file; once the published recap is out and there is no such file, that one is read as before."""
    if not release.early_weekly(key): return [], ""
    path, why = weekly_early.recap_file(key[:10], out.parent / "weekly-early", now)
    if path: return ["--recap", str(path)], ""
    return ([], "") if now >= weekly_early.open_until(key) else (None, why)


def candidates(now, only=None):
    # The day's recap is ready half an hour after the day ends: 12:00 UTC from 22 Dec 2026 on, 13:00 UTC before (7 AM
    # Toronto, Kevin, Dec 21; collector/recaps.ts dayEnd).
    end_h = 12 if now.date() >= d.date(2026, 12, 22) else 13
    day = now.date() if (now.hour, now.minute) >= (end_h, 30) else now.date() - d.timedelta(days=1)
    # Weekly: the last US weekly reset (Tuesday 15:00 UTC) whose recap is ready: from 6:35 AM Toronto that day for the early week
    # made for the maintenance (media/weekly_early.py, from Dec 29), else the reset-to-reset one from 15:30 UTC.
    wday = now.date() if now >= weekly_start(now.date().isoformat()) else now.date() - d.timedelta(days=1)
    wkey = (wday - d.timedelta(days=(wday.weekday() - 1) % 7)).isoformat()
    keys = {"raid": day.isoformat(), "weekly": wkey, "daily": day.isoformat(), "news": now.date().isoformat(),
            "alert": now.astimezone(ET).date().isoformat(), "gap": now.date().isoformat()}
    if live_day.on(now):
        # today's, or an earlier day's that still isn't made: none is skipped for starting late (Kevin, Dec 24)
        open_now = {k: live_day.current(k, now) for k in live_day.START}
        keys.update({k: key or live_day.today(now) for k, key in open_now.items()})
        closed = [k for k, key in open_now.items() if not key]
    else: closed = [k for k, t in START.items() if (now.hour, now.minute) < t]
    kinds = [only] if only else [k for k in ORDER if k not in closed
                                  and (k != "alert" or ALERT_HOURS[0] <= now.astimezone(ET).hour < ALERT_HOURS[1])]
    return [(k, keys[k]) for k in kinds]


def french_key(now):
    """("weekly", "<reset day>-fr"): the French weekly of the latest reset whose recap is ready (candidates' weekly key)."""
    return "weekly", dict(candidates(now, "weekly"))["weekly"] + french.SUFFIX


def french_ready(now, key, made, due, on=None):
    """Whether the French weekly (Kevin, Dec 23: "Start both") may be made this run. It never delays an English show: the
    switch is on (media/french.py), it is in its start window (french.in_window), that week's English weekly is
    already made (made: a set of (kind, key) made on main, or a function; from Dec 29 it stops waiting for it at noon, its own
    time: Kevin, Dec 24, no show is skipped), the recap is still within french.MAX_AGE_H
    hours of its reset, and nothing else is due (due: the shows this run could make, English or not). A reason string when
    it may not, "" when it may."""
    if not (french.on() if on is None else on): return "the French weekly is off"
    if not french.in_window(now, key): return "outside the French weekly's start window"
    week = key[: -len(french.SUFFIX)]
    alone = release.early_weekly(key) and now >= release.weekly_public(key)
    if not alone and not (made(("weekly", week)) if callable(made) else ("weekly", week) in made): return "the English weekly isn't made yet"
    try: reset = d.datetime.combine(d.date.fromisoformat(week), d.time(15), d.timezone.utc)
    except ValueError: return "not a weekly key"
    if now - reset > d.timedelta(hours=french.MAX_AGE_H): return "the week is too old for the French weekly"
    if due: return "an English show is due"
    return ""


def make_by(now, kind, post_by, key=""):
    """When this show has to have started: its Post by time, or the end of the UTC day if it can't be made after that.
    A Wowhead story's Short (key ...-w<id>) can be made for a day after the story, so its Post by time is its limit."""
    if live_day.live(kind, key):   # due the moment it may start, ahead of an alert or news; one left from an earlier day after today's
        return live_day.start(kind, key) if key == live_day.today(now) else live_day.closes(kind, key)
    if kind not in SAME_DAY or "-w" in key: return post_by
    if kind == "weekly" and release.early_weekly(key):   # up when the servers go down (Kevin, Dec 24)
        return min(post_by, release.weekly_start(key))
    if kind == "alert":
        return min(post_by, d.datetime.combine(now.astimezone(ET).date(), d.time(ALERT_HOURS[1]), ET).astimezone(d.timezone.utc))
    return min(post_by, d.datetime.combine(now.date() + d.timedelta(days=1), d.time(0), d.timezone.utc))


def turn(kind, key, now):
    """0 for a show that goes before alerts and news, 1 for the rest; make_by orders each group. First are today's evening
    shows, one left from an earlier day for the 24 hours after its start (Kevin, Dec 24: none is skipped; later than that it
    takes its turn by make_by, so one that can't be made never blocks the news for days), and a scheduled show two hours past
    its normal start (Dec 22: the weekly lost to raid prep, then to two news Shorts, and sat until its day ended; Kevin: "make
    sure nothing gets stuck again")."""
    if live_day.live(kind, key): return 0 if key == live_day.today(now) or now < live_day.start(kind, key) + d.timedelta(hours=24) else 1
    late = latest_start(kind, key)
    return 0 if late is not None and now >= late else 1


def already_posted(kind, key):
    """On YouTube already (media/publish.py's "posted" label), so it isn't made again when its artifact is gone."""
    try: r = subprocess.run(["gh", "api", f"repos/{os.environ['GITHUB_REPOSITORY']}/labels/posted%20youtube%20goldcandle-113-{kind}-{key}"], capture_output=True)
    except (KeyError, OSError): return False
    return r.returncode == 0


def already_made(kind, key):
    """Made by a scheduled run on main. A hand-started sample has the same name but never posts, so it doesn't count
    (Dec 19: a sample of the day's show would have kept the real one from being made)."""
    name = f"goldcandle-live-{kind}-{key}"; repo = os.environ["GITHUB_REPOSITORY"]
    def ask(path, jq):
        r = subprocess.run(["gh", "api", f"/repos/{repo}/actions/{path}", "--jq", jq], capture_output=True, text=True)
        if r.returncode != 0: raise RuntimeError(r.stderr[-300:])
        return r.stdout.split()
    try:
        runs = ask(f"artifacts?name={name}&per_page=100",
                   '.artifacts[]|select(.expired==false and .workflow_run.head_branch=="main")|.workflow_run.id')
        return any(ask(f"runs/{i}", ".event") != ["workflow_dispatch"] for i in runs)
    except RuntimeError as e:
        # Can't tell: don't make a second copy of something that may already be waiting for Kevin's tap.
        print("could not check", name, e); return True


def made_title(kind, key):
    """The title of the show a scheduled run on main made, from that run's "Show: <kind> <key> | <title>" job
    (goldcandle-studio3d-show.yml). Dec 23: planning the made story again to read its title came back empty, so the
    second "New Forever hotfixes" Short was picked anyway."""
    name = f"goldcandle-live-{kind}-{key}"; repo = os.environ["GITHUB_REPOSITORY"]
    def ask(path, jq):
        r = subprocess.run(["gh", "api", f"/repos/{repo}/actions/{path}", "--jq", jq], capture_output=True, text=True)
        return r.stdout.splitlines() if r.returncode == 0 else []
    for run in ask(f"artifacts?name={name}&per_page=100",
                   '.artifacts[]|select(.expired==false and .workflow_run.head_branch=="main")|.workflow_run.id'):
        for job in ask(f"runs/{run}/jobs?per_page=100", ".jobs[].name"):
            head = f"Show: {kind} {key} | "
            if job.startswith(head): return " ".join(job[len(head):].split())[:120]
    return ""


def source_alert(kind, key, out, err, failed):
    """Kevin, Dec 21: a news day must never be missed in silence. When produce.py can't read a news source (a SOURCE DOWN
    line) or the news check fails outright, one alert issue a day (label goldcandle-alert, assigned to the owner, so
    GitHub notifies him) says which source and why; later checks that day add only a source not named yet."""
    if kind != "news": return
    down = [l.split("SOURCE DOWN:", 1)[1].strip() for l in out.splitlines() if "SOURCE DOWN:" in l]
    if failed: down.append("the news check stopped: " + (err.strip().splitlines() or ["no message"])[-1][:300])
    if not down: return
    repo = os.environ.get("GITHUB_REPOSITORY"); owner = (repo or "/").split("/")[0]
    if not repo: print("news source alert (no repo):", down); return
    mark = "goldcandle-alert"; marker = f"<!-- news-sources day={key} -->"
    def gh(*args, body=None):
        r = subprocess.run(["gh", "api", *args], input=body, capture_output=True, text=True)
        if r.returncode != 0: raise RuntimeError(r.stderr[-300:])
        return json.loads(r.stdout) if r.stdout.strip() else None
    try:
        names = sorted({d.split(" ", 1)[0] for d in down})
        mine = [i for i in gh(f"repos/{repo}/issues?labels={mark}&state=all&per_page=50") or [] if marker in (i.get("body") or "")]
        lines = "\n".join(f"- {d}" for d in down)
        if not mine:
            try: gh(f"repos/{repo}/labels", "-f", f"name={mark}", "-f", "color=d73a4a")
            except RuntimeError: pass   # label exists
            body = (f"The Blizzard News check for {key} could not read a news source, so a story may be missing:\n{lines}\n\n"
                    "The check runs again every hour and uses whatever source it can read. Nothing was posted because of this.\n\n"
                    + marker + "".join(f"<!-- src={n} -->" for n in names))
            gh(f"repos/{repo}/issues", "--input", "-", body=json.dumps({"title": f"GoldCandle news source down ({key})", "body": body,
                                                                         "labels": [mark], "assignees": [owner]}))
            print("news source alert opened:", down); return
        seen = (mine[0].get("body") or "") + "".join(c["body"] for c in gh(f"repos/{repo}/issues/{mine[0]['number']}/comments?per_page=100") or [])
        new = [n for n in names if f"<!-- src={n} -->" not in seen]
        if new:
            gh(f"repos/{repo}/issues/{mine[0]['number']}/comments", "-f", "body=" + lines + "".join(f"<!-- src={n} -->" for n in new))
            if mine[0].get("state") == "closed": gh("-X", "PATCH", f"repos/{repo}/issues/{mine[0]['number']}", "-f", "state=open")
    except RuntimeError as e:
        print("::warning::could not open the news source alert:", e, down)


# Kevin, Dec 23: "make sure nothing gets bug/frozen stopped". A show that is due but keeps being skipped (the Dec 22 weekly
# was refused as "not reset day" every hour from midnight on) gets one alert naming the reason, once it is SKIP_ALERT_H
# hours past its normal start; a different reason later is added to the same issue. News, alerts and the gap show can
# rightly have nothing to make, so only the scheduled shows are watched.
SCHEDULED = {"daily": range(7), "raid": (1, 4), "weekly": (1,)}
NORMAL_START = {"daily": (12, 30), "raid": (14, 30), "weekly": (15, 30)}
SKIP_ALERT_H = 2
SHOW_NAMES = {"daily": "daily market show", "raid": "raid prep show", "weekly": "weekly recap", "gap": "faction show"}
WEEKLY_SKIP_ALERT_H = 1   # the weekly made for the maintenance has three hours in all: one urgent news Short may go first, not two
SKIP_LOOKBACK_D = 3


def skip_overdue(kind, key, now):
    """True when a scheduled show for this key is due and SKIP_ALERT_H hours past its normal start (UTC)."""
    if live_day.live(kind, key[:10]):   # an evening show (the faction show too: a Sunday without one is never silent)
        return latest_start(kind, key) <= now < live_day.closes(kind, key[:10])
    if kind not in SCHEDULED: return False
    try: day = d.date.fromisoformat(key[:10])
    except ValueError: return False
    if day.weekday() not in SCHEDULED[kind] or (now.date() - day).days > SKIP_LOOKBACK_D: return False
    return now >= latest_start(kind, key)


def latest_start(kind, key):
    """When a scheduled show of this key should have started at the latest: SKIP_ALERT_H hours after its normal start, UTC;
    None for news, alerts and the gap show, or a key that isn't a date."""
    if live_day.live(kind, key[:10]): return live_day.start(kind, key[:10]) + d.timedelta(hours=SKIP_ALERT_H)
    if kind not in NORMAL_START: return None
    try: day = d.date.fromisoformat(key[:10])
    except ValueError: return None
    if kind == "weekly" and release.early_weekly(key): return weekly_start(key) + d.timedelta(hours=WEEKLY_SKIP_ALERT_H)
    h, m = NORMAL_START[kind]
    return d.datetime.combine(day, d.time(h, m), d.timezone.utc) + d.timedelta(hours=SKIP_ALERT_H)


def skip_reason(out, err):
    """The last line produce.py printed that says why (its own words), else the last error line."""
    for text in (out, err):
        lines = [l.strip() for l in text.splitlines() if l.strip() and not l.startswith(("{", "["))]
        if lines: return lines[-1][:200]
    return "produce.py made no episode and said nothing"


def skip_alert(kind, key, reason, now, gh=None):
    """One alert issue per skipped show (label goldcandle-alert, assigned to the owner so GitHub notifies him); a new reason
    is added as a comment. Returns what it did: "opened", "noted", "known" or "" (not overdue, or no repository)."""
    if not skip_overdue(kind, key, now): return ""
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not repo and gh is None: print("skipped show (no repo):", kind, key, reason); return ""
    owner = (repo or "/").split("/")[0]
    if gh is None:
        def gh(*args, body=None):
            r = subprocess.run(["gh", "api", *args], input=body, capture_output=True, text=True)
            if r.returncode != 0: raise RuntimeError(r.stderr[-300:])
            return json.loads(r.stdout) if r.stdout.strip() else None
    show = SHOW_NAMES[kind]
    mark = "goldcandle-render-alert"; marker = f"<!-- show-skipped {kind}-{key} -->"
    tag = "<!-- reason=" + re.sub(r"[^a-z0-9]+", "-", reason.lower())[:60] + " -->"
    try:
        mine = [i for i in gh(f"repos/{repo}/issues?labels={mark}&state=all&per_page=50") or [] if marker in (i.get("body") or "")]
        if not mine:
            body = (f"@{owner} the GoldCandle {show} for {key} is due but the hourly check keeps skipping it. Its reason:\n\n"
                    f"> {reason}\n\nNothing was posted because of this. The check runs again every hour"
                    + (", and the show is made with fresh prices as soon as it can be" if live_day.live(kind, key) else "")
                    + "; this issue gets a note "
                    f"if the reason changes.\n\n{marker}{tag}")
            gh(f"repos/{repo}/issues", "--input", "-", body=json.dumps({"title": f"GoldCandle {show} for {key} keeps being skipped",
                                                                         "body": body, "labels": [mark], "assignees": [owner]}))
            print("skipped show alert opened:", kind, key, reason); return "opened"
        seen = (mine[0].get("body") or "") + "".join(c["body"] for c in gh(f"repos/{repo}/issues/{mine[0]['number']}/comments?per_page=100") or [])
        if tag in seen: return "known"
        gh(f"repos/{repo}/issues/{mine[0]['number']}/comments", "-f", f"body=Still skipped, now because: {reason}{tag}")
        if mine[0].get("state") == "closed": gh("-X", "PATCH", f"repos/{repo}/issues/{mine[0]['number']}", "-f", "state=open")
        return "noted"
    except RuntimeError as e:
        print("::warning::could not open the skipped show alert:", e, kind, key, reason); return ""


def tuesday_first(due, now, urgent):
    """The sorted queue, with the weekly made for the maintenance moved up until it is due out (release.weekly_public): only urgent
    news goes before it, and not once it is late. Anything else, a late show of the day before included, can wait an hour or
    two; the weekly has a set minute. urgent: the news keys that are urgent."""
    for x in due:
        kind, key = x[-2], x[-1]
        if kind == "weekly" and release.early_weekly(key) and now < release.weekly_public(key):
            late = now >= release.weekly_start(key) + d.timedelta(hours=WEEKLY_SKIP_ALERT_H)
            ahead = [] if late else [y for y in due if y[-2] == "news" and y[-1] in urgent]
            return ahead + [x] + [y for y in due if y is not x and y not in ahead]
    return due


def post_by(publication, kind):
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "media"))
    import publish
    return publish.deadline(json.loads(pathlib.Path(publication).read_text()), kind)


def finish_first(now, eps, line="all"):
    """A show an earlier run planned and started but never finished goes first, whatever its own start window says: the
    plan job's resume step then picks it up from its finished parts (studio3d/render_resume.py). (kind, key) or None.
    Writes eps/<kind>/publication.json from that run's plan, which is all the resume step reads."""
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not repo: return None
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); import render_resume as rr, urllib.parse
    def posted(ep):
        name = urllib.parse.quote(f"posted youtube {ep}", safe="")
        return subprocess.run(["gh", "api", f"repos/{repo}/labels/{name}"], capture_output=True).returncode == 0
    try:
        runs = rr.api(f"repos/{repo}/actions/workflows/{rr.WORKFLOW}/runs?branch=main&per_page=100")["workflow_runs"]
        left = rr.unfinished(runs, rr.artifacts_of(repo), rr.read_plan(repo), posted, now,
                             mine=lambda ep: QL.has(line, QL.kind_of(ep)))   # the other line finishes its own
    except (RuntimeError, KeyError, ValueError) as e:
        print("could not look for an unfinished show:", e); return None
    if not left: return None
    parts = left["episode"].split("-", 3)          # goldcandle-113-<kind>-<key>
    if len(parts) != 4 or parts[2] not in ORDER: return None
    kind, key = parts[2], parts[3]
    if key.endswith(french.SUFFIX) and not french.on(): return None   # switched off: nothing French is made
    out = eps / kind; out.mkdir(parents=True, exist_ok=True)
    for n, b in left["files"].items():
        if n in ("publication.json", "episode.json"): (out / n).write_bytes(b)
    return kind, key


def title_of(publication):
    try: return " ".join(str(json.loads(pathlib.Path(publication).read_text()).get("youtube", {}).get("title", "")).split())[:120]
    except (OSError, ValueError, AttributeError): return ""


def write_queue(out, now, items, line="all"):
    """show-queue.json (next to the episodes folder, never inside it: the plan step reads every folder there) for the owner
    dashboard: what was due when this run picked, the picked show first, each with its title and the time it should have
    started by. The plan job uploads it as the show-queue artifact."""
    rows = [{"kind": k, "key": key.split("-w")[0], "story": key, "title": t, "make_by": by.isoformat() if by else ""}
            for (k, key), t, by in items]
    (out.parent / "show-queue.json").write_text(json.dumps({"v": 1, "at": now.isoformat(), "line": line, "queue": rows[:12]}, ensure_ascii=False))


def main():
    p = argparse.ArgumentParser(); p.add_argument("--out", type=pathlib.Path, required=True)
    p.add_argument("--only", choices=ORDER, help="pick only this kind")
    p.add_argument("--line", choices=("all", "shows", "news"), default="all", help="pick only this line's kinds"); a = p.parse_args()
    out_file, env_file = os.environ.get("GITHUB_OUTPUT", "/dev/null"), os.environ.get("GITHUB_ENV", "/dev/null")
    pick = None
    if pathlib.Path("GOLDCANDLE_EPISODES_PAUSED").exists():
        print("Automatic episodes are paused (GOLDCANDLE_EPISODES_PAUSED on main); nothing scheduled.")
    else:
        due = []; rush = set(); titles = {}; now = d.datetime.now(d.timezone.utc)
        left = None if a.only else finish_first(now, a.out, a.line)
        if left:
            kind, key = left
            pick = (kind, key); print("Finishing a show an earlier run started:", pick)
        todo = [] if left else [(k, key) for k, key in candidates(now, a.only) if QL.has(a.line, k)]
        if any(k == "news" for k, _ in todo): todo += [("news", k) for k in wowhead_keys()]
        # Dec 22: two Wowhead stories can come out as the same Short ("New Forever hotfixes" twice: hotfix write-ups are read
        # with one fixed line). A news story whose title a Short of the same day already has, made or picked, is skipped.
        made_titles, made = set(), {(k, key) for k, key in todo if already_made(k, key) or (live_day.live(k, key) and already_posted(k, key))}
        for kind, key in sorted(made):
            print("already made", kind, key)
            if kind == "news" and "-w" in key:
                t = made_title(kind, key); print("its title:", t or "(not found)")
                made_titles.add((key[:10], t))
        for kind, key in todo:
            story = kind == "news" and "-w" in key
            if (kind, key) in made: continue
            # Kevin, Dec 23 ("Daily first"): a weekly recap that missed its own day waits until today's daily is made.
            # From Dec 25 the daily starts in the evening, so the weekly only waits once the daily may start.
            today = live_day.today(now) if live_day.on(now) else now.date().isoformat()
            if kind == "weekly" and key < today and (not live_day.on(now) or now >= live_day.start("daily", today)) and not already_made("daily", today):
                print("late weekly waits for today's daily:", key); continue
            out = a.out / (kind if "-w" not in key else f"{kind}-{key}")   # each Wowhead story plans in its own folder
            extra, why = weekly_args(key, now, a.out) if kind == "weekly" else ([], "")
            if kind in ("daily", "raid") and live_day.live(kind, key):   # its own 24 hours, up to the newest prices
                path, why = live_day.recap_file(key, a.out.parent / "live-day", now)
                extra = ["--live", str(path)] if path else None
            if extra is None:
                print(kind, "not this run:", key, why); skip_alert(kind, key, why, now); continue
            r = subprocess.run([sys.executable, "media/produce.py", "--kind", kind, "--key", key, "--out", str(out), "--plan-only", *extra],
                               capture_output=True, text=True)
            print(kind, key, r.stdout[-800:], r.stderr[-800:])
            source_alert(kind, key, r.stdout, r.stderr, r.returncode != 0)
            if story and (out / "publication.json").exists():
                t = title_of(out / "publication.json")
                same = (key[:10], t[:80] + "…" if len(t) > 80 else t)   # as the Show job name has it (cut at 80)
                if same[1] and same in made_titles:
                    print("same Short as one made or picked today, skipped:", key, same[1]); shutil.rmtree(out, ignore_errors=True); continue
                made_titles.add(same)
            if (out / "episode.json").exists() and (out / "publication.json").exists():
                by = make_by(now, kind, post_by(out / "publication.json", kind), key)
                # Kevin, Dec 21: a nerf, buff or hotfix ("urgent", media/wowhead.py) renders first, the newest first.
                ep = json.loads((out / "episode.json").read_text() or "{}")
                urgent = bool(ep.get("urgent"))
                if urgent: by = min(by, now); rush.add(key)
                due.append((turn(kind, key, now), by, 0 if urgent else 1, ORDER.index(kind), -float(ep.get("snapshot") or 0) if urgent else 0, kind, key))
                titles[(kind, key)] = title_of(out / "publication.json")
            else:
                print("no verified story for", kind, key)
                skip_alert(kind, key, skip_reason(r.stdout, r.stderr), now)
        # The French weekly (media/french.py): planned only when it may go (french_ready), and only then put in the queue,
        # so it can never take an English show's turn.
        if not left and not a.only and QL.has(a.line, "weekly") and french.on():
            fk = french_key(now)
            # Until noon on its day it goes before a news Short that isn't urgent (tuesday_first); any other show due goes first.
            soon = release.early_weekly(fk[1]) and now < release.weekly_public(fk[1])
            others = [x for x in due if not (soon and x[-2] == "news" and x[-1] not in rush)]
            why = french_ready(now, fk[1], lambda x: x in made or already_made(*x), others)
            made_fr = not why and already_made(*fk)
            extra, late = weekly_args(fk[1], now, a.out) if not why and not made_fr else (None, "")
            if why or late: print("French weekly not this run:", why or late)
            elif made_fr: print("already made", *fk)
            else:
                out = a.out / "weekly-fr"
                r = subprocess.run([sys.executable, "media/produce.py", "--kind", "weekly", "--key", fk[1][: -len(french.SUFFIX)],
                                    "--lang", "fr", "--out", str(out), "--plan-only", *extra], capture_output=True, text=True)
                print("weekly (French)", fk[1], r.stdout[-800:], r.stderr[-800:])
                if (out / "episode.json").exists() and (out / "publication.json").exists():
                    due.append((1, post_by(out / "publication.json", "weekly"), 1, len(ORDER), 0, "weekly", fk[1]))
                    titles[fk] = title_of(out / "publication.json")
                else:
                    print("no French weekly for", fk[1]); shutil.rmtree(out, ignore_errors=True)
        if not due and not left and not a.only and QL.has(a.line, "news"):
            pk = player_story(now, a.out)
            if pk:
                pub = a.out / f"news-{pk}" / "publication.json"
                due.append((2, post_by(pub, "news"), 1, len(ORDER), 0, "news", pk)); titles[("news", pk)] = title_of(pub)
        if due:
            # The one whose time runs out first renders first (shows render one at a time); ties keep ORDER.
            # Nothing is skipped for being late (Kevin, Dec 19).
            due.sort(); due = tuesday_first(due, now, rush); pick = (due[0][-2], due[0][-1])
            # The plan step reads eps/<kind> (show3d.py plan keeps one episode per kind), so the picked Wowhead story
            # moves there and the news stories not picked this hour are cleared away.
            for f in sorted(a.out.glob("news-*")):
                if pick[0] == "news" and f.name == f"news-{pick[1]}":
                    shutil.rmtree(a.out / "news", ignore_errors=True); f.rename(a.out / "news")
                else: shutil.rmtree(f)
            # The French weekly plans in eps/weekly-fr; picked, it becomes eps/weekly (the plan step reads eps/<kind>).
            if (a.out / "weekly-fr").exists():
                if pick[1].endswith(french.SUFFIX):
                    shutil.rmtree(a.out / "weekly", ignore_errors=True); (a.out / "weekly-fr").rename(a.out / "weekly")
                else: shutil.rmtree(a.out / "weekly-fr")
            print("due, most urgent first:", [(x[-2], x[-1], x[1].isoformat()) for x in due])
        write_queue(a.out, now, ([(pick, titles.get(pick, ""), None)] if left else [])
                    + [((x[-2], x[-1]), titles.get((x[-2], x[-1]), ""), x[1]) for x in due], a.line)
    new = sorted((a.out.parent / "weekly-early" / "new").glob("weekly-*.json"))
    if new:   # the plan job keeps the week built now, so the other language and later runs tell the same figures
        with open(env_file, "a") as f: f.write(f"WEEKLY_RECAP_KEY={new[-1].stem[len('weekly-'):]}\n")
    with open(out_file, "a") as f:
        f.write(f"go={'true' if pick else 'false'}\n"); f.write(f"kind={pick[0] if pick else ''}\n")
    if pick:
        with open(env_file, "a") as f: f.write(f"SHOW_KEY={pick[1]}\n")
        print("Live show to make:", pick)
    else:
        print("Nothing due for the live show this hour.")


if __name__ == "__main__":
    main()
