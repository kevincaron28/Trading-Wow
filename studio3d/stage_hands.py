"""Guests' resting hands on the curved desk (media/ROADMAP.md item A5, Dec 22 2026).

The Dec 22 show (run 50947102331) had Fenwick's resting hands 10 to 13 cm over the curved desk on most checked frames.
Each guest's rest pose comes from his own build desk (hand_polish._rest_on_desk), where Fenwick sits so far back that
his hands never reach over the counter: the forearm stays level at elbow height and the hand hangs off it in the air.
show_stage.fit_seat then turns him onto the arc and lifts or lowers the whole goblin, but it cannot push him further
in (his belly is at the back edge already), so the hands stay where his build left them.

This pass runs in show_stage.py right after the seats are fitted, before the habits and emotes, and changes the hands
only (never the seat, the desk, the cameras or the lights):
1. a new rest pose per arm, measured against the curved desk itself (a ray-cast profile of its top across the arc, so
   the bevel at the back edge counts): the wrist reaches in over the counter, the arm solved from the shoulder with the
   elbow kept out and back; the palm turns flat to the top; the wrist lowers until the heel of the palm, the palm or
   the forearm (sleeve included) rests on the top; the hand bends down at the wrist (no more than hand_polish allows)
   until the palm rests too; then each finger curls down to the top or lifts out of it;
2. the show's arm keys move to it: every key is carried by the same change in proportion to how close that arm is to
   its old rest there (rest_weight). Resting keys and finger taps land on the new rest; gestures, which are far from
   rest, keep their keys exactly, and the wind-ups between get part of the change, so nothing pops.
The habits and emotes after it take frame 1 as the rest, so they start from and come home to the new pose.

Grix is left alone: he sits on the counter he was built at (desk_contact), and his hands were measured on it.
An arm whose hand already rests on the top (heel or palm within REST_OK) keeps its pose.
GOLDCANDLE_GUEST_HANDS=0 turns it off. Render cost: none (keys only).
The math (desk profile, weights, reach, quaternion steps) is plain Python, tested in studio3d/test_stage_hands.py.
"""
import math, os

GAP = .003            # metres between skin and the desk top (as hand_polish.GAP)
REST_OK = .015        # a resting heel or palm this close over the top is already resting: the arm is left alone
INSET = .13           # how far in from the back edge the heel of the palm should come to rest (metres, world)
REACH = .92           # most of the arm's full length the shoulder-to-wrist distance may use (keeps the elbow bent)
FINGER_TOUCH = .008   # a fingertip higher than this over the top is curled down to it
LIFT_MAX = .2         # most a finger is lifted (straightened back) out of the top; the hand rises instead
LIFT_CAP = .04        # most the whole resting hand is raised so it clears the top on every resting frame
PALM_TILT_MAX = .45   # most the hand may slope down from the wrist (as hand_polish.PALM_TILT_MAX)
NEAR, FAR = math.radians(2.0), math.radians(20.0)   # arm this close to its old rest: full change; this far: none
SIDES = ("L", "R")
CHAIN = ("upperarm01", "upperarm02", "lowerarm01", "lowerarm02", "wrist")


def on():
    return os.environ.get("GOLDCANDLE_GUEST_HANDS", "1") != "0"


# ------------------------------------------------------------------ plain math (tested without Blender)
def top_at(profile, r):
    """Desk top height at distance r from the arc's centre, from a profile [(r, z), ...] sorted by r (None where a
    sample missed the desk). None outside the desk or where the ray found nothing."""
    if not profile or r < profile[0][0] or r > profile[-1][0]: return None
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        if r0 <= r <= r1:
            if z0 is None or z1 is None: return z0 if z1 is None else z1
            if r1 - r0 < 1e-9: return max(z0, z1)
            k = (r - r0) / (r1 - r0)
            return z0 + (z1 - z0) * k
    return profile[-1][1]


