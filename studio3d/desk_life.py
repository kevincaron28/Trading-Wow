"""Quiet life in the bottom of the frame (media/ROADMAP.md item 16, finding 8).

Below the ticker (y 1390 to 1920 of the 1080 x 1920 frame) the team shots showed only the dark desk front and floor.
Phone apps cover that band with their buttons and captions, so nothing here has text, numbers or letters: only light and
small things that move, in the goblin-tech style of the set.
* the desk front is lit: one warm, low light in front of the desk, its beam (Cycles "spread") kept below the counter
  top so it never lights a face from below;
* a small goblin coin press on the floor in front of the desk, between Grix and Fenwick: its drum and crank turn, a
  piston works, its furnace window flickers and a fresh coin slides down the chute into the tray every 1.6 seconds;
* a brass coin balance with coin stacks and loose coins on the floor between Grix and Mags, its beam slowly rocking;
* candle sconces and two pressure gauges (tick marks only, needles twitching) on the desk front, outside the
  GOLDCANDLE / MARKET DESK lettering.
Runs once on the staged show from wow_look.apply() (show_stage.py), after the desk is curved. Render cost: one light
(the sconces, furnace and dials glow by emission alone) and a few hundred small faces. GOLDCANDLE_DESK_LIFE=0 turns it
off. All geometry and shading are original; no game assets.
"""
import math, os, random
import bpy
from mathutils import Matrix, Vector

TAG = "goldcandle_desk_life"
RB = 4.0                 # show_stage.RB: radius of the curved counter's back edge
# Desk front layout of build_studio.py, as angles on the curved desk (radians; negative = screen left). The lettering
# spans about +-0.36 and the blue fascia lights reach 0.38; the fascia inset ends at about 0.73.
LETTERING = .40
SCONCES, GAUGES = .48, .62
# Dec 22 (goblin_studio.py): out beside the desk's wings, not in the middle of the room shot in front of the lettering
PRESS, BALANCE = -.95, .95
LOOP = 1.6               # seconds per coin from the press
SIZE = 1.6               # the anchors are built at twice life size (newsroom_grix.py), so the props are scaled up too


# ------------------------------------------------------------------ where the desk is
def desk_arc(scene=None):
    """Centre, radii and heights of the curved desk: what show_stage.py stored, else measured from the counter."""
    scene = scene or bpy.context.scene
    s = scene.get("gc_desk_arc")
    if s:
        d = dict(s)
        return dict(cx=d["cx"], cy=d["cy"], rb=d["rb"], rf=d["rf"], top=d["top"])
    o = bpy.data.objects.get("Desk counter")
    if o is not None:
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        top = max(v.z for v in bb); front = min(v.y for v in bb); back = max(v.y for v in bb)
        cx = (min(v.x for v in bb) + max(v.x for v in bb)) / 2
    else:
        top, front, back, cx = 1.225, -1.75, -.29, 0.0
    return dict(cx=cx, cy=back - RB, rb=RB, rf=RB - (back - front), top=top)


def at(arc, ph, r_off, z=0.0):
    """World matrix for a prop at angle ph on the desk, r_off metres from the counter's front edge (negative = toward
    the cameras), with its local -Y facing the cameras as the desk front does."""
    r = arc["rf"] + r_off
    p = Vector((arc["cx"] + r * math.sin(ph), arc["cy"] + r * math.cos(ph), z))
    return Matrix.Translation(p) @ Matrix.Rotation(-ph, 4, "Z")


def beam_top(light_z, light_r_off, elevation, half_spread, arc):
    """Height at which the top edge of a light's beam crosses the counter's front edge (pure maths, see test_desk_life)."""
    run = -light_r_off            # horizontal distance from the light to the counter front
    return light_z + run * math.tan(elevation + half_spread)


# ------------------------------------------------------------------ materials
def _mat(name, base, metal=0.0, rough=.55, emit=None, strength=0.0):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*base, 1); b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = strength
    return m


