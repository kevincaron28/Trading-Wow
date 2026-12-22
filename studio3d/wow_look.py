"""Goblin-tech atmosphere over the finished newsroom (Kevin, Dec 19: "animations faces lighting everything to make this
more realistic for in the wow universe", "make sure we stay thematic").

Runs once on the staged show, after every other script, and only adds or retunes:
* light: the flat studio wash becomes lantern light: a smaller warm key from the side, a low alchemy-green fill, a strong
  gold rim, amber wall light. Nothing cold blue is left;
* set: hanging oil lanterns, steam off the copper pipes, drifting embers, and wall gears that really turn;
* screens: navy office panels become dark wood and verdigris copper. Every number and chart stays as it was;
* skin: weathered pores, creases and broken highlights on the approved greens; eyes: amber that catches the light.
Grix's approved shape, hair, glasses, earrings and suit are not touched. Every piece is original geometry and shading.
Each step logs and never stops an episode.
"""
import math, random
import bpy
import numpy as np
from mathutils import Matrix, Vector

TAG = "goldcandle_wow"
WALL_Y = 2.05          # the pipes and the screen wall
AMBER, GOLD, FEL = (1.0, .60, .24), (1.0, .70, .30), (.30, .95, .50)


def _mat(name, base=(.5, .5, .5), metal=0.0, rough=.5, emit=None, strength=0.0):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*base, 1); b.inputs["Metallic"].default_value = metal; b.inputs["Roughness"].default_value = rough
    if emit: b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = strength
    return m


def _add(o, name, mat=None):
    o.name = name; o[TAG] = True
    if mat is not None: o.data.materials.clear(); o.data.materials.append(mat)
    return o


def _cyl(name, loc, r, h, mat, r2=None, n=20):
    bpy.ops.mesh.primitive_cone_add(vertices=n, radius1=r, radius2=r if r2 is None else r2, depth=h, location=loc)
    o = _add(bpy.context.object, name, mat)
    for p in o.data.polygons: p.use_smooth = len(p.vertices) == 4
    return o


# ------------------------------------------------------------------ light
def lights():
    n = 0
    for o in bpy.data.objects:
        if o.type != "LIGHT" or o.get(TAG): continue
        d, nm = o.data, o.name
        if nm.startswith("Key"): d.color = (1.0, .76, .50); d.energy *= 1.02; d.size = 1.7
        elif nm.startswith("Fill"): d.color = (.66, .84, .62); d.energy *= .42
        elif nm.startswith("Rim"): d.color = GOLD; d.energy *= 1.45; d.size = min(d.size, 2.2)
        elif nm.startswith("Screen spill"): d.color = (.62, .92, .58); d.energy *= .60
        elif nm.startswith(("Wall wash", "Low wall", "Backdrop")): d.color = AMBER; d.energy *= 1.9
        elif nm.startswith("Desk top light"): d.color = (1.0, .74, .46); d.energy *= .75 if nm == "Desk top light" else 1.5   # a guest's own copy: Mags sat dark
        else: continue
        n += 1
    w = bpy.context.scene.world
    if w and w.use_nodes and w.node_tree.nodes.get("Background"):
        bg = w.node_tree.nodes["Background"]; bg.inputs["Color"].default_value = (.020, .013, .008, 1); bg.inputs["Strength"].default_value = .5
    return n


# ------------------------------------------------------------------ set
def _glass():
    m = bpy.data.materials.get("WOW lantern glass")
    if m: return m
    m = bpy.data.materials.new("WOW lantern glass"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); mix = nt.nodes.new("ShaderNodeMixShader"); tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission"); lw = nt.nodes.new("ShaderNodeLayerWeight")
    tr.inputs[0].default_value = (1.0, .80, .52, 1); em.inputs[0].default_value = (1.0, .46, .12, 1); em.inputs[1].default_value = 1.7
    lw.inputs["Blend"].default_value = .55
    nt.links.new(lw.outputs["Facing"], mix.inputs[0]); nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    return m


