"""Where people stop watching each GoldCandle Short (Kevin, Dec 25: "All five"; media/ROADMAP.md G4).

The results log (media/results_log.py) already keeps the average percent watched. This says where in the show people leave,
in the show's own lines: YouTube's audience retention curve for the video (how many of its viewers are watching at each
hundredth of it), laid over the show's timeline.json (when each line is said). Read with the same yt-analytics.readonly
permission the results log has; nothing new to allow.

  which show a video is: publish.py's label "posted youtube goldcandle-113-daily-2026-12-24" holds "posted <video id> ..."
  when each line is said: timeline.json in that show's artifact (goldcandle-live-<kind>-<key>, kept 30 days)

YouTube's figures come two to three days after a Short is posted, and it gives no curve to a video with very few views: such a
Short is listed as "not yet" and asked again the next day.

    python media/retention.py --csv retention-log.csv [--results goldcandle-results.json]   (env as results_log.py, GH_TOKEN)
"""
from __future__ import annotations
import argparse, csv, datetime as dt, io, json, os, pathlib, re, subprocess, sys, tempfile, time, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from results_log import ANALYTICS, SCOPE  # noqa: E402

FIELDS = ["id", "kind", "key", "date", "views", "line", "role", "start", "end", "at_start", "at_end", "lost", "text"]
MIN_AGE_D, MAX_AGE_D = 2, 28     # days after posting: no figures before, no timeline (and no news) after
SETTLED_D = 10                   # a curve read this long after posting is kept as it is
MOST = 25                        # videos asked per run
EPISODE = re.compile(r"^posted youtube goldcandle-113-([a-z]+)-(\d{4}-\d{2}-\d{2}\S*)$")
POSTED = re.compile(r"^posted ([A-Za-z0-9_-]{11}) (\d{4}-\d{2}-\d{2})")
ROLE = {"title": "the cover", "hook": "the first line", "callback": "yesterday's call", "open": "Grix's hello", "story": "a story", "verdict": "Grix's call", "sign": "the goodbye",
        "aside": "a side remark", "toss": "a handover", "reply": "a reply", "react": "a reaction"}


def curve(access, video, start, end, send):
    """([(share of the video 0..1, share of viewers watching)], state): "on", "none" (YouTube has no curve yet) or "error ..."."""
    q = urllib.parse.urlencode({"ids": "channel==MINE", "startDate": start, "endDate": end, "metrics": "audienceWatchRatio",
                                "dimensions": "elapsedVideoTimeRatio", "filters": f"video=={video}", "sort": "elapsedVideoTimeRatio"})
    s, _, b = send("GET", f"{ANALYTICS}?{q}", {"Authorization": "Bearer " + access}, None)
    if s != 200: return [], f"error {s}"
    rows = [(float(r[0]), float(r[1])) for r in (json.loads(b or b"{}").get("rows") or [])]
    return (rows, "on") if len(rows) >= 20 and any(v > 0 for _, v in rows) else ([], "none")


def at(points, share):
    """Viewers still watching at this share of the video, in percent (straight line between YouTube's points)."""
    if share <= points[0][0]: return points[0][1] * 100
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if share <= x1: return (y0 + (y1 - y0) * (share - x0) / max(1e-9, x1 - x0)) * 100
    return points[-1][1] * 100


def lines(timeline, points):
    """One row per spoken line (and the title card before it): percent watching as it starts and ends, and how many points were lost."""
    title, total = float(timeline.get("title") or 0), float(timeline.get("video") or 0) or float(timeline.get("title") or 0) + float(timeline.get("total") or 0)
    beats = timeline.get("timeline") or []
    if not beats or total <= 0: return []
    parts = ([("title", 0.0, title, "Title card")] if title else []) + \
            [(b.get("role", ""), title + b["start"], title + b["start"] + b["length"], b.get("voice", "")) for b in beats]
    out = []
    for i, (role, a, b, text) in enumerate(parts):
        pa, pb = at(points, a / total), at(points, min(1.0, b / total))
        out.append(dict(line=i, role=role, start=round(a, 1), end=round(b, 1), at_start=round(pa), at_end=round(pb), lost=round(pa - pb, 1), text=text))
    return out


def leaves(rows):
    """The line most people left during, or None. The goodbye is left out: everyone leaves there."""
    r = [x for x in rows if x["role"] != "sign"]
    top = max(r, key=lambda x: x["lost"], default=None)
    return top if top and top["lost"] >= 1 else None


def by_role(all_rows):
    """[(kind of line, points lost a line on average, how many lines)], worst first: where the shows lose people as a rule."""
    g = {}
    for x in all_rows: g.setdefault(x["role"], []).append(float(x["lost"]))
    return sorted(((k, round(sum(v) / len(v), 1), len(v)) for k, v in g.items() if k != "sign"), key=lambda x: -x[1])


