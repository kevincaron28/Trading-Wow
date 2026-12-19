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
# Desk check (Dec 19, hands dipping into the desk): over the whole test timeline, how far the lowest forearm or hand
# point over the counter sits from its top. Negative = inside the desk.
def desk_check():
    import numpy as np
    from mathutils import Vector
    desk = bpy.data.objects.get('Desk counter')
    if desk is None: print('MOTION desk check: no counter', flush=True); return None
    bb = [desk.matrix_world @ Vector(c) for c in desk.bound_box]
    top = max(v.z for v in bb); x0, x1 = min(v.x for v in bb), max(v.x for v in bb); y0, y1 = min(v.y for v in bb), max(v.y for v in bb)
    meshes = [o for o in bpy.data.objects if o.type == 'MESH' and not o.hide_render and any(m.type == 'ARMATURE' for m in o.modifiers)]
    groups = ('lowerarm', 'wrist', 'hand', 'finger', 'thumb', 'metacarpal', 'palm')
    arm_idx = {}
    for o in meshes:
        gi = {g.index for g in o.vertex_groups if any(k in g.name.lower() for k in groups)}
        arm_idx[o.name] = np.array([v.index for v in o.data.vertices if sum(g.weight for g in v.groups if g.group in gi) > .5], int)
    rows = []
    for f in range(1, 1 + round(total * FPS) + 1, 6):
        scene.frame_set(f); dg = bpy.context.evaluated_depsgraph_get(); low = None
        for o in meshes:
            idx = arm_idx[o.name]
            if not len(idx): continue
            ev = o.evaluated_get(dg); me = ev.to_mesh()
            if len(me.vertices) == len(o.data.vertices):
                co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)[idx]
                M = np.array(ev.matrix_world); w = co @ M[:3, :3].T + M[:3, 3]
                on = (w[:, 0] > x0) & (w[:, 0] < x1) & (w[:, 1] > y0) & (w[:, 1] < y1)
                if on.any(): z = float(w[on, 2].min()); low = z if low is None else min(low, z)
            ev.to_mesh_clear()
        if low is not None: rows.append((f, round(low - top, 4)))
    dips = [r for r in rows if r[1] < -.004]
    print('MOTION desk check: %d frames with hands on the desk, %d dip in more than 4 mm, deepest %s, lowest gaps %s' % (
        len(rows), len(dips), min((r[1] for r in rows), default=None), sorted(r[1] for r in rows)[:8]), flush=True)
    scene.frame_set(1)
    return dict(frames=len(rows), dips=dips, rows=rows)


desk = desk_check()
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
(a.out / 'motion-plan.json').write_text(json.dumps(dict(events=events, stills=done, desk_check=desk), indent=1))
