"""How big each render part of a GoldCandle 3D show may be, and how long the whole render should take.

The Dec 18 raid prep missed its slot: 8 parts of ~77 frames each, and GitHub's runners render a final 1080p frame in
about 2.5 minutes, so every GitHub part needed over 3 hours, past its job limit. This module splits before rendering,
so that no part's estimate goes past PART_TARGET (90 min) and none can come near PART_LIMIT (2 h, well under the job
timeout). Paces are measured, per runner type, for the final look (Cycles, 1080x1920, 20 samples):
  - GitHub ubuntu-24.04 (4 CPU): ~150 s a frame (Dec 17 daily shard: 26 frames in ~70 min with setup)
  - Kevin's PC (GTX 1060, CUDA): ~26 s a frame (Dec 18 raid prep: 77 frames in 33 min)
  Dec 22 remeasure, after soft focus, the side chart and the skin and hair work: GitHub 160-290 s a frame (news Short,
  run 51156335965), the PC 64-75 s (run 51127679533; 135-184 s while something else used its graphics card).
Previews (Eevee, PR 166) and smaller frames are scaled from those.

Usage from a workflow:  python studio3d/render_budget.py --frames 616 --wanted 30 --size 1080 --quality final \
                          --pc-jobs 4 --slots 24      -> prints JSON {"per_job": .., "jobs": .., "minutes": ..}
"""
import argparse, json, math

PACE = {"github": 240.0, "pc": 70.0}   # seconds per final 1080p frame (Dec 22 remeasure)
SETUP_MIN = 10.0                        # per part: checkout, Blender download, scene load, upload
PART_TARGET_MIN = 90.0                  # aim: every part done in 90 min
PART_LIMIT_MIN = 120.0                  # never plan a part longer than 2 h
GITHUB_SLOTS = 40                       # GitHub Pro runs at most 40 hosted jobs at once (free plan: 20; Pro since Dec 23)


def pace(runner, size=1080, quality="final"):
    """Seconds per frame on this runner for this frame size and look."""
    s = PACE[runner] * (size / 1080.0) ** 2
    return s * (0.15 if quality == "preview" else 1.0)


def part_minutes(frames, runner, size=1080, quality="final"):
    return SETUP_MIN + frames * pace(runner, size, quality) / 60.0


def frames_per_job(wanted, size=1080, quality="final"):
    """The wanted frames per part, cut down until a GitHub part fits the 90-minute target."""
    most = max(1, math.floor((PART_TARGET_MIN - SETUP_MIN) * 60.0 / pace("github", size, quality)))
    return max(1, min(int(wanted), most))


def plan(frames, wanted, size=1080, quality="final", pc_jobs=0, slots=24):
    """Parts, frames per part and the expected wall-clock minutes for the whole render.

    The first pc_jobs parts run one after another on Kevin's PC; the rest run on GitHub, up to
    min(slots - pc_jobs, GITHUB_SLOTS) at a time.
    """
    per = frames_per_job(wanted, size, quality)
    jobs = max(1, math.ceil(frames / per))
    pc = min(pc_jobs, jobs)
    gh_jobs = jobs - pc
    lanes = max(1, min(max(1, slots - pc), GITHUB_SLOTS))
    gh_minutes = math.ceil(gh_jobs / lanes) * part_minutes(per, "github", size, quality) if gh_jobs else 0.0
    pc_minutes = pc * part_minutes(per, "pc", size, quality)
    longest_part = part_minutes(per, "github" if gh_jobs else "pc", size, quality)
    assert longest_part <= PART_LIMIT_MIN, f"part estimate {longest_part:.0f} min is over the {PART_LIMIT_MIN:.0f} min limit"
    return {"frames": frames, "per_job": per, "jobs": jobs, "pc_jobs": pc,
            "part_minutes": round(longest_part, 1), "minutes": round(max(gh_minutes, pc_minutes), 1)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--frames", type=int, required=True); p.add_argument("--wanted", type=int, default=30)
    p.add_argument("--size", type=int, default=1080); p.add_argument("--quality", default="final")
    p.add_argument("--pc-jobs", type=int, default=0); p.add_argument("--slots", type=int, default=24)
    a = p.parse_args()
    print(json.dumps(plan(a.frames, a.wanted, a.size, a.quality, a.pc_jobs, a.slots)))


if __name__ == "__main__":
    main()
