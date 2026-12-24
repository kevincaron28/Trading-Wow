"""The week's figures for the weeklies made for the Tuesday maintenance (Kevin, Dec 24: "make weekly finish earlier on Tuesdays
instead? in best world we get them during patch server downtime").

The published weekly recap runs reset to reset and is out after the servers are back (Tuesday 15:30 UTC), too late for a show
that takes one and a half to three hours to render. From Dec 29 the shows tell the 7 days up to Tuesday 05:00 UTC (midnight in
Toronto in winter), built by collector/weekly-early.ts with the published recap's own rules, on the show's GitHub runner, from
the public data branch. The app, Discord, the podcasts, the economy page and the other regions keep their reset-to-reset week.

`recap_file` gives studio3d/show_pick.py the file for a reset day:
  1. the one an earlier run on main built (artifact goldcandle-weekly-recap-<key>), so Week in Gold and Semaine en Or tell
     exactly the same figures;
  2. else, until the published recap is out (15:30 UTC that Tuesday), it is built now; the plan job keeps it as that artifact;
  3. else None with a reason: before 15:30 UTC the weekly waits for the next run, after it the published recap is used, as before.
"""
from __future__ import annotations
import datetime as dt, io, json, os, pathlib, subprocess, sys, tempfile, zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import release

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO = "kevincaron28/trading-wow"
HOUSE = 113
AUTO = ("schedule", "repository_dispatch")
# What collector/weekly-early.ts reads for one house (collector/weekly.ts loadContext and loadHouse): about 90 MB, seconds.
FILES = ("/meta.json", "/items.json", f"/index/{HOUSE}.json", f"/h2/{HOUSE}/", f"/early/{HOUSE}/")


def artifact(key):
    return f"goldcandle-weekly-recap-{key[:10]}"


def open_until(key):
    """Until when the early week may be built: the published reset-to-reset recap is out half an hour after the reset."""
    return dt.datetime.combine(dt.date.fromisoformat(key[:10]), dt.time(15, 30), dt.timezone.utc)


def _gh(path, raw=False):
    r = subprocess.run(["gh", "api", path], capture_output=True)
    if r.returncode != 0: raise RuntimeError(r.stderr.decode(errors="replace").strip()[-200:])
    return r.stdout if raw else json.loads(r.stdout)


def valid(recap, key):
    """The early week of this reset day, whole (7 days to 05:00 UTC)."""
    end = release.weekly_early_end(key).timestamp()
    return (isinstance(recap, dict) and recap.get("early") is True and recap.get("kind") == "weekly" and recap.get("key") == key[:10]
            and recap.get("house") == HOUSE and recap.get("end") == end and recap.get("start") == end - 7 * 86400)


def kept(key, gh=_gh):
    """The file an earlier scheduled run on main built, or None."""
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not repo: return None
    try:
        arts = gh(f"repos/{repo}/actions/artifacts?name={artifact(key)}&per_page=100")["artifacts"]
        for a in sorted(arts, key=lambda a: a["created_at"]):   # the first one built is the week's
            run = a.get("workflow_run") or {}
            if a["expired"] or run.get("head_branch") != "main" or gh(f"repos/{repo}/actions/runs/{run['id']}")["event"] not in AUTO: continue
            data = json.loads(zipfile.ZipFile(io.BytesIO(gh(f"repos/{repo}/actions/artifacts/{a['id']}/zip", raw=True))).read(f"weekly-{key[:10]}.json"))
            if valid(data, key): return data
    except (RuntimeError, KeyError, ValueError, OSError, zipfile.BadZipFile) as e:
        print("could not read the week's kept figures:", e)
    return None


def from_data(script, key, out, now):
    """Runs collector/<script> on the newest public prices, writing `out`. Returns "" or why not. Also media/live_day.py's."""
    url = f"https://github.com/{os.environ.get('GITHUB_REPOSITORY') or REPO}"
    with tempfile.TemporaryDirectory() as t:
        steps = [["git", "init", "-q", t], ["git", "-C", t, "remote", "add", "origin", url],
                 ["git", "-C", t, "sparse-checkout", "set", "--no-cone", *FILES],
                 ["git", "-C", t, "fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", "data"],
                 ["git", "-C", t, "checkout", "-q", "FETCH_HEAD"],
                 ["node", "--max-old-space-size=4096", str(ROOT / "collector" / script), t, key[:10], str(out), "--now", now.isoformat()]]
        for cmd in steps:
            try: r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            except (OSError, subprocess.TimeoutExpired) as e: return f"{cmd[0]} did not finish: {type(e).__name__}"
            if r.returncode != 0:
                said = (r.stdout.strip() if r.returncode == 3 else r.stderr.strip() or r.stdout.strip()).splitlines()
                return said[-1][:200] if said else f"{cmd[0]} failed ({r.returncode})"
        print(r.stdout.strip())
    return ""


def build(key, out, now):
    """Builds the early week from the data branch into `out`. Returns "" or why not."""
    why = from_data("weekly-early.ts", key, out, now)
    if why: return why
    try: ok = valid(json.loads(pathlib.Path(out).read_text()), key)
    except (OSError, ValueError): ok = False
    return "" if ok else "the built week isn't the one asked for"


def recap_file(key, folder, now, keep=kept, make=build):
    """(path or None, reason). The early week's file for this reset day; see the module notes. A new one is also put in
    `folder`/new for the plan job to keep."""
    if not release.early_weekly(key): return None, "not a week made for the maintenance"
    folder = pathlib.Path(folder); folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"weekly-{key[:10]}.json"
    if out.is_file(): return out, ""
    data = keep(key)
    if data is not None:
        out.write_text(json.dumps(data)); return out, ""
    if now < release.weekly_early_end(key): return None, "the week isn't over yet"
    if now >= open_until(key): return None, "the published recap is out"
    why = make(key, out, now)
    if why:
        out.unlink(missing_ok=True); return None, why
    (folder / "new").mkdir(exist_ok=True); (folder / "new" / out.name).write_bytes(out.read_bytes())
    return out, ""


if __name__ == "__main__":
    # python media/weekly_early.py <reset day> <folder>   -> builds or fetches the file and prints where it is
    path, why = recap_file(sys.argv[1], sys.argv[2], dt.datetime.now(dt.timezone.utc))
    print(path or why); sys.exit(0 if path else 1)
