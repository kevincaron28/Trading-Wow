"""Grix's polished hand poses and timing (Dec 19: "hand animations are still very sloppy").

Called from grix_motion.py for Grix and, since Dec 21 (media/ROADMAP.md item 11), for Mags and Fenwick at the desk too;
Zip at the screen wall keeps his standing gestures (stand_wall.py). What was wrong in the posted
shows, and what this does about it:
* open palms flew off the sides of the close-up, seen end-on as two blobs: hands stay inside the frame (measured
  through the camera), fingers point out to the side so their shape reads, elbows stay down.
* "rubbing hands" crossed one hand through the other: the hands are pushed apart until their bones keep a finger's
  width between them, then circle slowly.
* every move snapped in and out in a third of a second with both hands in step: slower ease, a small settle, the
  right hand a frame or two behind the left and the fingers behind the hand.
* the coin flip happened behind the sign-off card: the hand came up beside his head (Dec 24: now a fist beside
  his chest, elbow down, as a real thumb flip).
Targets are measured from the rig, as in grix_motion, so a changed body or camera still works.
"""
import bpy
from mathutils import Vector, Quaternion
from bpy_extras.object_utils import world_to_camera_view
import arm_checks as AC

IN, OUT = .5, .6          # seconds to reach a pose and to come home (were .32 and .36)
SETTLE = .16              # after arriving, ease back from a slight overshoot
OVER = 1.06
# Coin flip hand (Dec 24): shares of shoulder width out to his right, arm length forward, desk -> chin height
FLIP_AT = (.70, .50, .60)    # Dec 26 (Kevin's polish pick): at .45 the fist sat half under the ticker in the close-up
FLICK_AT = (.70, .53, .68)
LAG_R, LAG_FINGERS = AC.LAG_R, AC.LAG_FINGERS  # frames


def _is_finger(b):
    return b.startswith(("finger", "metacarpal"))


def _cam(name):
    return next((o for o in bpy.data.objects if o.type == 'CAMERA' and o.name.startswith(name)), None)


def _hand_points(H, s):
    """Bone ends of one hand in armature space (wrist and every finger joint)."""
    bones = H.rig.pose.bones
    pts = [bones[f"wrist.{s}"].head.copy()]
    for i in range(1, 6):
        for j in (1, 2, 3):
            b = bones.get(f"finger{i}-{j}.{s}")
            if b: pts.append(b.tail.copy())
    return pts


def _segments(H, s):
    bones = H.rig.pose.bones
    return [(b.head.copy(), b.tail.copy()) for i in range(1, 6) for j in (1, 2, 3)
            if (b := bones.get(f"finger{i}-{j}.{s}"))] + [(bones[f"wrist.{s}"].head.copy(), bones[f"wrist.{s}"].tail.copy())]


def _gap(H):
    """Smallest distance between the two hands' bones (sampled along each bone)."""
    def sample(s): return [a.lerp(b, k / 4) for a, b in _segments(H, s) for k in range(5)]
    left, right = sample("L"), sample("R")
    return min((p - q).length for p in left for q in right)


def _outside(H, spec, cam, margin):
    """How far the posed hands stick out of the frame's sides, as a fraction of its width."""
    if cam is None: return 0.0
    scene = bpy.context.scene; M = H.rig.matrix_world; worst = 0.0
    for s in spec:
        for p in _hand_points(H, s):
            u = world_to_camera_view(scene, cam, M @ p).x
            worst = max(worst, margin - u, u - (1 - margin))
    return worst


def elbow_rises(H, sides=None):
    """Elbow height over the shoulder per side, for the pose applied now (arm_checks.elbow_rise)."""
    bones = H.rig.pose.bones; out = {}
    for s in (sides or H.shoulder):
        ua, la = bones.get(f"upperarm01.{s}"), bones.get(f"lowerarm01.{s}")
        if ua is not None and la is not None:
            out[s] = round(AC.elbow_rise(tuple(ua.head), tuple(la.head)), 3)
    return out


