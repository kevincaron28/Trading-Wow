"""Who renders which frames of a live show (Kevin, Dec 19: "yes render speed up"). Pure Python, no bpy.

Two rules, both about time only (same frames, same quality):
  - Every part gets a spread of the whole show: part j of k takes every k-th frame. Close-ups cost about twice a wide
    shot, so solid blocks made some parts run 108 minutes while others took 45 (Dec 18 raid prep).
  - Parts are short (8 frames, about 20 minutes) and wait in line for the 15 runners. GitHub's machines differ by half (123
    to 191 s a frame in the Dec 19 daily), so one big part each meant waiting for the slowest one, and a show a little too
    long for 15 big parts (over 45 s with the PC on) needed a second full round (about 160 minutes instead of 100). Getting a part ready takes a minute.
  - Kevin's PC takes a third of the frames when it is on (a quarter until Dec 22), in its own run (goldcandle-pc-frames.yml), so its work never
    sits in GitHub's render slots. It takes whole 2-second stretches spread over the show, not every 4th frame: its GPU
    and GitHub's CPUs could differ by a hair, and that must not alternate from frame to frame.
The PC hands its frames in as SLICES pieces. verdict() decides when the PC is gone; only the missing pieces go back to
GitHub, cut into short parts.
Dec 22 (Kevin's yes to "make the PC count"): on the news Short the PC rendered its first piece of 15 frames in 37 minutes,
slower than usual because something else was using its graphics card, and the watch gave everything back to GitHub just
as that piece was done. Now the pieces are smaller (12, about 7 frames each, so the watch sees progress every few
minutes), the pace behind the "went quiet" limit is the measured one, and the PC takes a third. A third is too much when
GitHub has many free machines, so once every GitHub part of the show is done, the pieces the PC hasn't started go back to
GitHub; the piece it is on is waited for first.

Usage:  python studio3d/render_split.py jobs --frames 616 --per 32 [--pc]        -> matrix JSON for the render job
        python studio3d/render_split.py count --ranges ranges.json --share pc --slice 2
        python studio3d/render_split.py done FRAMES                              -> finished frames in a folder
        python studio3d/render_split.py watch --show-run ID --ranges ranges.json --out DIR --size 1080 --quality final
        python studio3d/render_split.py cancel --show-run ID
"""
import argparse, json, math, os, pathlib, shutil, subprocess, sys, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import render_budget as rb

BLOCK = 30           # frames in one stretch (2 s at 15 fps)
EVERY = 3            # the PC takes one stretch in three (four until Dec 22)
SLICES = 12          # pieces the PC uploads one by one (6 until Dec 22; goldcandle-pc-frames.yml has one step each)
MAX_PARTS = 80       # the watchers read a run's first 100 jobs, so very long shows get bigger parts
PART_SETUP_MIN = 1.5 # a runner's minutes before the first frame of a part (Dec 19 logs: about 1.2)
BACK_PER_PART = 16   # frames per part when the PC's frames come back to GitHub
PICKUP_MIN = 15      # the PC must start within this
TOTAL_MIN = 170      # and be done within this, whatever happens
WORKFLOW = "goldcandle-pc-frames.yml"