def lantern(loc, k, s=1.0, energy=16):
    x, y, z = loc; brass = bpy.data.materials.get("GC painted brass") or _mat("WOW brass", (.55, .33, .10), 1, .4)
    iron = bpy.data.materials.get("GC goblin iron") or brass; nm = f"WOW lantern {k}"
    # hung from an iron arm on the wall, not from the ceiling: a chain up there draws a line through the GoldCandle sign
    _cyl(nm + " chain", (x, y, z + .25 * s), .007 * s, .14 * s, iron, n=8)
    arm = _cyl(nm + " arm", (x, (y + WALL_Y) / 2, z + .32 * s), .012 * s, WALL_Y - y + .06, iron, n=10); arm.rotation_euler.x = math.pi / 2
    _cyl(nm + " arm knob", (x, y - .02, z + .32 * s), .022 * s, .04 * s, brass, n=12)
    _cyl(nm + " hood", (x, y, z + .155 * s), .115 * s, .09 * s, brass, .03 * s)
    _cyl(nm + " rim", (x, y, z + .105 * s), .12 * s, .016 * s, brass)
    _cyl(nm + " glass", (x, y, z), .072 * s, .19 * s, _glass(), .085 * s)
    _cyl(nm + " base", (x, y, z - .115 * s), .10 * s, .045 * s, brass, .085 * s)
    _cyl(nm + " finial", (x, y, z - .16 * s), .012 * s, .05 * s, brass, .035 * s, 12)
    for j in range(4):
        a = math.pi / 4 + j * math.pi / 2; _cyl(nm + " bar", (x + .096 * s * math.cos(a), y + .096 * s * math.sin(a), z), .007 * s, .21 * s, iron, n=8)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=10, radius=1, location=(x, y, z - .02 * s)); f = bpy.context.object
    f.scale = (.024 * s, .024 * s, .058 * s); _add(f, nm + " flame", _mat("WOW flame", (1, .5, .1), 0, .5, (1.0, .50, .13), 14))
    bpy.ops.object.light_add(type="POINT", location=(x, y, z)); L = bpy.context.object; L.name = nm + " light"; L[TAG] = True
    L.data.color = (1.0, .56, .22); L.data.shadow_soft_size = .05
    sc = bpy.context.scene; r = random.Random(k * 7 + 1); ph = r.uniform(0, 6)
    for fr in range(1, sc.frame_end + 8, 4):                                         # the flame breathes
        t = fr / 30; L.data.energy = energy * (1 + .10 * math.sin(7.1 * t + ph) + .07 * math.sin(12.7 * t + 2 * ph)); L.data.keyframe_insert("energy", frame=fr)


def steam(loc, k, w=.55, h=1.0):
    """A wisp off a pipe joint: one card with a noise that climbs. Catches the lantern colour, hides nothing."""
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=(math.pi / 2, 0, 0)); o = bpy.context.object; o.scale = (w, h, 1)
    m = bpy.data.materials.new(f"WOW steam {k}"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new; L = nt.links.new
    out, mix, tr, em, tc, mp, nz, rp = (N("ShaderNode" + s) for s in ("OutputMaterial", "MixShader", "BsdfTransparent", "Emission", "TexCoord", "Mapping", "TexNoise", "MapRange"))
    em.inputs[0].default_value = (1.0, .74, .46, 1); em.inputs[1].default_value = .42
    nz.inputs["Scale"].default_value = 2.6; nz.inputs["Detail"].default_value = 4; nz.inputs["Distortion"].default_value = .9
    L(tc.outputs["UV"], mp.inputs["Vector"]); mp.inputs["Scale"].default_value = (1.2, .8, 1); L(mp.outputs[0], nz.inputs["Vector"])
    end = bpy.context.scene.frame_end; s = mp.inputs["Location"]
    s.default_value = (k * 3.1, 0, 0); s.keyframe_insert("default_value", frame=1); s.default_value = (k * 3.1, -end / 30 * .22, 0); s.keyframe_insert("default_value", frame=end)
    rp.inputs["From Min"].default_value = .46; rp.inputs["From Max"].default_value = .78; L(nz.outputs["Fac"], rp.inputs["Value"])
    sx = N("ShaderNodeSeparateXYZ"); L(tc.outputs["UV"], sx.inputs[0])
    def op(kind, a, b):
        q = N("ShaderNodeMath"); q.operation = kind; q.use_clamp = kind == "MULTIPLY"
        for i, v in enumerate((a, b)):
            if hasattr(v, "is_output"): L(v, q.inputs[i])
            else: q.inputs[i].default_value = v
        return q.outputs[0]
    side = op("MULTIPLY", op("MULTIPLY", sx.outputs[0], op("SUBTRACT", 1.0, sx.outputs[0])), 4.0)
    up = op("MULTIPLY", op("MULTIPLY", sx.outputs[1], 6.0), op("SUBTRACT", 1.0, sx.outputs[1]))
    L(op("MULTIPLY", op("MULTIPLY", rp.outputs[0], side), op("MULTIPLY", up, .55)), mix.inputs[0])
    L(tr.outputs[0], mix.inputs[1]); L(em.outputs[0], mix.inputs[2]); L(mix.outputs[0], out.inputs[0])
    _add(o, f"WOW steam {k}", m); o.visible_shadow = False


def embers(n=34, seed=5):
    r = random.Random(seed); end = bpy.context.scene.frame_end; mat = _mat("WOW ember", (1, .5, .1), 0, .5, (1.0, .52, .16), 9)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1); first = _add(bpy.context.object, "WOW ember", mat)
    for k in range(n):
        o = first if k == 0 else first.copy()
        if k: bpy.context.scene.collection.objects.link(o)
        s = r.uniform(.0022, .0055); o.scale = (s, s, s); o.visible_shadow = False
        p = Vector((r.uniform(-1.7, 1.7), r.uniform(.5, 2.0), r.uniform(1.3, 3.5))); v = Vector((r.uniform(-.03, .03), 0, r.uniform(.03, .09))); ph = r.uniform(0, 6)
        for fr in range(1, end + 20, 20):
            t = fr / 30; z = 1.3 + (p.z - 1.3 + v.z * t) % 2.3
            o.location = (p.x + v.x * t + .06 * math.sin(.8 * t + ph), p.y, z); o.keyframe_insert("location", frame=fr)
        for fc in o.animation_data.action.fcurves:                                   # a wrapped ember must not streak back down
            ks = fc.keyframe_points
            for a, b in zip(ks, ks[1:]): a.interpolation = "CONSTANT" if abs(b.co[1] - a.co[1]) > 1 else "LINEAR"