def _fit(H, name, spec, cam, margin=.05, gap=0.0):
    """Solve a pose, then pull the hands in until they are inside the frame, push them apart until they clear, and
    bring any elbow back below its shoulder (a raised elbow folds the sleeve like a rubber tube; ROADMAP item 30)."""
    for attempt in range(8):
        pose = H.pose(spec)
        H.apply(pose)
        out = _outside(H, spec, cam, margin)
        close = gap and len(spec) == 2 and _gap(H) < gap
        rise = elbow_rises(H, list(spec))
        print("HANDS fit %s #%d: outside %.3f, hand gap %s, elbow rise %s, wrists %s" % (
            name, attempt, out, "%.3f" % _gap(H) if len(spec) == 2 else "-", rise,
            {s: tuple(round(v, 3) for v in H.rig.pose.bones[f"wrist.{s}"].head) for s in spec}), flush=True)
        H.apply(H.rest)
        high = {s: r for s, r in rise.items() if r > AC.ELBOW_MAX}
        if out <= 0 and not close and not high: break
        for s, h in spec.items():
            t = h["target"].copy(); pole = h["pole"]
            if close: t.x += (1 if s == "L" else -1) * .035 * H.sw
            elif out > 0: t.x *= .92; t.y += .01 * H.arm[s]   # in toward the middle, a touch back from the camera
            if s in high:
                p2, t2 = AC.lower_elbow(tuple(pole), tuple(t), high[s], H.arm[s])
                pole, t = Vector(p2), Vector(t2)
            spec[s] = dict(h, target=t, pole=pole)
    return pose


def safe_overshoot(H, rest, pose, w=OVER):
    """overshoot(), unless carrying the pose past itself lifts an elbow over the shoulder: then the pose itself."""
    over = overshoot(rest, pose, w)
    H.apply(over); rise = elbow_rises(H); H.apply(rest)
    return over if AC.elbows_ok(rise) else pose


# How far each resting finger turns toward the middle finger (0 = as built, 1 = along it). Kevin, Dec 22: Mags's big
# hands looked spread out, so his fingers close more.
FAN_CLOSE = {"grix": ((2, .4), (4, .4), (5, .5)),
             "mags": ((2, .65), (4, .65), (5, .75))}


def relaxed_rest(H):
    """Resting hands with the fingers drawn together a little (they were splayed like starfish)."""
    H.apply(H.rest)
    bones = H.rig.pose.bones
    for s in H.shoulder:
        mid = bones.get(f"finger3-1.{s}")
        if not mid: continue
        lead = (mid.tail - mid.head).normalized()
        _, _, normal = H.hand_frame(s)
        who = bpy.context.scene.get("anchor_id") or "grix"
        for i, share in FAN_CLOSE.get(who, FAN_CLOSE["grix"]):
            b = bones.get(f"finger{i}-1.{s}")
            if not b: continue
            d = (b.tail - b.head).normalized()
            flat = lambda v: (v - normal * v.dot(normal)).normalized()   # close the fan only: no curl into the desk
            turn = flat(d).rotation_difference(flat(lead))
            turn = Quaternion().slerp(turn, share)
            pivot = b.head.copy()
            m = turn.to_matrix().to_4x4(); m.translation = pivot - turn.to_matrix() @ pivot
            b.matrix = m @ b.matrix
            bpy.context.view_layer.update()
    desk = _desk()
    if desk is not None:
        try:
            _rest_on_desk(H, desk)
        except Exception as e:   # never stop an episode over the resting pose: keep the old one
            print("HANDS rest on desk skipped:", repr(e), flush=True)
    out = H.capture()
    if hasattr(H, "reset_scale"): H.reset_scale()   # bone scale back (grix_motion.Hands.__init__)
    H.apply(H.rest)
    return out