def is_pc(position):
    return (position // BLOCK) % EVERY == 1


def select(idx, share="all", piece=-1, shard=0, shards=1):
    """The frames of one part. share: all, github (what the PC doesn't take) or pc; piece: one slice of the PC's."""
    if share not in ("all", "github", "pc"):
        raise ValueError(f"unknown share {share!r}")
    if not 0 <= shard < shards:
        raise ValueError(f"part {shard} of {shards}")
    mine = [f for p, f in enumerate(idx) if share == "all" or is_pc(p) == (share == "pc")]
    if piece >= 0:
        per = math.ceil(len(mine) / SLICES)
        mine = mine[piece * per:(piece + 1) * per]
    return mine[shard::shards]


def whole_png(path):
    """True for a finished PNG. A crash can leave half a file, which must be rendered again."""
    path = pathlib.Path(path)
    if not path.exists() or path.stat().st_size < 64:
        return False
    with open(path, "rb") as f:
        f.seek(-12, 2)
        return f.read()[4:8] == b"IEND"


def entry(share, shard, shards, piece=-1):
    return {"anchor": "stage", "shard": shard, "shards": shards, "share": share, "piece": piece}


def github_jobs(frames, per, pc):
    share = "github" if pc else "all"
    k = min(MAX_PARTS, max(1, math.ceil(len(select(range(frames), share)) / per)))
    return [entry(share, i, k) for i in range(k)]


def back_jobs(frames, missing):
    """Short GitHub parts for the PC pieces that never arrived."""
    out = []
    for s in missing:
        k = math.ceil(len(select(range(frames), "pc", s)) / BACK_PER_PART)
        out += [entry("pc", i, k, s) for i in range(k)]
    return out


def estimate(frames, per, size=1080, quality="final", pc=True, lanes=29):   # 29 render machines at once on GitHub Pro with the PC on (Dec 23)
    """Expected minutes for the whole render."""
    k = len(github_jobs(frames, per, pc))
    mine = len(select(range(frames), "github" if pc else "all"))
    part = PART_SETUP_MIN + math.ceil(mine / k) * rb.pace("github", size, quality) / 60
    # As many full rounds as the runners need when parts are long; with short ones the work spreads evenly and the last part
    # runs over by at most its own length.
    gh_min = min(math.ceil(k / lanes) * part, k * part / lanes + part)
    pc_min = rb.part_minutes(len(select(range(frames), "pc")), "pc", size, quality) if pc else 0
    if pc and pc_min > gh_min:
        # GitHub finishes first and takes back the pieces the PC hasn't started (watch): about the time of sharing all
        # the frames by speed, plus one part.
        rate = lanes * 60 / rb.pace("github", size, quality) + 60 / rb.pace("pc", size, quality)
        pc_min = min(pc_min, frames / rate + part)
    return round(max(gh_min, pc_min), 1)


def stall_minutes(frames, size=1080, quality="final"):
    """Longest wait between two pieces before the PC counts as gone: setup plus 2.5 times one piece."""
    n = len(select(range(frames), "pc", 0))
    return max(30.0, rb.SETUP_MIN + 2.5 * n * rb.pace("pc", size, quality) / 60)


def verdict(status, have, waited, quiet, stall, github_done=False, current=None):
    """'done', 'wait', or why the rest goes back to GitHub. waited: minutes since the PC was asked; quiet: since its
    last sign of life (pickup or a finished piece). github_done: every GitHub part of the show is finished; current:
    the piece the PC is rendering now, or None."""
    if len(have) == SLICES:
        return "done"
    if github_done and status == "in_progress" and (current is None or current in have) and quiet <= stall:
        return "GitHub finished its share first"
    if status == "completed":
        return "the PC's run ended early"
    if waited > TOTAL_MIN:
        return "the PC took too long"
    if status != "in_progress":
        return "the PC did not start" if waited > PICKUP_MIN else "wait"
    return "the PC went quiet" if quiet > stall else "wait"


# ---- network (gh) ----
def gh(*args):
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args[:3])}: {r.stderr.strip()[:200]}")
    return r.stdout


def find_run(repo, show_run):
    d = json.loads(gh("api", f"repos/{repo}/actions/workflows/{WORKFLOW}/runs?event=workflow_dispatch&per_page=50"))
    mine = [r for r in d["workflow_runs"] if r["display_title"] == f"PC frames for show {show_run}"]
    return max(mine, key=lambda r: r["id"]) if mine else None


def pieces(repo, run_id):
    d = json.loads(gh("api", f"repos/{repo}/actions/runs/{run_id}/artifacts?per_page=100"))
    return sorted(int(a["name"].rsplit("-", 1)[1]) for a in d["artifacts"]
                  if a["name"].startswith("pc-frames-") and not a["expired"])


def job_status(repo, run_id):
    """The PC job's own status: a run can say in_progress while its job still waits for the PC."""
    jobs = json.loads(gh("api", f"repos/{repo}/actions/runs/{run_id}/jobs"))["jobs"]
    return jobs[0]["status"] if jobs else "queued"


def current_piece(repo, run_id):
    """The piece the PC is rendering or handing in now (step 'Piece k of N' or 'Hand in piece k'), or None."""
    jobs = json.loads(gh("api", f"repos/{repo}/actions/runs/{run_id}/jobs"))["jobs"]
    for st in (jobs[0].get("steps") or []) if jobs else []:
        words = st.get("name", "").split()
        if st.get("status") != "in_progress":
            continue
        try:
            if words[:1] == ["Piece"]:
                return int(words[1]) - 1
            if words[:3] == ["Hand", "in", "piece"]:
                return int(words[3]) - 1
        except (IndexError, ValueError):
            return None
    return None


def github_done(repo, show_run):
    """True when every GitHub render part of the show has finished (the render matrix, not the PC's own run)."""
    jobs, page = [], 1
    while True:
        d = json.loads(gh("api", f"repos/{repo}/actions/runs/{show_run}/jobs?per_page=100&page={page}"))
        jobs += d.get("jobs", [])
        if len(d.get("jobs", [])) < 100 or page >= 5:
            break
        page += 1
    parts = [j for j in jobs if j.get("name", "").startswith("render (")]
    return bool(parts) and all(j.get("status") == "completed" for j in parts)


