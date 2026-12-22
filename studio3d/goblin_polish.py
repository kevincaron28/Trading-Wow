"""WoW-style goblin polish for every GoldCandle anchor (Claude, Dec 22; Kevin: "we need to make the news broadcast
visually like in game wow goblins"). A first pass on top of the existing build, not a new model: the MPFB base, its
face keys, rig, wardrobe and materials stay as they are. Original shapes only, no game assets.

What a game goblin has that ours lacked, and what this file does about it:

* ears(): broad leaf-shaped blades, a little longer and flatter out to the side (ours were narrow cones pointing up).
  Each ear's cross-section is widened most at mid-length (root and tip stay put), the blade is stretched outward
  and tilted a few degrees toward the horizontal. One extra shape key, `gc-goblin-polish`, built before the rig so
  MPFB fits hair, glasses and earrings to it. grix_ears.py still measures the ears at the stage, so ear acting works.
* teeth(): pointed teeth. Each tooth island of the MakeHuman teeth is tapered toward its biting tip (upper teeth
  point down, lower teeth up), so the grin reads as a goblin's. All teeth shape keys get the same change.
* hands(): bigger hands (game goblins have huge hands). The wrist scale is raised from the build's value, except Grix:
  at the desk, 1.28 or more sinks his resting palms 4-11 mm into the counter (motion_stills desk check), so he keeps 1.22.
* legs(): standing anchors (Zip at the wall) get short goblin legs and big feet: the thigh bone is scaled down
  (the whole leg follows) and the foot scaled back up. stand_wall.py grounds him by his lowest vertex as before.
  Seated anchors keep their legs, so desk and seat fitting are untouched.
* body_stills(): optional quick front and side stills of the bare built model (GOBLIN_BODY_STILLS=<dir>), for
  look checks only. The show never sets it.

GOLDCANDLE_GOBLIN_POLISH=0 turns all of it off (the build is then exactly as before).
"""
import math
import os
import numpy as np

ON = os.environ.get("GOLDCANDLE_GOBLIN_POLISH", "1") != "0"

# Per anchor. legs/feet only for anchors that stand on camera.
SPEC = {
    "grix":    dict(ear_broad=1.32, ear_long=1.08, ear_tilt=-7.0, teeth=.75,  # hands stay at grix_look's 1.22: 1.28 and 1.34 sank the resting palms 4-11 mm into the desk (motion desk check)
                    nose=1.10, brow=1.0, eye_shrink=.30, head=1.05),
    "zip":     dict(ear_broad=1.30, ear_long=1.08, ear_tilt=-10.0, teeth=.75, hands=1.50, legs=.72, feet=1.28,
                    nose=1.10, brow=.8, eye_shrink=.25, head=1.06),
    "mags":    dict(ear_broad=1.28, ear_long=1.06, ear_tilt=-5.0, teeth=.75, hands=1.32,  # Dec 22 (Kevin): his 1.50 hands looked too big
                    nose=1.08, brow=1.0, eye_shrink=.25),
    "fenwick": dict(ear_broad=1.25, ear_long=1.05, ear_tilt=-4.0, teeth=.60, hands=1.40, nose=1.0, brow=.6, eye_shrink=.15),
}


def log(*a):
    print("GOBLIN POLISH", *a, flush=True)


def spec_for(anchor):
    return dict(SPEC.get(anchor) or SPEC["grix"])


# ------------------------------------------------------------------ pure numpy (tested in test_goblin_polish.py)
def _smoothstep(t):
    t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)


