"""GoldCandle Live: the whole news team in one shared newsroom (private R&D, runs in Blender).

Kevin, Dec 18 ("Yes, do it"): one newsroom. Grix hosts at the centre of the desk, Fenwick sits beside him
(Blizzard news), Mags at the end of the desk (raid prep), and Zip stands at the market screen wall like a
weather presenter, next to the price charts.

  blender -b grix/performed.blend --python show_stage.py -- --guests DIR --plan SHOW --out stage.blend --shots shots.json

DIR/<id>/performed.blend are the other anchors after perform_grix.py (lip sync, blinks, gestures on the show's
master clock). Their character objects (rig, body, clothes, hair, eyes, teeth) are appended into Grix's newsroom
with their animation, then moved to their places. New cameras frame the whole room, Grix with each guest, and
each anchor alone; timeline markers cut between them from the show plan (timeline.json + anchors/<id>/cams.json).
shots.json records which camera is live when and where the speaker's head sits in it (for the chart bubble).
"""
import bpy, json, math, sys, argparse, pathlib
from mathutils import Vector, Matrix
from bpy_extras.object_utils import world_to_camera_view

p = argparse.ArgumentParser()
p.add_argument('--guests', required=True, type=pathlib.Path); p.add_argument('--plan', required=True, type=pathlib.Path)
p.add_argument('--out', required=True, type=pathlib.Path); p.add_argument('--shots', required=True, type=pathlib.Path)
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
scene = bpy.context.scene; FPS = scene.render.fps or 30
fr = lambda t: 1 + round(t * FPS)

# Places, relative to where newsroom_grix.py seated each anchor (desk centre). x across the desk (4.12 m wide),
# yaw in degrees (positive turns the anchor to their left). Zip stands at the video wall (y 2.72, 7.35 m wide).
# Fenwick and Mags sit on Grix's left, so the right of the desk is open to Zip at the wall behind it.
PLACES = {
    'fenwick': dict(dx=-0.98, dy=0.03, yaw=-12),
    'mags': dict(dx=-1.88, dy=0.08, yaw=-20),
    'zip': dict(dx=-2.45, dy=2.15, yaw=24, stand=True),
}


def is_face(o):
    return o.type == 'MESH' and o.data.shape_keys and 'viseme_PP' in o.data.shape_keys.key_blocks


def character(objs):
    """The rig of the anchor in objs and every object that belongs to that character."""
    face = next(o for o in objs if is_face(o))
    rig = face.find_armature() or face.parent
    while rig and rig.parent: rig = rig.parent
    keep = {rig}

    def walk(o):
        for c in o.children:
            keep.add(c); walk(c)
    walk(rig)
    for o in objs:
        if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object in keep for m in o.modifiers): keep.add(o)
    return rig, face, keep


def head(rig, face):
    bpy.context.view_layer.update()
    pb = rig.pose.bones.get('head') if rig.type == 'ARMATURE' else None
    if pb: return (rig.matrix_world @ pb.head).lerp(rig.matrix_world @ pb.tail, 0.45)
    dg = bpy.context.evaluated_depsgraph_get(); ev = face.evaluated_get(dg)
    return ev.matrix_world @ Vector(ev.bound_box[1])


def lowest(objs):
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); z = 1e9
    for o in objs:
        if o.type != 'MESH': continue
        ev = o.evaluated_get(dg)
        for c in ev.bound_box: z = min(z, (ev.matrix_world @ Vector(c)).z)
    return z


host_rig, host_face, host_keep = character(list(scene.objects))
heads = {'grix': head(host_rig, host_face)}
rigs = {'grix': (host_rig, host_face)}
coll = scene.collection
for gdir in sorted(d for d in a.guests.iterdir() if (d / 'performed.blend').exists()):
    gid = gdir.name
    with bpy.data.libraries.load(str(gdir / 'performed.blend'), link=False) as (src, dst):
        dst.objects = list(src.objects)
    loaded = [o for o in dst.objects if o is not None]
    rig, face, keep = character(loaded)
    for o in loaded:
        if o in keep: coll.objects.link(o)
        else: bpy.data.objects.remove(o, do_unlink=True)
    pl = PLACES.get(gid, dict(dx=2.0 * len(rigs), dy=0, yaw=0))
    if (gdir / 'wall.json').exists():
        # stand_wall.py already stood this anchor at the lead chart of the same trading-floor wall: keep that spot
        pl = dict(dx=0, dy=0, yaw=0)
    pivot = rig.location.copy()
    rig.rotation_euler.z += math.radians(pl['yaw'])
    rig.location = pivot + Vector((pl['dx'], pl['dy'], 0))
    if pl.get('stand'):
        # Seated anchors are lowered behind the desk; standing at the wall, the feet go on the floor.
        rig.location.z += 0.0 - lowest(keep)
    rigs[gid] = (rig, face); heads[gid] = head(rig, face)
    print('STAGE guest', gid, 'objects', len(keep), 'head', tuple(round(v, 2) for v in heads[gid]), flush=True)
bpy.ops.outliner.orphans_purge(do_recursive=True)

