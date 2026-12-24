"""Posts finished GoldCandle episodes that never reached a platform (Kevin, Dec 19: "none will stay not posted").

Twice an hour (.github/workflows/goldcandle-catch-up.yml) it looks at the episodes the scheduled shows finished on main
in the last days and, for each platform without a "posted <platform> <episode>" record, posts that exact video through
media/publish.py. The record is what keeps it to once: publish.py claims it before every upload.
  - A platform that said no (TikTok sign-in, too many drafts) is tried again every time, and Kevin gets one issue about
    it, closed by itself once the video is up.
  - An upload that may have gone through is never repeated; Kevin gets an issue to look at the channel.
  - Before each post, Grix's calls are checked against the latest prices (media/fresh_check.py): the copy says when the
    prices are from, and a call whose price moved gets a note; it never holds the show. Only bad price data (unreadable,
    or over 6 hours old) holds the first post and opens one issue; it posts once fresh prices can be read or Kevin closes
    the issue as completed.
Left alone: runs still working, samples and other branches, episodes Kevin skipped ("Close as not planned"), and
everything while GOLDCANDLE_EPISODES_PAUSED exists or GOLDCANDLE_PUBLISH isn't auto.

Usage:  python media/catch_up.py [--dry]     (env GH_TOKEN, GITHUB_REPOSITORY, OWNER, and publish.py's own)
"""
import argparse, datetime as dt, io, json, os, pathlib, re, subprocess, sys, tempfile, time, zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import french, fresh_check, publish, release

# GitHub starts this job every 20 to 40 minutes, never on the minute. A run that finds a finished show due within WAIT_MIN
# waits here and posts it at its time (Kevin, Dec 24: the weeklies up as the servers go down; media/release.py).
WAIT_MIN = 45
SINCE = dt.datetime(2026, 12, 18, 11, 29, tzinfo=dt.timezone.utc)   # Kevin turned posting on; older renders were tests
DAYS = 4                 # episode days looked back (a weekly: its last two resets)
# Instagram is a new account, so missed videos go up one at a time, hours after its last Reel, never in a burst (Kevin, Dec 20).
# Only in a few short windows a day (8 AM, 11 AM, 2 PM and 6 PM Eastern), so a refusal isn't knocked on every half hour either.
# Dec 23 (Kevin: "fix the instagram"): every new show posts its Reel the moment it goes public, so the six hours after the
# last Reel almost never passed and missed videos waited for days (the Dec 22 daily). Now three hours, newest first, and a
# show's first release always takes Instagram with it (sweep).
PACE_HOURS = {"instagram": 3}
PACED_WINDOWS = (13, 16, 19, 23)   # UTC hours
# Facebook Reels started on 21 Dec 2026 (PR 241): only episodes from that day on are caught up there, never older ones.
FIRST_DAY = {"facebook": "2026-12-21"}
PACED_DAYS = 14          # a paced platform needs longer to catch up, so it looks back further
STALE_CLAIM_MIN = 60     # an upload takes a minute; a claim older than this was cut off half-way
AUTO = ("schedule", "repository_dispatch")
MARK = "goldcandle-render-alert"   # the label of Kevin's other GoldCandle alerts
NAMES = {"youtube": "YouTube", "tiktok": "TikTok", "instagram": "Instagram", "facebook": "Facebook"}


def ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def wanted(now, days=DAYS):
    """(artifact name, episode id) of every episode that could exist, oldest day first (so a channel that was just connected
    fills up in order), live shows before solo ones."""
    out = []
    for back in reversed(range(2 * 7)):
        day = now.date() - dt.timedelta(days=back)
        kinds = [k for k in ("alert", "raid", "daily", "news") if back <= days] + (["weekly"] if day.weekday() == 1 else []) + (["gap"] if day.weekday() == 6 else [])
        for kind in kinds:
            for fmt in ("live", "3d"):
                out.append((f"goldcandle-{fmt}-{kind}-{day}", f"goldcandle-113-{kind}-{day}"))
        # The French weekly (media/french.py) of that reset, while it is switched on: held for 7 AM like the English one,
        # it is posted here (YouTube only; publish.py skips the other platforms for it).
        if day.weekday() == 1 and french.on():
            out.append((f"goldcandle-live-weekly-{day}{french.SUFFIX}", f"goldcandle-113-weekly-{day}{french.SUFFIX}"))
    return out


def pick(artifacts, runs):
    """The newest finished artifact a real (scheduled, main) run made. runs: id -> run."""
    good = [a for a in artifacts
            if not a["expired"] and ts(a["created_at"]) >= SINCE and a["workflow_run"]["head_branch"] == "main"
            and runs(a["workflow_run"]["id"])["event"] in AUTO and runs(a["workflow_run"]["id"])["status"] == "completed"]
    return max(good, key=lambda a: a["created_at"]) if good else None