# ------------------------------------------------------------------ hands resting on the desk
# Kevin, Dec 20: "the hands are also above the desk and not resting on the desk". newsroom_grix.desk_contact lowers
# the whole of Grix until the lowest point of his arms touches the counter, but in his resting pose that point was
# a fingertip: the wrists stood up off the desk and the palms floated a few centimetres over it. The resting pose is
# now measured against the desk itself: palms turned flat to the top, the wrists lowered (arm solved from the
# shoulder) until the heel of the palm or the forearm rests on the counter, then each finger curled or lifted until
# its tip touches the top without going into it. Gestures start from and come back to this pose.
GAP = .003        # metres between skin and the desk top (world units, so it holds at any rig scale)
FINGER_TOUCH = .008  # a fingertip higher than this over the top is curled down to it
SKIN = .004       # the shown skin (after its smoothing modifiers) sits about this much under what _arm_low measures
                  # (Dec 22 motion desk check: 12 frames 4-8 mm in the desk once the hands rested flatter)
PALM_TILT_MAX = .32  # most the fingers may point down toward the desk (slope of the hand), so the palm can rest too
                    # (was .45: Dec 22 stills, the wrist looked broken with the fingers hanging down)


def _desk():
    """World top and footprint of the newsroom counter Grix is seated at, or None."""
    o = bpy.data.objects.get("Desk counter")
    if o is None or o.type != "MESH":
        return None
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return dict(top=max(v.z for v in bb), x0=min(v.x for v in bb), x1=max(v.x for v in bb),
                y0=min(v.y for v in bb), y1=max(v.y for v in bb))


_KIND = {}


def _kinds(o, s):
    """Per-vertex part of one side's arm on mesh o: 'heel' (wrist), 'palm' (metacarpals), 'forearm', 'f1'..'f5'."""
    key = (o.name, s)
    if key in _KIND:
        return _KIND[key]
    sfx = "." + s
    names = {}
    for g in o.vertex_groups:
        n = g.name
        if not n.endswith(sfx): continue
        if n.startswith("wrist"): names[g.index] = "heel"
        elif n.startswith("metacarpal"): names[g.index] = "palm"
        elif n.startswith("lowerarm"): names[g.index] = "forearm"
        elif n.startswith("finger") and len(n) > 6 and n[6].isdigit(): names[g.index] = "f" + n[6]
    out = []
    for v in o.data.vertices:   # weights summed per part: the palm heel is shared by the wrist and metacarpal bones
        tot = {}
        for g in v.groups:
            k = names.get(g.group)
            if k: tot[k] = tot.get(k, 0.0) + g.weight
        best = max(tot, key=tot.get) if tot else None
        out.append(best if best and tot[best] > .5 else None)
    _KIND[key] = out
    return out


def _arm_low(H, s, desk):
    """Lowest world height over the counter of this side's palm, forearm (sleeve included) and each finger."""
    import numpy as np
    rig = H.rig
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and not o.hide_render and
              (o.parent == rig or any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers))]
    off = []
    for o in meshes:   # measure the skinned surface only (masks and subdivision change the vertex count)
        for m in o.modifiers:
            if m.type != "ARMATURE" and m.show_viewport: m.show_viewport = False; off.append(m)
    bpy.context.view_layer.update()
    low = {}
    try:
        dg = bpy.context.evaluated_depsgraph_get()
        for o in meshes:
            kinds = _kinds(o, s)
            if not any(kinds): continue
            ev = o.evaluated_get(dg); me = ev.to_mesh()
            try:
                n = len(me.vertices)
                if n != len(kinds): continue
                co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
                M = np.array(ev.matrix_world); w = co @ M[:3, :3].T + M[:3, 3]
                over = (w[:, 0] > desk["x0"]) & (w[:, 0] < desk["x1"]) & (w[:, 1] > desk["y0"]) & (w[:, 1] < desk["y1"])
                k = np.array([x or "" for x in kinds])
                for name in set(kinds) - {None}:
                    sel = over & (k == name)
                    if sel.any(): low[name] = min(low.get(name, 9e9), float(w[sel, 2].min()))
            finally:
                ev.to_mesh_clear()
    finally:
        for m in off: m.show_viewport = True
        bpy.context.view_layer.update()
    return low