def ear_delta(p, ear, side, broad=1.3, long=1.08, tilt_deg=-7.0, bins=14):
    """Offsets for one ear (vertices p[ear] on the side where sign(x) == side).
    t runs 0 at the root (30th percentile of |x|) to 1 at the tip. The blade's height (z) and a little of its
    depth (y) around its own centre line grow by `broad` at mid-length, nothing at root and tip; the blade is
    stretched outward by `long`, then turned about the root in the x-z plane (negative tilt lowers the tip)."""
    d = np.zeros_like(p)
    sel = ear & (np.sign(p[:, 0]) == side)
    if sel.sum() < 20: return d, 0
    q = p[sel]; ax = np.abs(q[:, 0])
    x0 = np.percentile(ax, 30); x1 = ax.max()
    t = np.clip((ax - x0) / max(x1 - x0, 1e-6), 0, 1)
    # centre line: median y, z per bin of t, interpolated
    edges = np.linspace(0, 1, bins + 1); mids, cy, cz = [], [], []
    for i in range(bins):
        m = (t >= edges[i]) & (t <= edges[i + 1])
        if m.sum() >= 3:
            mids.append(.5 * (edges[i] + edges[i + 1])); cy.append(np.median(q[m, 1])); cz.append(np.median(q[m, 2]))
    if len(mids) < 3: return d, 0
    ly = np.interp(t, mids, cy); lz = np.interp(t, mids, cz)
    bump = np.sin(math.pi * np.clip(t, 0, 1) ** .85)  # 0 at root and tip, 1 near 45% along
    b = 1 + (broad - 1) * bump
    new = q.copy()
    new[:, 2] = lz + (q[:, 2] - lz) * b
    new[:, 1] = ly + (q[:, 1] - ly) * (1 + .30 * (b - 1))
    # stretch outward (keeps the root), most at the tip
    grow = (long - 1) * _smoothstep(t)
    new[:, 0] = q[:, 0] + side * grow * (ax - x0).clip(0)
    # tilt about the root, more toward the tip
    root = np.array([side * x0, np.median(q[t < .15, 1]) if (t < .15).sum() else q[:, 1].mean(),
                     np.median(q[t < .15, 2]) if (t < .15).sum() else q[:, 2].mean()])
    a = side * math.radians(tilt_deg) * _smoothstep(t)
    r = new - root
    ca, sa = np.cos(a), np.sin(a)
    nx = r[:, 0] * ca - r[:, 2] * sa; nz = r[:, 0] * sa + r[:, 2] * ca
    new[:, 0] = root[0] + nx; new[:, 2] = root[2] + nz
    d[sel] = new - q
    return d, int(sel.sum())


def islands(n, edges):
    """Connected vertex islands (union-find over edges). Returns a label per vertex."""
    parent = np.arange(n)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    for a, b in edges:
        ra, rb = find(int(a)), find(int(b))
        if ra != rb: parent[ra] = rb
    return np.array([find(i) for i in range(n)])


def teeth_delta(co, labels, amount=.55):
    """Taper each tooth island toward its biting tip. Upper teeth (island centre above the teeth's middle) point
    down, lower teeth up. Vertices in the outer 45% toward the tip move toward the island's centre line in x and y
    by up to `amount`. Islands that are too big (a gum or a whole arch) are left alone."""
    d = np.zeros_like(co)
    ids, counts = np.unique(labels, return_counts=True)
    zmid = np.median(co[:, 2]); span = max(np.ptp(co[:, 0]), 1e-6)
    done = 0
    for i, c in zip(ids, counts):
        m = labels == i
        if c < 6: continue
        q = co[m]
        if np.ptp(q[:, 0]) > .22 * span: continue  # not one tooth
        upper = q[:, 2].mean() > zmid
        h = q[:, 2]; lo, hi = h.min(), h.max()
        if hi - lo < 1e-7: continue
        s = (hi - h) / (hi - lo) if upper else (h - lo) / (hi - lo)  # 0 at the root, 1 at the tip
        w = _smoothstep((s - .55) / .45) * amount
        cx, cy = np.median(q[:, 0]), np.median(q[:, 1])
        dd = np.zeros_like(q)
        dd[:, 0] = (cx - q[:, 0]) * w; dd[:, 1] = (cy - q[:, 1]) * w * .5
        d[m] = dd; done += 1
    return d, done


