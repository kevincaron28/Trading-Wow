"""Set lab: the GoldCandle newsroom with clay stand-ins for the anchors, for set and camera work (private R&D).

The real anchors come from MPFB (create_grix_mpfb.py), which needs downloads a sandbox or a fresh machine may not
have. Set dressing and camera placement only need bodies of the right size in the right places, so this makes clay
goblins with the same bone and vertex-group names the pipeline reads (head, neck01, upperarm/lowerarm/wrist .L/.R,
a face mesh with a viseme_PP shape key). The rest of the pipeline then runs unchanged: build_studio.py ->
newsroom_grix.py (desk contact, trading floor) -> show_stage.py (curved desk, guests, cameras, wow_look, decor).

  blender -b --python set_lab.py -- standin --id grix --out lab/grix/face.blend
  blender -b --python set_lab.py -- standin --id mags --seat --out lab/guests/mags/performed.blend
  blender -b --python set_lab.py -- standin --id zip --wall --out lab/guests/zip/performed.blend
  python3 set_lab.py plan --out lab/plan --anchors grix,zip,mags,fenwick
  blender -b stage.blend --python set_lab.py -- stills --out DIR [--size 360] [--samples 8] [--cams A,B]

studio3d/ci/set_lab.sh runs all of it. Stills are look checks only (Kevin, Dec 18: quick low-quality stills for
look checks); the stand-ins are not characters and never appear in a show.
"""
import argparse, json, math, pathlib, sys

MODES = ('standin', 'plan', 'stills')
SEAT = (0.0, 0.05, 0.318)   # where newsroom_grix.desk_contact puts this stand-in host
# stand_wall.py: Zip stands just right of the lead chart, turned 24 degrees toward it, head top at 2.70 m.
WALL_STAND = (1.18, 2.60 - 0.62, 0.0)
WALL_TURN = math.radians(-24)
COLOURS = {   # skin, suit: tell the anchors apart in a still
    'grix': ((.13, .30, .06), (.04, .05, .09)), 'zip': ((.22, .36, .07), (.30, .12, .04)),
    'mags': ((.10, .26, .10), (.05, .14, .12)), 'fenwick': ((.18, .26, .08), (.16, .10, .05)),
}


def _args():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    p = argparse.ArgumentParser()
    p.add_argument('mode', choices=MODES)
    p.add_argument('--out', required=True, type=pathlib.Path)
    p.add_argument('--id', default='grix')
    p.add_argument('--seat', action='store_true', help='place on Grix\'s seat (show_stage.py turns guests onto the arc)')
    p.add_argument('--wall', action='store_true', help='stand at the screen wall like stand_wall.py')
    p.add_argument('--anchors', default='grix')
    p.add_argument('--size', type=int, default=360)
    p.add_argument('--samples', type=int, default=8)
    p.add_argument('--cams', default='')
    return p.parse_args(argv)


# ------------------------------------------------------------------ plan (no Blender needed)
def plan(out: pathlib.Path, anchors):
    """A short show plan that cuts through every camera show_stage.py makes: wide, two-shots, singles, sign-off."""
    out.mkdir(parents=True, exist_ok=True); t = 0.0; beats = []

    def beat(spk, shot, role='story', length=2.0, partner=None):
        nonlocal t
        b = dict(speaker=spk, start=round(t, 2), length=length, shot=shot, role=role, text='')
        if partner: b['partner'] = partner
        beats.append(b); t += length
    # the roles show_script.py writes, so show_shots.cut() is exercised: hook, open, verdict, toss, story, reply, sign
    beat('grix', 'single', 'hook')
    beat('grix', 'quad', 'open')
    beat('grix', 'single', 'verdict')
    for g in anchors:
        if g == 'grix': continue
        beat('grix', 'two', 'toss', partner=g); beat(g, 'single'); beat(g, 'two', 'reply', partner='grix')
    beat('grix', 'quad', 'sign')
    (out / 'timeline.json').write_text(json.dumps(dict(timeline=beats), indent=1))
    for g in anchors:
        d = out / 'anchors' / g; d.mkdir(parents=True, exist_ok=True)
        mine = [b for b in beats if b['speaker'] == g and b['shot'] == 'single']
        cuts = []
        for b in mine:
            cuts += [[b['start'], 'CAM_02'], [round(b['start'] + b['length'] / 2, 2), 'CAM_03']]
        (d / 'cams.json').write_text(json.dumps(cuts or [[0, 'CAM_02']]))
    print('LAB plan', len(beats), 'beats', round(t, 1), 's', flush=True)
    return t