# Cameras: one look for the room, Grix with each guest, and two singles per anchor (same offsets as Grix's own
# close and three-quarter cameras, turned with the anchor).
cams = {o.name.split(' / ')[0]: o for o in scene.objects if o.type == 'CAMERA'}
hh = heads['grix']
off2 = cams['CAM_02'].location - hh if 'CAM_02' in cams else Vector((0, -3.2, 0.05))
off3 = cams['CAM_03'].location - hh if 'CAM_03' in cams else Vector((1.4, -2.9, 0.15))
lens2 = cams['CAM_02'].data.lens if 'CAM_02' in cams else 58


def aim(name, loc, target, lens, fstop=None):
    c = bpy.data.objects.get(name)
    if c is None:
        c = bpy.data.objects.new(name, bpy.data.cameras.new(name)); coll.objects.link(c)
    c.location = loc; c.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    c.data.lens = lens; c.data.sensor_width = 36; c.data.sensor_fit = 'AUTO'
    c.data.dof.use_dof = fstop is not None
    if fstop: c.data.dof.aperture_fstop = fstop; c.data.dof.focus_distance = (Vector(target) - Vector(loc)).length
    return c


def frame_pair(name, h1, h2):
    """Both heads in a 9:16 frame: back off until the pair spans about 60 percent of the width."""
    mid = (h1 + h2) / 2; span = max(0.9, (h1 - h2).length); lens = 34
    half_w = 36 * 9 / 16 / 2 / lens          # tan of half the horizontal view
    d = span / 0.6 / 2 / half_w
    return aim(name, mid + Vector((0, -d, 0.35)), mid - Vector((0, 0, 0.45)), lens, 4.0)


everyone = list(heads.values())
centre = sum(everyone, Vector()) / len(everyone)
xs = [v.x for v in everyone]; span = max(xs) - min(xs) + 1.6
half_w = 36 * 9 / 16 / 2 / 24
aim('STAGE_WIDE', Vector((centre.x, -1.6 - span / 2 / half_w, centre.z + 0.9)), centre - Vector((0, 0, 0.9)), 24, 8.0)
for gid, h in heads.items():
    aim(f'CLOSE_{gid}', h + off2, h - Vector((0, 0, 0.27)), lens2, 2.4)
    o3 = Matrix.Rotation(rigs[gid][0].rotation_euler.z - host_rig.rotation_euler.z, 3, 'Z') @ off3
    aim(f'THREEQ_{gid}', h + o3, h - Vector((0, 0, 0.55)), lens2, 3.2)
    if gid != 'grix': frame_pair(f'TWO_{gid}', heads['grix'], h)
# Zip at the wall reads best a little wider: knees up, wall charts beside.
if 'zip' in heads:
    h = heads['zip']; aim('CLOSE_zip', h + Vector((0.55, -4.6, -0.35)), h - Vector((0.35, 0, 0.75)), 40, 3.5)

# Camera plan from the show: the room for quad beats, Grix with the guest for two-shots, the speaker alone for
# singles and charts (the anchor's own cams.json alternates close-up and three-quarter).
beats = json.loads((a.plan / 'timeline.json').read_text())['timeline']
own = {}
for gid in heads:
    f = a.plan / 'anchors' / gid / 'cams.json'
    own[gid] = json.loads(f.read_text()) if f.exists() else [[0, 'CAM_02']]


def own_cam(gid, t):
    c = 'CAM_02'
    for t0, n in own[gid]:
        if t0 <= t + 1e-6: c = n
    return {'CAM_03': f'THREEQ_{gid}'}.get(c, f'CLOSE_{gid}')


plan = []
for b in beats:
    spk, t0, t1 = b['speaker'], b['start'], b['start'] + b['length']
    if b['shot'] == 'quad': plan.append((t0, 'STAGE_WIDE', spk))
    elif b['shot'] == 'two':
        guest = b['speaker'] if b['speaker'] != 'grix' else (b.get('partner') or 'grix')
        plan.append((t0, f'TWO_{guest}' if guest in heads and guest != 'grix' else 'STAGE_WIDE', spk))
    else:
        cuts = [t0] + [t for t, _ in own.get(spk, []) if t0 < t < t1]
        for t in cuts: plan.append((t, own_cam(spk, t) if spk in heads else 'STAGE_WIDE', spk))
    if b['role'] == 'sign':
        plan.append((t0 + min(2.4, 0.45 * b['length']), 'CLOSE_grix', 'grix'))
plan.sort(key=lambda x: x[0])
merged = []
for t, c, s in plan:
    if merged and merged[-1][1] == c: continue
    merged.append((t, c, s))
scene.timeline_markers.clear()
for t, c, s in merged:
    m = scene.timeline_markers.new(c, frame=fr(t)); m.camera = bpy.data.objects[c]
scene.camera = bpy.data.objects[merged[0][1]]

# Where each anchor's head sits in each camera (the chart bubble crops the speaker's face).
uv = {}
for c in [o for o in scene.objects if o.type == 'CAMERA']:
    uv[c.name] = {g: [round(v, 4) for v in world_to_camera_view(scene, c, h)[:2]] for g, h in heads.items()}
a.shots.write_text(json.dumps(dict(stage=True, cameras=[dict(start=t, camera=c, speaker=s) for t, c, s in merged], head_uv=uv), indent=2))
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(a.out.resolve()))
print('STAGE saved', a.out, 'anchors', list(heads), 'cuts', len(merged), flush=True)
