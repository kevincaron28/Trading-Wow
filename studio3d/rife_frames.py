"""Smoother movement for GoldCandle Live (media/ROADMAP.md item 15, private R&D, off by default).

The anchors render at 15 pictures a second (show3d.ANCHOR_FPS) and the video runs at 30, so every anchor picture is
shown twice while the cards and the ticker move at 30. RIFE (Practical-RIFE by hzwer, MIT licence, model files under the
same MIT licence per its README) makes the picture halfway between two rendered ones, so the goblins move at 30 too,
with no extra Blender render.

Switch: GOLDCANDLE_RIFE=on (repository variable of the same name in the show workflow). Anything else, or a failure
anywhere in this step, leaves the show exactly as before: compose only uses a halfway picture that exists.

  python studio3d/rife_frames.py run --frames FRAMES/stage --model RIFE_DIR [--light light.json]
      Writes mid-NNNNN.png beside frame-NNNNN.png: the picture halfway to the next rendered frame. Skipped across a
      camera cut (shots.json "cameras"), next to a frame missing from the render, and for frames only seen blurred
      behind a chart (light.json, half size).
  python studio3d/rife_frames.py compare --video show.mp4 --start 0.3 --end 10.3 --model RIFE_DIR --out DIR
      Kevin's comparison (done when he has compared 10 s both ways): the anchor pictures of a posted show, as they air
      (each shown twice) beside the same seconds with RIFE's halfway pictures, plus close-up stills and timings.

Everything above the Model class is plain Python for the tests (test_rife_frames.py); the model needs torch.
"""
from __future__ import annotations
import argparse, json, os, pathlib, sys, time

RIFE_REPO = "https://github.com/hzwer/Practical-RIFE"
RIFE_COMMIT = "bbfd2ea90910789a860ea3e2b32a240cd577b75e"   # pinned: code read on Dec 21 2026
# Model files: the README's own Google Drive links. "The content of these links is under the same MIT license as this
# project." 4.26 is its newest full model (2024-09-21).
WEIGHTS = {"4.26": "1gViYvvQrtETBgU1w8axZSsr7YUuw31uy"}
WEIGHTS_SHA256 = {"4.26": "c2452dd2b244947d4be580156bbead60d6b72af5736860f7d6b3f99648c9c4cc"}   # first download, Dec 21 2026 (GitHub run 50815186833)
ANCHOR_FPS = 15
VIDEO_FPS = 30


def enabled(value=None) -> bool:
    """The switch. Off unless GOLDCANDLE_RIFE says on."""
    v = os.environ.get("GOLDCANDLE_RIFE", "") if value is None else value
    return str(v).strip().lower() in ("on", "1", "true", "yes")


def frame_name(i: int) -> str:
    return f"frame-{i + 1:05d}.png"          # render_ranges.py: anchor frame i is frame-{i+1:05d}.png


def mid_name(i: int) -> str:
    return f"mid-{i + 1:05d}.png"            # halfway from frame i to frame i + 1


def cut_after(cameras, anchor_fps=ANCHOR_FPS, video_fps=VIDEO_FPS) -> set[int]:
    """Anchor frames i with a camera cut before frame i + 1. Blender renders anchor frame i at timeline frame 1 + 2i
    (render_ranges.py, step 2) and a camera marker sits at 1 + round(start * 30) (show_stage.py, show_cameras.py)."""
    step = video_fps // anchor_fps; out = set()
    for c in cameras or []:
        m = 1 + round(float(c["start"]) * video_fps)
        if m <= 1: continue
        i = (m - 2) // step                   # 1 + step * i < m <= 1 + step * (i + 1)
        out.add(i)
    return out


def pairs(idx, light=(), cuts=()) -> list[int]:
    """Frames i whose halfway picture to i + 1 can be made: both rendered, both full size, no camera cut between."""
    have = set(idx); light = set(light); cuts = set(cuts)
    return [i for i in sorted(have) if i + 1 in have and i not in light and i + 1 not in light and i not in cuts]


def pick(now, rendered, mids, anchor_fps=ANCHOR_FPS):
    """Which picture shows at show second `now` on the 30 fps grid: ("mid", i) on the second of the two video frames
    that used to repeat anchor frame i, when its halfway picture exists; else ("frame", i). rendered: sorted ids."""
    import bisect
    h = round(now * anchor_fps * 2); i = h // 2
    if h % 2 and i in mids: return ("mid", i)
    k = bisect.bisect_right(rendered, i) - 1
    return ("frame", rendered[max(0, min(len(rendered) - 1, k))])


def plan_folder(folder: pathlib.Path, light=()):
    """(frame ids, frame ids to interpolate from) for one anchor folder of rendered frames."""
    idx = sorted(int(f.stem.split("-")[1]) - 1 for f in folder.glob("frame-*.png"))
    shots = folder / "shots.json"
    cams = json.loads(shots.read_text()).get("cameras", []) if shots.exists() else []
    return idx, pairs(idx, light, cut_after(cams))