def turn_gears():
    """Parent each wall gear's teeth, hub and windows to one pivot and turn it; a small gear runs the other way, faster."""
    objs = [o for o in bpy.data.objects if o.type == "MESH" and " cog" in o.name.lower() and not o.get(TAG)]
    bpy.context.view_layer.update()
    ctr = {o.name: sum((o.matrix_world @ Vector(c) for c in o.bound_box), Vector()) / 8 for o in objs}
    discs = [o for o in objs if o.name.split(".")[0] in ("Wall cog", "Wall cog small", "Brass cog", "Brass cog small", "Tower cog")]
    end = bpy.context.scene.frame_end; done = 0
    for o in discs:
        stem = o.name.split(".")[0]; c = ctr[o.name]; bb = [o.matrix_world @ Vector(q) for q in o.bound_box]; rad = max((q - c).length for q in bb)
        parts = [p for p in objs if p.name.split(".")[0] in (stem, stem + " tooth", stem + " hub", stem + " window", stem + " hole")
                 and (ctr[p.name] - c).length < rad * 1.25 and min(discs, key=lambda q: (ctr[q.name] - ctr[p.name]).length + (9 if q.name.split(".")[0] != stem else 0)) is o]
        teeth = [ctr[p.name] - c for p in parts if "tooth" in p.name]
        if len(teeth) < 5: continue
        ax = np.linalg.svd(np.array([list(t) for t in teeth]))[2][2]; ax = Vector(ax) * (1 if ax[1] >= 0 else -1)
        e = bpy.data.objects.new("WOW gear " + o.name, None); bpy.context.scene.collection.objects.link(e); e[TAG] = True
        e.matrix_world = Matrix.Translation(c) @ ax.to_track_quat("Z", "Y").to_matrix().to_4x4(); bpy.context.view_layer.update(); inv = e.matrix_world.inverted()
        for p in parts: w = p.matrix_world.copy(); p.parent = e; p.matrix_parent_inverse = inv; p.matrix_world = w
        e.rotation_mode = "XYZ"; z0 = e.rotation_euler.z; spin = (-.75 if "small" in stem else .42)
        for fr in (1, end): e.rotation_euler.z = z0 + spin * (fr - 1) / 30; e.keyframe_insert("rotation_euler", index=2, frame=fr)
        for fc in e.animation_data.action.fcurves:
            for q in fc.keyframe_points: q.interpolation = "LINEAR"
        done += 1
    return done


def screens():
    """The trim of the screens: verdigris and dark wood for navy. Data colours (green, red, gold, white) are unchanged."""
    tones = {"Header bar navy": (.085, .034, .012), "Brand wash": (.060, .026, .010), "Row stripe": (.040, .020, .008), "Chart grid": (.17, .11, .045),
             "Backlit cyan": FEL}
    n = 0
    for m in bpy.data.materials:
        t = tones.get(m.name.split(".")[0])
        if t is None or not m.use_nodes: continue
        for nd in m.node_tree.nodes:
            s = nd.inputs.get("Color") if nd.type == "EMISSION" else nd.inputs.get("Emission Color") if nd.type == "BSDF_PRINCIPLED" else None
            if s is not None and not s.is_linked: s.default_value = (*t, 1); n += 1
    return n