# ------------------------------------------------------------------ Blender steps
def ears(obj, spec):
    if not ON: return 0
    import bpy
    import grix_goblin as G
    me = obj.data
    p = G.mixed(obj)
    z = p[:, 2]; top = z.max(); H = max(np.ptp(z), 1e-6)
    head = z > top - .15 * H
    w = None
    for n in ("l-ear-shape-pointed", "r-ear-shape-pointed", "l-ear-scale-incr", "r-ear-scale-incr"):
        wn = G._weights(obj, n)
        if wn is not None: w = wn if w is None else np.maximum(w, wn)
    if w is None: log("ears: no ear targets, skipped"); return 0
    ear = (w > .04) & head
    delta = np.zeros_like(p); total = 0
    for side in (1, -1):
        d, n = ear_delta(p, ear, side, spec.get("ear_broad", 1.3), spec.get("ear_long", 1.08), spec.get("ear_tilt", -7.0))
        delta += d; total += n
    delta += brow_and_eyes(obj, p, head, spec)
    delta = G._smooth(me, delta, 3)
    if not np.isfinite(delta).all(): log("ears: nonfinite, skipped"); return 0
    if "gc-goblin-polish" in me.shape_keys.key_blocks:
        obj.shape_key_remove(me.shape_keys.key_blocks["gc-goblin-polish"])
    kb = obj.shape_key_add(name="gc-goblin-polish", from_mix=False)
    base = G._coords(me, me.shape_keys.key_blocks[0].name)
    kb.data.foreach_set("co", (base + delta).ravel()); kb.value = 1.0
    bpy.context.view_layer.update()
    log(f"ears: {total} ear vertices, broad {spec.get('ear_broad')}, long {spec.get('ear_long')}, tilt {spec.get('ear_tilt')}, max move {np.linalg.norm(delta, axis=1).max():.4f} m")
    return total


def brow_and_eyes(obj, p, head, spec):
    """Pass 2: a heavier brow ridge that comes forward and a little down over each eye, and slightly smaller eyes,
    for the sly, beady look of a game goblin. The lids are protected (the brow fades to zero inside the eye rim), so
    blinks and the face driver work as before; the eye size goes through MPFB's own eye target, as goblin_shape does,
    so the eyeballs are refitted to the new lids."""
    import grix_goblin as G
    delta = np.zeros_like(p)
    b = spec.get("brow", 0.0); shrink = spec.get("eye_shrink", 0.0)
    if not b and not shrink: return delta
    x, y, z = p.T
    H = max(np.ptp(z), 1e-6); unit = float(np.clip(H / 1.75, .80, 1.20))
    keys = obj.data.shape_keys.key_blocks
    if shrink:
        for name in ("l-eye-scale-incr", "r-eye-scale-incr"):
            if name in keys:
                k = keys[name]
                delta -= shrink * (G._coords(obj.data, name) - G._coords(obj.data, k.relative_key.name))
    lip = G._weights(obj, "mouth-scale-horiz-incr")
    protect = np.ones(len(p)) if lip is None else 1 - np.clip(lip / .22, 0, 1)
    n = 0
    for side in ("l", "r"):
        e = G._landmark(obj, side + "-eye-scale-incr", p, head)
        if e is None: continue
        ex, ey, ez = e
        front = np.clip((ey + .014 * unit - y) / (.026 * unit), 0, 1) * head
        ridge = np.exp(-((x - ex) / (.040 * unit)) ** 2 - ((z - (ez + .025 * unit)) / (.011 * unit)) ** 2) * front * protect
        rim = 1 - np.exp(-((x - ex) / (.021 * unit)) ** 2 - ((z - ez) / (.012 * unit)) ** 2)
        ridge *= rim
        delta[:, 1] -= unit * .0070 * b * ridge
        delta[:, 2] -= unit * .0022 * b * ridge
        n += int((ridge > .2).sum())
    log(f"brow {b} over {n} vertices, eyes {-shrink:+.2f} of the eye target")
    return delta