# ---------------------------------------------------------------- GitHub: which show a video is, and its timeline
def gh(*args):
    r = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=120)
    if r.returncode: raise RuntimeError(r.stderr[-300:])
    return r.stdout


def posted(repo, ask=gh):
    """[dict(id, kind, key, on)] of the YouTube Shorts publish.py recorded, newest first."""
    out = []
    for page in range(1, 11):
        got = json.loads(ask("api", f"repos/{repo}/labels?per_page=100&page={page}"))
        for l in got:
            e, p = EPISODE.match(l.get("name") or ""), POSTED.match(l.get("description") or "")
            if e and p: out.append(dict(id=p.group(1), kind=e.group(1), key=e.group(2), on=p.group(2)))
        if len(got) < 100: break
    return sorted(out, key=lambda x: (x["on"], x["key"]), reverse=True)


def timeline_of(repo, kind, key, ask=gh):
    """timeline.json of the show as a scheduled run on main made it, or None when it is gone."""
    name = f"goldcandle-live-{kind}-{key}"
    for run in ask("api", f"/repos/{repo}/actions/artifacts?name={name}&per_page=100", "--jq",
                   '.artifacts[]|select(.expired==false and .workflow_run.head_branch=="main")|.workflow_run.id').split():
        if ask("api", f"/repos/{repo}/actions/runs/{run}", "--jq", ".event").strip() == "workflow_dispatch": continue
        with tempfile.TemporaryDirectory() as tmp:
            ask("run", "download", run, "-R", repo, "-n", name, "-D", tmp)
            for f in pathlib.Path(tmp).rglob("timeline.json"): return json.loads(f.read_text(encoding="utf-8"))
    return None


def update(old_text, videos, views, read_curve, read_timeline, today):
    """(new csv text, notes). Keeps every row already logged; a Short is read again until SETTLED_D days after posting."""
    old = list(csv.DictReader(io.StringIO(old_text or ""))); have = {}
    for r in old: have.setdefault(r["id"], []).append(r)
    notes, asked = [], 0
    for v in videos:
        age = (today - dt.date.fromisoformat(v["on"])).days
        if not MIN_AGE_D <= age <= MAX_AGE_D or asked >= MOST: continue
        was = have.get(v["id"])
        if was and (dt.date.fromisoformat(was[0]["date"]) - dt.date.fromisoformat(v["on"])).days >= SETTLED_D: continue
        asked += 1; name = f"{v['kind']} {v['key']}"
        points, state = read_curve(v["id"])
        if not points: notes.append(f"{name}: {'YouTube has no curve for it yet' if state == 'none' else state}"); continue
        try: tl = read_timeline(v["kind"], v["key"])
        except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as e: notes.append(f"{name}: its timeline can't be read ({str(e)[:80]})"); continue
        rows = lines(tl or {}, points)
        if not rows: notes.append(f"{name}: its timeline is gone"); continue
        have[v["id"]] = [dict(id=v["id"], kind=v["kind"], key=v["key"], date=today.isoformat(), views=views.get(v["id"], ""), **r) for r in rows]
        top = leaves(rows); notes.append(f"{name}: " + (f"most left during {ROLE.get(top['role'], top['role'])} at {top['start']:.0f} s ({top['at_start']}% to {top['at_end']}%): {top['text'][:70]}" if top else "nobody left in the middle"))
    buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=FIELDS, extrasaction="ignore", lineterminator="\n"); w.writeheader()
    for rows in sorted(have.values(), key=lambda r: (r[0]["key"], r[0]["kind"])): w.writerows(rows)
    return buf.getvalue(), notes


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--csv", required=True); ap.add_argument("--results", default=""); a = ap.parse_args(argv)
    import publish, youtube_signin
    access, granted = youtube_signin.access_now()
    if granted and SCOPE not in granted: print("watch time isn't allowed yet; nothing read"); return
    today = dt.date.today(); repo = os.environ["GITHUB_REPOSITORY"]; p = pathlib.Path(a.csv)
    res = json.loads(pathlib.Path(a.results).read_text()) if a.results else {}
    views = {s["id"]: s.get("views") or "" for s in (res.get("shorts") or []) + (res.get("older") or [])}
    text, notes = update(p.read_text(encoding="utf-8") if p.exists() else "", posted(repo), views,
                         lambda v: curve(access, v, "2026-12-01", today.isoformat(), publish.http), lambda k, key: timeline_of(repo, k, key), today)
    p.write_text(text, encoding="utf-8")
    rows = list(csv.DictReader(io.StringIO(text)))
    out = ["## Where people stop watching", "", *[f"- {n}" for n in notes], "", "| Kind of line | Points lost a line | Lines |", "|---|---|---|",
           *[f"| {ROLE.get(k, k)} | {x} | {n} |" for k, x, n in by_role(rows)]]
    print("\n".join(out))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f: f.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
