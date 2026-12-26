"""Joint check for the anchors' arm and hand animation (Kevin, Dec 24: "the coin flip animation has grix arms bend in
the wrong way, make sure animations dont revers hand or arm bends in un natural ways").

After every gesture, habit, emote and resting-hand pass has keyed the arms (show_stage.py, perform_grix.py), this walks
the episode's frames and measures each anchor's joints the way a body bends:

* elbow  folds about one axis only, fixed in the upper arm: never backward round that axis, never more than
         ELBOW_OFF_MAX degrees sideways out of its plane, never past ELBOW_FLEX_MAX (arm_checks.elbow_bend).
* wrist  bends at most WRIST_MAX_DEG from the forearm (arm_checks.limit_bend sets that when poses are solved; the
         blend between two keys may pass a few degrees over, so WRIST_SLACK).
* finger joints never fold backward (toward the back of the hand) more than FINGER_BACK_MAX degrees.
* forearm turns no further than palm-up or palm-down (Dec 24, Kevin: "i dtill have a feeling the rotations are the
         erong way": the old coin flip turned it about 175 degrees, palm facing out, and the fist pound 160), and the
         wrist tips no further toward the thumb or the little finger than a wrist goes (arm_checks ranges). A pose can
         sit inside every bend limit and still be turned the wrong way round; these two catch that.

It prints one JOINTS line per anchor with the worst frame of each kind and keeps the result on the scene
(scene["gc_joints"]), so the render log and the test render's report show it. A frame over a limit is reported, not
fixed here, and never stops a show; GOLDCANDLE_JOINT_STRICT=1 (test renders) turns a failed check into an error.
judge() and finger_bend() are pure Python for the tests; sweep() needs bpy.
"""
import json, math, os
import arm_checks as AC

STEP = 2                  # frames between checks
WRIST_SLACK = 8.0         # degrees a blend between two keys may pass WRIST_MAX_DEG
TURN_SLACK = 10.0         # the same for the forearm's turn
TILT_SLACK = 5.0          # and the wrist's side tilt
FINGER_BACK_MAX = 30.0    # a knuckle may lift back a little (a flat hand on a desk); more reads as broken
FINGERS = (2, 3, 4, 5)


class JointError(Exception):
    """A failed check under GOLDCANDLE_JOINT_STRICT=1."""


def strict(env=None):
    env = os.environ if env is None else env
    return str(env.get("GOLDCANDLE_JOINT_STRICT", "0")).strip().lower() in ("1", "on", "true", "yes")


def finger_bend(prev, cur, axis):
    """Signed fold in degrees from bone direction prev to cur about the hand's knuckle axis, positive toward the palm.
    axis = along x palm for that hand (fingers' direction crossed with the way the palm faces): a fixed axis, so a
    finger already curled toward the palm still measures right. Negative is a finger joint bending backward."""
    def dot(a, b): return sum(x * y for x, y in zip(a, b))
    def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    kn = math.sqrt(dot(axis, axis))
    if kn < 1e-9:
        return 0.0
    k = tuple(x / kn for x in axis)
    return math.degrees(math.atan2(dot(cross(prev, cur), k), dot(prev, cur)))


def judge(samples):
    """samples: dicts with frame, side, fold, off, backward, wrist and finger (most backward finger fold, degrees).
    Returns a summary with the worst frame of each kind and the frames over a limit."""
    bad = []
    worst = dict(off=(0.0, None), fold=(0.0, None), wrist=(0.0, None), finger=(0.0, None), turn=(0.0, None),
                 tilt=(0.0, None))
    backward = 0
    for s in samples:
        why = []
        if s.get("backward"):
            backward += 1; why.append("elbow backward")
        if s["off"] > AC.ELBOW_OFF_MAX: why.append("elbow sideways %.0f" % s["off"])
        if s["fold"] > AC.ELBOW_FLEX_MAX: why.append("elbow fold %.0f" % s["fold"])
        if s["wrist"] > AC.WRIST_MAX_DEG + WRIST_SLACK: why.append("wrist %.0f" % s["wrist"])
        if s.get("finger", 0.0) < -FINGER_BACK_MAX: why.append("finger back %.0f" % -s["finger"])
        t = s.get("turn")
        if t is not None and (t > AC.SUPINATION_MAX + TURN_SLACK or t < -AC.PRONATION_MAX - TURN_SLACK):
            why.append("forearm turned %.0f" % t)
        u = s.get("ulnar", 0.0)
        if u > AC.ULNAR_MAX + TILT_SLACK or u < -AC.RADIAL_MAX - TILT_SLACK: why.append("wrist tipped %.0f" % u)
        for k in ("off", "fold", "wrist"):
            if s[k] > worst[k][0]: worst[k] = (s[k], s["frame"])
        if -s.get("finger", 0.0) > worst["finger"][0]: worst["finger"] = (-s.get("finger", 0.0), s["frame"])
        if t is not None and abs(t) > abs(worst["turn"][0]): worst["turn"] = (t, s["frame"])
        if abs(u) > abs(worst["tilt"][0]): worst["tilt"] = (u, s["frame"])
        if why: bad.append((s["frame"], s["side"], ", ".join(why)))
    return dict(checked=len(samples), ok=not bad, bad=bad[:40], bad_count=len(bad), backward=backward,
                worst={k: (round(v, 1), f) for k, (v, f) in worst.items()})