def materials():
    """The set's own painted materials where they exist (newsroom_trading_floor.py), so the props match the room."""
    get = bpy.data.materials.get
    brass = get("GC painted brass") or _mat("Desk life brass", (.55, .33, .10), 1, .42)
    iron = get("GC goblin iron") or _mat("Desk life iron", (.08, .075, .07), .6, .6)
    gold = get("Coin gold") or _mat("Desk life coin gold", (.95, .62, .16), 1, .28)
    return dict(brass=brass, iron=iron, gold=gold, copper=get("GC painted copper") or brass,
                wax=_mat("Desk life candle wax", (.80, .66, .46), 0, .6),
                dial=_mat("Desk life gauge dial", (.62, .52, .34), 0, .7, (1.0, .78, .46), .25),
                flame=_mat("Desk life flame", (1, .5, .1), 0, .5, (1.0, .52, .14), 12.0),
                furnace=_mat("Desk life furnace glow", (1, .4, .1), 0, .5, (1.0, .38, .08), 6.0),
                dark=_mat("Desk life dark tick", (.03, .025, .02), 0, .7))


# ------------------------------------------------------------------ building blocks (local coordinates, then placed)
_made = []


def _add(o, name, mat, parent=None):
    o.name = name; o[TAG] = True
    if mat is not None and o.type == "MESH": o.data.materials.clear(); o.data.materials.append(mat)
    if parent is not None:
        o.parent = parent
    _made.append(o)
    return o


def box(name, loc, dims, mat, parent=None, bevel=.004):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o = bpy.context.object
    o.data.transform(Matrix.Diagonal((*dims, 1)))   # real size in the mesh, so the bevel keeps its width
    if bevel:
        bv = o.modifiers.new("bevel", "BEVEL"); bv.width = min(bevel, min(dims) * .3); bv.segments = 2
    return _add(o, name, mat, parent)


def cyl(name, loc, r, depth, mat, parent=None, rot=(0, 0, 0), verts=24, r2=None):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r, radius2=r if r2 is None else r2, depth=depth,
                                    location=loc, rotation=rot)
    o = bpy.context.object
    for p in o.data.polygons: p.use_smooth = len(p.vertices) == 4
    return _add(o, name, mat, parent)


def pivot(name, M, parent=None):
    """An empty that carries a group of parts: M is its world matrix, or its matrix inside the parent."""
    e = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(e); e[TAG] = True
    e.empty_display_size = .05
    if parent is not None: e.parent = parent
    e.matrix_basis = M
    _made.append(e)
    return e


def _fcurves(owner):
    ad = owner.animation_data
    if not ad or not ad.action: return []
    try:
        return list(ad.action.fcurves)
    except AttributeError:   # layered actions (Blender 4.4+) without the legacy proxy
        try:
            from bpy_extras import anim_utils
            return list(anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot).fcurves)
        except Exception:
            return []


def _cycle(o, path, index=-1):
    """Repeat the keys of one animated property for the whole show."""
    for fc in _fcurves(o):
        if fc.data_path == path and (index < 0 or fc.array_index == index):
            fc.modifiers.new("CYCLES")
            for k in fc.keyframe_points: k.interpolation = "LINEAR"


def _noise(owner, path, index, strength, scale, phase):
    """Small irregular movement for a whole property (a flame, a needle) with one key and an F-curve noise."""
    for fc in _fcurves(owner):
        if fc.data_path == path and (index < 0 or fc.array_index == index):
            n = fc.modifiers.new("NOISE"); n.strength = strength; n.scale = scale; n.phase = phase


