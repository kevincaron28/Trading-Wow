"""Render one slice of one anchor's on-screen frames for GoldCandle Live (private R&D).
  blender -b performed.blend --python render_ranges.py -- --ranges ranges.json --shard 0 --shards 6 --out FRAMES [--size 1080]
ranges.json (show3d.py plan) lists the 15 fps frame indices where this anchor is on screen; frame i is written as
frame-{i+1:05d}.png like render_shard.py, so slices from parallel jobs merge into one folder per anchor.
light.json beside it (show3d.py chart_frames) lists the frames only seen blurred behind a chart: those render at half size.
"""
import bpy, argparse, sys, pathlib, json, math, os, time
p = argparse.ArgumentParser()
p.add_argument('--ranges', required=True, type=pathlib.Path)
p.add_argument('--shard', type=int, required=True); p.add_argument('--shards', type=int, required=True)
p.add_argument('--share', default='all', help='all | github | pc: whose frames (render_split.py)')
p.add_argument('--slice', type=int, default=-1, help="one piece of the PC's frames")
p.add_argument('--out', type=pathlib.Path, required=True); p.add_argument('--size', type=int, default=1080)
p.add_argument('--samples', type=int, default=20); p.add_argument('--step', type=int, default=2)
p.add_argument('--quality', help='final | preview | eevee | light (default GOLDCANDLE_RENDER_QUALITY, else final)')
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:]); a.out.mkdir(parents=True, exist_ok=True)
s = bpy.context.scene
idx = json.loads(a.ranges.read_text())
light = a.ranges.with_name('light.json'); light = set(json.loads(light.read_text())) if light.exists() else set()
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import render_split as rs
# A spread of the whole show, not one block: close-ups cost about twice a wide shot.
mine = rs.select(idx, a.share, a.slice, a.shard, a.shards)
import render_quality as rq  # final for posted shows, preview for samples (PR 166); GPU on Kevin's PC
rq.apply(s, a.quality, a.size, a.samples, tag='RANGES')
import show_grade  # colour grade and soft focus (ROADMAP Phase 10, V2); GOLDCANDLE_GRADE=0 / GOLDCANDLE_SOFT_FOCUS=0 turn them off
show_grade.apply(s, tag='RANGES')
s.render.image_settings.file_format = 'PNG'; s.render.use_persistent_data = True
markers = sorted(((m.frame, m.camera) for m in s.timeline_markers if m.camera), key=lambda x: x[0])
for n, i in enumerate(mine):
    if rs.whole_png(a.out / f'frame-{i + 1:05d}.png'): continue  # a second try (render_part.sh) renders only what is missing
    f = min(s.frame_end, 1 + i * a.step); s.frame_set(f)
    cam = [c for fm, c in markers if fm <= f]
    if cam: s.camera = cam[-1]
    s.render.resolution_percentage = 50 if i in light else 100
    if rq.pick(a.quality) == "light":  # one subdivision level on wide and medium shots; close-ups keep the HD two
        close = any(w in s.camera.name.upper() for w in ("CLOSE", "TIGHT", "CAM_02"))
        s.render.use_simplify = not close; s.render.simplify_subdivision_render = 1
    s.render.filepath = str(a.out / f'frame-{i + 1:05d}.png'); t0 = time.time(); bpy.ops.render.render(write_still=True)
    print(f'RANGES {a.shard}: {n + 1}/{len(mine)} frame {i + 1} ({s.camera.name}) {s.render.resolution_percentage}% {time.time() - t0:.1f}s', flush=True)
print(f'RANGES {a.shard} done: {len(mine)} frames', flush=True)