def _measure(rig, sides, palm_sign):
    pb = rig.pose.bones; out = []
    for s in sides:
        S, E, W = pb[f"upperarm01.{s}"].head, pb[f"lowerarm01.{s}"].head, pb[f"wrist.{s}"].head
        hinge = pb[f"lowerarm01.{s}"].matrix.to_3x3().col[0]
        fold, off, back = AC.elbow_bend(tuple(S), tuple(E), tuple(W), tuple(hinge))
        mid = pb.get(f"finger3-1.{s}")
        along = ((mid.head if mid else pb[f"wrist.{s}"].tail) - W).normalized()
        f = (W - E).normalized()
        wrist = math.degrees(math.acos(max(-1.0, min(1.0, f.dot(along)))))
        i2, i5 = pb.get(f"finger2-1.{s}"), pb.get(f"finger5-1.{s}")
        finger = 0.0
        if i2 and i5:
            palm = along.cross((i5.head - i2.head).normalized()).normalized() * palm_sign.get(s, 1.0)
            knuckle = along.cross(palm)
            for i in FINGERS:
                prev = None
                for j in (1, 2, 3):
                    b = pb.get(f"finger{i}-{j}.{s}")
                    if b is None: break
                    d = (b.tail - b.head).normalized()
                    if prev is not None:   # middle and end joints: the knuckle itself may lift back a little
                        finger = min(finger, finger_bend(tuple(prev), tuple(d), tuple(knuckle)))
                    prev = d
        turn, ulnar = None, 0.0
        if i2 and i5:
            medial = (-1.0 if s == "L" else 1.0, 0.0, 0.0)       # armature +x is the anchor's left
            turn = AC.forearm_turn(tuple(E - S), tuple(W - E), tuple(palm), medial)
            ulnar = AC.wrist_angles(tuple(W - E), tuple(along), tuple(palm), palm_sign.get(s, 1.0))[1]
        out.append(dict(side=s, fold=fold, off=off, backward=back, wrist=wrist, finger=finger, turn=turn, ulnar=ulnar))
    return out


def sweep(scene, rigs, step=STEP, tag="JOINTS"):
    """rigs: {anchor id: armature}. Walks the frames, prints and returns {id: summary}."""
    import bpy
    res = {}
    keep = scene.frame_current
    for gid, rig in rigs.items():
        if rig is None or getattr(rig, "type", "") != "ARMATURE": continue
        pb = rig.pose.bones
        sides = [s for s in ("L", "R") if all(pb.get(f"{n}.{s}") for n in ("upperarm01", "lowerarm01", "wrist"))]
        if not sides: continue
        scene.frame_set(scene.frame_start); bpy.context.view_layer.update()
        palm_sign = {}
        for s in sides:   # at the first frame the hands rest on the desk: that side of the hand is the palm
            W = pb[f"wrist.{s}"].head; mid = pb.get(f"finger3-1.{s}"); i2, i5 = pb.get(f"finger2-1.{s}"), pb.get(f"finger5-1.{s}")
            if mid and i2 and i5:
                n = (mid.head - W).normalized().cross((i5.head - i2.head).normalized())
                palm_sign[s] = -1.0 if n.z > 0 else 1.0
        samples = []
        for fr in range(scene.frame_start, scene.frame_end + 1, step):
            scene.frame_set(fr)
            for m in _measure(rig, sides, palm_sign):
                m["frame"] = fr; samples.append(m)
        res[gid] = judge(samples)
        r = res[gid]
        print("%s %s: %s, %d checks, worst elbow sideways %s, fold %s, wrist %s, finger back %s, forearm turn %s, wrist "
              "tip %s, backward elbows %d%s" % (
            tag, gid, "ok" if r["ok"] else "%d over a limit" % r["bad_count"], r["checked"], r["worst"]["off"],
            r["worst"]["fold"], r["worst"]["wrist"], r["worst"]["finger"], r["worst"]["turn"], r["worst"]["tilt"], r["backward"],
            "" if r["ok"] else "; first: %s" % r["bad"][:6]), flush=True)
    scene.frame_set(keep)
    try: scene["gc_joints"] = json.dumps(res)[:60000]
    except Exception: pass
    if strict() and any(not r["ok"] for r in res.values()):
        raise JointError("%s: an anchor's arm bends past a natural limit (GOLDCANDLE_JOINT_STRICT=1)" % tag)
    return res


