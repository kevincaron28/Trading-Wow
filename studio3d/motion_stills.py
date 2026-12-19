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
# Test layout: intro (up) 0-8 s, a falling story 8-13 s, chart up 13-18 s, chart down 18-23 s, sign-off 23-28 s:
# every gesture the daily, weekly, raid, news and alert shows use.
timeline = [dict(shot='anchor', start=0.0, length=8.0, vstart=0.4, tone='up'),
            dict(shot='anchor', start=8.0, length=5.0, vstart=8.2, tone='down'),
            dict(shot='chart', start=13.0, length=5.0, tone='up'),
            dict(shot='chart', start=18.0, length=5.0, tone='down'),
            dict(shot='cta', start=23.0, length=5.0, tone='gold')]
total = 28.0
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



def hand_check():
    """Numbers for the hand polish, every 3rd frame of each gesture: hand points outside the close-up frame, faces of one
    hand crossing the other hand, and hands crossing the head or jacket. Zero crossings is the goal."""
    from mathutils.bvhtree import BVHTree
    from bpy_extras.object_utils import world_to_camera_view
    cam = next((o for o in bpy.data.objects if o.type == 'CAMERA' and o.name.startswith('CAM_02')), None)
    meshes = [o for o in bpy.data.objects if o.type == 'MESH' and not o.hide_render and any(m.type == 'ARMATURE' for m in o.modifiers)]
    keys = ('wrist', 'finger', 'thumb', 'metacarpal', 'hand', 'palm')
    part = {}
    for o in meshes:
        names = {g.index: g.name.lower() for g in o.vertex_groups}
        out = []
        for v in o.data.vertices:
            gs = [(names.get(g.group, ''), g.weight) for g in v.groups]
            kind = None
            for side in ('.l', '.r'):
                if sum(w for n, w in gs if n.endswith(side) and any(k in n for k in keys)) > .5: kind = side[1]
            if kind is None and sum(w for n, w in gs if any(k in n for k in ('upperarm', 'lowerarm', 'clavicle', 'shoulder') + keys)) < .2: kind = 'body'
            out.append(kind)
        part[o.name] = out
    rows = []
    for t, g, hold in events:
        worst = dict(gesture=g, start=round(t, 2), outside=0.0, hands_cross=0, body_cross=0)
        for f in range(fr(t), min(fr(t + .9 + hold), fr(total)) + 1, 3):
            scene.frame_set(f); dg = bpy.context.evaluated_depsgraph_get()
            co = {'l': [], 'r': [], 'body': []}; polys = {'l': [], 'r': [], 'body': []}; pts = []
            for o in meshes:
                ev = o.evaluated_get(dg); me = ev.to_mesh()
                if len(me.vertices) == len(part[o.name]):
                    M = ev.matrix_world; world = [M @ v.co for v in me.vertices]
                    for k in co:
                        remap = {}
                        for poly in me.polygons:
                            vs = list(poly.vertices)
                            if all(part[o.name][i] == k for i in vs):
                                for i in vs:
                                    if i not in remap: remap[i] = len(co[k]); co[k].append(world[i])
                                polys[k].append([remap[i] for i in vs])
                    pts += [world[i] for i, k in enumerate(part[o.name]) if k in ('l', 'r')]
                ev.to_mesh_clear()
            trees = {k: BVHTree.FromPolygons(co[k], polys[k]) for k in co if polys[k]}
            if 'l' in trees and 'r' in trees: worst['hands_cross'] = max(worst['hands_cross'], len(trees['l'].overlap(trees['r'])))
            if 'body' in trees: worst['body_cross'] = max(worst['body_cross'], sum(len(trees[s].overlap(trees['body'])) for s in 'lr' if s in trees))
            if cam and pts and f >= fr(t + .3):
                out = 0
                for p_ in pts:
                    uv = world_to_camera_view(scene, cam, p_)
                    out += not (0 <= uv.x <= 1)
                worst['outside'] = max(worst['outside'], round(out / len(pts), 3))
        rows.append(worst); print('MOTION hand check', worst, flush=True)
    scene.frame_set(1)
    return rows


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
hands = hand_check()
for i, (t, g, cam) in enumerate(shots):
    if cam not in cams: continue
    scene.camera = cams[cam]; scene.frame_set(fr(t))
    name = f'motion-{i:02d}-{g}-{cam.lower().replace("_", "")}-{t:05.2f}s.jpg'
    scene.render.filepath = str(a.out / name); bpy.ops.render.render(write_still=True); done.append(name)
    print('MOTION still', name, flush=True)
(a.out / 'motion-plan.json').write_text(json.dumps(dict(events=events, stills=done, desk_check=desk, hand_check=hands), indent=1))

# Short motion clip of every gesture (hand polish review): only on the hand-polish branch, where it is the thing to look at.
import os, shutil, subprocess
if os.environ.get('GITHUB_REF_NAME', '').startswith('claude/grix-hand'):
    frames = a.out / 'clip-frames'; frames.mkdir(exist_ok=True)
    scene.camera = cams['CAM_02']; scene.render.resolution_x = 270; scene.render.resolution_y = 480
    scene.cycles.samples = 6; scene.cycles.use_denoising = True
    want = sorted({f for t, g, hold in events for f in range(fr(max(0, t - .3)), min(fr(total), fr(t + 1.6 + hold)), 3)})
    for n, f in enumerate(want):
        scene.frame_set(f); scene.render.filepath = str(frames / ('%04d.jpg' % n)); bpy.ops.render.render(write_still=True)
    if shutil.which('ffmpeg'):
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', '10', '-i', str(frames / '%04d.jpg'),
                        '-pix_fmt', 'yuv420p', str(a.out / 'gestures.mp4')], check=False)
        if (a.out / 'gestures.mp4').exists(): shutil.rmtree(frames)
    print('MOTION clip', len(want), 'frames', flush=True)
