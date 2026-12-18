"""Render one slice of one anchor's on-screen frames for GoldCandle Live (private R&D).
  blender -b performed.blend --python render_ranges.py -- --ranges ranges.json --shard 0 --shards 6 --out FRAMES [--size 1080]
ranges.json (show3d.py plan) lists the 15 fps frame indices where this anchor is on screen; frame i is written as
frame-{i+1:05d}.png like render_shard.py, so slices from parallel jobs merge into one folder per anchor.
"""
import bpy, argparse, sys, pathlib, json, math, os
p = argparse.ArgumentParser()
p.add_argument('--ranges', required=True, type=pathlib.Path)
p.add_argument('--shard', type=int, required=True); p.add_argument('--shards', type=int, required=True)
p.add_argument('--out', type=pathlib.Path, required=True); p.add_argument('--size', type=int, default=1080)
p.add_argument('--samples', type=int, default=20); p.add_argument('--step', type=int, default=2)
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:]); a.out.mkdir(parents=True, exist_ok=True)
s = bpy.context.scene
idx = json.loads(a.ranges.read_text())
per = math.ceil(len(idx) / a.shards); mine = idx[a.shard * per:(a.shard + 1) * per]
s.render.resolution_x = a.size; s.render.resolution_y = round(a.size * 16 / 9); s.render.resolution_percentage = 100
s.render.engine = 'CYCLES'; s.cycles.device = 'CPU'; s.cycles.samples = a.samples; s.cycles.use_denoising = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
try:
    import grix_hd; grix_hd.cycles(s)
except Exception as e: print('HD cycles settings skipped', e, flush=True)
if a.samples <= 8:  # quick preview: lighter geometry and light paths, same look and framing
    s.render.use_simplify = True; s.render.simplify_subdivision_render = 1; s.cycles.max_bounces = 4
gpu = os.environ.get('GOLDCANDLE_CYCLES_DEVICE', '').upper()
if gpu in ('CUDA', 'OPTIX'):
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = gpu; prefs.get_devices()
        for d in prefs.devices: d.use = d.type == gpu
        if any(d.use for d in prefs.devices): s.cycles.device = 'GPU'
    except Exception as e: print(f'GPU setup failed ({e}), CPU render', flush=True)
s.render.image_settings.file_format = 'PNG'; s.render.use_persistent_data = True
markers = sorted(((m.frame, m.camera) for m in s.timeline_markers if m.camera), key=lambda x: x[0])
for n, i in enumerate(mine):
    f = min(s.frame_end, 1 + i * a.step); s.frame_set(f)
    cam = [c for fm, c in markers if fm <= f]
    if cam: s.camera = cam[-1]
    s.render.filepath = str(a.out / f'frame-{i + 1:05d}.png'); bpy.ops.render.render(write_still=True)
    print(f'RANGES {a.shard}: {n + 1}/{len(mine)} frame {i + 1} ({s.camera.name})', flush=True)
print(f'RANGES {a.shard} done: {len(mine)} frames', flush=True)