def rest_weight(angle, near=NEAR, far=FAR):
    """How much of the new rest a key gets: 1 when its arm is within `near` (radians) of the old rest, 0 from `far` on,
    a smooth step between (so wind-ups ease from the new rest into the gesture)."""
    if angle <= near: return 1.0
    if angle >= far: return 0.0
    t = (angle - near) / (far - near)
    return 1.0 - t * t * (3 - 2 * t)


def quat_angle(q, p):
    """Angle (radians) between two rotations given as (w, x, y, z); q and -q are the same rotation."""
    d = abs(sum(a * b for a, b in zip(q, p)))
    return 2 * math.acos(min(1.0, d))


def quat_mul(a, b):
    aw, ax, ay, az = a; bw, bx, by, bz = b
    return (aw * bw - ax * bx - ay * by - az * bz, aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw)


def quat_inv(q):
    w, x, y, z = q; n = w * w + x * x + y * y + z * z
    return (w / n, -x / n, -y / n, -z / n)


def quat_pow(q, t):
    """The rotation q carried a fraction t of the way from no rotation (slerp from identity), shortest way round."""
    w, x, y, z = q
    if w < 0: w, x, y, z = -w, -x, -y, -z
    w = min(1.0, w); half = math.acos(w); s = math.sin(half)
    if s < 1e-9: return (1.0, 0.0, 0.0, 0.0)
    h2 = half * t; k = math.sin(h2) / s
    return (math.cos(h2), x * k, y * k, z * k)


def carry(q, old_rest, new_rest, weight):
    """A key q moved by a share `weight` of the change from old_rest to new_rest (local rotations, (w, x, y, z)):
    q @ (old^-1 @ new)^weight. The result keeps q's sign, so the curve never swings the long way round."""
    if old_rest is None or new_rest is None or weight <= 0: return tuple(q)
    if sum(a * b for a, b in zip(old_rest, new_rest)) < 0: new_rest = tuple(-v for v in new_rest)
    d = quat_pow(quat_mul(quat_inv(old_rest), new_rest), min(1.0, weight))
    out = quat_mul(q, d)
    if sum(a * b for a, b in zip(out, q)) < 0: out = tuple(-v for v in out)
    return out


def reach_in(wrist, shoulder, centre, heel_r, goal_r, arm_len, reach=REACH):
    """How far (metres, along the floor toward the arc's centre) the wrist moves in so the heel of the palm comes to
    goal_r, limited so the shoulder-to-wrist distance stays within `reach` of the arm's length. Points are (x, y, z)."""
    want = max(0.0, heel_r - goal_r)
    if want <= 0: return 0.0
    dx, dy = centre[0] - wrist[0], centre[1] - wrist[1]; n = math.hypot(dx, dy) or 1.0; dx, dy = dx / n, dy / n
    lo, hi = 0.0, want
    for _ in range(30):     # the longest step that keeps the arm bent
        mid = (lo + hi) / 2
        p = (wrist[0] + dx * mid, wrist[1] + dy * mid, wrist[2])
        if math.dist(p, shoulder) <= reach * arm_len: lo = mid
        else: hi = mid
    return lo


# ------------------------------------------------------------------ Blender
def desk_profile(arc, ph, counter=None, step=.005):
    """[(r, z)] across the desk top at seat angle ph: rays straight down onto the curved counter, from just inside its
    front edge to just past its back edge. Without the mesh, the flat top from show_stage's arc."""
    rf, rb, top, cx, cy = arc["rf"], arc["rb"], arc["top"], arc["cx"], arc["cy"]
    rs = [rf + .01 + i * step for i in range(int((rb - rf + .02) / step) + 1)]
    if counter is None: return [(r, top if r <= rb else None) for r in rs]
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(counter, dg)    # object space
    Mi = counter.matrix_world.inverted(); M = counter.matrix_world
    out = []
    for r in rs:
        o = Mi @ Vector((cx + r * math.sin(ph), cy + r * math.cos(ph), top + .5))
        d = (Mi.to_3x3() @ Vector((0, 0, -1))).normalized()
        hit = bvh.ray_cast(o, d, 2.0)
        out.append((r, (M @ hit[0]).z if hit[0] is not None else None))
    while out and out[-1][1] is None: out.pop()
    return out


