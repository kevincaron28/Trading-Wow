"""What each GoldCandle episode posted where, for Kevin's owner dashboard (Kevin, Dec 22: "the dashboard also includes the
new socials").

media/publish.py keeps one GitHub label per platform and episode ("posted <platform> <episode id>", the post-once
record) whose description says what happened: "posted <video id> <time>", "uploading since <time>" or "upload may have
gone through; not retried". This reads those labels with the workflow's own token and writes goldcandle-status.json:

    {"v": 1, "updated": 1797900000, "tiktok": "buffer", "instagram": "buffer", "facebook": "buffer",
     "episodes": [{"episode": "goldcandle-113-daily-2026-12-21", "kind": "daily", "key": "2026-12-21",
                   "platforms": {"youtube": {"state": "posted", "id": "FAVGdfoif5k", "at": "2026-12-21 18:35Z"},
                                 "tiktok": {"state": "posted", "id": "...", "at": "..."}, ...}}, ...],
     "alerts": [{"number": 271, "title": "...", "url": "https://github.com/...", "created": "..."}]}

Also: "queue", what was waiting when the newest show was picked; "schedule", the regular shows' next start and release
(media/release.py); "render_minutes", the median minutes from start to finished video per kind from recent runs.
Newest episodes first, the last 14 days. "tiktok"/"instagram"/"facebook" say how each platform posts now: "buffer"
(automatic, through Buffer: the switch files GOLDCANDLE_TIKTOK_BUFFER and GOLDCANDLE_SOCIAL_BUFFER on main), or
"direct"/"inbox" otherwise. "alerts" are the open goldcandle-render-alert issues (studio3d/render_watch.py), "ready" the open
"Ready to post" notices waiting for Kevin (null: couldn't be read). Uploaded to R2 next to
shows.json by .github/workflows/goldcandle-shows-feed.yml; the dashboard reads it without a GitHub key, so its keyless
hourly allowance stays for the live progress. Never posts anything anywhere.

    python media/show_status.py --out goldcandle-status.json   (env GH_TOKEN, GITHUB_REPOSITORY)
"""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, os, pathlib, re, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import show_queue_lines as QL   # noqa: E402  the scheduled line and the news line of the live shows (ROADMAP F18)

R2_KEY = "goldcandle-status.json"
PLATFORMS = ("youtube", "tiktok", "instagram", "facebook")
LABEL = re.compile(r"^posted (youtube|tiktok|instagram|facebook) (goldcandle-\d+-([a-z]+)-(\d{4}-\d{2}-\d{2}(?:-[\w-]+)?))$")
# An episode id too long for a GitHub label (over 50 characters, like a Wowhead story's news Short) is recorded under the
# first 16 hex digits of its SHA-256 (media/publish.py record_name); EPISODE matches the ids it can be.
HASHED = re.compile(r"^posted (youtube|tiktok|instagram|facebook) ([0-9a-f]{16})$")
EPISODE = re.compile(r"^goldcandle-\d+-([a-z]+)-(\d{4}-\d{2}-\d{2}(?:-[\w-]+)?)$")
KEEP_DAYS = 14


def state_of(description):
    """{'state', 'id', 'at'} from a post-once record's description (media/publish.py PostedRecord)."""
    d = " ".join(str(description or "").split())
    m = re.match(r"^posted (\d{4}-\d{2}-\d{2} \d{2}:\d{2}Z)", d)   # a Buffer post has no video ID of its own yet
    if m:
        return {"state": "posted", "id": "", "at": m.group(1)}
    m = re.match(r"^posted (\S+)(?: (\d{4}-\d{2}-\d{2} \d{2}:\d{2}Z))?", d)
    if m:
        return {"state": "posted", "id": m.group(1)[:80], "at": m.group(2) or ""}
    m = re.match(r"^uploading since (\d{4}-\d{2}-\d{2} \d{2}:\d{2}Z)", d)
    if m:
        return {"state": "uploading", "id": "", "at": m.group(1)}
    if d.startswith("upload may have gone through"):
        return {"state": "unclear", "id": "", "at": ""}
    if d == "":
        return {"state": "posted", "id": "", "at": ""}   # a label with no note: the record says it posted
    return {"state": "unclear", "id": "", "at": ""}


