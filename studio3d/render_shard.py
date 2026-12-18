"""Render one share of Grix's performance at 15 fps (every 2nd frame of the 30 fps timeline).
  blender -b performed.blend --python render_shard.py -- --shard 0 --shards 6 --out FRAMES [--size 1080]
Frame i (0-based, 15 fps) is written as frame-{i+1:05d}.png, so shards from parallel jobs merge
into one sequence. Quality (render_quality.py): final for posted episodes, preview or eevee for tests and samples.
"""
import bpy, argparse, sys, pathlib, json, math, os, time
p = argparse.ArgumentParser()
p.add_argument('--shard', type=int, required=True); p.add_argument('--shards', type=int, required=True)
p.add_argument('--out', type=pathlib.Path, required=True); p.add_argument('--size', type=int, default=1080)
p.add_argument('--samples', type=int, default=20); p.add_argument('--step', type=int, default=2)
p.add_argument('--quality', choices=['final', 'preview', 'eevee'], help='default GOLDCANDLE_RENDER_QUALITY, else final')
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:]); a.out.mkdir(parents=True, exist_ok=True)
s = bpy.context.scene
count = math.ceil((s.frame_end - 1) / a.step) + 1
# Every shards-th frame (shard 3 of 16 renders frames 3, 19, 35, ...), not one block: close-ups cost about twice a
# wide shot, so contiguous blocks left the close-up shards finishing 20-30 minutes after the rest.
mine = list(range(a.shard, count, a.shards))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import render_quality as rq  # final for posted episodes, a faster preview for tests and samples
q = rq.apply(s, a.quality, a.size, a.samples, tag=f'SHARD {a.shard}')
s.render.image_settings.file_format = 'PNG'; s.render.use_persistent_data = True
markers = sorted(((m.frame, m.camera) for m in s.timeline_markers if m.camera), key=lambda x: x[0])
for i in mine:
    f = min(s.frame_end, 1 + i * a.step); s.frame_set(f)
    cam = [c for fm, c in markers if fm <= f]
    if cam: s.camera = cam[-1]
    t0 = time.time(); q = rq.render_still(s, a.out / f'frame-{i + 1:05d}.png', q, a.size, a.samples, tag=f'SHARD {a.shard}')
    print(f'SHARD {a.shard}: frame {i + 1}/{count} ({s.camera.name}) {time.time() - t0:.1f}s', flush=True)
print(f'SHARD {a.shard} done: {len(mine)} frames, every {a.shards}th from {a.shard + 1}, of {count}', flush=True)