def _rest_on_desk(H, desk):
    bones = H.rig.pose.bones
    sc = H.rig.matrix_world.to_scale().z
    top = desk["top"]
    for s in H.shoulder:
        if not bones.get(f"lowerarm01.{s}"): continue
        before = _arm_low(H, s, desk)
        along, _, _ = H.hand_frame(s)
        heading = Vector((along.x, along.y, 0))
        heading = heading.normalized() if heading.length > 1e-4 else Vector((0, -1, 0))
        slope = .10
        flat = lambda: (heading + Vector((0, 0, -slope))).normalized()   # knuckles a touch under the wrist joint
        H.orient_hand(s, flat(), Vector((0, 0, -1)))              # palm faces the desk

        def settle():
            """Lower the wrist (arm solved from the shoulder) until the lowest of heel, palm and forearm is on the top."""
            for _ in range(5):
                low = _arm_low(H, s, desk)
                parts = [low[k] for k in ("heel", "palm", "forearm") if k in low]
                if not parts: return
                drop = min(parts) - (top + GAP + SKIN)
                if abs(drop) < .0015: return
                w = bones[f"wrist.{s}"].head.copy(); e = bones[f"lowerarm01.{s}"].head.copy()
                pole = e - (H.shoulder[s] + w) / 2           # keep the elbow where it is, out and back
                H.solve_arm(s, w - Vector((0, 0, drop / sc)), pole)
                H.orient_hand(s, flat(), Vector((0, 0, -1)))
        settle()
        # The sleeve cuff is thick: with the forearm resting on the top the palm can still float, so the hand bends
        # down at the wrist (as a resting hand does) until the palm under the knuckles rests on the top as well.
        for _ in range(8):
            low = _arm_low(H, s, desk)
            if "palm" not in low or low["palm"] - top <= GAP + .002 or slope >= PALM_TILT_MAX: break
            slope = min(PALM_TILT_MAX, slope + .06); H.orient_hand(s, flat(), Vector((0, 0, -1)))
        settle()
        added = {i: 0.0 for i in range(1, 6)}
        for _ in range(8):
            low = _arm_low(H, s, desk); moved = False
            for i in range(1, 6):
                z = low.get(f"f{i}")
                if z is None: continue
                gap = z - top
                if gap < GAP * .5 and added[i] > AC.FINGER_LIFT_MIN: c = -.03   # in the desk: lift the finger, a little only
                elif gap > FINGER_TOUCH and i > 1 and added[i] < .3: c = .04   # floating: let it rest on the top
                else: continue
                added[i] += c
                H.curl(s, [c if j == i else 0 for j in range(2, 6)], c if i == 1 else 0)
                moved = True
            if not moved: break
        # Fingers still in the desk after their small lift (Dec 22: bending them further up read as broken fingers):
        # first point the hand less down (flatter), with the palm resting again; only then raise the whole hand.
        def finger_low():
            lw = _arm_low(H, s, desk); fz = [lw[f"f{i}"] for i in range(2, 6) if f"f{i}" in lw]
            return min(fz) if fz else None
        flat_steps = 0
        while slope > 0 and (finger_low() or 9) - top < GAP * .5 and flat_steps < 6:
            slope = max(0.0, slope - .05); flat_steps += 1
            H.orient_hand(s, flat(), Vector((0, 0, -1))); settle()
        low = _arm_low(H, s, desk)
        fz = [low[f"f{i}"] for i in range(2, 6) if f"f{i}" in low]
        if fz and min(fz) - top < GAP * .5:
            lift = top + GAP - min(fz)
            w = bones[f"wrist.{s}"].head.copy(); e = bones[f"lowerarm01.{s}"].head.copy()
            H.solve_arm(s, w + Vector((0, 0, lift / sc)), e - (H.shoulder[s] + w) / 2)
            H.orient_hand(s, flat(), Vector((0, 0, -1)))
            print("HANDS rest on desk %s: hand raised %.4f m so the fingers clear the top without bending up" % (s, lift), flush=True)
        low = _arm_low(H, s, desk)
        print("HANDS rest on desk %s: desk top %.3f, gaps before %s, after %s, finger curl added %s" % (
            s, top, {k: round(v - top, 4) for k, v in sorted(before.items())},
            {k: round(v - top, 4) for k, v in sorted(low.items())}, {k: round(v, 2) for k, v in added.items() if v}), "hand slope %.2f" % slope, flush=True)


