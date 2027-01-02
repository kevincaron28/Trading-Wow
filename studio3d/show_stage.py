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
import bpy, bmesh, json, math, os, sys, argparse, pathlib
import numpy as np
from mathutils import Vector, Matrix
from bpy_extras.object_utils import world_to_camera_view

p = argparse.ArgumentParser()
p.add_argument('--guests', required=True, type=pathlib.Path); p.add_argument('--plan', required=True, type=pathlib.Path)
p.add_argument('--out', required=True, type=pathlib.Path); p.add_argument('--shots', required=True, type=pathlib.Path)
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
scene = bpy.context.scene; FPS = scene.render.fps or 30
fr = lambda t: 1 + round(t * FPS)

# Kevin, Dec 18 ("Do it now"): a long curved Bloomberg-style anchor desk. ChatGPT's straight counter is bent into
# an arc around a centre C in front of the desk (toward the camera), and lengthened at both ends. The counter keeps
# its height and depth, so every anchor seated on the straight desk (newsroom_grix.desk_contact) is simply turned
# about C to a seat on the arc: hands stay on the top, body behind the back edge, facing in toward the centre.
RB = 4.0          # radius of the counter's back edge (m)
STRETCH = 1.2     # each end of the desk grows by this much (m, along the arc)
SEATS = {'fenwick': -0.50, 'mags': 0.50}   # seat angle on the arc (radians; negative = screen left)
# Zip stands at the video wall (stand_wall.py writes wall.json); anyone else without a seat goes on the arc too.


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


def wbox(o):
    dg = bpy.context.evaluated_depsgraph_get(); ev = o.evaluated_get(dg)
    pts = [ev.matrix_world @ Vector(c) for c in ev.bound_box]
    lo = Vector([min(v[i] for v in pts) for i in range(3)]); hi = Vector([max(v[i] for v in pts) for i in range(3)])
    return lo, hi


counter = bpy.data.objects.get('Desk counter')
if counter is not None:
    lo, hi = wbox(counter); TOP, BOT = hi.z, lo.z; DCX = (lo.x + hi.x) / 2; HALF = (hi.x - lo.x) / 2
    FRONT, BACK = lo.y, hi.y
else:   # ChatGPT's counter: centre (0, -1.02, 1.14), 4.12 x 1.46 x 0.17
    TOP, BOT, DCX, HALF, FRONT, BACK = 1.225, 1.055, 0.0, 2.06, -1.75, -0.29
C = Vector((DCX, BACK - RB, 0.0)); RF = RB - (BACK - FRONT)
X0, X1 = 1.2, HALF - 0.44          # flat middle kept, ends (with their bevels) moved out, the span between stretched
UMAX = HALF + STRETCH              # half length of the curved counter along its back edge


def stretch(u):
    a_ = abs(u); s_ = 1 if u >= 0 else -1
    if a_ <= X0: return u
    if a_ >= X1: return u + s_ * STRETCH
    return s_ * (X0 + (a_ - X0) * (X1 - X0 + STRETCH) / (X1 - X0))


def bend(u, y):
    """Straight desk (u along the desk from its centre, y) -> point on the arc and the turn there."""
    r = y - C.y; ph = u / RB
    return Vector((C.x + r * math.sin(ph), C.y + r * math.cos(ph))), ph


def about_c(ph):
    """Turn about the arc's centre that takes something at the desk centre to angle ph on the arc."""
    C3 = Vector((C.x, C.y, 0))
    return Matrix.Translation(C3) @ Matrix.Rotation(-ph, 4, 'Z') @ Matrix.Translation(-C3)


def curve_desk():
    dg = bpy.context.evaluated_depsgraph_get()
    pick = {}
    for o in scene.objects:
        if o in host_keep: continue
        nm = o.name
        if o.type == 'EMPTY' and nm.startswith('Desk monitor') and o.parent is None:
            pick[o] = 'monitor'; continue
        if o.type == 'LIGHT' and nm.startswith('Candle glow'):
            pick[o] = 'prop'; continue
        if o.type not in ('MESH', 'FONT', 'CURVE') or o.hide_render: continue
        lo, hi = wbox(o); c = (lo + hi) / 2; ext = hi - lo
        if not (DCX - HALF - .15 < c.x < DCX + HALF + .15 and FRONT - .2 < c.y < BACK + .02 and c.z < TOP + .7): continue
        if ext.x > 2 * HALF + .8: continue                       # the floor and other room-wide pieces
        if nm.startswith('Desk'): pick[o] = 'bend' if ext.x > .3 else 'rigid'
        else: pick[o] = 'prop'
    # move only the top of each parent chain (screens carry their bezel, glass and chart with them)
    def moved_above(o):
        q = o.parent
        while q is not None:
            if q in pick: return True
            q = q.parent
        return False
    pick = {o: k for o, k in pick.items() if not moved_above(o)}
    n = dict(bend=0, rigid=0, prop=0, monitor=0)
    for o, kind in pick.items():
        n[kind] += 1
        if kind == 'bend':
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
            me.transform(o.matrix_world)
            bm = bmesh.new(); bm.from_mesh(me)
            xs = [v.co.x for v in bm.verts]; step = .05
            x = math.floor(min(xs) / step) * step + step
            while x < max(xs):
                bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(x, 0, 0), plane_no=(1, 0, 0))
                x += step
            for v in bm.verts:
                q, _ = bend(stretch(v.co.x - DCX), v.co.y); v.co.x, v.co.y = q.x, q.y
            bm.normal_update()
            for f in bm.faces: f.smooth = True
            for e in bm.edges:   # keep ChatGPT's crisp edges and bevels, smooth only the new curve
                e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < math.radians(10)
            bm.to_mesh(me); bm.free()
            new = bpy.data.objects.new(o.name + ' curved', me)
            for k in o.keys():
                try: new[k] = o[k]
                except Exception: pass
            for col in o.users_collection: col.objects.link(new)
            o.hide_render = True; o.hide_viewport = True
            continue
        P = (sum(wbox(o), Vector()) / 2) if o.type in ('MESH', 'FONT', 'CURVE') else o.matrix_world.translation.copy()
        u = P.x - DCX; sgn = 1 if u >= 0 else -1
        if kind == 'rigid': u = stretch(u)
        elif kind == 'prop': u = sgn * min(abs(u) + 1.3, UMAX - .35)      # coins and candle out on the wings
        else: u = sgn * (UMAX - .45)                                       # desk monitors at the two ends
        q, ph = bend(u, P.y)
        M = Matrix.Translation(Vector((q.x, q.y, P.z))) @ Matrix.Rotation(-ph, 4, 'Z') @ Matrix.Translation(-P)
        o.matrix_world = M @ o.matrix_world
    bpy.context.view_layer.update()
    print('STAGE desk curved: radius %.2f, back edge %.2f m long, %s' % (RB, 2 * UMAX, n), flush=True)


