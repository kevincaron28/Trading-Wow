"""Grix's polished hand poses and timing (Dec 19: "hand animations are still very sloppy").

Called from grix_motion.py for Grix only; the news team keeps its own gestures. What was wrong in the posted
shows, and what this does about it:
* open palms flew off the sides of the close-up, seen end-on as two blobs: hands stay inside the frame (measured
  through the camera), fingers point out to the side so their shape reads, elbows stay down.
* "rubbing hands" crossed one hand through the other: the hands are pushed apart until their bones keep a finger's
  width between them, then circle slowly.
* every move snapped in and out in a third of a second with both hands in step: slower ease, a small settle, the
  right hand a frame or two behind the left and the fingers behind the hand.
* the coin flip happened behind the sign-off card: the hand now comes up beside his head.
Targets are measured from the rig, as in grix_motion, so a changed body or camera still works.
"""
import bpy
from mathutils import Vector, Quaternion
from bpy_extras.object_utils import world_to_camera_view

IN, OUT = .5, .6          # seconds to reach a pose and to come home (were .32 and .36)
SETTLE = .16              # after arriving, ease back from a slight overshoot
OVER = 1.06
LAG_R, LAG_FINGERS = 2, 2  # frames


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


def _fit(H, name, spec, cam, margin=.05, gap=0.0):
    """Solve a pose, then pull the hands in until they are inside the frame and push them apart until they clear."""
    for attempt in range(8):
        pose = H.pose(spec)
        H.apply(pose)
        out = _outside(H, spec, cam, margin)
        close = gap and len(spec) == 2 and _gap(H) < gap
        print("HANDS fit %s #%d: outside %.3f, hand gap %s, wrists %s" % (
            name, attempt, out, "%.3f" % _gap(H) if len(spec) == 2 else "-",
            {s: tuple(round(v, 3) for v in H.rig.pose.bones[f"wrist.{s}"].head) for s in spec}), flush=True)
        H.apply(H.rest)
        if out <= 0 and not close: break
        for s, h in spec.items():
            t = h["target"].copy()
            if close: t.x += (1 if s == "L" else -1) * .035 * H.sw
            elif out > 0: t.x *= .92; t.y += .01 * H.arm[s]   # in toward the middle, a touch back from the camera
            spec[s] = dict(h, target=t)
    return pose


def relaxed_rest(H):
    """Resting hands with the fingers drawn together a little (they were splayed like starfish)."""
    H.apply(H.rest)
    bones = H.rig.pose.bones
    for s in H.shoulder:
        mid = bones.get(f"finger3-1.{s}")
        if not mid: continue
        lead = (mid.tail - mid.head).normalized()
        _, _, normal = H.hand_frame(s)
        for i, share in ((2, .4), (4, .4), (5, .5)):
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
    out = H.capture()
    H.apply(H.rest)
    return out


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
        for key, z, along, normal, curl in (("flip", .74, (.3, -.8, .1), (0, 0, 1), (.28, .34, .42, .5)),
                                            ("flick", .86, (.25, -.6, .6), (0, .35, 1), (.12, .18, .26, .34))):
            lib[key] = _fit(H, key, {"R": dict(target=Vector((-.72 * sw, mid.y - .34 * A, desk + z * rise)),
                                               pole=Vector((-.5, .5, -1)), along=Vector(along), normal=Vector(normal),
                                               curl=curl, thumb=.25)}, three or close)
    for s in H.shoulder:
        tap = H.pose({s: dict(curl=(-.22, -.14, 0, 0), thumb=0)})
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


def overshoot(rest, pose, w=OVER):
    """The pose carried a little past itself, for the settle."""
    out = {}
    for b, q in pose.items():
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