# ------------------------------------------------------------------ the props
def coin_press(M, mats, fps):
    root = pivot("Desk life coin press", M)
    box("Coin press base", (0, 0, .05), (.34, .22, .10), mats["iron"], root, .01)
    box("Coin press body", (.02, .01, .18), (.24, .17, .16), mats["brass"], root, .012)
    # furnace window on the front: a warm glow that flickers (emission only, no light)
    win = cyl("Coin press furnace window", (.02, -.077, .17), .035, .01, mats["furnace"], root, (math.pi / 2, 0, 0), 20)
    cyl("Coin press window rim", (.02, -.079, .17), .043, .006, mats["iron"], root, (math.pi / 2, 0, 0), 20)
    # drum on top, turning about its long axis
    dp = pivot("Coin press drum pivot", Matrix.Translation((.02, .01, .32)), root)
    cyl("Coin press drum", (0, 0, 0), .065, .22, mats["copper"], dp, (0, math.pi / 2, 0), 24)
    for k in range(6):
        a = k * math.pi / 3
        box("Coin press drum rib", (0, .066 * math.cos(a), .066 * math.sin(a)), (.226, .008, .008), mats["brass"], dp, 0)
    # crank wheel on the right side, turning with the drum
    cp = pivot("Coin press crank pivot", Matrix.Translation((.165, .01, .32)), root)
    cyl("Coin press crank wheel", (0, 0, 0), .085, .014, mats["brass"], cp, (0, math.pi / 2, 0), 28)
    for k in range(4):
        box("Coin press crank spoke", (.009, 0, 0), (.006, .15, .012), mats["iron"], cp, 0).rotation_euler.x = k * math.pi / 4
    cyl("Coin press crank handle", (.03, 0, .07), .009, .05, mats["iron"], cp, (0, math.pi / 2, 0), 10)
    # piston at the back left, working up and down
    cyl("Coin press piston sleeve", (-.08, .05, .30), .026, .08, mats["iron"], root, (0, 0, 0), 16)
    pist = cyl("Coin press piston", (-.08, .05, .36), .016, .10, mats["brass"], root, (0, 0, 0), 14)
    # chute and tray on the left, with a few coins already in it
    ch = box("Coin press chute", (-.205, -.03, .10), (.13, .05, .006), mats["brass"], root, .002)
    ch.rotation_euler.y = math.radians(-38)
    box("Coin press tray", (-.30, -.04, .018), (.12, .11, .036), mats["iron"], root, .006)
    rnd = random.Random(16)
    for k in range(7):
        c = cyl("Coin press tray coin", (-.30 + rnd.uniform(-.04, .04), -.04 + rnd.uniform(-.035, .035), .04 + .004 * k), .024,
                .004, mats["gold"], root, (rnd.uniform(-.25, .25), rnd.uniform(-.25, .25), 0), 20)
    # motion: one loop, repeated for the whole show
    end = 1 + round(LOOP * fps)
    for f, a in ((1, 0.0), (end, 2 * math.pi)):
        dp.rotation_euler.x = a; dp.keyframe_insert("rotation_euler", index=0, frame=f)
        cp.rotation_euler.x = a; cp.keyframe_insert("rotation_euler", index=0, frame=f)
    _cycle(dp, "rotation_euler", 0); _cycle(cp, "rotation_euler", 0)
    z0 = pist.location.z
    for f, dz in ((1, 0), (1 + round(LOOP * fps / 4), .028), (1 + round(LOOP * fps / 2), 0), (end, 0)):
        pist.location.z = z0 + dz; pist.keyframe_insert("location", index=2, frame=f)
    _cycle(pist, "location", 2)
    coin = cyl("Coin press fresh coin", (0, 0, 0), .024, .004, mats["gold"], root, (0, 0, 0), 20)
    a0, a1, a2 = Vector((-.15, -.03, .145)), Vector((-.26, -.03, .06)), Vector((-.30, -.04, .07))
    keys = ((1, a0, 0.0), (round(LOOP * fps * .30), a0, 1.0), (round(LOOP * fps * .55), a1, 1.0),
            (round(LOOP * fps * .70), a2, 1.0), (round(LOOP * fps * .90), a2, 0.0), (end, a0, 0.0))
    for f, p, s in keys:
        coin.location = p; coin.scale = (s, s, s); coin.rotation_euler = (0, math.radians(-38 if p is a0 else 0), 0)
        coin.keyframe_insert("location", frame=f); coin.keyframe_insert("scale", frame=f)
    _cycle(coin, "location"); _cycle(coin, "scale")
    nt = win.active_material.node_tree; b = nt.nodes["Principled BSDF"]
    glow = b.inputs["Emission Strength"]; glow.keyframe_insert("default_value", frame=1)
    _noise(nt, 'nodes["Principled BSDF"].inputs[%d].default_value' % list(b.inputs).index(glow), -1, 2.0, 6, 3)
    return root