def library(H):
    A = sum(H.arm.values()) / max(1, len(H.arm)); sw = H.sw
    desk = sum(H.rest_wrist[s].z for s in H.rest_wrist) / max(1, len(H.rest_wrist))
    rise = H.chin.z - desk; mid = H.chest
    close, three = _cam('CAM_02'), _cam('CAM_03')
    H.rest = relaxed_rest(H)
    lib = {"rest": H.rest}
    side = lambda s: 1 if s == "L" else -1

    def both(x, y, z, pole, along, normal, curl, thumb):
        return {s: dict(target=Vector((side(s) * x * sw, mid.y - y * A, desk + z * rise)),
                        pole=Vector((side(s) * pole[0], pole[1], pole[2])),
                        along=Vector((side(s) * along[0], along[1], along[2])),
                        normal=Vector((side(s) * normal[0], normal[1], normal[2])),
                        curl=curl, thumb=thumb) for s in H.shoulder}

    # "here's the market": palms up beside the lower chest, fingers out to the sides, little finger curled most
    lib["open"] = _fit(H, "open", both(.46, .38, .34, (.8, .15, -1), (.38, -.9, .2), (-.3, -.05, 1),
                                       (.10, .20, .32, .46), 0.0), close, margin=.02)
    lib["shrug"] = _fit(H, "shrug", both(.56, .34, .46, (1, .15, -.8), (.55, -.78, .3), (-.4, -.1, 1),
                                         (.08, .18, .30, .44), 0.0), close, margin=.02)
    # "profits": palms facing each other under the chin, fingers forward and up, never through each other
    finger = (H.rig.pose.bones["finger3-1.L"].head - H.rig.pose.bones["wrist.L"].head).length
    for key, roll in (("rubA", 1), ("rubB", -1)):
        spec = both(.16, .46, .42, (1, .45, -1), (-.16, -.72, .66), (-1, 0, .05), (.22, .28, .36, .46), .25)
        for s, h in spec.items():
            slide = h["along"].normalized() * (roll * side(s) * .035 * A)   # one hand forward as the other goes back
            spec[s] = dict(h, target=h["target"] + slide)
        lib[key] = _fit(H, key, spec, close, gap=.34 * finger)
    if "L" in H.shoulder:
        S = H.shoulder["L"]
        lib["point"] = _fit(H, "point", {"L": dict(target=Vector((S.x + .02 * sw, S.y - .37 * A, H.chin.z - .05 * A)),
                                                   pole=Vector((.6, .4, -1)), along=Vector((.5, -.3, .95)),
                                                   normal=Vector((-.25, -1, .1)), curl=(0, 1.0, 1.1, 1.15), thumb=.6)}, close)
    if "R" in H.shoulder:
        # The coin flip as people do it (Dec 24, Kevin: "reseaech real movements ... i dtill have a feeling the
        # rotations are the erong way"): a loose fist, thumb up and tucked under the index finger with the coin on the
        # thumbnail, the elbow down by the ribs and the fist beside the chest (in the close-up), the wrist about straight; the
        # thumb snaps up and the hand lifts a little. Before, the elbow rose out to the side, the hand came up beside
        # the jaw palm-up, and to turn the palm up from there the forearm was twisted about 175 degrees, past where a
        # forearm can turn (and the wrist was tipped back 48 degrees). Palm facing in = the forearm's thumb-up middle.
        fist = (1.55, 1.5, 1.3, 1.2)     # a closed fist: knuckles 80-90, middle joints 95-100, end joints 65 degrees
        for key, (x, y, z), along, thumb in (("flip", FLIP_AT, (.12, -1, .3), .9), ("flick", FLICK_AT, (.1, -1, .45), 0.0)):
            lib[key] = _fit(H, key, {"R": dict(target=Vector((-x * sw, mid.y - y * A, desk + z * rise)),
                                               pole=Vector((-.25, .7, -1)), along=Vector(along), normal=Vector((1, 0, .12)),
                                               curl=fist, thumb=thumb)}, three or close)
    for s in H.shoulder:
        tap = H.pose({s: dict(curl=(*AC.TAP_CURL, 0, 0), thumb=0)})
        lib["tap" + s] = {b: (q if b.endswith("." + s) else H.rest[b]) for b, q in tap.items()}
    return lib