class Arms:
    """One seated goblin's arm surface (skin and sleeves), measured against the curved desk per side and part."""

    def __init__(self, rig, arc, profile):
        import bpy
        self.rig, self.arc, self.profile = rig, arc, profile
        self.meshes = [o for o in bpy.data.objects if o.type == "MESH" and not o.hide_render and
                       any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers)]
        import hand_polish as HP
        self.kinds = {(o.name, s): HP._kinds(o, s) for o in self.meshes for s in SIDES}

    def low(self, s):
        """{part: (lowest gap over the desk top, points below the top, median r)} for side s; parts as
        hand_polish._kinds: heel, palm, forearm, f1..f5. Gaps in metres (world), over the counter only."""
        import bpy, numpy as np
        off = []
        for o in self.meshes:   # the skinned surface only (masks and subdivision change the vertex count)
            for m in o.modifiers:
                if m.type != "ARMATURE" and m.show_viewport: m.show_viewport = False; off.append(m)
        bpy.context.view_layer.update()
        cx, cy = self.arc["cx"], self.arc["cy"]
        rs = np.array([p[0] for p in self.profile]); zs = np.array([np.nan if p[1] is None else p[1] for p in self.profile])
        acc = {}
        try:
            dg = bpy.context.evaluated_depsgraph_get()
            for o in self.meshes:
                kinds = self.kinds[(o.name, s)]
                if not any(kinds): continue
                ev = o.evaluated_get(dg); me = ev.to_mesh()
                try:
                    n = len(me.vertices)
                    if n != len(kinds): continue
                    co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
                    Mw = np.array(ev.matrix_world); w = co @ Mw[:3, :3].T + Mw[:3, 3]
                    r = np.hypot(w[:, 0] - cx, w[:, 1] - cy)
                    surf = np.interp(r, rs, zs, left=np.nan, right=np.nan)
                    k = np.array([x or "" for x in kinds])
                    for name in set(kinds) - {None}:
                        sel = k == name
                        if not sel.any(): continue
                        on = sel & ~np.isnan(surf)
                        g = (w[on, 2] - surf[on]) if on.any() else np.zeros(0)
                        a = acc.setdefault(name, [9e9, 0, []])
                        if len(g): a[0] = min(a[0], float(g.min())); a[1] += int((g < -.005).sum())
                        a[2].append(r[sel])
                finally:
                    ev.to_mesh_clear()
        finally:
            for m in off: m.show_viewport = True
            bpy.context.view_layer.update()
        return {k: (None if v[0] > 1e8 else v[0], v[1], float(np.median(np.concatenate(v[2])))) for k, v in acc.items()}


def _summary(low):
    hand = [v[0] for k, v in low.items() if k != "forearm" and v[0] is not None]
    return dict(hand_gap=round(min(hand), 3) if hand else None,
                forearm_gap=round(low["forearm"][0], 3) if low.get("forearm") and low["forearm"][0] is not None else None,
                through=sum(v[1] for v in low.values()),
                heel_r=round(low["heel"][2], 3) if "heel" in low else None)


