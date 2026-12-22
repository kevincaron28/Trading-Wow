"""Redo a live show's render parts that came back without frames, in the same run (Kevin, Dec 22: "make sure shows
always go through").

Until now one bad part failed the whole run: on Dec 21 and Dec 22 a GitHub machine hung while installing system
packages, the show then waited for every other part to finish, failed, and only a new run (the render watch's restart)
picked it up, an hour or more later. Now a render part never fails the run: it uploads its frames when it has them all,
and this script lists the parts whose frames never arrived (show-frames-<anchor>-<shard> missing) so the render-again
job renders just those, straight away, in the same run. If a part fails twice, the run fails as before and the render
watch's restart (render_resume.py) is the third chance.

Usage:  python studio3d/render_redo.py --jobs '<where.outputs.jobs>' --run RUN_ID   (env GH_TOKEN, GITHUB_REPOSITORY)
        -> prints the parts to redo as JSON ("[]" when every part delivered)
"""
import argparse, json, os, subprocess, sys


def artifact_name(job):
    """The artifact a render part uploads (goldcandle-studio3d-show.yml, render job)."""
    return f"show-frames-{job['anchor']}-{job['shard']}"


def to_redo(jobs, names):
    """The parts with no frames artifact. names: the run's artifact names (expired ones left out by the caller)."""
    have = set(names)
    return [j for j in jobs if artifact_name(j) not in have]


def run_artifacts(repo, run_id):
    """Every unexpired artifact name of a run (paged: long shows have more than 100)."""
    out, page = [], 1
    while True:
        r = subprocess.run(["gh", "api", f"repos/{repo}/actions/runs/{run_id}/artifacts?per_page=100&page={page}"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"artifacts of run {run_id}: {r.stderr.strip()[:200]}")
        d = json.loads(r.stdout)
        arts = d.get("artifacts", [])
        out += [a["name"] for a in arts if not a.get("expired")]
        if len(arts) < 100 or len(out) >= d.get("total_count", 0):
            return out
        page += 1


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--jobs", required=True, help="the render matrix (JSON list)")
    p.add_argument("--run", required=True)
    a = p.parse_args()
    jobs = json.loads(a.jobs)
    redo = to_redo(jobs, run_artifacts(os.environ["GITHUB_REPOSITORY"], a.run))
    print(f"{len(jobs) - len(redo)} of {len(jobs)} parts delivered their frames; redoing {len(redo)}", file=sys.stderr)
    print(json.dumps(redo))


if __name__ == "__main__":
    main()
