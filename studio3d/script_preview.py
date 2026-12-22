"""Before/after script samples of the news shows, text and real timing, no video (media/ROADMAP.md item 49).

    python3 studio3d/script_preview.py BEFORE_TREE AFTER_TREE FIXTURES OUT_DIR KEY@NOW [KEY@NOW ...]

For each news key (a forum day 2026-12-21, or a Wowhead story 2026-12-21-w384317) at its planning time and each tree (a checkout of the code
before and after the change), plans the episode with that tree's own produce.py from the same captured sources
(media/source_capture.py), then the short show with that tree's own show3d.plan: real Kokoro voices, real line lengths,
the title frame counted. Writes report.md (both scripts side by side with each line's start time and the posted length)
and report.json. No render, no publishing.
"""
from __future__ import annotations
import json, os, pathlib, subprocess as sp, sys

RUN = ("import sys, pathlib; t = pathlib.Path(sys.argv[1]); sys.path[:0] = [str(t / 'studio3d'), str(t / 'media')]; "
       "import show3d; show3d.plan(pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3]))")


def one(tree: pathlib.Path, fixtures, now, key, work: pathlib.Path):
    eps = work / "eps"; (eps / "news").mkdir(parents=True, exist_ok=True)
    r = sp.run([sys.executable, str(tree / "media" / "produce.py"), "--kind", "news", "--key", key, "--now", now,
                "--fixtures", str(fixtures), "--plan-only", "--out", str(eps / "news")], capture_output=True, text=True)
    if not (eps / "news" / "episode.json").exists():
        return dict(error=(r.stdout + r.stderr)[-1500:] or "no episode")
    env = dict(os.environ, GOLDCANDLE_LENGTH="short")
    p = sp.run([sys.executable, "-c", RUN, str(tree), str(eps), str(work / "plan")], capture_output=True, text=True, env=env, cwd=str(tree))
    if p.returncode:
        return dict(error=(p.stdout + p.stderr)[-1500:])
    meta = json.loads((work / "plan" / "timeline.json").read_text())
    ep = json.loads((eps / "news" / "episode.json").read_text())
    lines = [dict(start=round(b["start"] + meta["title"], 1), length=round(b["length"], 1), speaker=b["speaker"], role=b["role"],
                  voice=b["voice"], said=b.get("said", b["voice"])) for b in meta["timeline"]]
    return dict(video=meta["video"], lines=lines, news=round(sum(l["length"] for l in lines if l["role"] == "story"), 1), words=sum(len(l["voice"].split()) for l in lines),
                scenes=[dict(label=s.get("label"), title=s.get("title"), metric=s.get("metric"), voice=s.get("voice")) for s in ep["scenes"]],
                source=ep.get("source"), plans=[ln for ln in p.stdout.splitlines() if ln.startswith("PLAN")])


def md(key, side, r):
    if "error" in r:
        return [f"**{side}:** no show ({r['error'].strip().splitlines()[-1] if r['error'].strip() else 'no episode'})", ""]
    out = [f"**{side}: {r['video']:.1f} s posted, {r['news']:.1f} s of it the news itself, {r['words']} words spoken**", "", "| at | who | line |", "|---|---|---|"]
    out += [f"| {l['start']:.1f} s | {l['speaker']} | {l['said'].replace('|', '/')} |" for l in r["lines"]]
    return out + [""]


def main(before, after, fixtures, out, keys):
    out.mkdir(parents=True, exist_ok=True)
    rep, text = {}, ["# News show scripts, before and after", "", "Same captured sources for both; short show, real Kokoro voices, title frame counted.", ""]
    for kn in keys:
        k, now = kn.split("@")
        rep[k] = {side: one(tree, fixtures, now, k, out / "work" / side / k) for side, tree in (("before", before), ("after", after))}
        text += [f"## {k} (planned at {now})", ""] + md(k, "Before", rep[k]["before"]) + md(k, "After", rep[k]["after"])
        src = rep[k]["after"].get("source") or rep[k]["before"].get("source")
        if src: text += [f"Source: {src}", ""]
    (out / "report.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False))
    (out / "report.md").write_text("\n".join(text), encoding="utf-8")
    print("\n".join(text))


if __name__ == "__main__":
    a = sys.argv[1:]
    main(pathlib.Path(a[0]).resolve(), pathlib.Path(a[1]).resolve(), pathlib.Path(a[2]).resolve(), pathlib.Path(a[3]).resolve(), a[4:])