def fit_side(H, arms, s, centre, gap=GAP, force=False):
    """New resting pose of side s on the curved desk (left applied on the rig): the lowest resting part `gap` over the
    top. Returns a report."""
    from mathutils import Vector
    rig = H.rig; bones = rig.pose.bones; M = rig.matrix_world; Mi = M.inverted(); sc = M.to_scale().z
    top = arms.arc["top"]; rb = arms.arc["rb"]
    before = arms.low(s); rep = dict(before=_summary(before))
    rest_parts = [before[k][0] for k in ("heel", "palm") if before.get(k) and before[k][0] is not None]
    if not force and rest_parts and min(rest_parts) < REST_OK and before["heel"][2] < rb - .01:
        rep["kept"] = "already resting"; return rep
    C3 = Vector((centre[0], centre[1], 0))

    def inward(p):
        d = Vector((C3.x - p.x, C3.y - p.y, 0)); return d.normalized() if d.length > 1e-6 else Vector((0, -1, 0))

    # 1. reach in over the counter, wrist at its own height, elbow kept out and back
    W = M @ bones[f"wrist.{s}"].head; S = M @ H.shoulder[s]
    arm_len = H.arm[s] * sc
    heel_r = before["heel"][2] if "heel" in before else math.hypot(W.x - centre[0], W.y - centre[1])
    step = reach_in(tuple(W), tuple(S), centre, heel_r, rb - INSET, arm_len)
    w_arm = bones[f"wrist.{s}"].head.copy(); e_arm = bones[f"lowerarm01.{s}"].head.copy()
    pole = e_arm - (H.shoulder[s] + w_arm) / 2
    if step > .002:
        H.solve_arm(s, Mi @ (W + inward(W) * step), pole)
    rep["reach_in"] = round(step, 3)
    # palm flat to the top, fingers pointing in toward the desk centre, knuckles a touch under the wrist
    slope = [.10]

    def flat():
        d = Mi.to_3x3() @ inward(M @ bones[f"wrist.{s}"].head); d.z = 0
        d = d.normalized() if d.length > 1e-6 else Vector((0, -1, 0))
        return (d + Vector((0, 0, -slope[0]))).normalized()
    down = (Mi.to_3x3() @ Vector((0, 0, -1))).normalized()
    H.orient_hand(s, flat(), down)

    def settle():
        """Lower (or raise) the wrist until the lowest of heel, palm and forearm over the counter is on the top."""
        for _ in range(6):
            low = arms.low(s)
            parts = [low[k][0] for k in ("heel", "palm", "forearm") if low.get(k) and low[k][0] is not None]
            if not parts: return
            drop = min(parts) - gap
            if abs(drop) < .0015: return
            w = bones[f"wrist.{s}"].head.copy(); e = bones[f"lowerarm01.{s}"].head.copy()
            H.solve_arm(s, w - Vector((0, 0, drop / sc)), e - (H.shoulder[s] + w) / 2)
            H.orient_hand(s, flat(), down)
    settle()
    # 2. a resting hand bends down at the wrist until the palm under the knuckles rests on the top as well
    for _ in range(8):
        low = arms.low(s)
        if not low.get("palm") or low["palm"][0] is None or low["palm"][0] <= gap + .002 or slope[0] >= PALM_TILT_MAX: break
        slope[0] = min(PALM_TILT_MAX, slope[0] + .06); H.orient_hand(s, flat(), down)
    settle()
    # 3. each finger down to the top, or out of it
    added = {i: 0.0 for i in range(1, 6)}
    for _ in range(10):
        low = arms.low(s); moved = False
        for i in range(1, 6):
            v = low.get(f"f{i}")
            if not v or v[0] is None: continue
            g = v[0]
            if g < gap - GAP * .5 and added[i] > -LIFT_MAX: c = -.04
            elif g > gap + FINGER_TOUCH - GAP and i > 1 and added[i] < .4: c = .04
            else: continue
            added[i] += c; H.curl(s, [c if j == i else 0 for j in range(2, 6)], c if i == 1 else 0); moved = True
        if not moved: break
    # a finger that cannot lift any further out of the top: the whole hand rises instead
    low = arms.low(s); f_low = [low[f"f{i}"][0] for i in range(1, 6) if low.get(f"f{i}") and low[f"f{i}"][0] is not None]
    if f_low and min(f_low) < gap - .001:
        w = bones[f"wrist.{s}"].head.copy(); e = bones[f"lowerarm01.{s}"].head.copy()
        H.solve_arm(s, w + Vector((0, 0, (gap - min(f_low)) / sc)), e - (H.shoulder[s] + w) / 2)
        H.orient_hand(s, flat(), down); low = arms.low(s)
    rep.update(after=_summary(low), slope=round(slope[0], 2), curl={k: round(v, 2) for k, v in added.items() if v})
    return rep


