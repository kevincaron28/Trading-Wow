"""Render one slice of Grix's performance at 15 fps (every 2nd frame of the 30 fps timeline).
  blender -b performed.blend --python render_shard.py -- --shard 0 --shards 6 --out FRAMES [--size 1080]
Frame i (0-based, 15 fps) is written as frame-{i+1:05d}.png, so shards from parallel jobs merge
into one sequence. Private R&D; same Cycles CPU settings as the look-development stills.
"""
import bpy, argparse, sys, pathlib, json, math
p = argparse.ArgumentParser()
p.add_argument('--shard', type=int, required=True); p.add_argument('--shards', type=int, required=True)
p.add_argument('--out', type=pathlib.Path, required=True); p.add_argument('--size', type=int, default=1080)
p.add_argument('--samples', type=int, default=20); p.add_argument('--step', type=int, default=2)
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:]); a.out.mkdir(parents=True, exist_ok=True)
s = bpy.context.scene
count = math.ceil((s.frame_end - 1) / a.step) + 1
per = math.ceil(count / a.shards); lo, hi = a.shard * per, min(count, (a.shard + 1) * per)
s.render.resolution_x = a.size; s.render.resolution_y = round(a.size * 16 / 9); s.render.resolution_percentage = 100
s.render.engine = 'CYCLES'; s.cycles.device = 'CPU'; s.cycles.samples = a.samples; s.cycles.use_denoising = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
try:
    import grix_hd; grix_hd.cycles(s)  # same denoise settings as the look-dev stills
except Exception as e: print('HD cycles settings skipped', e, flush=True)
s.render.image_settings.file_format = 'PNG'; s.render.use_persistent_data = True
markers = sorted(((m.frame, m.camera) for m in s.timeline_markers if m.camera), key=lambda x: x[0])
for i in range(lo, hi):
    f = min(s.frame_end, 1 + i * a.step); s.frame_set(f)
    cam = [c for fm, c in markers if fm <= f]
    if cam: s.camera = cam[-1]
    s.render.filepath = str(a.out / f'frame-{i + 1:05d}.png'); bpy.ops.render.render(write_still=True)
    print(f'SHARD {a.shard}: frame {i + 1}/{count} ({s.camera.name})', flush=True)
print(f'SHARD {a.shard} done: frames {lo + 1}..{hi} of {count}', flush=True)