def find_mids(folder: pathlib.Path) -> dict:
    return {int(f.stem.split("-")[1]) - 1: f for f in folder.glob("mid-*.png")}


# ----------------------------------------------------------------------------- the model (torch)

class Model:
    """Practical-RIFE's model from a folder holding its train_log (RIFE_HDv3.py, IFNet_HDv3.py, flownet.pkl)."""

    def __init__(self, rife_dir, threads=None):
        import torch
        self.torch = torch
        if threads: torch.set_num_threads(int(threads))
        torch.set_grad_enabled(False)
        rife_dir = pathlib.Path(rife_dir).resolve(); sys.path.insert(0, str(rife_dir))
        from train_log.RIFE_HDv3 import Model as M   # noqa: E402 (the model's own code ships with its weights)
        self.m = M(); self.m.load_model(str(rife_dir / "train_log"), -1); self.m.eval(); self.m.device()
        self.version = getattr(self.m, "version", 0)
        self.dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    def mid(self, a, b, scale=1.0):
        """The picture halfway between PIL images a and b (same size)."""
        import numpy as np
        torch = self.torch; F = torch.nn.functional
        w, h = a.size
        t0 = torch.from_numpy(np.asarray(a.convert("RGB"), np.float32) / 255.).permute(2, 0, 1)[None].to(self.dev)
        t1 = torch.from_numpy(np.asarray(b.convert("RGB"), np.float32) / 255.).permute(2, 0, 1)[None].to(self.dev)
        tmp = max(128, int(128 / scale)); ph = ((h - 1) // tmp + 1) * tmp; pw = ((w - 1) // tmp + 1) * tmp
        pad = (0, pw - w, 0, ph - h); t0, t1 = F.pad(t0, pad), F.pad(t1, pad)
        out = self.m.inference(t0, t1, 0.5, scale) if self.version >= 3.9 else self.m.inference(t0, t1, scale)
        arr = (out[0, :, :h, :w].clamp(0, 1).permute(1, 2, 0).cpu().numpy() * 255 + .5).astype("uint8")
        from PIL import Image
        return Image.fromarray(arr)


def run(frames: pathlib.Path, model_dir, light_file=None, limit=None, threads=None):
    from PIL import Image
    light = json.loads(pathlib.Path(light_file).read_text()) if light_file and pathlib.Path(light_file).exists() else []
    idx, todo = plan_folder(frames, light)
    if limit: todo = todo[: int(limit)]
    m = Model(model_dir, threads); t_all = time.time(); times = []; prev = None
    for n, i in enumerate(todo):
        out = frames / mid_name(i)
        if out.exists(): continue
        a = prev[1] if prev and prev[0] == i else Image.open(frames / frame_name(i)).convert("RGB")
        b = Image.open(frames / frame_name(i + 1)).convert("RGB")
        if a.size != b.size: continue
        t0 = time.time(); m.mid(a, b).save(out); times.append(time.time() - t0); prev = (i + 1, b)
        if n % 25 == 0: print(f"RIFE {n + 1}/{len(todo)} mid {i + 1} {a.size[0]}x{a.size[1]} {times[-1]:.2f}s", flush=True)
    report = dict(frames=len(idx), halfway=len(times), skipped=len(idx) - len(todo),
                  seconds=round(time.time() - t_all, 1), per_frame=round(sum(times) / max(1, len(times)), 3))
    print("RIFE done", json.dumps(report), flush=True)
    return report


# ----------------------------------------------------------------------------- Kevin's comparison clip

def _diff(a, b, box=None):
    import numpy as np
    x = np.asarray(a.crop(box) if box else a, np.int16); y = np.asarray(b.crop(box) if box else b, np.int16)
    return float(np.abs(x - y).mean())


def anchor_pictures(frames30):
    """The 15 fps anchor pictures inside a posted show's 30 fps frames: each anchor picture airs on two video frames
    (the overlays move at 30), so keep the phase whose pairs differ least."""
    box = (90, 560, 990, 1250)   # the anchors, under the caption line and above the strap and ticker
    d = [_diff(frames30[k], frames30[k + 1], box) for k in range(len(frames30) - 1)]
    even = sum(d[0::2]) / max(1, len(d[0::2])); odd = sum(d[1::2]) / max(1, len(d[1::2]))
    p = 0 if even <= odd else 1
    return frames30[p::2], p, round(even, 2), round(odd, 2)


def compare(video, start, end, model_dir, out: pathlib.Path, height=540, threads=None):
    """Side-by-side clip: left as it airs (each anchor picture twice), right with RIFE's halfway pictures."""
    import subprocess as sp, tempfile
    from PIL import Image, ImageDraw, ImageFont
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        sp.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.3f}", "-i", str(video), "-t", f"{end - start:.3f}",
                "-vf", "fps=30", "-start_number", "0", f"{td}/f-%05d.png"], check=True)
        f30 = [Image.open(p).convert("RGB") for p in sorted(pathlib.Path(td).glob("f-*.png"))]
    pics, phase, d_same, d_next = anchor_pictures(f30)
    print(f"COMPARE {len(f30)} video frames, {len(pics)} anchor pictures (phase {phase}, diff {d_same} vs {d_next})", flush=True)
    m = Model(model_dir, threads)
    # A camera cut: the two pictures are far apart. Then the halfway picture would be a cross-blend, so repeat instead.
    cut = [_diff(pics[k], pics[k + 1], (90, 560, 990, 1250)) > 28 for k in range(len(pics) - 1)]
    mids, times = [], []
    for k in range(len(pics) - 1):
        if cut[k]: mids.append(None); continue
        t0 = time.time(); mids.append(m.mid(pics[k], pics[k + 1])); times.append(time.time() - t0)
    # Bench at the show's own size on this machine (the comparison frames are already 1080 x 1920).
    w, h = pics[0].size
    pw = round(height * w / h / 2) * 2; ph = height
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
    except Exception:
        font = ImageFont.load_default()

    def label(im, txt):
        d = ImageDraw.Draw(im); d.rectangle((0, 0, im.width, 34), fill=(12, 18, 28)); d.text((10, 6), txt, font=font, fill=(241, 196, 93))
        return im

    seq_l, seq_r = [], []
    for k, p in enumerate(pics):
        seq_l += [p, p]
        seq_r += [p, mids[k] if k < len(mids) and mids[k] is not None else p]
    clip = out / "rife-before-after.mp4"
    args = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{pw * 2 + 8}x{ph + 34}",
            "-framerate", "30", "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(clip)]
    proc = sp.Popen(args, stdin=sp.PIPE)
    for a, b in zip(seq_l, seq_r):
        im = Image.new("RGB", (pw * 2 + 8, ph + 34), (241, 196, 93))
        im.paste(a.resize((pw, ph), Image.Resampling.LANCZOS), (0, 34)); im.paste(b.resize((pw, ph), Image.Resampling.LANCZOS), (pw + 8, 34))
        d = ImageDraw.Draw(im); d.rectangle((0, 0, im.width, 33), fill=(12, 18, 28))
        d.text((10, 6), "NOW: 15 fps, each twice", font=font, fill=(246, 248, 252)); d.text((pw + 18, 6), "RIFE: 30 fps", font=font, fill=(241, 196, 93))
        proc.stdin.write(im.tobytes())
    proc.stdin.close(); proc.wait()
    # Close-ups of the risky parts (hands and mouth): anchor picture, RIFE's halfway picture, next anchor picture.
    moving = sorted((k for k in range(len(mids)) if mids[k] is not None), key=lambda k: -_diff(pics[k], pics[k + 1], (90, 560, 990, 1250)))[:3]
    for n, k in enumerate(sorted(moving)):
        a, mid, b = pics[k], mids[k], pics[k + 1]
        tiles = [label(x.crop((140, 420, 940, 1260)).resize((360, 378), Image.Resampling.LANCZOS), t)
                 for x, t in ((a, f"picture {k + 1}"), (mid, "RIFE halfway"), (b, f"picture {k + 2}"))]
        sheet = Image.new("RGB", (360 * 3 + 16, 378), (241, 196, 93))
        for j, tl in enumerate(tiles): sheet.paste(tl, (j * 368, 0))
        sheet.save(out / f"rife-closeup-{n + 1}.jpg", quality=88)
    report = dict(video=str(video), start=start, end=end, video_frames=len(f30), anchor_pictures=len(pics),
                  halfway_made=len(times), camera_cuts_kept_as_repeats=sum(cut),
                  seconds_per_halfway_picture_1080x1920=round(sum(times) / max(1, len(times)), 3),
                  machine=f"{os.cpu_count()} CPU threads, {'GPU' if m.dev.type == 'cuda' else 'no GPU'}",
                  model=f"Practical-RIFE {RIFE_COMMIT[:7]}, version {m.version}")
    (out / "rife-timing.json").write_text(json.dumps(report, indent=2))
    print("COMPARE done", json.dumps(report), flush=True)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(); sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run"); r.add_argument("--frames", type=pathlib.Path, required=True); r.add_argument("--model", required=True)
    r.add_argument("--light"); r.add_argument("--limit", type=int); r.add_argument("--threads", type=int)
    c = sub.add_parser("compare"); c.add_argument("--video", type=pathlib.Path, required=True); c.add_argument("--start", type=float, default=0.3)
    c.add_argument("--end", type=float, default=10.3); c.add_argument("--model", required=True); c.add_argument("--out", type=pathlib.Path, required=True)
    c.add_argument("--height", type=int, default=540); c.add_argument("--threads", type=int)
    a = p.parse_args()
    if a.cmd == "run": run(a.frames, a.model, a.light, a.limit, a.threads)
    else: compare(a.video, a.start, a.end, a.model, a.out, a.height, a.threads)
