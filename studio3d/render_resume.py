"""Resume a live show that failed, instead of rendering it again from the start (Kevin, Dec 21: "it doesnt make sense
that if it faild it has to restart all over").

Every render part uploads its frames the moment it finishes (show-frames-* artifacts, kept 3 days). When a scheduled or
collector-started run of the live show picks an episode that an earlier run of the last RECENT_H hours already planned and
staged but never finished, it takes that run's plan and scene (show-plan, show-anchor-*) and its finished frames, renders
only the frames still missing, and composes as usual. Nothing GitHub's own "re-run failed jobs" does is needed (it refused
on Dec 21). A chain of runs is followed back to the run that staged the scene; after MAX_CHAIN runs the show starts fresh,
in case the scene itself is what keeps failing.

Usage:  python studio3d/render_resume.py find --episode goldcandle-113-daily-2026-12-21 --run 123 --out resume.json
        python studio3d/render_resume.py fetch --runs 120,121 --prefix show-frames- --out DIR
        python studio3d/render_resume.py missing --ranges stage-ranges.json --have DIR --out missing.json
        python studio3d/render_resume.py jobs --missing missing.json --per 8          -> matrix JSON (or [])
(env GH_TOKEN, GITHUB_REPOSITORY)
"""
import argparse, datetime as dt, io, json, math, os, pathlib, subprocess, sys, zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import render_split as rs
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "media"))
import live_day

WORKFLOW = "goldcandle-studio3d-show.yml"
RECENT_H = 20        # artifacts are kept 3 days; a show this old is resumed, anything older starts fresh
MAX_CHAIN = 3        # runs in a row that may share one scene
AUTO = ("schedule", "repository_dispatch")
NEEDED = ("show-plan", "show-anchor-stage")


def ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def candidates(runs, current, now):
    """Earlier finished runs on main, newest first, that may hold a scene and frames for this show."""
    out = []
    for r in runs:
        if r["id"] >= current or r.get("head_branch") != "main" or r.get("event") not in AUTO:
            continue
        if r.get("status") != "completed" or r.get("conclusion") not in ("failure", "cancelled", "timed_out"):
            continue
        made = ts(r.get("created_at"))
        if made and (now - made).total_seconds() > RECENT_H * 3600:
            continue
        out.append(r)
    return sorted(out, key=lambda r: r["id"], reverse=True)


def stale(episode, root, run, runs, now):
    """True for an evening show (media/live_day.py) whose prices were read too long ago to pick up again: it starts over with
    fresh ones (Kevin, Dec 24: old prices are useless). root: the run that read them."""
    kind, key = (str(episode or "").split("-", 3) + ["", ""])[2:4]
    if not live_day.live(kind, key): return False
    read = ts(next((r.get("created_at") for r in runs if r["id"] == root), None) or run.get("created_at"))
    return read is None or (now - read).total_seconds() > live_day.RESUME_H * 3600


def plan_for(run, artifacts, read_plan):
    """{"root", "frames_from"} when `run` can be resumed, else None. read_plan(run_id, artifact) -> {name: bytes}."""
    live = {a["name"]: a for a in artifacts if not a.get("expired")}
    if "show-plan" not in live:
        return None
    files = read_plan(run["id"], live["show-plan"])
    chain = json.loads(files["resume.json"]) if "resume.json" in files else None
    if chain:
        return {"root": chain["root"], "frames_from": chain["frames_from"] + [run["id"]],
                "episode": json.loads(files.get("publication.json", b"{}")).get("episode_id")}
    if "show-anchor-stage" not in live:
        return None   # never got as far as the scene: nothing to reuse
    return {"root": run["id"], "frames_from": [run["id"]], "episode": json.loads(files.get("publication.json", b"{}")).get("episode_id")}


def find(episode, current, runs, artifacts_of, read_plan, now):
    for r in candidates(runs, current, now):
        p = plan_for(r, artifacts_of(r["id"]), read_plan)
        if not p or p["episode"] != episode or stale(episode, p["root"], r, runs, now):
            continue
        if len(p["frames_from"]) > MAX_CHAIN:
            return None   # this scene failed too often: start fresh
        return {"root": p["root"], "frames_from": p["frames_from"]}
    return None


def unfinished(runs, artifacts_of, read_plan, posted, now, mine=lambda episode: True):
    """The newest show a run started and never finished: {"episode", "files"} or None. It is finished first, whatever its
    own start window says (Dec 21: an alert that failed at 8 PM would otherwise never have been made, because alerts only
    start before 8 PM). posted(episode) is True once YouTube has it; mine(episode): whether this line of shows makes it."""
    for r in candidates(runs, 1 << 62, now):
        live = {a["name"]: a for a in artifacts_of(r["id"]) if not a.get("expired")}
        if "show-plan" not in live:
            continue
        files = read_plan(r["id"], live["show-plan"])
        ep = json.loads(files.get("publication.json", b"{}")).get("episode_id")
        if not mine(ep):
            continue
        chain = json.loads(files["resume.json"]) if "resume.json" in files else {"frames_from": []}
        if stale(ep, chain.get("root"), r, runs, now):
            continue
        if not ep or posted(ep) or len(chain["frames_from"]) + 1 > MAX_CHAIN:
            continue
        if "resume.json" not in files and "show-anchor-stage" not in live:
            continue
        return {"episode": ep, "files": files}
    return None