# ---- Fix pass (Dec 26, Kevin's polish pick: Mags's elbow swung 13 degrees sideways and his forearm turned 95 degrees in
# raid prep, Zip's forearm 106 in the price alert; Grix's own gestures were already inside every limit).
# Runs before sweep(), on every anchor, and only touches frames over a limit. Two corrections, each keyed at that frame:
# * elbow out of its plane: the forearm spins about its own length (lowerarm01) until its hinge lies in the plane the arm
#   bends in, and the twist bone (lowerarm02) spins back by the same amount, so the hand ends where it was;
# * forearm turned past palm-up or palm-down: the twist bone turns back to just inside the range (the hand turns with it).
FIX_OFF_TO = AC.ELBOW_OFF_MAX - 4.0            # where an elbow swung sideways ends up, in degrees
FIX_TURN_IN = 2.0                              # degrees inside the turn range a fixed forearm ends
FIX_TURN_MAX = 30.0                            # a forearm further past than this is a wrong pose, left to the report


def _signed(a, b, axis):
    """Signed angle from a to b about axis (all unit-ish mathutils vectors), radians."""
    return math.atan2(a.cross(b).dot(axis), a.dot(b))


def _key(pb, fr):
    path = "rotation_quaternion" if pb.rotation_mode == "QUATERNION" else "rotation_euler"
    pb.keyframe_insert(path, frame=fr)


def _spin(pb, angle):
    from mathutils import Matrix
    pb.matrix_basis = pb.matrix_basis @ Matrix.Rotation(angle, 4, "Y")


def fix(scene, rigs, step=1, tag="JOINT FIX"):
    """Brings each anchor's elbows back into their plane and forearm turns back inside the range at the frames over a
    limit (see above). Returns {id: number of corrections}. Never raises: a rig it can't read is left as it was."""
    import bpy
    out = {}
    keep = scene.frame_current
    for gid, rig in rigs.items():
        try:
            if rig is None or getattr(rig, "type", "") != "ARMATURE": continue
            pb = rig.pose.bones
            sides = [s for s in ("L", "R") if all(pb.get(f"{n}.{s}") for n in ("upperarm01", "lowerarm01", "lowerarm02", "wrist"))]
            if not sides: continue
            scene.frame_set(scene.frame_start); bpy.context.view_layer.update()
            palm_sign = {}
            for s in sides:
                W = pb[f"wrist.{s}"].head; mid = pb.get(f"finger3-1.{s}"); i2, i5 = pb.get(f"finger2-1.{s}"), pb.get(f"finger5-1.{s}")
                if mid and i2 and i5:
                    n = (mid.head - W).normalized().cross((i5.head - i2.head).normalized())
                    palm_sign[s] = -1.0 if n.z > 0 else 1.0
            n_fix = 0
            for fr in range(scene.frame_start, scene.frame_end + 1, step):
                scene.frame_set(fr)
                for m in _measure(rig, sides, palm_sign):
                    s = m["side"]; lo1, lo2 = pb[f"lowerarm01.{s}"], pb[f"lowerarm02.{s}"]
                    if m["off"] > AC.ELBOW_OFF_MAX and not m["backward"]:
                        S, E, W = pb[f"upperarm01.{s}"].head, lo1.head, pb[f"wrist.{s}"].head
                        c = (E - S).normalized().cross((W - E).normalized()).normalized()
                        mx = lo1.matrix.to_3x3(); X, Y = mx.col[0].normalized(), mx.col[1].normalized()
                        tgt = c if X.dot(c) >= 0 else -c
                        full = _signed(X - Y * X.dot(Y), tgt - Y * tgt.dot(Y), Y)
                        ang = full * (1.0 - FIX_OFF_TO / max(m["off"], 1e-6))
                        _spin(lo1, ang); bpy.context.view_layer.update(); _spin(lo2, -ang)
                        _key(lo1, fr); _key(lo2, fr); n_fix += 1
                        bpy.context.view_layer.update()
                    t = m.get("turn")
                    if t is not None and (AC.SUPINATION_MAX + TURN_SLACK < t <= AC.SUPINATION_MAX + FIX_TURN_MAX
                                          or -AC.PRONATION_MAX - FIX_TURN_MAX <= t < -AC.PRONATION_MAX - TURN_SLACK):
                        goal = AC.SUPINATION_MAX - FIX_TURN_IN if t > 0 else -AC.PRONATION_MAX + FIX_TURN_IN
                        for _ in range(3):   # the measured turn follows the spin closely, not exactly: a few passes
                            ex = math.radians(t - goal); best = None
                            for sign in (1.0, -1.0):
                                base = lo2.matrix_basis.copy(); _spin(lo2, -sign * ex); bpy.context.view_layer.update()
                                t2 = next((q.get("turn") for q in _measure(rig, [s], palm_sign)), None)
                                if t2 is not None and (best is None or abs(t2 - goal) < best[0]): best = (abs(t2 - goal), sign, t2)
                                lo2.matrix_basis = base; bpy.context.view_layer.update()
                            if not best: break
                            _spin(lo2, -best[1] * ex); bpy.context.view_layer.update(); t = best[2]
                            if abs(t - goal) < 3.0: break
                        _key(lo2, fr); n_fix += 1
            out[gid] = n_fix
        except Exception as e:   # never lose a show over the fix pass
            print("%s %s skipped: %r" % (tag, gid, e), flush=True)
    scene.frame_set(keep)
    print("%s: %s" % (tag, out), flush=True)
    return out
