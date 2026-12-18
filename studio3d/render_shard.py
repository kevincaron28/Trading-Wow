"""Render one share of Grix's performance at 15 fps (every 2nd frame of the 30 fps timeline).
  blender -b performed.blend --python render_shard.py -- --shard 0 --shards 6 --out FRAMES [--size 1080]
Frame i (0-based, 15 fps) is written as frame-{i+1:05d}.png, so shards from parallel jobs merge
into one sequence. Private R&D; same Cycles CPU settings as the look-development stills.
"""
import bpy, argparse, sys, pathlib, json, math, os
p = argparse.ArgumentParser()
p.add_argument('--shard', type=int, required=True); p.add_argument('--shards', type=int, required=True)
p.add_argument('--out', type=pathlib.Path, required=True); p.add_argument('--size', type=int, default=1080)
p.add_argument('--samples', type=int, default=20); p.add_argument('--step', type=int, default=2)
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:]); a.out.mkdir(parents=True, exist_ok=True)
s = bpy.context.scene
count = math.ceil((s.frame_end - 1) / a.step) + 1
# Every shards-th frame (shard 3 of 16 renders frames 3, 19, 35, ...), not one block: close-ups cost about twice a
# wide shot, so contiguous blocks left the close-up shards finishing 20-30 minutes after the rest.
mine = list(range(a.shard, count, a.shards))
s.render.resolution_x = a.size; s.render.resolution_y = round(a.size * 16 / 9); s.render.resolution_percentage = 100
s.render.engine = 'CYCLES'; s.cycles.device = 'CPU'; s.cycles.samples = a.samples; s.cycles.use_denoising = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
try:
    import grix_hd; grix_hd.cycles(s)  # same denoise settings as the look-dev stills
except Exception as e: print('HD cycles settings skipped', e, flush=True)
# Kevin's PC runner sets GOLDCANDLE_CYCLES_DEVICE=CUDA (its GTX 1060 through WSL2) in the runner's .env file.
# GitHub's runners leave it unset and render on the CPU as before; any GPU problem also falls back to the CPU.
gpu = os.environ.get('GOLDCANDLE_CYCLES_DEVICE', '').upper()
if gpu in ('CUDA', 'OPTIX'):
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = gpu; prefs.get_devices()
        for d in prefs.devices: d.use = d.type == gpu
        if any(d.use for d in prefs.devices):
            s.cycles.device = 'GPU'; print(f'SHARD {a.shard}: rendering on {gpu}', [d.name for d in prefs.devices if d.use], flush=True)
        else: print(f'SHARD {a.shard}: no {gpu} device found, CPU render', flush=True)
    except Exception as e: print(f'SHARD {a.shard}: GPU setup failed ({e}), CPU render', flush=True)
s.render.image_settings.file_format = 'PNG'; s.render.use_persistent_data = True
markers = sorted(((m.frame, m.camera) for m in s.timeline_markers if m.camera), key=lambda x: x[0])
for i in mine:
    f = min(s.frame_end, 1 + i * a.step); s.frame_set(f)
    cam = [c for fm, c in markers if fm <= f]
    if cam: s.camera = cam[-1]
    s.render.filepath = str(a.out / f'frame-{i + 1:05d}.png'); bpy.ops.render.render(write_still=True)
    print(f'SHARD {a.shard}: frame {i + 1}/{count} ({s.camera.name})', flush=True)
print(f'SHARD {a.shard} done: {len(mine)} frames, every {a.shards}th from {a.shard + 1}, of {count}', flush=True)