def state(record, now):
    """What a platform's record says: 'missing', 'posted', 'busy' (uploading now) or 'unclear' (may have gone through)."""
    if record is None:
        return "missing"
    m = re.match(r"uploading since (\d{4}-\d\d-\d\d \d\d:\d\d)Z", record)
    if m:
        since = dt.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc)
        return "busy" if now - since < dt.timedelta(minutes=STALE_CLAIM_MIN) else "unclear"
    return "unclear" if "may have gone through" in record else "posted"


def platforms():
    """Where the shows post by themselves: YouTube unless it waits for Kevin's tap, TikTok when connected."""
    out = []
    if os.environ.get("YOUTUBE_REFRESH_TOKEN") and os.environ.get("GOLDCANDLE_YT_MODE", "direct") != "tap":
        out.append("youtube")
    buffer = bool(os.environ.get("BUFFER_API_KEY"))
    social = buffer and os.environ.get("GOLDCANDLE_INSTAGRAM_ROUTE") == "buffer"
    if os.environ.get("TIKTOK_REFRESH_TOKEN") or (buffer and os.environ.get("GOLDCANDLE_TIKTOK_MODE") == "buffer"):
        out.append("tiktok")
    if os.environ.get("INSTAGRAM_TOKEN") or social:
        out.append("instagram")
    if social:   # Dec 21: Instagram and Facebook Reels go through Buffer, so a missed one is posted again too
        out.append("facebook")
    return out