curve_desk()
scene['gc_desk_arc'] = dict(cx=C.x, cy=C.y, rb=RB, rf=RF, top=TOP)   # where desk_life.py (ROADMAP item 16) puts its props
heads = {'grix': head(host_rig, host_face)}
rigs = {'grix': (host_rig, host_face)}
keeps = {'grix': host_keep}; seated = {'grix': 0.0}; standing = set()
coll = scene.collection
for gdir in sorted(d for d in a.guests.iterdir() if (d / 'performed.blend').exists() and d.name != 'stage'):
    gid = gdir.name
    with bpy.data.libraries.load(str(gdir / 'performed.blend'), link=False) as (src, dst):
        dst.objects = list(src.objects)
    loaded = [o for o in dst.objects if o is not None]
    rig, face, keep = character(loaded)
    for o in loaded:
        if o in keep: coll.objects.link(o)
        else: bpy.data.objects.remove(o, do_unlink=True)
    keeps[gid] = keep
    if (gdir / 'wall.json').exists():
        # stand_wall.py already stood this anchor at the lead chart of the same trading-floor wall: keep that spot
        standing.add(gid)
    else:
        ph = SEATS.get(gid, (-1) ** len(seated) * (0.5 + 0.35 * (len(seated) // 2)))
        rig.matrix_basis = about_c(ph) @ rig.matrix_basis; seated[gid] = ph   # basis: keeps the rig's own constraints
    rigs[gid] = (rig, face); heads[gid] = head(rig, face)
    print('STAGE guest', gid, 'objects', len(keep), 'head', tuple(round(v, 2) for v in heads[gid]), flush=True)
bpy.ops.outliner.orphans_purge(do_recursive=True)


# Zip at the wall (Kevin, Dec 20: his face "seems off"): the desk's Key and Fill are aimed at Grix from the camera side
# and lit the standing anchor flat and bright. They now skip him; he keeps the warm side key and dim fill that
# stand_wall.py parented to his rig ('Wall anchor ...'), which light only him.
def light_standing(gid):
    me = [o for o in keeps[gid] if o.type == 'MESH']
    if not me: return
    away = bpy.data.collections.new(f'GC {gid}: not lit by the desk lights')
    only = bpy.data.collections.new(f'GC {gid}: face lights')
    for o in me: away.objects.link(o); only.objects.link(o)
    for co in away.collection_objects: co.light_linking.link_state = 'EXCLUDE'
    cut, own = [], []
    for o in scene.objects:
        if o.type != 'LIGHT': continue
        if o in keeps[gid] and o.name.startswith('Wall anchor'):
            o.light_linking.receiver_collection = only; own.append(o.name)
        elif o not in keeps[gid] and o.name.startswith(('Key', 'Fill', 'Screen spill')):
            rc = o.light_linking.receiver_collection
            if rc is None:
                o.light_linking.receiver_collection = away; cut.append(o.name)
            elif all(co.light_linking.link_state == 'EXCLUDE' for co in rc.collection_objects):
                for m in me:   # a second standing anchor joins the same exclusion
                    if m.name not in rc.objects: rc.objects.link(m)
                for co in rc.collection_objects: co.light_linking.link_state = 'EXCLUDE'
                cut.append(o.name)
    print('STAGE light %s: own face lights %s, desk lights kept off him %s' % (gid, own, cut), flush=True)


for gid in sorted(standing):
    try: light_standing(gid)
    except Exception as e: print('STAGE light %s skipped: %r' % (gid, e), flush=True)

ARM_GROUPS = ('lowerarm', 'wrist', 'hand', 'finger', 'thumb', 'metacarpal', 'palm')
_pts_cache = {}


def anchor_points(gid, frame):
    """World points of one anchor at a frame (every 3rd vertex), and which of them are forearms and hands."""
    key = (gid, frame)
    if key in _pts_cache: return _pts_cache[key]
    if scene.frame_current != frame: scene.frame_set(frame)
    dg = bpy.context.evaluated_depsgraph_get(); P, A = [], []
    for o in keeps[gid]:
        if o.type != 'MESH' or o.hide_render: continue
        ev = o.evaluated_get(dg); me = ev.to_mesh(); n = len(me.vertices)
        if n:
            co = np.empty(n * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
            M = np.array(ev.matrix_world); w = co @ M[:3, :3].T + M[:3, 3]
            arm = np.zeros(n, bool)
            gi = {g.index for g in o.vertex_groups if any(k in g.name.lower() for k in ARM_GROUPS)}
            if gi and n == len(o.data.vertices):
                for v in o.data.vertices:
                    if sum(g.weight for g in v.groups if g.group in gi) > .5: arm[v.index] = True
            P.append(w[::3]); A.append(arm[::3])
        ev.to_mesh_clear()
    out = (np.concatenate(P), np.concatenate(A)) if P else (np.zeros((0, 3)), np.zeros(0, bool))
    _pts_cache[key] = out
    return out


def on_counter(w):
    dx, dy = w[:, 0] - C.x, w[:, 1] - C.y
    r = np.hypot(dx, dy); u = np.arctan2(dx, dy) * RB
    return (r > RF) & (r < RB) & (np.abs(u) < UMAX) & (w[:, 2] > BOT)


# ---- Seats that fit (Kevin, Dec 18: "the animations clip through"). Each guest was seated on its own copy of the
# desk, then turned onto the arc; the Dec 18 sample still had Mags's hands 3-4 cm inside the counter top on every
# checked frame and Fenwick's hands never over it at all. Measured over the whole performance (up to 40 frames spread over the show):
#   1. hands that never reach the counter: slide the anchor in toward the desk until the body meets the back edge;
#   2. resting hands: lift or lower the whole anchor so the lowest quarter of its per-frame resting hand heights sits
#      on the top (gestures above the desk are left alone).
GAP = 0.004


def sample_frames(step=30, cap=40):
    fs = list(range(1, scene.frame_end + 1, step))
    return fs[::max(1, len(fs) // cap)][:cap]


def polar(w):
    dx, dy = w[:, 0] - C.x, w[:, 1] - C.y
    return np.hypot(dx, dy), np.arctan2(dx, dy) * RB


def fit_seat(gid, ph, frames):
    """Per frame, the anchor's lowest hand points (lowest 5 percent of forearm and hand points along the desk): where
    they sit across the desk (distance r from the arc's centre) and how high. Hands are then brought over the counter
    (front edge RF to back edge RB) and their usual resting height onto its top."""
    rig = rigs[gid][0]; radial = Vector((math.sin(ph), math.cos(ph), 0)); moved = Vector()
    for rnd in range(4):
        hr, hz, body_r = [], [], []
        for f_ in frames:
            w, arm = anchor_points(gid, f_)
            if not len(w): continue
            r, u = polar(w); near = np.abs(u) < UMAX; aw = arm & near
            if aw.sum() >= 10:
                zz = w[aw, 2]; cut = np.percentile(zz, 5); lo = aw & (w[:, 2] <= cut)
                hr.append(float(np.median(r[lo]))); hz.append(float(zz.min()))
            # belly and legs at desk height (between the counter's top and bottom): they must stay behind its back edge
            body = ~arm & near & (w[:, 2] < TOP - .01) & (w[:, 2] > BOT)
            if body.any(): body_r.append(float(r[body].min()))
        if not hr:
            print('STAGE seat fit %s: no hands found near the desk' % gid, flush=True); break
        mr = float(np.median(hr)); over = [z for r_, z in zip(hr, hz) if RF < r_ < RB]
        print('STAGE seat fit %s round %d: hands at r %.3f (front %.3f, back %.3f), lowest %.3f above the top in a quarter '
              'of frames, body from r %s, %d of %d frames over the counter' % (
                  gid, rnd, mr, RF, RB, float(np.percentile(hz, 25)) - TOP,
                  '%.3f' % min(body_r) if body_r else '-', len(over), len(hr)), flush=True)
        step = Vector()
        if body_r and min(body_r) < RB + .006:
            # Belly or legs inside the counter (Fenwick, Dec 22 stage checks: 22-25 body points in the desk on every frame,
            # after the "sit higher" step below lifted his belly into the counter's height band). Sit back first.
            step += radial * (RB + .012 - min(body_r))
        elif mr > RB - .08:     # hands behind the back edge: come forward, never with the body into the desk
            room = (min(body_r) - (RB + .012)) if body_r else .3
            if room > .005: step -= radial * min(room, mr - (RB - .15))
            else:
                # Already against the back edge and the arms are too short to reach over (Fenwick, Dec 18: hands
                # 8 cm behind the edge and 6 cm below the top, so the fingers vanished into the desk). Sit him higher
                # so the hands rest on the back lip instead of inside it.
                dz = TOP + GAP - float(np.percentile(hz, 25))
                if dz > .004: step.z = min(.15, dz)
        elif mr < RF + .08:   # hands past the front edge: sit back
            step += radial * (RF + .18 - mr)
        elif len(over) >= max(2, len(hr) // 5):
            dz = TOP + GAP - float(np.percentile(over, 25))
            if abs(dz) > .004: step.z = max(-.25, min(.25, dz))
        if step.length < .004: break
        rig.matrix_basis = Matrix.Translation(step) @ rig.matrix_basis; moved += step
        _pts_cache.clear(); bpy.context.view_layer.update()
    # Last word to the body: whatever the rounds did, the belly and legs end behind the counter's back edge.
    body_r = []
    for f_ in frames:
        w, arm = anchor_points(gid, f_)
        if not len(w): continue
        r, u = polar(w)
        body = ~arm & (np.abs(u) < UMAX) & (w[:, 2] < TOP - .01) & (w[:, 2] > BOT)
        if body.any(): body_r.append(float(r[body].min()))
    if body_r and min(body_r) < RB + .006:
        step = radial * (RB + .012 - min(body_r))
        rig.matrix_basis = Matrix.Translation(step) @ rig.matrix_basis; moved += step
        _pts_cache.clear(); bpy.context.view_layer.update()
        print('STAGE seat fit %s: body was %.3f m inside the back edge, sat back' % (gid, RB - min(body_r)), flush=True)
    print('STAGE seat fit %s: moved %s (in %.3f m, up %.3f m)' % (
        gid, tuple(round(v, 3) for v in moved), -moved.dot(radial), moved.z), flush=True)
    return moved


fit_frames = sample_frames()
seat_moves = {}
for gid, ph in list(seated.items()):
    if gid == 'grix': continue          # Grix sat on this very counter in his own newsroom (desk_contact)
    seat_moves[gid] = [round(v, 3) for v in fit_seat(gid, ph, fit_frames)]
    heads[gid] = head(*rigs[gid])
scene.frame_set(1); _pts_cache.clear()

# Each guest at the desk gets Grix's desk lights, turned with them, so nobody sits in a dark patch.
for gid, ph in seated.items():
    if gid == 'grix': continue
    for nm in ('Desk top light', 'Desk bounce'):
        src = bpy.data.objects.get(nm)
        if src is None or src.type != 'LIGHT': continue
        cp = src.copy(); cp.data = src.data.copy(); cp.data.energy *= .85; cp.name = f'{nm} {gid}'
        coll.objects.link(cp); cp.matrix_world = about_c(ph) @ src.matrix_world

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
    import show_shots as SH_
    if not SH_.classic(): return SH_.pair(aim, name, h1, h2, C)
    mid = (h1 + h2) / 2; span = max(0.9, (h1 - h2).length); lens = 34
    half_w = 36 * 9 / 16 / 2 / lens          # tan of half the horizontal view
    d = span / 0.6 / 2 / half_w
    return aim(name, mid + Vector((0, -d, 0.35)), mid - Vector((0, 0, 0.45)), lens, 4.0)


everyone = list(heads.values())
centre = sum(everyone, Vector()) / len(everyone)
xs = [v.x for v in everyone]; span = max(xs) - min(xs) + 1.2
# The room: everyone across the frame, aimed at the desk so the floor stays a band at the bottom (Dec 18 stills
# showed half a frame of floor).
# Dec 22 (Kevin: "make sure we have the best angles"): the solo show (the short format, which posts by default) has one
# head, so the old head-span framing put this "wide" 1.7 m from Grix, looking down at the desk top. The room shot now
# always frames at least ROOM_SPAN of the set at the anchors' depth, from head height plus a little, on a 32 mm lens:
# desk in the bottom third, anchors in the middle, the lead chart, header and arch above (show_shots.py has the grammar).
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); import show_shots as SH
ay = sum(heads[g].y for g in seated) / len(seated)
SH.room_wide(aim, centre, ay, span, TOP)
SH.establish(aim, centre, ay, TOP)
# Audit P14 (Dec 22): on the 58 mm close-up Grix's ear tips (about 0.54 m either side of his head) left the frame in most
# singles, and the ears are the goblin silhouette. His close-up is CLOSE_WIDE times the lens (a little wider, same place), so
# both tips stay inside with room for the camera-life push (show3d.PUSH_MAX). GOLDCANDLE_CLOSE_WIDE=1 keeps the old framing.
CLOSE_WIDE = float(os.environ.get('GOLDCANDLE_CLOSE_WIDE', '0.84'))
for gid, h in heads.items():
    aim(f'CLOSE_{gid}', h + off2, h - Vector((0, 0, 0.27)), lens2 * (CLOSE_WIDE if gid == 'grix' else 1.0), 2.4)
    o3 = Matrix.Rotation(rigs[gid][0].rotation_euler.z - host_rig.rotation_euler.z, 3, 'Z') @ off3
    aim(f'THREEQ_{gid}', h + o3, h - Vector((0, 0, 0.55)), lens2, 3.2)
    if gid != 'grix': frame_pair(f'TWO_{gid}', heads['grix'], h)
# Big moments (Grix's verdict): a tighter single from the close-up's own direction. Over-the-shoulder from behind Grix to an
# anchor at the screen wall, for the toss and reply (the front two-shot had to be moved 2.5 m to see past Grix, Dec 22 lab).
# Zip at the wall reads best a little wider: knees up, wall charts beside, shot straight through the gap
# between Grix and the guest on his side of the curved desk (check_cameras() below moves it if anyone is in frame).
for gid in standing:
    h = heads[gid]
    if SH.classic(): aim(f'CLOSE_{gid}', h + Vector((-0.15, -4.9, -0.2)), h + Vector((-0.3, 0, -0.6)), 60, 3.5)
    else: SH.wall_singles(aim, gid, h)     # inside the desk line, nothing between camera and the wall (ROADMAP item 46)
# Seated guests turn in toward the centre: their close-ups turn with them.
for gid, ph in seated.items():
    if gid == 'grix': continue
    h = heads[gid]; aim(f'CLOSE_{gid}', h + Matrix.Rotation(-ph, 3, 'Z') @ off2, h - Vector((0, 0, 0.27)), lens2, 2.4)
# Big moments (Grix's verdict): a tighter single along each close-up's own line (after the guests' turn above).
# Over-the-shoulder from behind Grix to an anchor at the screen wall, for the toss and reply (the front two-shot had to
# be moved 2.5 m to see past Grix, Dec 22 set lab).
for gid, h in heads.items():
    SH.tight(aim, gid, h, cams_now=bpy.data.objects.get(f'CLOSE_{gid}'))
for gid in standing:
    SH.over_shoulder(aim, gid, heads[gid], heads['grix'])
# Close-ups with the set behind the head, not the floor (set_surfaces.py, media/ROADMAP.md V7): a single whose rays past
# the head land on the floor comes down in 10 cm steps, same aim. GOLDCANDLE_SET_SURFACES=off keeps the aims as they were.
try:
    import set_surfaces
    if set_surfaces.enabled():
        set_surfaces.fix_close_ups(scene, aim, heads, seated, keeps, TOP, log=lambda s_: print('STAGE ' + s_, flush=True))
except Exception as e:   # never lose a show over a camera height
    import traceback; traceback.print_exc(); print('SET SURFACES cameras skipped: %r' % e, flush=True)

# Everyone in their place: listeners look at whoever talks, a speaker looks at the person they name ("Thanks, Zip"),
# eyes first and the head after (show_gaze.py, media/ROADMAP.md item 8). Before the checks below, so they see the turns.
try:
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); import show_gaze
    show_gaze.apply(scene, json.loads((a.plan / 'timeline.json').read_text()), rigs, heads,
                    {g: bpy.data.objects.get(f'CLOSE_{g}') for g in heads})
except Exception as e:   # never lose a show over where the eyes point
    import traceback; traceback.print_exc(); print('STAGE gaze skipped: %r' % e, flush=True)
# Listeners react to what is said: a grin on "list now", a wince on a big drop, a raised brow, a nod when named
# (show_react.py, media/ROADMAP.md item 9). After the looks, because the nods ride on the turned head.
try:
    import show_react
    show_react.apply(scene, json.loads((a.plan / 'timeline.json').read_text()), rigs, heads,
                     {g: bpy.data.objects.get(f'CLOSE_{g}') for g in heads})
except Exception as e:   # never lose a show over a nod
    import traceback; traceback.print_exc(); print('STAGE react skipped: %r' % e, flush=True)
_pts_cache.clear(); scene.frame_set(1)
# A signature habit, at most one per show (show_habits.py, media/ROADMAP.md item 12): Zip bounces on his toes at the wall,
# Mags thumps the desk, Fenwick adjusts his monocle. Grix's is his coin flip (perform_grix.py keys it). Before the checks.
habits = None
try:
    import show_habits
    habits = show_habits.apply_stage(scene, json.loads((a.plan / 'timeline.json').read_text()), rigs)
except Exception as e:   # never lose a show over a habit
    import traceback; traceback.print_exc(); print('STAGE habits skipped: %r' % e, flush=True)
_pts_cache.clear(); scene.frame_set(1)
# A WoW-style emote per line (cheer, wave, salute, clap, think...) on its stressed word (show_emotes.py), never over the
# habit. Before the checks, so they see the new hands. GOLDCANDLE_EMOTES=0 turns it off.
emotes = None
try:
    import show_emotes
    emotes = show_emotes.apply_stage(scene, json.loads((a.plan / 'timeline.json').read_text()), rigs,
                            {g: bpy.data.objects.get(f'CLOSE_{g}') for g in heads}, habits)
except Exception as e:   # never lose a show over an emote
    import traceback; traceback.print_exc(); print('STAGE emotes skipped: %r' % e, flush=True)
_pts_cache.clear(); scene.frame_set(1)
# Guests' resting hands onto the curved desk (stage_hands.py, media/ROADMAP.md item A5): each guest's rest pose came from
# his own build desk, so Fenwick's hands hung 5 cm (fingers) to 12 cm (cuffs) over this one. After the habits and emotes,
# so every resting frame is held on the top while the body breathes; gestures and emotes keep their keys. Hands only:
# the seat above, the desk and the cameras are untouched. GOLDCANDLE_GUEST_HANDS=0 turns it off.
guest_hands = {}
try:
    import stage_hands
    guest_hands = stage_hands.apply(scene, rigs, seated, dict(scene['gc_desk_arc']), bpy.data.objects.get('Desk counter curved'))
except Exception as e:   # never lose a show over the resting hands
    import traceback; traceback.print_exc(); print('STAGE guest hands skipped: %r' % e, flush=True)
_pts_cache.clear(); scene.frame_set(1)
# Grix's coin against his hand, now that every arm key is in (coin_check.py): a coin without its hand is left out.
try:
    import coin_check
    coin_check.apply(scene, rigs)
except Exception as e:   # never lose a show over a coin
    import traceback; traceback.print_exc(); print('STAGE coin skipped: %r' % e, flush=True)
_pts_cache.clear(); scene.frame_set(1)
# Joint check (joint_check.py, Kevin Dec 24: "make sure animations dont revers hand or arm bends in un natural ways"):
# every anchor's elbows, wrists and finger joints over the whole show, after all arm keys are in. Reported in the log
# and on the scene; GOLDCANDLE_JOINT_STRICT=1 makes a failed check stop a test render.
try:
    import joint_check
    _JointError = joint_check.JointError
except Exception as e:
    joint_check = None; _JointError = None; print('STAGE joints skipped: %r' % e, flush=True)
try:
    if joint_check and os.environ.get('GOLDCANDLE_JOINT_FIX', '1') != '0':   # Dec 26: guests' elbows and forearm turns
        joint_check.fix(scene, {g: r[0] for g, r in rigs.items()}, tag='STAGE joint fix')
    if joint_check: joint_check.sweep(scene, {g: r[0] for g, r in rigs.items()}, tag='STAGE joints')
except Exception as e:
    if _JointError and isinstance(e, _JointError): raise   # strict test renders only; a show never stops here
    import traceback; traceback.print_exc(); print('STAGE joints skipped: %r' % e, flush=True)
scene.frame_set(1)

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


try: bites = show_emotes.MG.bitten(emotes)      # his coin bite plays on the usual close-up (more_gestures.py)
except Exception: bites = set()
plan = []
for k_, b in enumerate(beats):
    spk, t0, t1 = b['speaker'], b['start'], b['start'] + b['length']
    special = f'CLOSE_{spk}' if k_ in bites else SH.cut(b, heads, standing)          # the cut plan per segment (show_shots.CUTS): None = the usual camera
    if special:
        plan.append((t0, special, spk))
    elif b['shot'] == 'quad': plan.append((t0, 'STAGE_WIDE', spk))
    elif b['shot'] == 'two':
        guest = b['speaker'] if b['speaker'] != 'grix' else (b.get('partner') or 'grix')
        plan.append((t0, f'TWO_{guest}' if guest in heads and guest != 'grix' else 'STAGE_WIDE', spk))
    else:
        cuts = [t0] + [t for t, _ in own.get(spk, []) if t0 < t < t1]
        for t in cuts: plan.append((t, own_cam(spk, t) if spk in heads else 'STAGE_WIDE', spk))
    if b['role'] == 'sign':
        if SH.classic():
            plan.append((t0 + min(0.6, 0.25 * b['length']), 'CLOSE_grix', 'grix'))   # show3d.sign_split (2 s close, ROADMAP item 36)
        else:   # no 0.6 s flash of the room: the sign-off opens on Grix and pulls back (show_shots.tv_moves)
            plan = [p_ for p_ in plan if p_[0] != t0] + [(t0, 'CLOSE_grix', 'grix')]
merged = SH.tidy_cuts(plan)
scene.timeline_markers.clear()
for t, c, s in merged:
    m = scene.timeline_markers.new(c, frame=fr(t)); m.camera = bpy.data.objects[c]
scene.camera = bpy.data.objects[merged[0][1]]
# The establishing shot is a crane move over its segment (show_shots.crane), after the cut list is final.
for i, (t, c, s_) in enumerate(merged):
    if c == 'ESTABLISH':
        t_end = merged[i + 1][0] if i + 1 < len(merged) else t + 3.0
        others = [heads[g] for g in seated if g != 'grix']
        print('STAGE crane ESTABLISH %.2f-%.2f s: %s m' % (t, t_end, SH.crane(bpy.data.objects['ESTABLISH'], fr(t), fr(t_end),
              host=heads['grix'], others=others)), flush=True)
        break
# The big screen follows the show's stories (studio_replica.py, Kevin Dec 23: "make sure the screen in back works to
# visually show information or charts"): one chart screen per story, switched at its beats. Before the wall dimmer, so it
# runs down with the wall on close shots. Any failure leaves the lead story's screen up, as before.
try:
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); import studio_replica
    print('STAGE story screens:', studio_replica.story_screens(beats, fr), flush=True)
except Exception as e:
    print('STAGE story screens skipped:', repr(e), flush=True)
# The screen wall runs down behind seated anchors' singles and two-shots, full on the room shots (show_shots.wall_level).
print('STAGE wall dimmer: %d materials keyed over %d cuts' % (SH.wall_dimmer(scene, [(fr(t), c) for t, c, _ in merged], standing),
      len(merged)), flush=True)

# ---- Checks before anyone sees a frame (Kevin, Dec 18: "make sure news room is perfect and no elements seem off").
def in_frame(P, T, lens, pts):
    f = (Vector(T) - Vector(P)).normalized(); rt = f.cross(Vector((0, 0, 1))).normalized(); up = rt.cross(f)
    d = pts - np.array(P); z = d @ np.array(f); zz = np.maximum(z, 1e-6)
    W, H = scene.render.resolution_x, scene.render.resolution_y
    hh, hw = (18 / lens, 18 * W / H / lens) if H >= W else (18 * H / W / lens, 18 / lens)
    return (z > .05) & (np.abs(d @ np.array(rt) / zz) < hw) & (np.abs(d @ np.array(up) / zz) < hh)


def blocked(P, gid, frame):
    """What sits between the camera and this anchor's face, if anything."""
    if scene.frame_current != frame: scene.frame_set(frame)
    dg = bpy.context.evaluated_depsgraph_get(); hh = head(*rigs[gid]); d = hh - Vector(P)
    hit, loc, nrm, idx, ob, mx = scene.ray_cast(dg, Vector(P), d.normalized(), distance=max(0.0, d.length - 0.3))
    if not hit or ob is None: return None
    ob = getattr(ob, 'original', ob)
    return None if ob in keeps[gid] else ob.name


def subjects(cam):
    if cam in ('STAGE_WIDE', 'ESTABLISH'): return set(heads)
    if cam.startswith(('TWO_', 'OTS_')): return {'grix', cam[4:]}
    return {cam.split('_', 1)[1]} if cam.split('_', 1)[1] in heads else set(heads)


def others(P, T, lens, cam, frames):
    """Points of anyone else in frame beside or in front of the people the shot is about (someone standing at the
    wall far behind them is background, not a problem)."""
    want = subjects(cam); f = np.array((Vector(T) - Vector(P)).normalized())
    far = max((heads[g] - Vector(P)).dot(Vector(f)) for g in want) + .3
    n = 0
    for f_ in frames:
        for g in heads:
            if g in want: continue
            w = anchor_points(g, f_)[0]; m = in_frame(P, T, lens, w) & (((w - np.array(P)) @ f) < far)
            n += int(m.sum())
    return n


def faces_blocked(P, cam, frames):
    return [f'{g} behind {b}' for f_ in frames for g in sorted(subjects(cam)) for b in [blocked(P, g, f_)] if b]


def inside_set(P):
    dx, dy = P.x - C.x, P.y - C.y; r = math.hypot(dx, dy); u = math.atan2(dx, dy) * RB
    if RF - .25 < r < RB + .35 and abs(u) < UMAX + .3 and P.z < TOP + .9: return True     # in the desk
    if any((Vector(P) - h).length < .9 for h in heads.values()): return True             # in someone's face
    return abs(P.x) > 3.7 or P.z < 1.0 or P.z > 3.6


# New cameras have no world matrix until Blender updates: without this the first one checked reads as looking straight
# down, and is then "moved" to film the floor (the Dec 20 sample, the first show that opens on a close-up).
bpy.context.view_layer.update()
cut_frames = {}
for t, c, s_ in merged:
    cut_frames.setdefault(c, []).append(fr(t + 0.4))
checks = dict(cameras={}, anchors={})
for cam, frames in cut_frames.items():
    frames = frames[:3]; ob = bpy.data.objects[cam]; P0 = ob.location.copy(); lens0 = ob.data.lens
    T = P0 + (ob.matrix_world.to_3x3() @ Vector((0, 0, -1))) * (ob.data.dof.focus_distance or 4.0)
    intr = others(P0, T, lens0, cam, frames); blk = faces_blocked(P0, cam, frames)
    P, ln = P0, lens0
    if (intr or blk) and cam not in ('STAGE_WIDE', 'ESTABLISH'):
        # Someone else is in the shot or in front of the face: try camera spots around this one, same aim and
        # framing (lens follows the distance), nearest clean spot wins.
        d0 = (T - P0).length; cands = []
        for dx in [k * .25 for k in range(-10, 11)]:
            for dy in (-1.5, -1.0, -.5, 0, .5, 1.0):
                for dz in (-.3, 0, .4):
                    Pc = P0 + Vector((dx, dy, dz))
                    if inside_set(Pc) or Pc.y > T.y - 1.5: continue
                    lc = lens0 * (T - Pc).length / d0
                    cands.append((others(Pc, T, lc, cam, frames), (Pc - P0).length, Pc, lc))
        cands.sort(key=lambda x: (x[0], x[1]))
        for i2, dist, Pc, lc in cands[:12]:
            b2 = faces_blocked(Pc, cam, frames)
            if (i2, len(b2)) < (intr, len(blk)) or (i2 == intr and len(b2) == len(blk) and dist < (P - P0).length):
                P, ln, intr, blk = Pc, lc, i2, b2
            if not i2 and not b2: break
        if (P - P0).length > 1e-6:
            aim(cam, P, T, ln, ob.data.dof.aperture_fstop if ob.data.dof.use_dof else None)
    moved = round((P - P0).length, 2)
    checks['cameras'][cam] = dict(others_in_frame=intr, face_blocked=blk, moved=moved)
    print('STAGE check camera %s: others in frame %d, faces blocked %s%s' % (
        cam, intr, blk or 'none', ', moved %.2f m to clear it' % moved if moved else ''), flush=True)

# A single that the check above moved (up to 40 cm higher) may show the floor behind the head again: lower it once more,
# only where that brings no one else into the shot and blocks no face (set_surfaces.py, V7).
try:
    import set_surfaces
    if set_surfaces.enabled():
        again = {c for c, v in checks['cameras'].items() if v['moved'] and c.split('_', 1)[0] in ('CLOSE', 'THREEQ', 'TIGHT')}

        def _still_clean(cam, P_, T_, lens_):
            fr_ = cut_frames.get(cam, [])[:3]; was = checks['cameras'][cam]
            return others(P_, T_, lens_, cam, fr_) <= was['others_in_frame'] and len(faces_blocked(P_, cam, fr_)) <= len(was['face_blocked'])
        if again:
            set_surfaces.fix_close_ups(scene, aim, heads, seated, keeps, TOP, log=lambda s_: print('STAGE ' + s_, flush=True),
                                       only=again, accept=_still_clean)
except Exception as e:
    import traceback; traceback.print_exc(); print('SET SURFACES camera recheck skipped: %r' % e, flush=True)

# Real TV-news camera moves on top of the cut list (show_shots.tv_moves): pushes, punch-ins, the verdict settling in and
# the sign-off pulling back, keyed after the checks above so they start from each camera's final place.
def _clear(cam, P):
    ob = bpy.data.objects[cam]; T = P + (ob.matrix_world.to_3x3() @ Vector((0, 0, -1))) * 4.0
    return others(P, T, ob.data.lens, cam, cut_frames.get(cam, [])[:3]) == 0
end_t = max(b['start'] + b['length'] for b in beats)
for cam_, mv in SH.tv_moves(merged, beats, heads, fr, end_t, _clear).items():
    print('STAGE moves %s: %s' % (cam_, '; '.join(mv)), flush=True)

# Seated anchors: hands on the counter top (not floating, not through it), body behind the desk; standing anchors:
# feet on the floor and clear of the desk. Checked on the frames the stills and every cut use.
look = sorted({f_ for v in cut_frames.values() for f_ in v[:2]})[:8]
hand_meters = {}
try:
    import stage_hands
    for gid in heads:
        if gid in standing: continue
        rg = rigs[gid][0]; hb = heads[gid]
        ph_ = seated.get(gid, math.atan2(hb.x - C.x, hb.y - C.y))
        hand_meters[gid] = stage_hands.Arms(rg, dict(scene['gc_desk_arc']),
                                            stage_hands.desk_profile(dict(scene['gc_desk_arc']), ph_, bpy.data.objects.get('Desk counter curved')))
except Exception as e: print('STAGE check skin skipped: %r' % e, flush=True)
for gid in heads:
    rows = []
    for f_ in look:
        w, arm = anchor_points(gid, f_); on = on_counter(w)
        if gid in standing:
            rows.append(dict(frame=f_, feet=round(float(w[:, 2].min()), 3), in_desk=int(on.sum())))
            continue
        a_on = w[arm & on]; b_on = w[~arm & on]
        rows.append(dict(frame=f_, hands_gap=round(float(a_on[:, 2].min()) - TOP, 3) if len(a_on) else None,
                         hands_through=int((a_on[:, 2] < TOP - .01).sum()), body_in_desk=int((b_on[:, 2] < TOP - .01).sum())))
        # The numbers above see only the sleeves of an anchor whose body mesh is masked (Fenwick), against the flat top
        # (the counter's back edge is rounded off over its last 8 cm). skin: skin and sleeves of each hand against the
        # desk's own top (ray-cast), the lower of the two hands (stage_hands.py).
        if hand_meters.get(gid) is not None:
            try:
                sk = [stage_hands._summary(hand_meters[gid].low(sd)) for sd in ('L', 'R')]
                g = [x['hand_gap'] for x in sk if x['hand_gap'] is not None]; fa = [x['forearm_gap'] for x in sk if x['forearm_gap'] is not None]
                rows[-1]['skin'] = dict(hand_gap=min(g) if g else None, forearm_gap=min(fa) if fa else None,
                                        through=sum(x['through'] for x in sk))
            except Exception as e: print('STAGE check skin %s skipped: %r' % (gid, e), flush=True)
    checks['anchors'][gid] = rows
    print('STAGE check anchor %s: %s' % (gid, json.dumps(rows)), flush=True)
# The whole show, not only the cut frames: hands through the top for every seated anchor, and anyone passing
# through anyone else (points of two anchors sharing a 2.5 cm cell).
checks['seat_moves'] = seat_moves
checks['guest_hands'] = {g: {k: v for k, v in r.items() if k in ('before', 'after', 'lift', 'planted', 'kept', 'off')}
                         for g, r in (guest_hands or {}).items() if isinstance(r, dict)}
checks['whole_show'] = {}
for gid in heads:
    if gid in standing: continue
    bad = []
    for f_ in fit_frames:
        w, arm = anchor_points(gid, f_); on = on_counter(w) & arm
        n = int((w[on][:, 2] < TOP - .01).sum())
        if n: bad.append([f_, n, round(float(w[on][:, 2].min()) - TOP, 3)])
    checks['whole_show'][gid] = dict(frames_checked=len(fit_frames), hands_through=bad)
    print('STAGE check whole show %s: hands through the top on %d of %d frames %s' % (gid, len(bad), len(fit_frames), bad[:6]), flush=True)
cell = .025; touching = []
ids = sorted(heads)
for f_ in fit_frames[::2]:
    cells = {g: {tuple(c) for c in np.floor(anchor_points(g, f_)[0] / cell).astype(int).tolist()} for g in ids}
    for i, g1 in enumerate(ids):
        for g2 in ids[i + 1:]:
            n = len(cells[g1] & cells[g2])
            if n: touching.append([f_, g1, g2, n])
checks['anchors_touching'] = touching
print('STAGE check anchors passing through each other: %s' % (touching[:10] or 'none'), flush=True)
(a.shots.parent / 'stage-checks.json').write_text(json.dumps(checks, indent=2))
scene.frame_set(1)

# Where each anchor's head sits in each camera (the chart bubble crops the speaker's face).
uv = {}
for c in [o for o in scene.objects if o.type == 'CAMERA']:
    uv[c.name] = {g: [round(v, 4) for v in world_to_camera_view(scene, c, h)[:2]] for g, h in heads.items()}
# Stop before hours of rendering if a shot misses the face it is about.
lost = [f'{g} in {c}' for c in cut_frames if c not in ('STAGE_WIDE', 'ESTABLISH') for g in sorted(SH.must_see(c, subjects(c)))
        if not (0.05 < uv[c][g][0] < 0.95 and 0.2 < uv[c][g][1] < 0.95)]
print('STAGE check faces in frame: %s' % ({c: {g: uv[c][g] for g in sorted(subjects(c))} for c in cut_frames if c not in ('STAGE_WIDE', 'ESTABLISH')}), flush=True)
if lost: raise SystemExit('STAGE ERROR: face out of frame: ' + ', '.join(lost))
a.shots.write_text(json.dumps(dict(stage=True, moves3d=not SH.classic(), cameras=[dict(start=t, camera=c, speaker=s) for t, c, s in merged], head_uv=uv), indent=2))
# Goblin-tech atmosphere (wow_look.py): lantern light, steam, turning gears, weathered skin. WOW_LOOK=0 turns it off.
import os
if os.environ.get('WOW_LOOK', '1') != '0':
    try:
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); import wow_look
        wow_look.apply(); scene.frame_set(1)
    except Exception as e: print('WOW LOOK skipped:', e, flush=True)
# Skin and cloth up close (skin_cloth.py, media/ROADMAP.md item 17): after wow_look's weathered skin, for every anchor.
try:
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); import skin_cloth
    skin_cloth.apply(rigs)
except Exception as e: print('SKIN CLOTH skipped:', e, flush=True)
# Light and detail on the goblins only (anchor_finish.py): a warm edge light and an eye light per goblin, linked to that
# goblin alone, and hair-like brows. GOLDCANDLE_ANCHOR_FINISH=0 turns it off.
try:
    import anchor_finish
    anchor_finish.apply(scene, rigs, heads, {g: bpy.data.objects.get(f'CLOSE_{g}') for g in heads})
except Exception as e: print('ANCHOR FINISH skipped:', e, flush=True)
# Guests' hair, brows, nose and cloth under those lights (team_look.py, media/ROADMAP.md P10). GOLDCANDLE_TEAM_LOOK=0 off.
try:
    import team_look
    team_look.apply(rigs)
except Exception as e: print('TEAM LOOK skipped:', e, flush=True)
# Floor and desk top as real surfaces (set_surfaces.py, media/ROADMAP.md V7): bevelled, dirty flagstones, darker; a varnished,
# grained desk top with soft edge wear. GOLDCANDLE_SET_SURFACES=off keeps the painted floor and desk.
try:
    import set_surfaces
    set_surfaces.apply(scene, log=lambda s_: print('STAGE ' + s_, flush=True))
except Exception as e:
    import traceback; traceback.print_exc(); print('SET SURFACES skipped: %r' % e, flush=True)
# Grix's friendly WoW look (grix_wow_look.py, Kevin's pick Dec 22): ears swung up, warmer skin, calmer ear colour,
# a slight sly squint. GOLDCANDLE_WOW_LOOK=0 turns it off.
try:
    import grix_wow_look
    grix_wow_look.apply(rigs)
except Exception as e: print('GRIX WOW LOOK skipped:', e, flush=True)
# Hand-painted game finish on the goblin skin (goblin_polish.py, Dec 22): runs last, so it also calms the pores that
# wow_look and skin_cloth just added. GOLDCANDLE_GOBLIN_POLISH=0 turns it off.
try:
    import goblin_polish; goblin_polish.painted_skin()
except Exception as e: print('GOBLIN PAINTED skipped:', e, flush=True)
# On Zip's close shots nobody else is in front of the lens (show_shots.clear_singles). After every finish above, so it
# finds all of an anchor's parts.
try:
    print('STAGE off camera on the wall singles:', SH.clear_singles(scene, [(fr(t), c) for t, c, _ in merged], standing,
          {g: r[0] for g, r in rigs.items()}) or 'nobody', flush=True)
except Exception as e: print('STAGE wall singles not cleared: %r' % e, flush=True)
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(a.out.resolve()))
print('STAGE saved', a.out, 'anchors', list(heads), 'cuts', len(merged), flush=True)
