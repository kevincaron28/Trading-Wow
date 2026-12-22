"""Zip stands at the trading-floor screen wall like a weatherman, for GoldCandle Live (private R&D, Dec 18).

Two steps, both in Blender on the anchor's newsroom file (news-team build, run_team.sh / build_newsroom.sh):

  place     before perform_grix.py. Moves the anchor off the desk to the lead chart on the video wall, feet on the
            floor, body turned a little toward the screen and face toward the camera. Solves a standing gesture
            library from his own rig (rest, point, trace up, trace down, present, both hands), checks every pose
            for clipping (feet on the floor, hands clear of the wall, hands and forearms outside the body and suit)
            and nudges a pose until it passes. Re-aims CAM_01 (full body with the chart), CAM_02 (waist up) and
            CAM_03 (three-quarter from the right) so the show's camera plan works unchanged, hides the desk, moves
            the key, fill and rim lights with him, and stores the library in the file.
              blender -b zip-newsroom.blend --python stand_wall.py -- place --save OUT.blend [--stills DIR]
  gestures  after perform_grix.py. Replaces the seated hand gestures with the standing ones, timed to the same
            plan (chart beats point at the chart and trace the move, anchor beats present it). Face, head,
            breathing and cameras from perform_grix.py stay as they are.
              blender -b performed.blend --python stand_wall.py -- gestures --plan PLAN_DIR --save performed.blend

The library is solved with grix_motion.Hands, so every target is measured from this anchor's own arms.
Nothing here is published.
"""
import bpy, json, math, sys, argparse, pathlib, os
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import grix_motion as GM
import arm_checks as AC

p = argparse.ArgumentParser()
p.add_argument('mode', choices=('place', 'gestures'))
p.add_argument('--save', required=True, type=pathlib.Path)
p.add_argument('--stills', type=pathlib.Path)
p.add_argument('--plan', type=pathlib.Path)
p.add_argument('--size', type=int, default=540)
p.add_argument('--samples', type=int, default=16)
p.add_argument('--head-top', type=float, default=2.70, help='top of the head when standing (m); the lead chart is 1.91-2.93')
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])

scene = bpy.context.scene
base = next(o for o in bpy.data.objects if o.type == 'MESH' and o.data.shape_keys and 'viseme_PP' in o.data.shape_keys.key_blocks)
rig = base.find_armature() or next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
assert rig is not None, 'no rig'
ID = scene.get('anchor_id', 'anchor')

WALL_Y = 2.60                    # front of the LED wall (newsroom_trading_floor.WALL_Y)
LEAD = dict(x0=-0.90, x1=0.90, z0=1.91, z1=2.93)  # lead chart screen
STAND_X = 1.18                   # just right of the lead chart (screen right), in front of the side tiles
TURN = math.radians(-24)         # body turned toward the chart (screen left)
CHART_POINT = Vector((0.30, WALL_Y, 2.50))       # where the latest candles are drawn
TRACE_UP = Vector((0.70, WALL_Y, 2.78))
TRACE_DOWN = Vector((0.70, WALL_Y, 2.08))
LEGS_IN = 4.5                    # degrees each thigh swings in from MPFB's A-pose
WALL_GAP = 0.07                  # nearest any part of him may come to the wall
# Kevin, Dec 20: "his arms have a weird bend with animations". The "present" pose lifted the elbow above the shoulder,
# where MPFB's skinning folds the sleeve and upper arm like a rubber tube. Every standing pose now keeps the elbow below
# the shoulder (the forearm does the lifting): elbow height minus shoulder height, over the upper arm's length, must be
# at most ELBOW_MAX (-0.12 is about 7 degrees below level), or the pose is nudged (more bend, elbow pulled down).
ELBOW_MAX = AC.ELBOW_MAX
LIB_KEY = 'gc_wall_library'


def log(*x):
    print('WALL', *x, flush=True)


def upd():
    bpy.context.view_layer.update()


def anchor_meshes():
    out = []
    for o in bpy.data.objects:
        if o.type != 'MESH': continue
        q = o
        while q is not None and q is not rig and q is not base: q = q.parent
        if (q is not None or o.find_armature() is rig or o is base) and not o.hide_render: out.append(o)
    return out


