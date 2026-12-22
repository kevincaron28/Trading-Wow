"""Private R&D: per-anchor silhouette for the GoldCandle news team (Kevin, Dec 18: "the news team
looks way too much alike"). Grix's goblin stage (grix_goblin.goblin_shape) gives every anchor the
same head; this adds one more shape key on top so each anchor reads differently at a glance:

* head(): scale the skull (taller, wider, deeper) with a soft blend into the neck.
* ears(): swing each ear about its own root (up like antennae, or drooping) and lengthen it.

Pose (hunch, head size, shoulder width) is set by pose(), a parameterised copy of
grix_goblin.anchor_pose. Grix's own files are not changed. Original shapes, no outside assets.
"""
import bpy, math
import numpy as np
import grix_goblin as G


def _ear_weights(obj):
    w = None
    for n in ("l-ear-shape-pointed", "r-ear-shape-pointed", "l-ear-scale-incr", "r-ear-scale-incr"):
        wn = G._weights(obj, n)
        if wn is not None: w = wn if w is None else np.maximum(w, wn)
    return w


def apply(obj, spec):
    sh = spec.get("shape") or {}
    if not sh: return 0
    p = G.mixed(obj); delta = np.zeros_like(p)
    x, y, z = p.T
    top = z.max(); H = max(np.ptp(z), 1e-6)
    headmask = z > top - .15 * H
    ew = _ear_weights(obj)
    ear = (ew > .04) & headmask if ew is not None else np.zeros(len(p), bool)
    skull = headmask & ~ear & (np.abs(x) < np.percentile(np.abs(x[headmask]), 85))
    c = np.array([0.0, np.median(y[skull]), np.percentile(z[skull], 45)])
    neck = np.percentile(z[headmask], 4)
    hz = top - neck

    # 1. Skull scale (x wide, y deep, z tall), blended to zero at the neck.
    s = np.array(sh.get("head", (1, 1, 1)), float)
    if np.any(np.abs(s - 1) > 1e-3):
        f = np.clip((z - neck) / (.35 * hz), 0, 1); f = f * f * (3 - 2 * f)
        f = np.where(z > neck, f, 0)
        delta += f[:, None] * (p - c) * (s - 1)
        print("ANCHOR SHAPE head", s.tolist(), flush=True)

    # 2. Ears: rotate about the root in the front plane (x, z); + lifts the tip, - droops it.
    ang = math.radians(sh.get("ear_angle", 0)); L = sh.get("ear_length", 1.0)
    back = sh.get("ear_back", 0.0)
    if ear.any() and (ang or abs(L - 1) > 1e-3 or back):
        q = p + delta
        for side in (1, -1):
            sel = ear & (np.sign(x) == side)
            if sel.sum() < 20: continue
            ax = np.abs(x[sel]); x0 = np.percentile(ax, 25); x1 = ax.max()
            t = np.clip((ax - x0) / max(x1 - x0, 1e-6), 0, 1) ** 1.1
            root = np.array([side * x0, np.median(y[sel]), np.percentile(z[sel], 45)])
            r = q[sel] - root
            a = side * ang * t
            ca, sa = np.cos(a), np.sin(a)
            nx = r[:, 0] * ca - r[:, 2] * sa; nz = r[:, 0] * sa + r[:, 2] * ca
            k = 1 + (L - 1) * t
            new = np.stack([nx * k, r[:, 1], nz * k], 1)
            new[:, 1] += back * t * np.abs(new[:, 0])  # sweep the tip back (+y is behind)
            delta[sel] += new - r
            print(f"ANCHOR SHAPE ear side {side}: {int(sel.sum())} verts, angle {sh.get('ear_angle', 0)}, length {L}", flush=True)

    delta = G._smooth(obj.data, delta, 4)
    me = obj.data
    if "gc-anchor-shape" in me.shape_keys.key_blocks:
        obj.shape_key_remove(me.shape_keys.key_blocks["gc-anchor-shape"])
    kb = obj.shape_key_add(name="gc-anchor-shape", from_mix=False)
    base = G._coords(me, me.shape_keys.key_blocks[0].name)
    if not np.isfinite(delta).all(): raise RuntimeError("Nonfinite anchor shape")
    kb.data.foreach_set("co", (base + delta).ravel()); kb.value = 1.0
    bpy.context.view_layer.update()
    moved = int((np.linalg.norm(delta, axis=1) > 1e-5).sum())
    print(f"ANCHOR SHAPE: {moved} vertices moved, max {np.linalg.norm(delta, axis=1).max():.4f} m", flush=True)
    return moved


def pose(rig, spec):
    """grix_goblin.anchor_pose with per-anchor posture: hunch, head size, shoulder width."""
    if rig is None: return []
    ps = dict(spine02=-0.10, spine01=-0.24, neck=-0.34, head_tilt=0.04, head_scale=G.HEAD_SCALE, shoulders=.84)
    ps.update(spec.get("pose") or {})
    done = []
    for bone, k in (("spine02", "spine02"), ("spine01", "spine01")):
        if G._aim(rig, bone, (0, ps[k], 1.0)): done.append(bone)
    fwd = ps.get("arm_fwd", 0.0)  # Dec 22 (Kevin: "Fix Fenwick"): elbows forward, so short arms reach past a pot belly
    for side, s in (("L", 1), ("R", -1)):
        for bone, d in ((f"upperarm01.{side}", (0.18 * s, -0.10 - fwd, -1.0)),
                        (f"lowerarm01.{side}", (0.10 * s, -1.0, -0.12)),
                        (f"wrist.{side}", (-0.20 * s, -1.0, -0.05))):
            if G._aim(rig, bone, d): done.append(bone)
    for bone, d in (("neck01", (0, ps["neck"], 1.0)), ("head", (0, ps["head_tilt"], 1.0))):
        if G._aim(rig, bone, d): done.append(bone)
    hb = rig.pose.bones.get("head")
    if hb: hb.scale = (ps["head_scale"],) * 3
    for side in ("L", "R"):
        cb = rig.pose.bones.get(f"clavicle.{side}")
        if cb: cb.scale = (ps["shoulders"],) * 3
    print("ANCHOR POSE", ps, done, flush=True)
    return done
