"""Look-dev stage 3 (motion + set session, Dec 18): pose Grix with grix_motion on a made-up test timeline
and render stills at each gesture's peak, so hand and body motion can be judged without a full episode.

blender -b grix-newsroom.blend --python motion_stills.py -- --out DIR [--size 540] [--samples 12]
Private R&D only: the timeline below is a fixed test layout, not market data, and nothing here is published.
"""
import bpy, sys, json, argparse, pathlib
p = argparse.ArgumentParser(); p.add_argument('--out', type=pathlib.Path, required=True)
p.add_argument('--size', type=int, default=540); p.add_argument('--samples', type=int, default=12)
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:]); a.out.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import grix_motion

scene = bpy.context.scene; FPS = 30; scene.render.fps = FPS
base = next(o for o in bpy.data.objects if o.type == 'MESH' and o.data.shape_keys and 'viseme_PP' in o.data.shape_keys.key_blocks)
rig = base.find_armature() or next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
# Test layout: intro (up) 0-8 s, two chart stories 8-13 and 13-18 s, sign-off 18-23 s.
timeline = [dict(shot='anchor', start=0.0, length=8.0, vstart=0.4, tone='up'),
            dict(shot='chart', start=8.0, length=5.0, tone='up'),
            dict(shot='chart', start=13.0, length=5.0, tone='down'),
            dict(shot='cta', start=18.0, length=5.0, tone='gold')]
total = 23.0
events = grix_motion.animate(scene, rig, timeline, total, FPS, 7, bpy.data.materials.get('Coin gold'))
cams = {o.name.split(' / ')[0]: o for o in bpy.data.objects if o.type == 'CAMERA'}
fr = lambda t: 1 + round(t * FPS)
shots = [(0.6, 'idle', 'CAM_02')]
for t0, g, hold in events:
    peak = t0 + .32 + min(hold, .9) * .5
    if g == 'flip': peak = t0 + .32 + .45   # coin in the air
    shots.append((peak, g, 'CAM_02'))
    if g in ('open', 'shrug', 'flip'): shots.append((peak, g, 'CAM_01'))
scene.render.resolution_x = a.size; scene.render.resolution_y = round(a.size * 16 / 9)
scene.cycles.samples = a.samples; scene.render.image_settings.file_format = 'JPEG'; scene.render.image_settings.quality = 88
import sys as _sys, os as _os; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import cycles_gpu; cycles_gpu.use_gpu(scene, 'MOTION_STILLS')
done = []
for i, (t, g, cam) in enumerate(shots):
    if cam not in cams: continue
    scene.camera = cams[cam]; scene.frame_set(fr(t))
    name = f'motion-{i:02d}-{g}-{cam.lower().replace("_", "")}-{t:05.2f}s.jpg'
    scene.render.filepath = str(a.out / name); bpy.ops.render.render(write_still=True); done.append(name)
    print('MOTION still', name, flush=True)
(a.out / 'motion-plan.json').write_text(json.dumps(dict(events=events, stills=done), indent=1))