def resting(rig, bones, rest, frames, near=NEAR):
    """{side: [frames where that arm is at its rest pose]} from the keyed curves (chain bones within `near`)."""
    curves = _fcurves(rig); out = {}
    path = lambda b: f'pose.bones["{b}"].rotation_quaternion'
    for s in SIDES:
        chain = [b for b in bones if b.endswith("." + s) and b.split(".")[0] in CHAIN and b in rest]
        fc = [(b, [curves.get((path(b), i)) for i in range(4)]) for b in chain]
        fc = [(b, c) for b, c in fc if all(x is not None for x in c)]
        if not fc: continue
        out[s] = [f for f in frames if max(quat_angle(tuple(x.evaluate(f) for x in c), tuple(rest[b])) for b, c in fc) <= near]
    return out


def sweep(scene, arms, at_rest):
    """Lowest gap of any resting part (hand, fingers, forearm) per side on each of its resting frames:
    {side: [(frame, gap), ...]}."""
    out = {s: [] for s in at_rest}
    for f in sorted({f for fs in at_rest.values() for f in fs}):
        scene.frame_set(f)
        for s, fs in at_rest.items():
            if f not in fs: continue
            lo = [v[0] for v in arms.low(s).values() if v[0] is not None]
            if lo: out[s].append((f, min(lo)))
    scene.frame_set(1)
    return out


def runs(flags):
    """[(first, last)] index runs where flags is true (plain Python)."""
    out, start = [], None
    for i, f in enumerate(flags):
        if f and start is None: start = i
        if not f and start is not None: out.append((start, i - 1)); start = None
    if start is not None: out.append((start, len(flags) - 1))
    return out


def plant_frames(first, last, step=3):
    """Frames to key in one resting stretch: both ends and every `step` frames between."""
    fs = list(range(first, last + 1, step))
    if fs[-1] != last: fs.append(last)
    return fs


PLANT = ("upperarm01", "lowerarm01", "lowerarm02", "wrist")


def plant_plan(scene, rig, bones_, rest, sides, step=3):
    """{frame: [sides]} to hold on the desk: both ends of every resting stretch of each arm (keyed curves within NEAR of
    rest), every `step` frames between, and every key the arm already has inside it."""
    curves = _fcurves(rig); path = lambda b: f'pose.bones["{b}"].rotation_quaternion'
    end = scene.frame_end; todo = {}
    for s in sides:
        chain = [b for b in bones_ if b.endswith("." + s) and b.split(".")[0] in CHAIN and b in rest]
        fc = [(b, [curves.get((path(b), i)) for i in range(4)]) for b in chain]
        fc = [(b, c) for b, c in fc if all(x is not None for x in c)]
        flags = [max(quat_angle(tuple(x.evaluate(f) for x in c), tuple(rest[b])) for b, c in fc) <= NEAR
                 for f in range(1, end + 1)] if fc else []
        # the arm's own keys inside a stretch (finger taps key the whole arm at rest) are held too, or the arm would
        # flick back to the unheld rest on them
        own = sorted({round(k.co[0]) for _, c in fc for k in c[0].keyframe_points})
        for a, b in runs(flags):
            fs = set(plant_frames(a + 1, b + 1, step)) | {f for f in own if a + 1 <= f <= b + 1}
            for f in fs: todo.setdefault(f, []).append(s)
    return todo