# ------------------------------------------------------------------ clay stand-in
def standin(out: pathlib.Path, gid, seat=False, wall=False):
    import bpy, bmesh
    from mathutils import Vector, Matrix
    bpy.ops.wm.read_homefile(use_factory_startup=True)
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    scene = bpy.context.scene; scene['anchor_id'] = gid
    skin_c, suit_c = COLOURS.get(gid, COLOURS['grix'])

    def mat(name, c, rough=.55):
        m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = (*c, 1); b.inputs['Roughness'].default_value = rough; m.diffuse_color = (*c, 1)
        return m
    skin, suit = mat(f'Lab {gid} skin', skin_c, .5), mat(f'Lab {gid} suit', suit_c, .7)
    eye = mat(f'Lab {gid} eye', (.9, .75, .2), .2)

    # Bones (MPFB names). Seated: hips at z .3; standing adds legs and lifts everything.
    # Head 1.1 m above the resting hands once scaled 2x, like the MPFB Grix (head 2.32 m, counter top 1.225 m).
    lift = 0.0 if not wall else 0.62; hz = lift - .06
    J = {'root': (0, 0, 0), 'hips': (0, .02, .30 + lift), 'spine': (0, .02, .62 + lift), 'neck': (0, 0, .86 + hz),
         'head': (0, 0, .92 + hz), 'top': (0, 0, 1.24 + hz)}
    arms = {}
    for s, sx in (('L', 1), ('R', -1)):
        sh = (sx * .22, 0, .82 + lift)
        el = (sx * .27, -.10, .58 + lift) if not wall else (sx * .27, -.02, .55 + lift)
        wr = (sx * .17, -.27, .50 + lift) if not wall else (sx * .22, -.10, .36 + lift)
        hd = (wr[0], wr[1] - .05, wr[2] - .01)
        arms[s] = (sh, el, wr, hd)
    arm_data = bpy.data.armatures.new(f'{gid} rig'); rig = bpy.data.objects.new(f'{gid} rig', arm_data)
    scene.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT'); eb = arm_data.edit_bones

    def bone(name, h, t, parent=None):
        b = eb.new(name); b.head, b.tail = Vector(h), Vector(t)
        if parent: b.parent = eb[parent]
        return b
    bone('root', J['root'], (0, 0, .1)); bone('spine01', J['hips'], J['spine'], 'root')
    bone('neck01', J['spine'], J['head'], 'spine01'); bone('head', J['head'], J['top'], 'neck01')
    for s in 'LR':
        sh, el, wr, hd = arms[s]
        bone(f'upperarm01.{s}', sh, el, 'spine01'); bone(f'lowerarm01.{s}', el, wr, f'upperarm01.{s}')
        bone(f'wrist.{s}', wr, hd, f'lowerarm01.{s}')
        bone(f'eye.{s}', ((.06 if s == 'L' else -.06), -.14, 1.10 + hz), ((.06 if s == 'L' else -.06), -.2, 1.10 + hz), 'head')
        if wall:
            bone(f'upperleg01.{s}', ((.1 if s == 'L' else -.1), .02, lift), ((.1 if s == 'L' else -.1), .02, .32), 'root')
    bpy.ops.object.mode_set(mode='OBJECT')

    def blob(bm, centre, radii, seg=20):
        m = Matrix.Translation(Vector(centre)) @ Matrix.Diagonal((*radii, 1))
        return bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2 + 2, radius=1, matrix=m)['verts']

    def limb(bm, a, b, r):
        a, b = Vector(a), Vector(b); d = b - a
        m = Matrix.Translation((a + b) / 2) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        return bmesh.ops.create_cone(bm, segments=14, radius1=r, radius2=r * .85, depth=d.length, cap_ends=True, matrix=m)['verts']

    # body (suit) and arms in one skinned mesh
    me = bpy.data.meshes.new(f'{gid} body'); body = bpy.data.objects.new(f'{gid} body', me)
    scene.collection.objects.link(body); bm = bmesh.new(); groups = {}
    groups['spine01'] = blob(bm, (0, .02, .56 + lift), (.21, .16, .30))
    for s in 'LR':
        sh, el, wr, hd = arms[s]
        groups[f'upperarm01.{s}'] = limb(bm, sh, el, .065)
        groups[f'lowerarm01.{s}'] = limb(bm, el, wr, .055)
        groups[f'wrist.{s}'] = blob(bm, hd, (.055, .065, .035), 12)
        if wall:
            x = .1 if s == 'L' else -.1
            groups[f'upperleg01.{s}'] = limb(bm, (x, .02, lift + .1), (x, .02, .0), .07)
    bm.verts.index_update(); groups = {k: [v.index for v in vs] for k, vs in groups.items()}
    bm.to_mesh(me); bm.free()
    for gname, idx in groups.items():
        vg = body.vertex_groups.new(name=gname); vg.add(idx, 1.0, 'REPLACE')
    me.materials.append(suit); me.materials.append(skin)
    for p in me.polygons:   # hands in skin
        if all(any(abs(me.vertices[i].co.y - arms[s][3][1]) < .07 and abs(me.vertices[i].co.z - arms[s][3][2]) < .06 for s in 'LR') for i in p.vertices):
            p.material_index = 1

    # face: head, nose and the long goblin ears; a viseme_PP shape key so the pipeline finds it
    fm = bpy.data.meshes.new(f'{gid} face'); face = bpy.data.objects.new(f'{gid} face', fm)
    scene.collection.objects.link(face); bm = bmesh.new()
    blob(bm, (0, 0, 1.07 + hz), (.135, .13, .15), 24)   # about the MPFB goblin head, 2x
    blob(bm, (0, -.145, 1.06 + hz), (.03, .05, .03), 10)
    for sx in (1, -1):
        a, b = Vector((sx * .14, .01, 1.10 + hz)), Vector((sx * .40, .06, 1.20 + hz)); d = b - a
        m = Matrix.Translation((a + b) / 2) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4() @ Matrix.Diagonal((1, .35, 1, 1))
        bmesh.ops.create_cone(bm, segments=12, radius1=.07, radius2=.005, depth=d.length, cap_ends=True, matrix=m)
        blob(bm, (sx * .05, -.12, 1.10 + hz), (.024, .018, .024), 10)
    bm.to_mesh(fm); bm.free()
    fm.materials.append(skin); fm.materials.append(eye)
    for p in fm.polygons:
        c = sum((fm.vertices[i].co for i in p.vertices), Vector()) / len(p.vertices)
        if c.y < -.10 and abs(abs(c.x) - .05) < .03 and abs(c.z - (1.10 + hz)) < .03: p.material_index = 1
    vg = face.vertex_groups.new(name='head'); vg.add(list(range(len(fm.vertices))), 1.0, 'REPLACE')
    face.shape_key_add(name='Basis'); k = face.shape_key_add(name='viseme_PP')
    for v in k.data:
        if v.co.y < -.1 and v.co.z < 1.02 + hz: v.co.z += .01
    for o in (body, face):
        o.parent = rig; md = o.modifiers.new('Armature', 'ARMATURE'); md.object = rig
        for poly in o.data.polygons: poly.use_smooth = True
    rig['gc_standin'] = True
    if seat:
        rig.scale = (2, 2, 2); rig.location = SEAT
    if wall:
        s = 2.70 / (1.24 + hz)            # head top at 2.70 m like stand_wall.py --head-top
        rig.scale = (s, s, s); rig.location = WALL_STAND; rig.rotation_euler = (0, 0, WALL_TURN)
        (out.parent / 'wall.json').parent.mkdir(parents=True, exist_ok=True)
    scene.frame_start, scene.frame_end = 1, 30 * 30
    out.parent.mkdir(parents=True, exist_ok=True)
    if wall: (out.parent / 'wall.json').write_text(json.dumps(dict(standin=True, x=WALL_STAND[0])))
    bpy.ops.wm.save_as_mainfile(filepath=str(out.resolve()))
    print('LAB stand-in', gid, 'seat' if seat else 'wall' if wall else 'host', out, flush=True)