def ear_clean(base):
    """Pass 2, Kevin's 'ear spot': the hair-dark scalp paint (grix_scalp, grix_look._hair_fit) reached 3 cm past the
    skull at the upper ear root, so it painted a dark blotch on the front of each ear. Keep the paint off the ear
    blade's front and outer faces beyond a few millimetres from the skull; the back of the root (under the hair) keeps it."""
    if not ON: return 0
    me = base.data; sc = me.attributes.get("grix_scalp")
    if sc is None: log("ear clean: no scalp paint, skipped"); return 0
    import grix_look as L
    hd = L.Head(base)
    x, y, z = hd.p.T; ax = np.abs(x); u = hd.unit
    zb = np.floor(z / .005).astype(int); band = {}
    m = hd.head & (hd.ear_w < .02)
    for zi, xi in zip(zb[m], ax[m]):
        if xi > band.get(zi, 0.): band[zi] = xi
    wide = np.array([max(band.get(k, 0.), band.get(k - 1, 0.), band.get(k + 1, 0.)) or hd.skull_x for k in zb])
    out = ax - np.maximum(wide, hd.skull_x)
    nrm = np.asarray(hd.n)
    facing = np.clip((.30 - nrm[:, 1]) / .40, 0, 1)            # 1 where the surface faces forward or out, 0 facing back
    # The ear morph weights spread over the whole side of the skull (grix_look._hair_fit), so only what stands 1 cm or
    # more past the skull is the ear blade; pass 2's 4 mm left green holes in the paint on the side of the head.
    far = _smoothstep((out - .010 * u) / (.010 * u))           # 0 within 1 cm of the skull, 1 past 2 cm
    kill = hd.head * (hd.ear_w > .04) * facing * far
    val = np.zeros(len(hd.p), np.float32); sc.data.foreach_get("value", val)
    before = int((val > .5).sum())
    val = val * (1 - kill)
    # A crisp hair line, as painted game hair has: the skin shader adds noise to this value before its .30-.55 cut,
    # so values in between turned into green and dark blotches. Push them toward 0 or 1.
    val = _smoothstep((val - .30) / .35)
    val = val.astype(np.float32); sc.data.foreach_set("value", val)
    me.update()
    log(f"ear clean: scalp paint verts {before} -> {int((val > .5).sum())}")
    return before - int((val > .5).sum())


def head(rig, spec):
    if not ON or rig is None or not spec.get("head"): return None
    hb = rig.pose.bones.get("head")
    if hb is None: return None
    hb.scale = tuple(c * spec["head"] for c in hb.scale)
    log("head scale x", spec["head"], "->", round(hb.scale[0], 3))
    return hb.scale[0]


PAINTED = "GC goblin painted"


def painted_skin():
    """Pass 2: a hand-painted, game-like finish on every goblin skin material (the ones grix_materials builds). Game
    goblins have their light painted into the texture: warm yellow-green on the planes that face up, cool deep green
    underneath, crisp dark creases, soft brush streaks, little shine and no waxy glow. So: the colour gets a painted top
    light, cool shade and a touch more saturation (once), and the realistic layers are calmed (every call, so it also
    tames wow_look's and skin_cloth's pores when it runs again at the stage): bumps at 40%, matte, low specular, less
    subsurface. Safe to call more than once."""
    if not ON: return []
    import bpy
    import grix_materials as GM
    done = []
    for m in bpy.data.materials:
        if not m.use_nodes or m.get("grix_hair"): continue
        g = GM.G(m); b = g.bsdf()
        if b is None or not b.inputs["Base Color"].is_linked: continue
        rest = next((x for x in g.n if x.type == "ATTRIBUTE" and x.attribute_name == GM.REST), None)
        if rest is None: continue
        if not m.get(PAINTED):
            v = rest.outputs["Vector"]
            col = b.inputs["Base Color"].links[0].from_socket
            sep = g.node("ShaderNodeSeparateXYZ"); g.link(g.node("ShaderNodeNewGeometry").outputs["Normal"], sep.inputs[0])
            up = g.rng(sep.outputs["Z"], -.55, .85)                      # 0 facing down, 1 facing up
            shade = g.mix(1., col, (.66, .80, .66, 1), "MULTIPLY")       # cool deep green under the brow, nose and jaw
            lit = g.mix(.10, col, (.80, 1.0, .30, 1), "SCREEN")          # warm yellow-green on the top planes (pass 2 at .30 went pale)
            col = g.mix(up, shade, lit)
            # soft brush streaks: noise stretched along one direction, a few percent either way
            streak = g.rng(g.noise(g.mapping(v, (2.5, 2.5, 18.0)), 3.0, 2.0, .5), .3, .7, .93, 1.06)
            cx = g.node("ShaderNodeCombineXYZ")
            for i in range(3): g.link(streak, cx.inputs[i])
            col = g.mix(1., col, cx.outputs[0], "MULTIPLY")
            hs = g.node("ShaderNodeHueSaturation"); hs.inputs["Saturation"].default_value = 1.25
            g.link(col, hs.inputs["Color"]); g.link(hs.outputs["Color"], b.inputs["Base Color"])
            m[PAINTED] = True
        for nd in g.n:
            if nd.type == "BUMP" and nd.label != PAINTED:
                nd.inputs["Strength"].default_value *= .40; nd.label = PAINTED
        GM._put(g, b, "Roughness", .64); GM._put(g, b, "Specular IOR Level", .24)
        s = b.inputs.get("Subsurface Weight")
        if s is not None and not s.is_linked: s.default_value = min(s.default_value, .12)
        done.append(m.name)
    log("painted skin", done)
    return done