def missing(idx, have_names):
    """Frames of the plan with no finished file yet."""
    return [i for i in idx if f"frame-{i + 1:05d}.png" not in have_names]


def jobs(missing_idx, per):
    """GitHub parts for the missing frames: every part takes a spread of them (render_split.select, share all)."""
    if not missing_idx:
        return []
    k = min(rs.MAX_PARTS, max(1, math.ceil(len(missing_idx) / per)))
    return [{**rs.entry("all", i, k), "ranges": "missing"} for i in range(k)]


# ---- network ----

def api(path, raw=False):
    r = subprocess.run(["gh", "api", path], capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"gh api {path}: {r.stderr.decode()[:200]}")
    return r.stdout if raw else json.loads(r.stdout)


def artifacts_of(repo):
    return lambda run_id: api(f"repos/{repo}/actions/runs/{run_id}/artifacts?per_page=100")["artifacts"]


def unzip(repo, artifact):
    return zipfile.ZipFile(io.BytesIO(api(f"repos/{repo}/actions/artifacts/{artifact['id']}/zip", raw=True)))


def read_plan(repo):
    def read(_run_id, artifact):
        z = unzip(repo, artifact)
        return {n: z.read(n) for n in z.namelist() if n in ("publication.json", "resume.json", "episode.json")}
    return read


def fetch(repo, runs, prefix, out):
    """Every finished frame of these runs into one folder; whole PNGs only (a cut-off part may have left half a file)."""
    out.mkdir(parents=True, exist_ok=True)
    got = 0
    for run_id in runs:
        for a in artifacts_of(repo)(run_id):
            if a.get("expired") or not a["name"].startswith(prefix):
                continue
            try:
                z = unzip(repo, a)
            except (RuntimeError, zipfile.BadZipFile) as e:
                print(f"skipped {a['name']} of run {run_id}: {e}")   # its frames are rendered again (where) or fail the count (compose)
                continue
            for n in z.namelist():
                name = pathlib.PurePosixPath(n).name
                if not (name.startswith("frame-") and name.endswith(".png")):
                    continue
                dest = out / name
                dest.write_bytes(z.read(n))
                if rs.whole_png(dest): got += 1
                else: dest.unlink()
    return got


def main():
    p = argparse.ArgumentParser(); sub = p.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("find"); f.add_argument("--episode", required=True); f.add_argument("--run", type=int, required=True)
    f.add_argument("--out", type=pathlib.Path, required=True)
    g = sub.add_parser("fetch"); g.add_argument("--runs", required=True); g.add_argument("--prefix", default="show-frames-")
    g.add_argument("--out", type=pathlib.Path, required=True)
    m = sub.add_parser("missing"); m.add_argument("--ranges", type=pathlib.Path, required=True)
    m.add_argument("--have", type=pathlib.Path, required=True); m.add_argument("--out", type=pathlib.Path, required=True)
    j = sub.add_parser("jobs"); j.add_argument("--missing", type=pathlib.Path, required=True); j.add_argument("--per", type=int, required=True)
    a = p.parse_args()
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if a.cmd == "find":
        try:
            runs = api(f"repos/{repo}/actions/workflows/{WORKFLOW}/runs?branch=main&per_page=100")["workflow_runs"]
            r = find(a.episode, a.run, runs, artifacts_of(repo), read_plan(repo), dt.datetime.now(dt.timezone.utc))
        except (RuntimeError, KeyError, ValueError, zipfile.BadZipFile) as e:
            print(f"No resume ({e}); the show renders from the start."); r = None
        a.out.write_text(json.dumps(r or {}))
        print(f"Resuming from run {r['root']} (frames from {r['frames_from']})" if r else "Nothing to resume: a fresh render.")
    elif a.cmd == "fetch":
        print(fetch(repo, [int(x) for x in a.runs.split(",") if x], a.prefix, a.out), "finished frames")
    elif a.cmd == "missing":
        idx = json.loads(a.ranges.read_text())
        have = {q.name for q in a.have.glob("frame-*.png")} if a.have.exists() else set()
        left = missing(idx, have)
        # Dec 22: the folder for missing.json didn't exist on the runner, so every resumed show failed at "where".
        a.out.parent.mkdir(parents=True, exist_ok=True); a.out.write_text(json.dumps(left))
        print(f"{len(idx) - len(left)} of {len(idx)} frames already rendered, {len(left)} to render")
    else:
        print(json.dumps(jobs(json.loads(a.missing.read_text()), a.per)))


if __name__ == "__main__":
    main()