def plant(scene, rig, H, todo, ref):
    """Resting hands stay on the desk while the body breathes and sways: on each frame of todo (plant_plan), the wrist
    is held at its resting height (world) and the hand at its resting turn, ref[side] = (z, along, palm normal) from
    frame 1, the arm solved from the shoulder where it is on that frame, and the arm keyed. Fingers keep their keys.
    Returns {side: frames keyed}."""
    import hand_polish as HP
    from mathutils import Vector
    done = {s: 0 for s in ref}
    bones = rig.pose.bones; M = rig.matrix_world; sc = M.to_scale().z
    for f in sorted(todo):
        scene.frame_set(f)
        for s in todo[f]:
            names = [f"{n}.{s}" for n in PLANT if bones.get(f"{n}.{s}")]
            keep = {n: (bones[n].location.copy(), bones[n].scale.copy()) for n in names}
            H.shoulder[s] = bones[f"upperarm01.{s}"].head.copy()       # where the shoulder is on this frame
            z, a0, n0 = ref[s]
            w = bones[f"wrist.{s}"].head.copy(); e = bones[f"lowerarm01.{s}"].head.copy()
            H.solve_arm(s, w + Vector((0, 0, (z - (M @ w).z) / sc)), e - (H.shoulder[s] + w) / 2)
            H.orient_hand(s, a0, n0)
            for n in names:
                bones[n].location, bones[n].scale = keep[n]
                bones[n].rotation_quaternion = HP.same_sign(rig, n, f, bones[n].rotation_quaternion.copy())
                bones[n].keyframe_insert("rotation_quaternion", frame=f)
            done[s] += 1
    scene.frame_set(1)
    return done


def lift_needed(gaps, gap=GAP, cap=LIFT_CAP):
    """How far a resting hand must rise so its lowest part clears the top on every resting frame (plain numbers)."""
    lows = [g for _, g in gaps]
    if not lows: return 0.0
    return max(0.0, min(cap, gap - min(lows)))


