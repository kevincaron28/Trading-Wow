"""Before/after listening samples for the lively delivery (ROADMAP item 19). No video.

    python3 studio3d/lively_preview.py EPISODES_DIR OUT_DIR

EPISODES_DIR holds <kind>/episode.json (the sample plans in media/ci/voice-samples). Plans the show twice with the real
planner (show3d.plan): GOLDCANDLE_LIVELY=off (before) and on (after), for the long news-team show (all four anchors)
and for each one-desk short. Writes, per anchor, 19-voices-<anchor>-before.mp3 / -after.mp3 (the same few lines, joined
with short pauses, both at -14 LUFS), and report.json / report.txt: each short's posted length, the mix loudness after
the show's own loudness chain, Rhubarb mouth cues per anchor (set RHUBARB) and whether the mouth stays shut in each pause.
"""
import json, os, pathlib, subprocess as sp, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "media"))
import numpy as np  # noqa: E402
import broadcast_v2 as v2  # noqa: E402
import episode3d as e3  # noqa: E402
import show3d  # noqa: E402

LINES = 4
SHORT_MAX = 35.0


def run_plan(eps, out, lively, length, kinds=None):
    os.environ["GOLDCANDLE_LIVELY"] = lively; os.environ["GOLDCANDLE_LENGTH"] = length
    meta = show3d.plan(eps, out, kinds)
    return meta


def clip(out, b, lively):
    os.environ["GOLDCANDLE_LIVELY"] = lively
    x = v2.read_wav(out / "lines" / f"{show3d.line_key(b)}.wav")
    a, e = v2.speech_span(x)
    return x[int(a * v2.SR): int(e * v2.SR)]


def mp3(x, path):
    wav = path.with_suffix(".wav"); e3.write_wav(wav, x)
    sp.run(["ffmpeg", "-y", "-v", "error", "-i", str(wav), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000",
            "-ac", "1", "-b:a", "128k", str(path)], check=True)
    wav.unlink()


def cues(plan_dir, anchor):
    exe = os.environ.get("RHUBARB")
    d = plan_dir / "anchors" / anchor
    if not exe or not (d / "voice16k.wav").exists(): return None
    r = sp.run([exe, "-q", "-f", "json", "--dialogFile", str(d / "dialog.txt"), str(d / "voice16k.wav")],
               capture_output=True, text=True, timeout=600)
    return json.loads(r.stdout)["mouthCues"] if r.returncode == 0 else None


def shut_share(cue_list, t0, t1):
    """Share of [t0, t1] where Rhubarb keeps the mouth at rest or closed (X or A)."""
    if t1 <= t0: return None
    shut = sum(max(0.0, min(t1, c["end"]) - max(t0, c["start"])) for c in cue_list if c["value"] in ("X", "A"))
    return round(float(shut / (t1 - t0)), 2)


def main(eps, out):
    out.mkdir(parents=True, exist_ok=True); rep = {"shorts": {}, "anchors": {}, "lines": []}
    plans = {}
    for lively in ("off", "on"):
        plans[lively] = (out / f"plan-long-{lively}", run_plan(eps, out / f"plan-long-{lively}", lively, "long"))
        for kind in sorted(p.parent.name for p in eps.glob("*/episode.json")):
            meta = run_plan(eps, out / f"plan-short-{kind}-{lively}", lively, "short", [kind])
            rep["shorts"].setdefault(kind, {})[lively] = meta["video"]
            mix = out / f"plan-short-{kind}-{lively}" / "mix.wav"
            rep["shorts"][kind][lively + "_lufs"] = round(e3._lufs(mix, e3.loud_filter(mix)), 2)
            rep["shorts"][kind].setdefault("engine", meta["voice_engine"])
    (on_dir, on), (off_dir, off) = plans["on"], plans["off"]
    before = {(b["speaker"], b["voice"]): b for b in off["timeline"]}
    gap = np.zeros(int(0.45 * v2.SR), np.float32)
    for a in on["anchors"]:
        mine = [b for b in on["timeline"] if b["speaker"] == a and (b["speaker"], b["voice"]) in before]
        pick = [b for b in mine if b.get("delivery")][:LINES]
        pick += [b for b in mine if b not in pick][: LINES - len(pick)]
        pick.sort(key=lambda b: b["index"])
        if not pick: continue
        xa, xb = [], []
        for b in pick:
            xb += [clip(off_dir, before[(a, b["voice"])], "off"), gap]
            xa += [clip(on_dir, b, "on"), gap]
            rep["lines"].append(dict(anchor=a, voice=b["voice"], delivery=b.get("delivery"),
                                     before_s=round(len(xb[-2]) / v2.SR, 2), after_s=round(len(xa[-2]) / v2.SR, 2)))
        mp3(np.concatenate(xb), out / f"19-voices-{a}-before.mp3")
        mp3(np.concatenate(xa), out / f"19-voices-{a}-after.mp3")
        info = {}
        for lively, (d, meta) in plans.items():
            c = cues(d, a)
            if c is None: continue
            info[f"cues_{lively}"] = len(c)
            if lively == "on":
                pauses = []
                for b in meta["timeline"]:
                    if b["speaker"] != a or not (b.get("delivery") or {}).get("pause_at"): continue
                    at = b["delivery"]["pause_at"]; w = b["words"]
                    if len(w) > at:
                        t0, t1 = w[at - 1][1], w[at][0]
                        pauses.append(dict(pause=[round(t0, 2), round(t1, 2)], shut=shut_share(c, t0 + 0.04, t1 - 0.04),
                                           shapes="".join(x["value"] for x in c if x["end"] > t0 and x["start"] < t1)))
                info["mouth_shut_in_pauses"] = pauses
        rep["anchors"][a] = info
    rep["long"] = {"off": off["video"], "on": on["video"]}
    (out / "report.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False))
    lines = ["Lively voices preview (ROADMAP item 19). Sample plans (media/ci/voice-samples), not today's data.", "",
             "Posted length of each one-desk short (seconds, title frame included; must stay <= 35):"]
    for k, v in rep["shorts"].items():
        lines.append(f"  {k:7s} before {v['off']:5.2f}  after {v['on']:5.2f}   loudness after the show's chain: before {v['off_lufs']} LUFS, after {v['on_lufs']} LUFS   voice {v['engine']}")
    lines.append(f"  long news-team show: before {rep['long']['off']:.2f} s, after {rep['long']['on']:.2f} s")
    lines += ["", "Rhubarb mouth cues per anchor (long show) and share of each pause with the mouth shut:"]
    for a, v in rep["anchors"].items(): lines.append(f"  {a:8s} {v}")
    lines += ["", "Lines in the samples:"]
    for l in rep["lines"]:
        lines.append(f"  {l['anchor']:8s} {l['before_s']:4.2f}s -> {l['after_s']:4.2f}s  {json.dumps(l['delivery'] or {})}  {l['voice']}")
    (out / "report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    bad = [k for k, v in rep["shorts"].items() if v["on"] > SHORT_MAX + 1e-6]
    if bad: print("TOO LONG:", bad); return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])))