# ------------------------------------------------------------------ stills
def stills(out: pathlib.Path, size=360, samples=8, only=''):
    import bpy
    out.mkdir(parents=True, exist_ok=True); scene = bpy.context.scene
    scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'; scene.cycles.samples = samples
    scene.cycles.use_denoising = True; scene.cycles.max_bounces = 4
    try: scene.cycles.use_adaptive_sampling = True
    except Exception: pass
    scene.render.resolution_x = size; scene.render.resolution_y = round(size * 16 / 9); scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'JPEG'; scene.render.image_settings.quality = 88
    for o in scene.objects:       # the lab is about the set: subdivision on stand-ins and the hd pass only cost time
        for m in o.modifiers:
            if m.type == 'SUBSURF': m.render_levels = min(m.render_levels, 1)
    cams = sorted(o.name for o in scene.objects if o.type == 'CAMERA')
    want = [c.strip() for c in only.split(',') if c.strip()]
    if want: cams = [c for c in cams if any(c.startswith(w) for w in want)]
    scene.timeline_markers.clear()        # camera markers would switch every still back to the show's cut
    scene.frame_set(min(scene.frame_end, 45))
    done = []
    for c in cams:
        scene.camera = bpy.data.objects[c]; slug = c.split(' / ')[0].lower()
        scene.render.filepath = str(out / f'{slug}.jpg'); bpy.ops.render.render(write_still=True)
        done.append(slug); print('LAB still', c, flush=True)
    return done


if __name__ == '__main__':
    a = _args()
    if a.mode == 'plan': plan(a.out, [g for g in a.anchors.split(',') if g])
    elif a.mode == 'standin': standin(a.out, a.id, a.seat, a.wall)
    else: stills(a.out, a.size, a.samples, a.cams)