def world_verts(objs):
    """Posed vertex positions with only the armature (and shape keys) applied, so vertex indices match the mesh
    (masks under the suit and render subdivision are switched off while measuring)."""
    off = []
    for o in objs:
        for m in o.modifiers:
            if m.type != 'ARMATURE' and m.show_viewport: m.show_viewport = False; off.append(m)
    upd()
    dg = bpy.context.evaluated_depsgraph_get(); res = []
    for o in objs:
        ev = o.evaluated_get(dg); me = ev.to_mesh(); mw = o.matrix_world
        res.append((o, me, [mw @ v.co for v in me.vertices]))
    world_verts.off = off
    return res


def free(res):
    dg = bpy.context.evaluated_depsgraph_get()
    for o, me, _ in res: o.evaluated_get(dg).to_mesh_clear()
    for m in getattr(world_verts, 'off', []): m.show_viewport = True
    world_verts.off = []; upd()


def bbox(objs):
    res = world_verts(objs); pts = [v for _, _, vs in res for v in vs]; free(res)
    lo = Vector((min(v.x for v in pts), min(v.y for v in pts), min(v.z for v in pts)))
    hi = Vector((max(v.x for v in pts), max(v.y for v in pts), max(v.z for v in pts)))
    return lo, hi


# ------------------------------------------------------------------ clipping checks
HAND = ('wrist', 'finger', 'metacarpal', 'lowerarm02')
TORSO = ('spine', 'pelvis', 'neck', 'clavicle', 'breast', 'upperleg', 'root', 'head')


def group_mask(o, prefixes, thr=.5):
    idx = {g.index for g in o.vertex_groups if g.name.split('.')[0].startswith(prefixes)}
    if not idx: return None
    m = []
    for v in o.data.vertices:
        w = sum(g.weight for g in v.groups if g.group in idx)
        m.append(w >= thr)
    return m


def check(label):
    """Feet on the floor, nothing in the wall, hands and forearms not inside the body or suit."""
    objs = anchor_meshes(); upd()
    res = world_verts(objs)
    allv = [v for _, _, vs in res for v in vs]
    floor = min(v.z for v in allv); wall = WALL_Y - max(v.y for v in allv)
    hand_pts = []; obstacles = []
    for o, me, vs in res:
        hm = group_mask(o, HAND); tm = group_mask(o, TORSO)
        if hm and o is base: hand_pts += [vs[i] for i, f in enumerate(hm) if f and i < len(vs)]
        if tm and len(tm) == len(me.vertices):
            polys = [list(pl.vertices) for pl in me.polygons if all(tm[i] for i in pl.vertices)]
            if polys: obstacles.append((o.name, BVHTree.FromPolygons(vs, polys)))
    free(res)
    elbow = {}
    for s in ('L', 'R'):
        ua, la = rig.pose.bones.get(f'upperarm01.{s}'), rig.pose.bones.get(f'lowerarm01.{s}')
        if ua is None or la is None: continue
        S, E = rig.matrix_world @ ua.head, rig.matrix_world @ la.head
        elbow[s] = round((E.z - S.z) / max((E - S).length, 1e-6), 3)
    inside, closest = 0, 9.0
    for v in hand_pts[::2]:
        for name, bvh in obstacles:
            hit = bvh.find_nearest(v)
            if hit[0] is None: continue
            loc, n, _, d = hit
            closest = min(closest, d)
            if d < .04 and (v - loc).dot(n) < -1e-4: inside += 1
    r = dict(pose=label, floor_z=round(floor, 4), wall_gap=round(wall, 3), hand_inside=inside, hand_nearest=round(closest, 3),
             elbow_rise=elbow, ok=bool(-0.012 <= floor <= 0.03 and wall >= WALL_GAP - 1e-3 and inside == 0
                                       and max(elbow.values(), default=-1) <= ELBOW_MAX))
    log('CHECK', json.dumps(r))
    return r