def key(rig, pose, frame, bones=None, lag=True):
    """Key a pose with the right hand a beat behind the left and the fingers behind their hand."""
    for b, q in pose.items():
        if bones and b not in bones: continue
        pb = rig.pose.bones[b]
        late = (LAG_R if b.endswith(".R") else 0) + (LAG_FINGERS if _is_finger(b) else 0) if lag else 0
        pb.rotation_quaternion = same_sign(rig, b, frame + late, q)
        pb.keyframe_insert("rotation_quaternion", frame=frame + late)


TURN_BONES = ("lowerarm02", "wrist")


def overshoot(rest, pose, w=OVER):
    """The pose carried a little past itself, for the settle."""
    out = {}
    for b, q in pose.items():
        if b.startswith(TURN_BONES):   # Dec 24: carrying the forearm's turn past itself took palms-up 10 degrees past
            out[b] = q; continue       # where a forearm turns (joint check, GitHub test); the arm settles, the hand doesn't
        delta = rest[b].inverted() @ q
        if delta.w < 0: delta.negate()
        axis, angle = delta.to_axis_angle()
        out[b] = rest[b] @ Quaternion(axis, angle * w) if angle > 1e-5 else q
    return out


# ------------------------------------------------------------------ keys that never flip
# Kevin, Dec 20: "his arms have a weird bend with animations". q and -q are the same rotation, but Blender blends a
# quaternion key number by number, so two neighbouring keys with opposite signs swing the bone the long way round
# (through a folded, twisted arm) between them. Every key takes the sign closest to the bone's curve just before it.
_LAST, _CURVES = {}, {}


def _curves(rig):
    ad = rig.animation_data
    if not ad or not ad.action: return {}
    try:
        fcs = ad.action.fcurves
    except AttributeError:   # layered actions (Blender 4.4+) without the legacy proxy
        try:
            from bpy_extras import anim_utils
            fcs = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot).fcurves
        except Exception:
            return {}
    key = (rig.name, ad.action.name)
    n = len(fcs)
    if key not in _CURVES or _CURVES[key][0] != n:
        _CURVES[key] = (n, {(fc.data_path, fc.array_index): fc for fc in fcs})
    return _CURVES[key][1]


def same_sign(rig, bone, frame, q):
    """q, or -q when that is closer to the bone's keyed rotation just before `frame`."""
    q = Quaternion(q)
    path = f'pose.bones["{bone}"].rotation_quaternion'
    ref = None
    try:
        m = _curves(rig); fcs = [m.get((path, i)) for i in range(4)]
        if all(fc is not None and len(fc.keyframe_points) for fc in fcs):
            ref = Quaternion([fc.evaluate(frame - 1) for fc in fcs])
    except Exception:
        ref = None
    if ref is None: ref = _LAST.get((rig.name, bone))
    if ref is not None and q.dot(ref) < 0: q.negate()
    _LAST[(rig.name, bone)] = q
    return q