def episodes(labels, now=None, known=()):
    """Episodes from the labels, newest day first; each lists only the platforms that have a record. known: episode ids
    whose records may be under a hashed name (Dec 22: three news Shorts posted but read "not seen on YouTube")."""
    now = now or dt.datetime.now(dt.timezone.utc)
    cut = (now - dt.timedelta(days=KEEP_DAYS)).date().isoformat()
    hashed = {hashlib.sha256(e.encode()).hexdigest()[:16]: e for e in known if EPISODE.match(e)}
    out = {}
    for lb in labels:
        name = lb.get("name", "")
        m, h = LABEL.match(name), HASHED.match(name)
        if m:
            platform, ep, kind, key = m.groups()
        elif h and h.group(2) in hashed:
            platform, ep = h.group(1), hashed[h.group(2)]
            kind, key = EPISODE.match(ep).groups()
        else:
            continue
        if key[:10] < cut:
            continue
        e = out.setdefault(ep, {"episode": ep, "kind": kind, "key": key, "platforms": {}})
        e["platforms"][platform] = state_of(lb.get("description"))
    return sorted(out.values(), key=lambda e: (e["key"][:10], max([p["at"] for p in e["platforms"].values()] or [""])), reverse=True)


def routes(root="."):
    """How each platform posts now, from the switch files on main (see the publish job in goldcandle-studio3d-show.yml)."""
    r = pathlib.Path(root)
    tiktok = "buffer" if (r / "GOLDCANDLE_TIKTOK_BUFFER").exists() else "inbox"
    social = "buffer" if (r / "GOLDCANDLE_SOCIAL_BUFFER").exists() else "direct"
    return {"tiktok": tiktok, "instagram": social, "facebook": social if social == "buffer" else "off"}


def alert_run(issue):
    """The show run a render alert is about (studio3d/render_watch.py marks it), or 0."""
    m = re.search(r"<!-- goldcandle-render-alert run=(\d+) -->", issue.get("body") or "")
    return int(m.group(1)) if m else 0