# ------------------------------------------------------------------ place
def place():
    upd()
    H = GM.Hands(rig)  # measured in the seated desk pose (palm sign is set from the palms on the desk)
    # 1. take him off the desk: scale so the top of his head stands at --head-top, turn him to the chart, feet on the floor
    lo, hi = bbox(anchor_meshes())
    height = hi.z - lo.z
    k = min(1.0, a.head_top / height)
    s0 = rig.scale.x
    rig.scale = (s0 * k,) * 3
    rig.rotation_euler.z += TURN
    # MPFB's rest legs are an A-pose: bring the feet in under the hips (a presenter's stance), then ground him
    for side, sgn in (('L', 1), ('R', -1)):
        pb = rig.pose.bones.get(f'upperleg01.{side}')
        if pb is None: continue
        if pb.rotation_mode != 'QUATERNION': pb.rotation_mode = 'QUATERNION'
        GM._rotate_about(pb, pb.head.copy(), Matrix.Rotation(sgn * math.radians(LEGS_IN), 3, 'Y'))
    upd()
    lo, hi = bbox(anchor_meshes())
    rig.location += Vector((STAND_X - (lo.x + hi.x) / 2, 0, -lo.z + .004))
    upd()
    # stand him so his reach ends a hand's width short of the wall
    A_world = sum(H.arm.values()) / len(H.arm) * rig.scale.x
    lo, hi = bbox(anchor_meshes())
    back = hi.y
    rig.location.y += (WALL_Y - .30 - .55 * A_world) - back
    upd()
    lo, hi = bbox(anchor_meshes())
    log('placed scale %.3f -> %.3f height %.2f -> %.2f arm %.2f bbox %s %s' % (s0, rig.scale.x, height, hi.z - lo.z, A_world,
        tuple(round(v, 2) for v in lo), tuple(round(v, 2) for v in hi)))

    M = rig.matrix_world; Mi = M.inverted(); R3i = M.to_3x3().normalized().inverted()
    to_arm = lambda w: Mi @ Vector(w)
    dir_arm = lambda w: (R3i @ Vector(w)).normalized()
    sw, A = H.sw, sum(H.arm.values()) / len(H.arm)

    # 2. head and neck turn back toward the camera (the body faces the chart a little)
    for bn, f in (('neck01', .12), ('head', .13)):
        pb = rig.pose.bones.get(bn)
        if pb is None: continue
        if pb.rotation_mode != 'QUATERNION': pb.rotation_mode = 'QUATERNION'
        axis = (R3i @ Vector((0, 0, 1))).normalized()
        GM._rotate_about(pb, pb.head.copy(), Matrix.Rotation(-TURN * f, 3, axis)); upd()

    def side_x(s): return 1 if s == 'L' else -1  # armature +x is his left

    # 3. standing library, solved in armature space
    def hang(s, out=0.0):
        x = side_x(s); S = H.shoulder[s]
        return dict(target=S + Vector((x * (.16 + out) * sw, -.05 * A, -.93 * A)), pole=Vector((x * .5, 1, -.3)),
                    along=Vector((x * .06, -.12, -1)), normal=Vector((-x, .2, 0)), curl=(.28, .34, .4, .46), thumb=.25)

    def arm_to(s, point_w, frac, palm_w, curl, thumb, out=0.0, down=0.0):
        """Hand toward point_w at frac of the arm's reach, fingers along that line. down pulls the elbow lower."""
        S_w = M @ H.shoulder[s]; d = (Vector(point_w) - S_w).normalized()
        tgt_w = S_w + d * (frac * A_world)
        x = side_x(s)
        return dict(target=to_arm(tgt_w) + Vector((x * out * sw, 0, 0)),
                    pole=dir_arm((0, .4, -1 - down)) + Vector((x * .6 / (1 + down), 0, 0)),
                    along=dir_arm(d), normal=dir_arm(palm_w), curl=curl, thumb=thumb)

    def level(s, point_w, below=.10):
        """A point 1 m from the shoulder toward point_w, at shoulder height less `below` (m): a presenting hand
        reaches out to the chart at chest level, not up at it."""
        S_w = M @ H.shoulder[s]; d = Vector(point_w) - S_w; d.z = 0
        return S_w + d.normalized() + Vector((0, 0, -below))

    cam_dir = Vector((-.42, -.91, 0))  # toward the cameras (front left of him)
    POINT = ((0, .95, 1.05, 1.1), .55)
    OPEN = ((.08, .1, .14, .18), .05)

    def build(name, fn):
        """Solve a pose, then nudge it until it passes the clipping and elbow checks (up to 9 nudges)."""
        extra = dict(out=0.0, frac=0.0, bend=0.0)
        for tries in range(10):
            spec = fn(extra)
            q = H.pose(spec)
            H.apply(q); r = check(name)
            if r['ok']: return q, r
            if r['wall_gap'] < WALL_GAP: extra['frac'] += .06
            if r['hand_inside']: extra['out'] += .06
            if max(r['elbow_rise'].values(), default=-1) > ELBOW_MAX: extra['bend'] += .06   # bend more, elbow down
            if not (-0.012 <= r['floor_z'] <= 0.03):  # only the ground can fix this
                lo2, _ = bbox(anchor_meshes()); rig.location.z -= lo2.z - .004; upd()
        log('still failing after nudges:', name)
        return q, r

    lib, checks = {}, {}
    rest_fn = lambda e: {s: hang(s, e['out']) for s in H.shoulder}
    lib['rest'], checks['rest'] = build('rest', rest_fn)
    H.rest = lib['rest']
    for nm, pt in (('point', CHART_POINT), ('trace_up', TRACE_UP), ('trace_down', TRACE_DOWN)):
        def fn(e, pt=pt):
            spec = {'L': hang('L', e['out'])}
            spec['R'] = arm_to('R', pt, .90 - e['frac'] - e['bend'], (0, 0, -1), POINT[0], POINT[1], e['out'], 3 * e['bend'])
            return spec
        lib[nm], checks[nm] = build(nm, fn)

    def present(e):
        mid = level('R', CHART_POINT, .10 + .5 * e['bend'])
        return {'L': hang('L', e['out']), 'R': arm_to('R', mid, .66 - e['frac'] - e['bend'], cam_dir + Vector((0, 0, .9)),
                                                    OPEN[0], OPEN[1], e['out'], .6 + 3 * e['bend'])}
    lib['present'], checks['present'] = build('present', present)

    def both(e):
        mid = level('R', CHART_POINT, .16 + .5 * e['bend'])
        L_pt = (M @ H.shoulder['L']) + Vector((.25, -.9, -.35 - .5 * e['bend'])) * A_world
        return {'R': arm_to('R', mid, .64 - e['frac'] - e['bend'], cam_dir + Vector((0, 0, .9)), OPEN[0], OPEN[1], e['out'], .6 + 3 * e['bend']),
                'L': arm_to('L', L_pt, .66 - e['bend'], Vector((0, 0, 1)) + cam_dir * .3, OPEN[0], OPEN[1], e['out'], .6 + 3 * e['bend'])}
    lib['both'], checks['both'] = build('both', both)

    H.apply(lib['rest'])
    # 4. hide the desk and everything on it (he is away from it in every wall shot)
    hidden = 0
    for o in bpy.data.objects:
        if o.type in ('CAMERA', 'LIGHT') or o in anchor_meshes() or o is rig or o.name.startswith('Studio floor'): continue
        c = o.matrix_world.translation
        named = o.name.lower().startswith(('desk', 'counter')) or 'desk' in o.name.lower()
        try:
            corners = [o.matrix_world @ Vector(v) for v in o.bound_box]; cy = sum(v.y for v in corners) / 8; cz = sum(v.z for v in corners) / 8
            cx = sum(v.x for v in corners) / 8
        except Exception:
            cx, cy, cz = c
        if named or (-2.3 < cx < 2.3 and -2.0 < cy < -0.15 and cz < 1.7):
            o.hide_render = True; o.hide_viewport = True; hidden += 1
    log('desk objects hidden', hidden)
    # 5. head point, lights and cameras
    upd()
    hb = rig.pose.bones['head']; Hw = rig.matrix_world @ hb.head.lerp(hb.tail, .45)
    old = Vector(scene.get('head_world', (0, 0, 2.3)))
    scene['head_world'] = list(Hw)
    lo, hi = bbox(anchor_meshes())
    for o in bpy.data.objects:
        if o.type != 'LIGHT': continue
        if o.name in ('Key', 'Fill', 'Rim'):
            off = {'Key': (-2.4, -3.0, 1.6), 'Fill': (2.2, -2.6, .6), 'Rim': (.9, WALL_Y - .22 - Hw.y, 1.2)}[o.name]
            o.location = Hw + Vector(off)
            o.rotation_euler = (Hw - o.location).to_track_quat('-Z', 'Y').to_euler()
        elif o.name.startswith(('Screen spill', 'Desk top light')):
            o.location += (Hw - old); o.location.y = min(o.location.y, WALL_Y - .12)
            o.rotation_euler = (Hw - o.location).to_track_quat('-Z', 'Y').to_euler()
    face_lights(Hw)
    # every pose's extent, so the framing holds the pointing arm
    ext = []
    for nm in lib:
        H.apply(lib[nm]); l2, h2 = bbox(anchor_meshes()); ext += [l2, h2]
    H.apply(lib['rest'])
    zlo = Vector((min(v.x for v in ext), min(v.y for v in ext), min(v.z for v in ext)))
    zhi = Vector((max(v.x for v in ext), max(v.y for v in ext), max(v.z for v in ext)))
    box = lambda l, h: [Vector((x, y, z)) for x in (l.x, h.x) for y in (l.y, h.y) for z in (l.z, h.z)]
    zip_pts = box(zlo, zhi)
    chart = [Vector((x, WALL_Y, z)) for x in (-.55, LEAD['x1']) for z in (LEAD['z0'], LEAD['z1'])]
    cams = {o.name: o for o in bpy.data.objects if o.type == 'CAMERA'}

    def cam(name):
        if name in cams: return cams[name]
        bpy.ops.object.camera_add(); c = bpy.context.object; c.name = name; cams[name] = c; return c

    def frame(c, loc, pts, margin=1.10, focus=None, fstop=4.0, bias=Vector()):
        c.location = loc
        ctr = sum(pts, Vector()) / len(pts) + bias
        for _ in range(3):
            c.rotation_euler = (ctr - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); upd()
            Mi_c = c.matrix_world.inverted()
            loc_pts = [Mi_c @ v for v in pts]
            xs = [v.x / -v.z for v in loc_pts]; ys = [v.y / -v.z for v in loc_pts]
            cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
            ctr = c.matrix_world @ (Vector((cx, cy, -1)) * (sum(-v.z for v in loc_pts) / len(loc_pts)))
        c.rotation_euler = (ctr - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); upd()
        tx, ty = (max(xs) - min(xs)) / 2 * margin, (max(ys) - min(ys)) / 2 * margin
        c.data.sensor_fit = 'AUTO'; c.data.sensor_width = 36
        W, Hh = scene.render.resolution_x, scene.render.resolution_y
        if Hh >= W:  # portrait: the 36 mm spans the height
            half_h, half_w = 18.0, 18.0 * W / Hh
        else:
            half_w, half_h = 18.0, 18.0 * Hh / W
        c.data.lens = min(half_w / max(tx, 1e-3), half_h / max(ty, 1e-3))
        c.data.clip_start = .05
        f = focus if focus is not None else Hw
        c.data.dof.use_dof = True; c.data.dof.aperture_fstop = fstop; c.data.dof.focus_distance = (f - c.location).length
        return c

    scene.render.resolution_x, scene.render.resolution_y = 1080, 1920
    feet_c = Vector(((zlo.x + zhi.x) / 2, (zlo.y + zhi.y) / 2, 0))
    c1 = frame(cam('CAM_01 / Anchor wide'), feet_c + Vector((-1.55, -4.9, 1.55)), zip_pts + chart, 1.06, fstop=5.6)
    waist = rig.matrix_world @ rig.pose.bones['spine03'].head if rig.pose.bones.get('spine03') else Vector((feet_c.x, feet_c.y, .5 * Hw.z))
    # chest up: head, shoulders and chest of the resting pose (a pointing arm may leave the frame, the wide shot holds it)
    H.apply(lib['rest']); rl, rh = bbox(anchor_meshes())
    chest_z = Hw.z - .95 * (rh.z - Hw.z + .35)
    up_pts = [Vector((x, y, z)) for x in (rl.x, rh.x) for y in (rl.y, rh.y) for z in (chest_z, rh.z)]
    c2 = frame(cam('CAM_02 / Presenter close'), Hw + Vector((-1.25, -3.3, .05)), up_pts, 1.12, fstop=2.8)
    c3 = frame(cam('CAM_03 / Three-quarter'), Hw + Vector((2.1, -3.2, .15)), zip_pts + chart[:2], 1.08, fstop=3.2)
    c4 = frame(cam('CAM_04 / Wall side check'), Vector((feet_c.x + 3.8, (feet_c.y + WALL_Y) / 2 - .4, 1.5)), zip_pts + [Vector((zhi.x, WALL_Y, 0)), Vector((zhi.x, WALL_Y, zhi.z))], 1.10, fstop=11)
    c4.data.clip_start = max(.05, (c4.location - Vector((feet_c.x, feet_c.y, 1.0))).length - 1.7)  # see past the side tower
    log('cameras', {c.name: (tuple(round(v, 2) for v in c.location), round(c.data.lens, 1)) for c in (c1, c2, c3, c4)})
    scene.camera = c1

    scene[LIB_KEY] = json.dumps({nm: {b: list(q) for b, q in pose.items()} for nm, pose in lib.items()})
    scene['gc_wall_checks'] = json.dumps(checks)
    report = dict(anchor=ID, scale=round(rig.scale.x, 3), head_world=[round(v, 3) for v in Hw], checks=checks,
                  all_ok=all(c['ok'] for c in checks.values()))
    log('REPORT', json.dumps(report))

    if a.stills:
        a.stills.mkdir(parents=True, exist_ok=True)
        (a.stills / f'{ID}-wall-report.json').write_text(json.dumps(report, indent=2))
        render_stills(lib, H, {'wide': c1, 'close': c2, 'three': c3, 'side': c4})
        H.apply(lib['rest'])
    scene.render.resolution_x, scene.render.resolution_y = 1080, 1920
    scene.frame_set(1)
    a.save.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(a.save.resolve()))
    log('SAVED', a.save)