class GitHub:
    def __init__(self, repo, owner):
        self.repo, self.owner, self._runs = repo, owner, {}

    def api(self, path, *args, body=None, raw=False, missing_ok=False):
        r = subprocess.run(["gh", "api", f"repos/{self.repo}/{path}", *args], input=body, capture_output=True)
        if r.returncode != 0:
            if missing_ok and b"404" in r.stderr + r.stdout:
                return None
            raise RuntimeError(f"gh api {path}: {r.stderr.decode(errors='replace').strip()[:200]}")
        return r.stdout if raw else (json.loads(r.stdout) if r.stdout.strip() else None)

    def artifacts(self, name):
        return self.api(f"actions/artifacts?name={name}&per_page=100")["artifacts"]

    def run(self, run_id):
        if run_id not in self._runs:
            self._runs[run_id] = self.api(f"actions/runs/{run_id}")
        return self._runs[run_id]

    def record(self, platform, eid):
        name = publish.urllib.parse.quote(publish.record_name(platform, eid), safe="")
        d = self.api(f"labels/{name}", missing_ok=True)
        return None if d is None else (d.get("description") or "posted before")

    def last_post(self, platform):
        """When this platform last got a video (or started one), from its records; None if never."""
        out = subprocess.run(["gh", "api", "--paginate", f"repos/{self.repo}/labels?per_page=100", "--jq", ".[] | [.name, .description] | @tsv"], capture_output=True, text=True, encoding="utf-8")
        if out.returncode != 0: raise RuntimeError("could not read the posted records")
        times = [dt.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc) for line in out.stdout.splitlines()
                 if line.startswith(f"posted {platform} ") and (m := re.search(r"(\d{4}-\d\d-\d\d \d\d:\d\d)Z", line))]
        return max(times, default=None)

    def skipped(self):
        """Artifacts whose Ready to post notice Kevin closed as not planned."""
        issues = self.api("issues?labels=goldcandle-ready&state=closed&per_page=100") or []
        found = (re.search(r"goldcandle-tap artifact=(\S+)", i.get("body") or "") for i in issues if i.get("state_reason") == "not_planned")
        return {m.group(1) for m in found if m}

    def download(self, artifact_id, folder):
        zipfile.ZipFile(io.BytesIO(self.api(f"actions/artifacts/{artifact_id}/zip", raw=True))).extractall(folder)

    def _alert(self, eid, platform):
        marker = f"<!-- goldcandle-unposted {platform} {eid} -->"
        issues = self.api(f"issues?labels={MARK}&state=all&per_page=100") or []
        return marker, next((i for i in issues if marker in (i.get("body") or "")), None)

    def tell(self, eid, platform, why, retry):
        marker, issue = self._alert(eid, platform)
        if issue:
            return "already told"
        kind, day = eid.split("-", 3)[2:]
        if not self.api(f"labels/{MARK}", missing_ok=True):
            self.api("labels", "-f", f"name={MARK}", "-f", "color=d73a4a")
        after = ("It is tried again twice an hour, and this issue closes by itself once the video is up." if retry else
                 "It is not uploaded again, because that could post it twice. Check the channel: if the video is missing, "
                 f"delete the label `{publish.record_name(platform, eid)}` and it goes out within the hour.")
        body = f"@{self.owner} the GoldCandle {kind} video for {day} is finished but not on {NAMES[platform]} yet.\n\n- {why}\n\n{after}\n\n{marker}\n"
        self.api("issues", "--input", "-", body=json.dumps({"title": f"GoldCandle {kind} {day} is not on {NAMES[platform]} yet",
                 "body": body, "labels": [MARK], "assignees": [self.owner]}).encode())
        return "told Kevin"

    def _held(self, eid):
        marker = f"<!-- goldcandle-held {eid} -->"
        issues = self.api(f"issues?labels={MARK}&state=all&per_page=100") or []
        return marker, next((i for i in issues if marker in (i.get("body") or "")), None)

    def held(self, eid):
        """What Kevin's held-show issue says: None (no issue), 'open', 'go' (closed as completed) or 'skip' (not planned)."""
        _, issue = self._held(eid)
        if not issue: return None
        if issue["state"] == "open": return "open"
        return "skip" if issue.get("state_reason") == "not_planned" else "go"

    def hold(self, eid, lines):
        marker, issue = self._held(eid)
        if issue: return "already told"
        kind, day = eid.split("-", 3)[2:]
        if not self.api(f"labels/{MARK}", missing_ok=True):
            self.api("labels", "-f", f"name={MARK}", "-f", "color=d73a4a")
        body = (f"@{self.owner} the GoldCandle {kind} show for {day} is finished, but the latest prices can't be trusted, "
                "so its buy and sell calls can't be checked and it is held (media/fresh_check.py).\n\n" + "\n".join("- " + l for l in lines) +
                "\n\nIt is checked again every half hour and posts by itself once fresh prices can be read.\n"
                "- To post it anyway: close this issue as completed.\n- To skip it: close it as not planned.\n\n" + marker + "\n")
        self.api("issues", "--input", "-", body=json.dumps({"title": f"GoldCandle {kind} {day} held: price data is bad",
                 "body": body, "labels": [MARK], "assignees": [self.owner]}).encode())
        return "told Kevin"

    def unhold(self, eid, lines):
        _, issue = self._held(eid)
        if issue and issue["state"] == "open":
            self.api(f"issues/{issue['number']}/comments", "-f", "body=Fresh prices can be read again, so the show posts now.\n\n" + "\n".join("- " + l for l in lines))
            self.api(f"issues/{issue['number']}", "-X", "PATCH", "-f", "state=closed", "-f", "state_reason=completed")

    def settled(self, eid, platform):
        _, issue = self._alert(eid, platform)
        if issue and issue["state"] == "open":
            self.api(f"issues/{issue['number']}/comments", "-f", f"body=Posted on {NAMES[platform]} now.")
            self.api(f"issues/{issue['number']}", "-X", "PATCH", "-f", "state=closed")


def next_release(held, now):
    """Seconds until the soonest of these release times that is within WAIT_MIN, or None."""
    soon = [t for t in held if dt.timedelta(0) < t - now <= dt.timedelta(minutes=WAIT_MIN)]
    return (min(soon) - now).total_seconds() if soon else None