# ------------------------------------------------------------------ skin and eyes
def skin_and_eyes():
    import grix_materials as GM
    done = []
    for m in bpy.data.materials:
        if not m.use_nodes or m.get("grix_hair"): continue
        g = GM.G(m); b = g.bsdf()
        if b is None: continue
        rest = next((x for x in g.n if x.type == "ATTRIBUTE" and x.attribute_name == GM.REST), None)
        if rest is not None and b.inputs["Base Color"].is_linked:
            v = rest.outputs["Vector"]; col = b.inputs["Base Color"].links[0].from_socket
            # weathering: broken capillary warmth, sun-darkened blotches, a fine pore pattern in the colour itself
            blotch = g.rng(g.noise(v, 5.2, 6, .68, .8), .38, .66); fine = g.rng(g.noise(v, 46, 4, .7), .30, .70, .80, 1.13)
            col = g.mix(g.math("MULTIPLY", blotch, .75), col, (.66, .66, .50, 1), "MULTIPLY")
            ruddy = g.math("MULTIPLY", g.rng(g.noise(v, 3.4, 4, .6, .6), .52, .72), .30); col = g.mix(g.math("MULTIPLY", ruddy, 2.2), col, (1.35, .78, .62, 1), "MULTIPLY")
            cv = g.node("ShaderNodeCombineXYZ")
            for i in range(3): g.link(fine, cv.inputs[i])
            g.link(g.mix(1., col, cv.outputs[0], "MULTIPLY"), b.inputs["Base Color"])
            pores = g.voronoi(v, 92, "F1"); folds = g.noise(g.mapping(v, (3.2, 3.2, 15.0)), 2.4, 5, .62, 1.4)
            h = g.math("ADD", g.math("MULTIPLY", g.rng(pores, .0, .42), .55), g.math("MULTIPLY", folds, 1.25))
            old = b.inputs["Normal"].links[0].from_socket if b.inputs["Normal"].is_linked else None
            GM._put(g, b, "Normal", g.bump(h, .55, .0042, old))
            GM._put(g, b, "Roughness", g.rng(g.noise(v, 21, 5, .7), .32, .68, .34, .66)); GM._put(g, b, "Specular IOR Level", .46)
            GM._put(g, b, "Subsurface Weight", .30); GM._put(g, b, "Subsurface Radius", (1.0, .55, .22)); done.append(m.name)
        elif "high-poly" in m.name.lower() or "low-poly" in m.name.lower():
            s = b.inputs["Base Color"]
            if s.is_linked:
                src = g.mix(1., s.links[0].from_socket, (1.25, .90, .42, 1), "MULTIPLY"); g.link(src, s); g.link(src, b.inputs["Emission Color"])
                b.inputs["Emission Strength"].default_value = .22; done.append(m.name)
    return done


def apply(steps="light,set,screens,skin"):
    log = {}
    def run(name, fn):
        try: log[name] = fn()
        except Exception as e: log[name] = "FAILED " + repr(e)
    if "light" in steps: run("lights", lights)
    if "screens" in steps: run("screens", screens)
    if "skin" in steps: run("skin", skin_and_eyes)
    if "set" in steps:
        run("lanterns", lambda: [lantern(p, k, s) for k, (p, s) in enumerate((((-1.55, 1.75, 3.35), 1.0), ((1.55, 1.85, 3.30), .9), ((-2.88, .90, 3.55), 1.1), ((2.88, .90, 3.60), 1.1)))] and 4)
        run("steam", lambda: [steam(p, k) for k, p in enumerate(((-1.25, 2.02, 3.25), (1.30, 2.05, 3.15), (-1.9, 2.0, 3.2), (1.8, 2.0, 3.2)))] and 4)
        run("embers", embers); run("gears", turn_gears)
        # the empty bottom of the frame (media/ROADMAP.md item 16): desk front light, coin press, balance, sconces, gauges
        def life():
            import desk_life; return desk_life.apply()
        run("desk life", life)
        # a goblin broadcast studio, not an office (Kevin, Dec 21-22): goblin_decor.py
        def decor():
            import goblin_decor; return goblin_decor.apply()
        run("goblin decor", decor)
        # the room as a goblin broadcast studio, every piece placed by its camera (Kevin, Dec 22): goblin_studio.py
        def studio():
            import goblin_studio; return goblin_studio.apply()
        run("goblin studio", studio)
    print("WOW LOOK", log, flush=True)
    return log