# ------------------------------------------------------------------ face light
# Kevin, Dec 20: "the lighting on Zip's face in the background seems off" (roadmap: "washed out by the wall screens").
# In the posted shows his face was one even, bright green: the desk's big Key and Fill are aimed at Grix from the
# camera side, so at the wall they hit Zip square on with nothing to shape the face, and this file's own Key, Fill
# and wall spill did the same in the wall stills. He now has his own small warm lantern key from the side and above
# (his left, screen right, where the room's lanterns hang), a dim warm-green fill from the camera side, and the
# front Key/Fill and the cool screen spill no longer reach him (light linking: the rest of the room keeps them).
# The two lights are parented to his rig, so show_stage.py brings them into the shared newsroom with him.
FACE_KEY = dict(name='Wall anchor key', off=(1.35, -.50, .90), energy=85.0, size=.5, color=(1.0, .66, .38))
FACE_FILL = dict(name='Wall anchor fill', off=(-1.5, -2.4, -.10), energy=26.0, size=1.6, color=(.80, .84, .62))
NOT_ON_FACE = ('Key', 'Fill', 'Screen spill')


def link_set(name, objs, state):
    """A collection used only for light linking (never in the scene, so nothing renders twice)."""
    c = bpy.data.collections.new(name)
    for o in objs: c.objects.link(o)
    for co in c.collection_objects: co.light_linking.link_state = state
    return c