def sweep(hub, places, now=None, dry=False, post=publish.run, fresh=fresh_check.check_folder, held=None):
    """Returns report lines. hub is GitHub (or a stand-in in the tests). held: a list that gets the release time of every
    finished show that still waits for one."""
    now = now or dt.datetime.now(dt.timezone.utc)
    report, handled, skip = [], set(), hub.skipped()
    def due(p):
        if p not in PACE_HOURS: return True
        if now.hour not in PACED_WINDOWS: return False
        last = hub.last_post(p)
        return last is None or now - last >= dt.timedelta(hours=PACE_HOURS[p])
    every = tuple(places)
    paced = {p for p in places if p in PACE_HOURS}; places = [p for p in places if due(p)]
    recent = {eid for _, eid in wanted(now)}
    waiting = []   # paced platforms' missing videos not posted this turn, named in the report (never skipped in silence)
    # newest first (Dec 23): a fresh show is worth more on a catching-up account than an old one
    for name, eid in reversed(wanted(now, PACED_DAYS if paced else DAYS)):
        if eid in handled or name in skip:
            continue
        art = pick(hub.artifacts(name), hub.run)
        if not art:
            continue
        handled.add(eid)
        # A show made ahead of its release time waits for it (media/release.py, Kevin Dec 22), then posts here.
        at = release.waiting({"episode_id": eid}, now, made_at=ts(art["created_at"]))
        if at:
            report.append(f"{eid}: ready, goes public at {at.isoformat()}")
            if held is not None: held.append(at)
            continue
        # A show's first release (made ahead and held for its time, media/release.py) is a new show, not a missed one: it
        # takes Instagram with it, as a show posted the moment it is made does (Dec 22: the daily went out at its release
        # time on YouTube, TikTok and Facebook, and Instagram waited behind the pacing).
        first = all(state(hub.record(p, eid), now) == "missing" for p in every)
        mine = list(places) + ([p for p in every if p in paced and p not in places] if first else [])
        if any(p in paced and p not in mine and eid[-10:] >= FIRST_DAY.get(p, "") and state(hub.record(p, eid), now) == "missing"
               for p in every):
            waiting.append(eid)
        todo = []
        for p in [p for p in mine if (p in paced or eid in recent) and eid[-10:] >= FIRST_DAY.get(p, "")]:
            s = state(hub.record(p, eid), now)
            if s == "missing":
                todo.append(p)
            elif s == "unclear":
                report.append(f"{eid} {p}: may have gone through, not repeated" + ("" if dry else " (" + hub.tell(
                    eid, p, "The upload was cut off, so it may or may not have gone through.", retry=False) + ")"))
        if not todo:
            continue
        # The first post of a show waits while the price data is bad (media/fresh_check.py, audit P1, Kevin Dec 23).
        gate = hub.held(eid) if first else None
        if gate == "skip":
            report.append(f"{eid}: held, and Kevin chose to skip it"); continue
        places = [p for p in places if not (p in paced and p in todo)]   # one video, then wait for the next turn
        if dry:
            report.append(f"{eid}: would post on {', '.join(todo)}"); continue
        try:
            with tempfile.TemporaryDirectory() as t:
                hub.download(art["id"], t)
                md, _ = publish.load(t)
                if md["episode_id"] != eid:
                    raise publish.Refused(f"the file is {md['episode_id']}, not {eid}")
                # Every post gets the "Prices as of" line and any moved-price note (fresh_check.annotate); only the first post
                # of a show waits, and only for bad price data (Kevin, Dec 23).
                stuck, lines = fresh(t, now=now)
                if first and gate != "go":
                    if stuck:
                        report.append(f"{eid}: held, the price data is bad (" + hub.hold(eid, lines) + "): " + "; ".join(lines)); continue
                    if gate == "open":
                        hub.unhold(eid, lines)
                r = post(t, tuple(todo))
        except (publish.Refused, OSError, KeyError, ValueError, RuntimeError, zipfile.BadZipFile) as e:
            r = {"failed": {p: str(e) or type(e).__name__ for p in todo}}
        for p in r.get("posted", {}):
            hub.settled(eid, p); report.append(f"{eid} {p}: posted")
        for p, why in r.get("skipped", {}).items():
            report.append(f"{eid} {p}: {why}")
        for p, why in r.get("failed", {}).items():
            unclear = "may have gone through" in why
            report.append(f"{eid} {p}: not posted, {why} (" + hub.tell(eid, p, why, retry=not unclear) + ")")
    if waiting:
        report.append(f"waiting for Instagram's next turn (one Reel at a time): {', '.join(dict.fromkeys(waiting))}")
    return report


def main():
    a = argparse.ArgumentParser(); a.add_argument("--dry", action="store_true", help="only print what it would post")
    args = a.parse_args()
    if pathlib.Path("GOLDCANDLE_EPISODES_PAUSED").exists():
        print("Episodes are paused; nothing posted."); return
    places = platforms()
    if not places:
        print("::error::No platform is connected, so nothing can be posted."); sys.exit(1)
    hub = lambda: GitHub(os.environ["GITHUB_REPOSITORY"], os.environ.get("OWNER", "kevincaron28"))
    held = []
    report = sweep(hub(), places, dry=args.dry, held=held)
    wait = None if args.dry else next_release(held, dt.datetime.now(dt.timezone.utc))
    if wait is not None:
        print("\n".join("- " + r for r in report), f"\nWaiting {wait / 60:.0f} min for the next release time.", flush=True)
        time.sleep(wait + 1)
        if pathlib.Path("GOLDCANDLE_EPISODES_PAUSED").exists():
            print("Episodes are paused; nothing posted."); return
        report = sweep(hub(), places)
    text = "\n".join("- " + r for r in report) or f"Every finished episode is on {' and '.join(NAMES[p] for p in places)}."
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text + "\n")


if __name__ == "__main__":
    main()