def coin_balance(M, mats, fps):
    root = pivot("Desk life coin balance", M)
    box("Balance foot", (0, 0, .015), (.16, .10, .03), mats["iron"], root, .006)
    cyl("Balance post", (0, 0, .17), .011, .28, mats["brass"], root)
    bp = pivot("Balance beam pivot", Matrix.Translation((0, 0, .31)), root)
    box("Balance beam", (0, 0, 0), (.36, .014, .012), mats["brass"], bp, .003)
    for s in (-1, 1):
        cyl("Balance pan cord", (s * .17, 0, -.06), .002, .12, mats["iron"], bp, (0, 0, 0), 6)
        cyl("Balance pan", (s * .17, 0, -.12), .055, .008, mats["brass"], bp, (0, 0, 0), 24, .04)
        for k in range(2 if s < 0 else 4):
            cyl("Balance pan coin", (s * .17, 0, -.11 + .005 * k), .02, .004, mats["gold"], bp, (0, 0, 0), 18)
    period = 4.2
    for f, a in ((1, -4.0), (1 + round(period * fps / 2), 4.0), (1 + round(period * fps), -4.0)):
        bp.rotation_euler.y = math.radians(a); bp.keyframe_insert("rotation_euler", index=1, frame=f)
    for fc in _fcurves(bp): fc.modifiers.new("CYCLES")
    # coin stacks and loose coins around it on the floor
    rnd = random.Random(8)
    for k, (x, y, n) in enumerate(((-.22, -.05, 6), (.21, -.08, 9), (.30, .05, 4), (-.12, -.16, 3))):
        for j in range(n):
            cyl("Balance stack coin", (x + rnd.uniform(-.003, .003), y + rnd.uniform(-.003, .003), .003 + .0045 * j), .024, .0045,
                mats["gold"], root, (0, 0, rnd.uniform(0, 6.28)), 20)
    for k in range(9):
        a = rnd.uniform(0, 6.28); d = rnd.uniform(.12, .34)
        cyl("Balance loose coin", (d * math.cos(a), d * math.sin(a) - .06, .004), .024, .004, mats["gold"], root,
            (rnd.uniform(-.08, .08), rnd.uniform(-.08, .08), 0), 20)
    return root


def sconce(M, mats, k):
    root = pivot(f"Desk life sconce {k}", M)
    box("Sconce back plate", (0, .004, 0), (.07, .008, .14), mats["brass"], root, .003)
    box("Sconce arm", (0, -.03, -.035), (.014, .06, .012), mats["brass"], root, .002)
    cyl("Sconce cup", (0, -.06, -.025), .028, .022, mats["brass"], root, (0, 0, 0), 18, .02)
    cyl("Sconce candle", (0, -.06, .018), .016, .07, mats["wax"], root, (0, 0, 0), 14)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=1, location=(0, -.06, .066))
    fl = _add(bpy.context.object, "Sconce flame", mats["flame"], root); fl.scale = (.009, .009, .022)
    fl.keyframe_insert("scale", frame=1)
    _noise(fl, "scale", 2, .004, 4 + k, k * 1.7)
    _noise(fl, "scale", 0, .0015, 3 + k, k * 2.3)
    fl.visible_shadow = False
    return root