def face_lights(Hw):
    try:
        me = [o for o in anchor_meshes()]
        away = link_set('GC wall anchor: not lit by the desk lights', me, 'EXCLUDE')
        cut = []
        for o in bpy.data.objects:
            if o.type == 'LIGHT' and o.name.startswith(NOT_ON_FACE) and o.light_linking.receiver_collection is None:
                o.light_linking.receiver_collection = away; cut.append(o.name)
        only = link_set('GC wall anchor: face lights', me, 'INCLUDE')
        made = []
        for spec in (FACE_KEY, FACE_FILL):
            L = bpy.data.objects.get(spec['name'])
            if L is None:
                L = bpy.data.objects.new(spec['name'], bpy.data.lights.new(spec['name'], 'AREA')); scene.collection.objects.link(L)
            L.data.energy = spec['energy']; L.data.size = spec['size']; L.data.shape = 'DISK'; L.data.color = spec['color']
            L.location = Hw + Vector(spec['off'])
            L.rotation_euler = (Hw - L.location).to_track_quat('-Z', 'Y').to_euler()
            L.light_linking.receiver_collection = only
            upd(); w = L.matrix_world.copy(); L.parent = rig; L.matrix_world = w   # travels with him into the shared newsroom
            made.append(L.name)
        log('face lights', made, 'room lights kept off his face', cut)
    except Exception as e:   # never stop the show over a light
        log('face lights skipped', repr(e))