def cancel(repo, show_run):
    run = find_run(repo, show_run)
    if run and run["status"] != "completed":
        gh("api", "-X", "POST", f"repos/{repo}/actions/runs/{run['id']}/cancel")


def fetch(repo, run_id, piece, idx, out):
    """Download one piece and check that every frame is there. Nothing half-done is kept."""
    tmp = out.parent / f"piece-{piece}"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    try:
        gh("run", "download", str(run_id), "-R", repo, "-n", f"pc-frames-{piece}", "-D", str(tmp))
    except RuntimeError as e:
        print(e)
        return False
    want = {f"frame-{i + 1:05d}.png" for i in select(idx, "pc", piece)}
    if {p.name for p in tmp.glob("*.png") if whole_png(p)} != want:
        print(f"piece {piece} is incomplete")
        return False
    for p in tmp.glob("*.png"):
        shutil.move(str(p), str(out / p.name))
    return True


def watch(repo, show_run, idx, out, size, quality, sleep=time.sleep):
    """Wait for the PC's pieces. Returns (pieces GitHub has to render after all, why)."""
    out.mkdir(parents=True, exist_ok=True)
    start = last = time.time()
    seen, have, run, why, errors = None, [], None, "wait", 0
    stall = stall_minutes(len(idx), size, quality)
    while why == "wait":
        try:
            run = find_run(repo, show_run) or run
            status = "queued"
            if run:
                status = "completed" if run["status"] == "completed" else job_status(repo, run["id"])
                have = pieces(repo, run["id"])
            errors = 0
        except (RuntimeError, ValueError, KeyError) as e:
            errors += 1
            print(e, flush=True)
            if errors > 10:
                why = "GitHub did not answer"
                break
            sleep(60)
            continue
        done_gh, now_on = False, None
        if run and status == "in_progress":
            try:
                done_gh, now_on = github_done(repo, show_run), current_piece(repo, run["id"])
            except (RuntimeError, ValueError, KeyError) as e:
                print(e, flush=True)
        if (status, have) != seen:
            seen, last = (status, have), time.time()
            print(f"PC: {status}, pieces {have}" + (f", on piece {now_on}" if now_on is not None else ""), flush=True)
        why = verdict(status, have, (time.time() - start) / 60, (time.time() - last) / 60, stall, done_gh, now_on)
        if why == "wait":
            sleep(60)
    if why != "done":
        print(f"Back to GitHub: {why}", flush=True)
        try:
            cancel(repo, show_run)
            sleep(30)
            if run:
                have = pieces(repo, run["id"])  # one may have landed just now
        except (RuntimeError, ValueError, KeyError) as e:
            print(e)
    good = [s for s in have if fetch(repo, run["id"], s, idx, out)]
    missing = [s for s in range(SLICES) if s not in good]
    return missing, ("a piece was incomplete" if missing and why == "done" else why)


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    j = sub.add_parser("jobs")
    j.add_argument("--frames", type=int, required=True); j.add_argument("--per", type=int, required=True)
    j.add_argument("--pc", action="store_true")
    c = sub.add_parser("count")
    c.add_argument("--ranges", type=pathlib.Path, required=True); c.add_argument("--share", default="all")
    c.add_argument("--slice", type=int, default=-1)
    c.add_argument("--shard", type=int, default=0); c.add_argument("--shards", type=int, default=1)
    d = sub.add_parser("done")
    d.add_argument("folder", type=pathlib.Path)
    w = sub.add_parser("watch")
    w.add_argument("--show-run", required=True); w.add_argument("--ranges", type=pathlib.Path, required=True)
    w.add_argument("--out", type=pathlib.Path, required=True)
    w.add_argument("--size", type=int, default=1080); w.add_argument("--quality", default="final")
    x = sub.add_parser("cancel")
    x.add_argument("--show-run", required=True)
    a = p.parse_args()
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if a.cmd == "jobs":
        print(json.dumps(github_jobs(a.frames, a.per, a.pc)))
    elif a.cmd == "count":
        print(len(select(json.loads(a.ranges.read_text()), a.share, a.slice, a.shard, a.shards)))
    elif a.cmd == "done":
        print(sum(whole_png(p) for p in a.folder.glob("frame-*.png")))
    elif a.cmd == "cancel":
        cancel(repo, a.show_run)
    else:
        idx = json.loads(a.ranges.read_text())
        missing, why = watch(repo, a.show_run, idx, a.out, a.size, a.quality)
        got = SLICES - len(missing)
        note = f"Kevin's PC: {got} of {SLICES} pieces" + (f"; the rest went back to GitHub ({why})" if missing else "")
        print(note)
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write("back=" + json.dumps(back_jobs(len(idx), missing)) + f"\ngot={got}\n")
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write(note + "\n")


if __name__ == "__main__":
    main()