def gauge(M, mats, k):
    root = pivot(f"Desk life gauge {k}", M)
    cyl("Gauge rim", (0, -.012, 0), .07, .022, mats["brass"], root, (math.pi / 2, 0, 0), 28)
    cyl("Gauge dial", (0, -.024, 0), .058, .004, mats["dial"], root, (math.pi / 2, 0, 0), 28)
    for j in range(9):   # tick marks only, no figures
        a = math.radians(-135 + j * 33.75)
        t = box("Gauge tick", (.046 * math.sin(a), -.027, .046 * math.cos(a)), (.003, .002, .012), mats["dark"], root, 0)
        t.rotation_euler.y = a
    npv = pivot("Gauge needle pivot", Matrix.Translation((0, -.029, 0)), root)
    box("Gauge needle", (0, 0, .02), (.004, .002, .045), mats["dark"], npv, 0)
    cyl("Gauge hub", (0, -.03, 0), .006, .004, mats["brass"], root, (math.pi / 2, 0, 0), 12)
    npv.rotation_euler.y = math.radians(-20 + 30 * k); npv.keyframe_insert("rotation_euler", index=1, frame=1)
    _noise(npv, "rotation_euler", 1, math.radians(26), 14, k * 5.1)
    return root


def front_light(arc):
    """One warm light low in front of the desk, aimed up at the desk front, its beam kept under the counter top."""
    ph, r_off, z, elev, spread = 0.0, -1.25, .10, math.radians(14), math.radians(46)
    p = at(arc, ph, r_off, z).translation
    bpy.ops.object.light_add(type="AREA", location=p); L = bpy.context.object; L.name = "Desk life front light"; L[TAG] = True
    d = L.data; d.shape = "RECTANGLE"; d.size = 2.6; d.size_y = .25; d.energy = 60; d.color = (1.0, .64, .34)
    if hasattr(d, "spread"): d.spread = spread
    for attr in ("visible_camera", "visible_glossy"):
        if hasattr(L, attr): setattr(L, attr, False)
    aim = at(arc, ph, .05, z + 1.25 * math.tan(elev)).translation
    L.rotation_euler = (aim - p).to_track_quat("-Z", "Y").to_euler()
    _made.append(L)
    return L, beam_top(z, r_off, elev, spread / 2, arc)


def apply(scene=None):
    """Build everything; returns a short report. Never stops a show: wow_look runs it inside its own guard."""
    if os.environ.get("GOLDCANDLE_DESK_LIFE", "1") == "0":
        return "off (GOLDCANDLE_DESK_LIFE=0)"
    scene = scene or bpy.context.scene; fps = scene.render.fps or 30
    arc = desk_arc(scene); mats = materials(); _made.clear()
    face = .062  # the fascia inset's front face is .07 m behind the counter's front edge (build_studio.py); plates are .008
    report = {}
    L, top = front_light(arc); report["light beam top at counter front (m)"] = round(top, 3)
    report["counter top"] = round(arc["top"], 3)
    big = Matrix.Scale(SIZE, 4)
    coin_press(at(arc, PRESS, -.20 - .30 * SIZE, 0.0) @ big, mats, fps)
    coin_balance(at(arc, BALANCE, -.20 - .32 * SIZE, 0.0) @ big, mats, fps)
    for k, s in enumerate((-1, 1)):
        sconce(at(arc, s * SCONCES, face, .64), mats, k)
        gauge(at(arc, s * GAUGES, face, .66), mats, k)
    # The props cast no shadow from this fill (the press threw a dark blot on the desk front). The desk itself still
    # does, so the light never reaches the anchors behind it (Cycles shadow linking).
    try:
        props = bpy.data.collections.new("Desk life: no shadow from the front light")
        for o in _made:
            if o.type == "MESH": props.objects.link(o)
        L.light_linking.blocker_collection = props
        for co in props.collection_objects: co.light_linking.link_state = "EXCLUDE"
        # The press stands right in the beam and read as a blown-out copper block (Dec 21 stills): it is lit by the room
        # and its own furnace only.
        press = bpy.data.collections.new("Desk life: press not lit by the front light")
        for o in _made:
            if o.type == "MESH" and o.name.startswith("Coin press"): press.objects.link(o)
        L.light_linking.receiver_collection = press
        for co in press.collection_objects: co.light_linking.link_state = "EXCLUDE"
    except Exception as e:
        report["shadow link"] = "skipped " + repr(e)
    report["objects"] = sum(1 for o in _made if o.type == "MESH")
    report["faces"] = sum(len(o.data.polygons) for o in _made if o.type == "MESH")
    print("DESK LIFE", report, flush=True)
    return report