def render_stills(lib, H, cams):
    scene.render.engine = 'CYCLES'; scene.cycles.samples = a.samples; scene.cycles.use_denoising = True
    try:
        import cycles_gpu; cycles_gpu.use_gpu(scene, 'WALL')
    except Exception as e:
        log('GPU helper unavailable', e)
    W = a.size; scene.render.resolution_x, scene.render.resolution_y = W, round(W * 16 / 9)
    scene.render.image_settings.file_format = 'PNG'
    shots = [('rest', 'wide'), ('point', 'wide'), ('trace_up', 'wide'), ('trace_down', 'wide'), ('present', 'wide'),
             ('both', 'wide'), ('point', 'close'), ('present', 'close'), ('point', 'three'), ('point', 'side'), ('both', 'side')]
    for pose, cname in shots:
        H.apply(lib[pose]); scene.camera = cams[cname]
        scene.render.filepath = str(a.stills / f'{ID}-wall-{pose}-{cname}.png')
        bpy.ops.render.render(write_still=True); log('still', pose, cname)


# ------------------------------------------------------------------ gestures
def gestures():
    lib = {nm: {b: Quaternion(q) for b, q in pose.items()} for nm, pose in json.loads(scene[LIB_KEY]).items()}
    # q and -q are the same rotation, but keys are blended number by number: a pose stored with the other sign swings
    # the arm the long way round between keys. Every pose takes the sign closest to the resting pose, and each key
    # the sign closest to the bone's previous key.
    for nm, pose in lib.items():
        for b, q in pose.items():
            if b in lib['rest'] and q.dot(lib['rest'][b]) < 0: q.negate()
    last = {}
    bones = set(next(iter(lib.values())).keys())
    meta = json.loads((a.plan / 'timeline.json').read_text())
    timeline, total = meta['timeline'], meta['total']
    FPS = scene.render.fps or 30
    fr = lambda t: 1 + round(t * FPS)
    ad = rig.animation_data
    if ad and ad.action:
        try:
            fcs = ad.action.fcurves
        except AttributeError:  # layered actions (Blender 4.4+) without the legacy proxy
            from bpy_extras import anim_utils
            fcs = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot).fcurves
        gone = [fc for fc in fcs if any(f'pose.bones["{b}"]' in fc.data_path for b in bones)]
        for fc in gone: fcs.remove(fc)
        log('removed seated gesture curves', len(gone))
    for o in [o for o in bpy.data.objects if o.name.startswith('GoldCandle flip coin')]:
        bpy.data.objects.remove(o, do_unlink=True)

    # Polished timing (ROADMAP item 11, as Grix's hand_polish.py): a slower ease, a small overshoot that settles, the
    # right hand a beat behind the left and the fingers behind their hand. An overshoot that would lift an elbow over
    # the shoulder (the rubber-tube sleeve, item 30) is dropped for that pose.
    import hand_polish as HP

    def rises(pose):
        for b, q in pose.items():
            pb = rig.pose.bones.get(b)
            if pb is not None: pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = q
        upd(); out = {}
        for s_ in ('L', 'R'):
            ua, la = rig.pose.bones.get(f'upperarm01.{s_}'), rig.pose.bones.get(f'lowerarm01.{s_}')
            if ua is not None and la is not None:
                out[s_] = round(AC.elbow_rise(tuple(rig.matrix_world @ ua.head), tuple(rig.matrix_world @ la.head)), 3)
        return out

    over = {}
    for nm in lib:
        if nm == 'rest': continue
        cand = HP.overshoot(lib['rest'], lib[nm])
        r = rises(cand); over[nm] = cand if AC.elbows_ok(r) else lib[nm]
        log('overshoot', nm, 'elbow rise', r, 'kept' if over[nm] is cand else 'dropped')
    rises(lib['rest'])

    def key(pose, f):
        P = lib[pose] if isinstance(pose, str) else pose
        for b, q in P.items():
            pb = rig.pose.bones.get(b)
            if pb is None: continue
            q = q.copy()
            if b in last and q.dot(last[b]) < 0: q.negate()
            last[b] = q
            pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = q; pb.keyframe_insert('rotation_quaternion', frame=f + AC.lag(b))

    def key_mix(pose, w, f):
        # part of the way from rest to pose, arm bones only (the hand keeps its resting shape)
        for b, q in lib[pose].items():
            pb = rig.pose.bones.get(b)
            if pb is None or not b.startswith(('upperarm', 'lowerarm01', 'clavicle')): continue
            r = lib['rest'][b]; m = r.slerp(q, w)
            if b in last and m.dot(last[b]) < 0: m.negate()
            last[b] = m
            pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = m; pb.keyframe_insert('rotation_quaternion', frame=f)

    # Gestures on the word that matters (gesture_plan.py, ROADMAP item 10): "present" lands on the line's stressed word
    # after a short wind-up, a long line adds "both" on a later one, and chart beats (Zip behind the card) get none.
    # GOLDCANDLE_WORD_GESTURES=0: the fixed offsets below, chart points included.
    import gesture_plan as GP
    words = GP.on()
    IN, OUT = .34, .38
    PREP, STROKE = .2, .24
    master = GP.master_beats(a.plan) if words else None
    vis = GP.visible(timeline, master) if words else {}
    names = GP.titles(timeline, master) if words else {}
    ev = []
    for i, sc in enumerate(timeline):
        t0, L, v = sc['start'], sc['length'], sc.get('vstart', sc['start'])
        if sc['shot'] == 'chart':
            if words: continue
            tr = 'trace_down' if sc.get('tone') == 'down' else 'trace_up'
            ev.append((t0 + .3, ['point', tr], min(2.6, max(1.0, L * .6)), None))
        elif sc['shot'] == 'anchor':
            if words and sc.get('words'):
                for k, (lands, hold, _, _) in enumerate(GP.plan_line(sc, vis.get(i, 0.0), names.get(i), PREP, STROKE,
                                                                     max_hold=1.3, second=L > 4.0)):
                    ev.append((lands - PREP - STROKE, ['present' if k == 0 else 'both'], hold, lands))
                continue
            ev.append((max(.9, v + .35), ['present'], min(1.3, L * .3), None))
            if L > 4.0: ev.append((v + L * .58, ['both'], min(1.2, L * .22), None))
        elif sc['shot'] == 'cta':
            ev.append((t0 + .3, ['both'], min(1.4, max(.5, L - 1.0)), None))
    IN, OUT, SETTLE = .44, .52, HP.SETTLE   # polished timing (were .34 and .38 with no settle)
    key('rest', 1); until = -9; n = 0   # not `last`: that is the keys' sign memory above
    for t, seq, hold, lands in sorted(ev, key=lambda e: e[0]):
        if lands is not None:
            if t < until + .1 or lands + hold + OUT > total: continue   # stays on its word or is left out
            # wind-up: the arm lifts part of the way (elbow still below the shoulder: it only moves toward a checked pose)
            key('rest', fr(t)); key_mix(seq[0], .3, fr(lands - STROKE))
            if hold > SETTLE + .1:   # land a touch past the pose on the word and settle into it (elbow-checked overshoot)
                key(over[seq[0]], fr(lands)); key(seq[0], fr(lands + SETTLE))
            else:
                key(seq[0], fr(lands))
            key(seq[0], fr(lands + hold - .08))
            key('rest', fr(lands + hold + OUT)); until = lands + hold + OUT; n += 1
            continue
        t = max(t, until + .3)
        if t + IN + hold + OUT > total: continue
        key('rest', fr(t))
        step = hold / max(1, len(seq))
        for j, g in enumerate(seq):
            if j == 0 and step > SETTLE + .1:   # arrive a touch past the pose and settle into it
                key(over[g], fr(t + IN)); key(g, fr(t + IN + SETTLE))
            else:
                key(g, fr(t + IN + j * step))
            key(g, fr(t + IN + (j + 1) * step - .08))
        key('rest', fr(t + IN + hold + OUT)); until = t + IN + hold + OUT; n += 1
    key('rest', fr(total))
    log('gestures keyed', n, 'events over %.1fs' % total)
    bpy.ops.wm.save_as_mainfile(filepath=str(a.save.resolve()))
    log('SAVED', a.save)


place() if a.mode == 'place' else gestures()