def typical_minutes(durations):
    """Median minutes from a show's start to its finished video, per kind, from recent runs [(kind, minutes)]."""
    out = {}
    for kind in sorted({k for k, _ in durations}):
        xs = sorted(m for k, m in durations if k == kind)
        out[kind] = xs[len(xs) // 2]
    return out


# Kevin, Dec 23: "make sure nothing gets bug/frozen stopped". Each automatic pipeline on main: its name for the dashboard,
# how long it may go without a successful run before it counts as late, and how long one run may take before it counts as
# stuck (hours). Runs started by the schedule, the collector's signal or another run count; manual and branch runs don't.
PIPELINES = {
    "goldcandle-studio3d-show.yml": ("Live shows (pick, render, post)", 3, 6),
    "goldcandle-studio3d-episode.yml": ("3D episodes and alerts", 3, 6),
    "goldcandle-media.yml": ("Recaps and price data", 2, 2),
    "goldcandle-catch-up.yml": ("Posting at release time", 2, 1.5),   # it may wait 45 minutes for a release time
    "goldcandle-render-watch.yml": ("Render watch", 1, 0.5),
    "goldcandle-shows-feed.yml": ("Dashboard feed", 2, 1),
}
AUTO_EVENTS = ("schedule", "repository_dispatch", "workflow_run")


def _health(auto, late_h, stuck_h, now):
    """{state, last_ok, running_since, note} of one line of automatic runs."""
    def at(x):
        try: return dt.datetime.fromisoformat(str(x).replace("Z", "+00:00"))
        except ValueError: return None
    ok = [at(r.get("updated_at")) for r in auto if r.get("conclusion") == "success" and at(r.get("updated_at"))]
    going = [at(r.get("run_started_at") or r.get("created_at")) for r in auto if r.get("status") != "completed"]
    going = [g for g in going if g]
    last_ok, since = max(ok, default=None), min(going, default=None)
    row = {"state": "ok", "last_ok": last_ok.isoformat().replace("+00:00", "Z") if last_ok else "",
           "running_since": since.isoformat().replace("+00:00", "Z") if since else "", "note": ""}
    if since and (now - since).total_seconds() > stuck_h * 3600:
        row["state"], row["note"] = "stuck", f"a run has been going for over {stuck_h:g} h"
    # Dec 23: a run going within its limit is working, not late (a show that renders for hours leaves no
    # successful run behind meanwhile, and a show whose one render part was redone ends as "failure" though
    # it posted: the Dec 23 daily raised a false "late" while the weekly was rendering)
    elif not since and (not last_ok or (now - last_ok).total_seconds() > late_h * 3600):
        row["state"], row["note"] = "late", f"no successful run in the last {late_h:g} h"
    return row


def pipeline_health(runs_by_file, now=None):
    """[{name, file, state, last_ok, running_since, note}] for PIPELINES. state: "ok", "late" (no successful run within its
    limit), "stuck" (a run going longer than its limit) or "unknown" (couldn't read it). runs_by_file: {file: runs or None}.
    The live shows run in two lines (show_queue_lines.py); each is judged by itself, and the row shows the one in trouble."""
    now = now or dt.datetime.now(dt.timezone.utc)
    out = []
    for f, (name, late_h, stuck_h) in PIPELINES.items():
        runs = runs_by_file.get(f)
        row = {"name": name, "file": f, "state": "unknown", "last_ok": "", "running_since": "", "note": ""}
        if runs is not None:
            auto = [r for r in runs if r.get("event") in AUTO_EVENTS and r.get("head_branch") == "main"]
            if f == QL.WORKFLOW and any(QL.of(r) == "news" for r in auto):
                lines = [("the scheduled shows", "shows"), ("news and alerts", "news")]
                rows = [(who, _health([r for r in auto if QL.of(r) == line], late_h, stuck_h, now)) for who, line in lines]
                who, h = next(((w, h) for state in ("stuck", "late") for w, h in rows if h["state"] == state), ("", rows[0][1]))
                row.update(h, note=f"{who}: {h['note']}" if who else h["note"])
            else: row.update(_health(auto, late_h, stuck_h, now))
        out.append(row)
    return out


def ready_notices(issues):
    """The open "Ready to post" notices (media/open_ready_issue.sh) as the dashboard reads them; None when they couldn't be read,
    so "nothing waits" is never said by mistake. The repo is public, so this shows nothing new."""
    if issues is None: return None
    return [{"number": i["number"], "title": str(i.get("title", ""))[:140], "url": i.get("html_url", ""), "created": i.get("created_at", ""),
             "body": str(i.get("body") or "")[:8000]} for i in issues
            if "pull_request" not in i and (i.get("user") or {}).get("login") == "github-actions[bot]"][:10]


def build(labels, alerts, root=".", now=None, queue=None, durations=(), known=(), pipelines=None, ready=None):
    import release
    now = now or dt.datetime.now(dt.timezone.utc)
    return {"v": 1, "updated": int(now.timestamp()), **routes(root), "episodes": episodes(labels, now, known),
            "alerts": [{"number": i["number"], "title": str(i.get("title", ""))[:140], "url": i.get("html_url", ""),
                        "created": i.get("created_at", ""), "run": alert_run(i)} for i in alerts if "pull_request" not in i][:10],
            # What was waiting when the newest show was picked (studio3d/show_pick.py), the picked one first.
            "queue": queue or {"at": "", "queue": []},
            # The regular shows' next start and public release (media/release.py), and how long a show takes to make.
            "schedule": release.schedule(now, typical_minutes(list(durations))), "release_times": release.on(),
            # Dec 23: regular shows go public when finished, held to 7 AM Toronto in the night (owner dashboard reads this).
            "release_rule": {"at": "finished", "hold_until": list(release.HOLD)} if release.on() else {"at": "finished"},
            "render_minutes": typical_minutes(list(durations)),
            # Each automatic pipeline: ok, late or stuck (pipeline_health), for the dashboard's health panel.
            "pipelines": pipelines or [],
            # Episodes waiting for Kevin's OK (Dec 24: the dashboard asked GitHub itself without a key and got HTTP 403).
            "ready": ready_notices(ready)}


def gh_pages(path):
    """Every item of a paged GitHub list (gh api)."""
    out, page = [], 1
    while page <= 20:
        sep = "&" if "?" in path else "?"
        r = subprocess.run(["gh", "api", f"{path}{sep}per_page=100&page={page}"], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"gh api {path}: {r.stderr.strip()[:200]}")
        items = json.loads(r.stdout)
        out += items
        if len(items) < 100:
            return out
        page += 1
    return out


def gh_json(path):
    r = subprocess.run(["gh", "api", path], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"gh api {path}: {r.stderr.strip()[:200]}")
    return json.loads(r.stdout)


def recent_shows(repo, limit=100):
    """(queue, durations, known) from the newest scheduled show runs on main: each line's newest show-queue artifact, for each run
    that made a show its kind and minutes from start to finished video, and the episode ids those runs made (from their
    goldcandle-live-<kind>-<key> artifacts; house 113, media/produce.py HOUSE), so records kept under a hashed name can be
    read back."""
    import io, zipfile
    runs = gh_json(f"repos/{repo}/actions/workflows/goldcandle-studio3d-show.yml/runs?branch=main&per_page={limit}")["workflow_runs"]
    queues, durations, known = {}, [], set()
    for r in runs:
        if r.get("event") not in ("schedule", "repository_dispatch") or r["status"] == "pending":
            continue
        long_ = r["status"] == "completed" and (dt.datetime.fromisoformat(r["updated_at"].replace("Z", "+00:00"))
                                                - dt.datetime.fromisoformat(r["created_at"].replace("Z", "+00:00"))).total_seconds() > 15 * 60
        line = QL.of(r)
        if line in queues and not long_:
            continue
        arts = [a for a in gh_json(f"repos/{repo}/actions/runs/{r['id']}/artifacts?per_page=100").get("artifacts", []) if not a.get("expired")]
        for a in arts:
            m = re.match(r"^goldcandle-live-([a-z]+)-(\d{4}-\d{2}-\d{2}(?:-[\w-]+)?)$", a["name"])
            if m: known.add(f"goldcandle-113-{m.group(1)}-{m.group(2)}")
        q = next((a for a in arts if a["name"] == "show-queue"), None)
        if line not in queues and q:
            try:
                z = subprocess.run(["gh", "api", f"repos/{repo}/actions/artifacts/{q['id']}/zip"], capture_output=True)
                d = json.loads(zipfile.ZipFile(io.BytesIO(z.stdout)).read("show-queue.json"))
                queues[line] = {"at": str(d.get("at", ""))[:40], "run": r["id"], "queue": [
                    {k: str(x.get(k, ""))[:120] for k in ("kind", "key", "story", "title", "make_by")} for x in d.get("queue", [])[:12]]}
            except (zipfile.BadZipFile, KeyError, ValueError):
                pass
        made = next((a["name"] for a in arts if re.match(r"^goldcandle-live-[a-z]+-\d{4}-\d{2}-\d{2}$", a["name"])), None)
        if made and r.get("conclusion") == "success":
            jobs = gh_json(f"repos/{repo}/actions/runs/{r['id']}/jobs?per_page=100").get("jobs", [])
            plan = next((j for j in jobs if j["name"] == "plan" and j.get("started_at")), None)
            comp = next((j for j in jobs if j["name"] == "compose" and j.get("completed_at")), None)
            if plan and comp:
                mins = (dt.datetime.fromisoformat(comp["completed_at"].replace("Z", "+00:00"))
                        - dt.datetime.fromisoformat(plan["started_at"].replace("Z", "+00:00"))).total_seconds() / 60
                durations.append((made.split("-")[2], round(mins)))
    return merge_queues(queues), durations, sorted(known)


def merge_queues(queues):
    """One list for the dashboard: the scheduled line's shows (the one being made first), then the news line's."""
    have = [(line, queues[line]) for line in ("shows", "all", "news") if line in queues]
    if not have: return None
    return {"at": max(q["at"] for _, q in have), "run": have[0][1]["run"],
            "queue": [{**x, "line": line} for line, q in have for x in q["queue"]][:12]}


def r2_put(text, env=None):
    from instagram import r2_link
    import urllib.request
    env = env or os.environ
    url = r2_link("PUT", R2_KEY, env, seconds=600)
    req = urllib.request.Request(url, data=text.encode(), method="PUT",
                                 headers={"Content-Type": "application/json", "Cache-Control": "public, max-age=120"})
    with urllib.request.urlopen(req, timeout=30) as r:
        if r.status not in (200, 201): raise RuntimeError(f"R2 refused {R2_KEY} ({r.status})")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=R2_KEY)
    ap.add_argument("--r2", action="store_true", help="also upload to R2 when the R2_* secrets are set")
    a = ap.parse_args(argv)
    repo = os.environ["GITHUB_REPOSITORY"]
    labels = gh_pages(f"repos/{repo}/labels")
    # render alerts (studio3d/render_watch.py, show_pick.py skipped shows) and news source alerts (show_pick.py source_alert)
    alerts = gh_pages(f"repos/{repo}/issues?labels=goldcandle-render-alert&state=open")
    try: alerts += [i for i in gh_pages(f"repos/{repo}/issues?labels=goldcandle-alert&state=open") if i["number"] not in {a["number"] for a in alerts}]
    except RuntimeError as e: print("could not read news source alerts:", e)
    try: ready = gh_pages(f"repos/{repo}/issues?labels=goldcandle-ready&state=open")
    except RuntimeError as e: print("could not read the ready-to-post notices:", e); ready = None
    runs_by_file = {}
    for f in PIPELINES:
        try: runs_by_file[f] = gh_json(f"repos/{repo}/actions/workflows/{f}/runs?branch=main&per_page=60").get("workflow_runs", [])
        except (RuntimeError, ValueError, AttributeError) as e: print("could not read", f, e); runs_by_file[f] = None
    try:
        queue, durations, known = recent_shows(repo)
    except (RuntimeError, KeyError, ValueError) as e:
        print("could not read the show queue:", e); queue, durations, known = None, [], []
    health = pipeline_health(runs_by_file)
    for row in health:
        if row["state"] != "ok": print(f"pipeline {row['state']}: {row['name']} ({row['note'] or 'could not read'})")
    text = json.dumps(build(labels, alerts, queue=queue, durations=durations, known=known, pipelines=health, ready=ready),
                      ensure_ascii=False, separators=(",", ":"))
    pathlib.Path(a.out).write_text(text, encoding="utf-8")
    d = json.loads(text)
    print(f"{len(d['episodes'])} episodes, {len(d['alerts'])} open alerts, tiktok {d['tiktok']}, instagram {d['instagram']}")
    if a.r2:
        if all(os.environ.get(k) for k in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")):
            r2_put(text); print("uploaded to R2")
        else:
            print("R2 is not configured: skipped")


if __name__ == "__main__":
    main()