def teeth(spec):
    if not ON or not spec.get("teeth"): return 0
    import bpy
    t = next((o for o in bpy.data.objects if o.type == "MESH" and any(s.material and "teeth" in s.material.name.lower() for s in o.material_slots)), None)
    if t is None: log("teeth: none found"); return 0
    me = t.data; n = len(me.vertices)
    e = np.empty(len(me.edges) * 2, dtype=np.int64); me.edges.foreach_get("vertices", e); e = e.reshape(-1, 2)
    lab = islands(n, e)
    co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    keys = me.shape_keys.key_blocks if me.shape_keys else None
    basis = co
    if keys:
        basis = np.empty(n * 3); keys[0].data.foreach_get("co", basis); basis = basis.reshape(-1, 3)
    d, done = teeth_delta(basis, lab, spec["teeth"])
    if done < 6:
        log(f"teeth: only {done} tooth islands of {len(np.unique(lab))}, left as they are"); return 0
    if keys:
        for kb in keys:
            k = np.empty(n * 3); kb.data.foreach_get("co", k); kb.data.foreach_set("co", (k.reshape(-1, 3) + d).ravel())
    else:
        me.vertices.foreach_set("co", (co + d).ravel())
    me.update()
    log(f"teeth: {done} teeth pointed (amount {spec['teeth']}), {len(np.unique(lab))} islands")
    return done


def hands(rig, spec):
    if not ON or rig is None or not spec.get("hands"): return []
    done = []
    for side in ("L", "R"):
        pb = rig.pose.bones.get(f"wrist.{side}")
        if pb: pb.scale = (spec["hands"],) * 3; done.append(pb.name)
    log("hands scaled", spec["hands"], done)
    return done


def legs(rig, spec):
    if not ON or rig is None or not spec.get("legs"): return []
    L = spec["legs"]; F = spec.get("feet", 1.0)
    done = []
    for side in ("L", "R"):
        up = rig.pose.bones.get(f"upperleg01.{side}")
        ft = rig.pose.bones.get(f"foot.{side}")
        if up: up.scale = (L,) * 3; done.append(up.name)
        if ft: ft.scale = (F / L,) * 3; done.append(ft.name)  # undo the leg's scale on the foot, then make it big
    log("legs", L, "feet", F, done)
    return done


def body_stills(rig, tag):
    """Front and side stills of the built model, standing, plain grey backdrop. Look checks only."""
    out = os.environ.get("GOBLIN_BODY_STILLS")
    if not out: return []
    import bpy
    from mathutils import Vector
    os.makedirs(out, exist_ok=True)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    lo = Vector((1e9,) * 3); hi = Vector((-1e9,) * 3)
    for o in bpy.data.objects:
        if o.type != "MESH" or o.hide_render: continue
        ev = o.evaluated_get(deps); me = ev.to_mesh()
        for v in me.vertices:
            w = ev.matrix_world @ v.co
            lo = Vector(map(min, lo, w)); hi = Vector(map(max, hi, w))
        ev.to_mesh_clear()
    c = (lo + hi) / 2; h = hi.z - lo.z
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"; scene.cycles.device = "CPU"; scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 480, 720
    w = bpy.data.worlds.new("GOBLIN POLISH world"); w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.20, .21, .24, 1); scene.world = w
    bpy.ops.object.light_add(type="AREA", location=(c.x - 1.2 * h, c.y - 1.6 * h, hi.z + .4 * h))
    key = bpy.context.object; key.data.energy = 900 * h * h; key.data.size = h
    key.rotation_euler = (c - key.location).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.object.camera_add(); cam = bpy.context.object; scene.camera = cam
    cam.data.lens = 70; dist = h * 1.95
    shots = []
    for name, off in (("front", Vector((0, -dist, .05 * h))), ("side", Vector((dist, 0, .05 * h)))):
        cam.location = c + off; cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = os.path.join(out, f"{tag}-body-{name}.png")
        bpy.ops.render.render(write_still=True); shots.append(scene.render.filepath)
    log("body stills", shots, "height %.3f" % h)
    return shots