def stats(gaps):
    lows = sorted(g for _, g in gaps)
    if not lows: return None
    return dict(frames=len(lows), median=round(lows[len(lows) // 2], 3), lowest=round(lows[0], 3), highest=round(lows[-1], 3))


def _fcurves(rig):
    import hand_polish as HP
    return HP._curves(rig)


def rebase_keys(rig, bones, old, new, lag=4):
    """Carry every arm key on the rig from the old rest toward the new one, by how close that arm is to its old rest at
    that moment (rest_weight of the largest chain-bone angle, looked at over the last `lag` frames so the lagging right
    hand and fingers follow their arm). Returns {side: (keys moved fully, partly, left)}."""
    curves = _fcurves(rig); rep = {}
    path = lambda b: f'pose.bones["{b}"].rotation_quaternion'
    for s in SIDES:
        side = [b for b in bones if b.endswith("." + s) and b in old and b in new]
        chain = [b for b in side if b.split(".")[0] in CHAIN]
        fc = {b: [curves.get((path(b), i)) for i in range(4)] for b in side}
        fc = {b: c for b, c in fc.items() if all(x is not None for x in c)}
        if not fc or not chain: continue
        cache = {}

        def angle(f):
            if f not in cache:
                a = 0.0
                for b in chain:
                    if b not in fc: continue
                    q = tuple(c.evaluate(f) for c in fc[b])
                    a = max(a, quat_angle(q, tuple(old[b])))
                cache[f] = a
            return cache[f]
        plan = []
        for b, cs in fc.items():
            n = len(cs[0].keyframe_points)
            if any(len(c.keyframe_points) != n for c in cs): continue
            for k in range(n):
                f = cs[0].keyframe_points[k].co[0]
                w = max(rest_weight(angle(f - d)) for d in range(0, lag + 1))
                if w <= 0: continue
                q = tuple(c.keyframe_points[k].co[1] for c in cs)
                plan.append((b, k, w, carry(q, tuple(old[b]), tuple(new[b]), w)))
        full = part = 0
        for b, k, w, q in plan:     # every weight from the untouched curves first, then write
            for i, c in enumerate(fc[b]):
                kp = c.keyframe_points[k]; d = q[i] - kp.co[1]
                kp.co[1] = q[i]; kp.handle_left[1] += d; kp.handle_right[1] += d
            if w >= .999: full += 1
            else: part += 1
        for cs in fc.values():
            for c in cs: c.update()
        total = sum(len(cs[0].keyframe_points) for cs in fc.values())
        rep[s] = (full, part, total - full - part)
    return rep


def apply(scene, rigs, seated, arc, counter=None, skip=("grix",), step=12):
    """In show_stage.py after the habits and emotes: each seated guest's resting hands onto the curved desk top, on every
    frame where the arm rests (breathing, the chest layers and idle life included). rigs: {id: (rig, face)}; seated:
    {id: seat angle on the arc}; arc: show_stage's gc_desk_arc; counter: the curved counter mesh (ray-cast top)."""
    if not on():
        print("STAGE guest hands: off (GOLDCANDLE_GUEST_HANDS=0)", flush=True); return dict(off=True)
    import grix_motion as GM
    out = {}
    frames = list(range(1, scene.frame_end + 1, step))
    for gid, ph in seated.items():
        if gid in skip: continue
        rig = rigs.get(gid, (None,))[0]
        if rig is None or rig.type != "ARMATURE": continue
        try:
            scene.frame_set(1)
            profile = desk_profile(arc, ph, counter)
            H = GM.Hands(rig); old = dict(H.rest)
            arms = Arms(rig, arc, profile)
            sides = [s for s in H.shoulder if rig.pose.bones.get(f"lowerarm01.{s}") is not None]
            before = sweep(scene, arms, resting(rig, H.bones, old, frames))
            reps = {}
            for s in sides: reps[s] = fit_side(H, arms, s, (arc["cx"], arc["cy"]))
            new = H.capture(); H.reset_scale(); H.apply(old)
            if not any("kept" not in r for r in reps.values()):
                out[gid] = dict(sides=reps, kept=True); print("STAGE guest hands %s: kept %s" % (gid, reps), flush=True); continue
            keys = rebase_keys(rig, H.bones, old, new)
            # breathing and the chest layers move a resting hand: hold it on the desk on every resting frame
            scene.frame_set(1); bones = rig.pose.bones; M = rig.matrix_world
            moved = [s for s in sides if "kept" not in reps[s]]
            ref = {}
            for s in moved:
                a0, _, n0 = H.hand_frame(s); ref[s] = ((M @ bones[f"wrist.{s}"].head).z, a0.copy(), n0.copy())
            todo = plant_plan(scene, rig, H.bones, new, moved)
            planted = plant(scene, rig, H, todo, ref)
            at = {s: sorted(f for f, v in todo.items() if s in v)[::4] for s in moved}   # every 4th held frame (12 frames apart)
            after = sweep(scene, arms, at)
            lift = {s: lift_needed(after.get(s, [])) for s in moved}
            if any(v > .002 for v in lift.values()):   # still dipping somewhere: raise that hand by the deepest dip
                ref = {s: (ref[s][0] + lift[s], ref[s][1], ref[s][2]) for s in moved if lift[s] > .002}
                plant(scene, rig, H, {f: [s for s in v if s in ref] for f, v in todo.items()}, ref); after = sweep(scene, arms, at)
            H.shoulder = {s: rig.pose.bones[f"upperarm01.{s}"].head.copy() for s in H.shoulder}
            out[gid] = dict(sides=reps, keys=keys, planted=planted, lift={s: round(v, 3) for s, v in lift.items()},
                            before={s: stats(v) for s, v in before.items()}, after={s: stats(v) for s, v in after.items()})
            print("STAGE guest hands %s: resting frames before %s, after %s, lift %s, keys %s, planted %s" % (
                gid, out[gid]["before"], out[gid]["after"], out[gid]["lift"], keys, planted), flush=True)
            print("STAGE guest hands %s poses: %s" % (gid, reps), flush=True)
        except Exception as e:   # never lose a show over the resting hands
            import traceback; traceback.print_exc(); print("STAGE guest hands %s skipped: %r" % (gid, e), flush=True)
    scene.frame_set(1)
    return out
