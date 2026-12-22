"""Goblin trading-house dressing: the newsroom should read as a goblin port town's exchange, not an office.

Kevin, Dec 21: "i want a wow goblin themed sounds this has to take place in world of warcraft, same thing for the decor,
props etc". The set already has the trading-floor wall (newsroom_trading_floor.py), lanterns, steam and turning gears
(wow_look.py) and the coin press and balance (desk_life.py). This adds the rest of a goblin harbour exchange:
* the empty top of the room: a heavy timber beam with iron straps and knee braces, rope swags on iron hooks, two
  brass portholes looking out on a warm harbour sunset, a ship's wheel between them and palm fronds hanging in from
  the corners (a tropical port, not a city office);
* the copper pipes over the screens get red hand-wheel valves where the steam already rises;
* two pinned paper notices on the ends of the header frame, in a goblin merchant's voice, with no prices or numbers
  (the data rule: every figure on the set comes from the episode);
* a brass stock-ticker machine with a glass dome and a curl of paper tape spilling into a basket, behind the desk end;
* crates, barrels, coin sacks and a coil of rope: in the floor corners of the wide shot, and against the screen wall
  where Zip stands.
Every piece is original procedural geometry and shading (no game assets, no downloaded textures, no game logos,
insignia or names); the only words are the notices' own. Runs once from wow_look.apply() on the staged show, after
the desk is curved (it reads show_stage.py's desk arc, like desk_life.py). Adds no lights: the room's lanterns light
it. GOLDCANDLE_GOBLIN_DECOR=0 turns it off.
"""
import math, os, random
import bpy, bmesh
from mathutils import Matrix, Vector

TAG = "goldcandle_goblin_decor"
WALL_Y = 2.60                          # newsroom_trading_floor.WALL_Y: front of the LED wall
UPPER_Y = 2.71                         # front of build_studio.py's 'Upper dark panel' (y 2.80, depth .18)
PIPE_Y, PIPE_Z = WALL_Y - .06, 2.42 + 1.0125 / 2 + .22     # newsroom_trading_floor.goblin_tech: the top copper pipe
_made = []


# ------------------------------------------------------------------ materials
def _mat(name, base, metal=0.0, rough=.6, emit=None, strength=0.0):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*base, 1); b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough; m.diffuse_color = (*base, 1)
    if emit: b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = strength
    return m


def _noisy(name, a, b_, scale, rough=.8, bump=.3, stretch=(1, 1, 1)):
    """Two-tone matte material from world-space noise (works on any mesh without UVs)."""
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes.new, nt.links.new
    b = nt.nodes["Principled BSDF"]; geo = N("ShaderNodeNewGeometry"); mp = N("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = tuple(scale * s for s in stretch)
    nz = N("ShaderNodeTexNoise"); nz.inputs["Detail"].default_value = 6; nz.inputs["Roughness"].default_value = .6
    ramp = N("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].color = (*a, 1); ramp.color_ramp.elements[1].color = (*b_, 1)
    ramp.color_ramp.elements[0].position = .35; ramp.color_ramp.elements[1].position = .68
    L(geo.outputs["Position"], mp.inputs["Vector"]); L(mp.outputs["Vector"], nz.inputs["Vector"])
    L(nz.outputs["Fac"], ramp.inputs["Fac"]); L(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough; b.inputs["Specular IOR Level"].default_value = .25
    if bump:
        bp = N("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = .01
        L(nz.outputs["Fac"], bp.inputs["Height"]); L(bp.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = (*a, 1)
    return m


def _harbour():
    """Porthole glass: a warm sunset over a teal sea, the horizon a little low, a glint of sun on the water."""
    m = bpy.data.materials.get("Goblin porthole view")
    if m: return m
    m = bpy.data.materials.new("Goblin porthole view"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    out = N("ShaderNodeOutputMaterial"); em = N("ShaderNodeEmission"); em.inputs["Strength"].default_value = 1.15
    tc = N("ShaderNodeTexCoord"); sep = N("ShaderNodeSeparateXYZ"); L(tc.outputs["Generated"], sep.inputs[0])
    ramp = N("ShaderNodeValToRGB"); cr = ramp.color_ramp; cr.interpolation = "EASE"
    stops = ((0.0, (.02, .10, .12)), (.40, (.05, .22, .24)), (.43, (1.0, .55, .20)), (.47, (1.0, .70, .32)),
             (.62, (.95, .42, .22)), (.85, (.40, .20, .32)), (1.0, (.16, .10, .22)))
    cr.elements[0].position, cr.elements[0].color = stops[0][0], (*stops[0][1], 1)
    cr.elements[1].position, cr.elements[1].color = stops[-1][0], (*stops[-1][1], 1)
    for pos, c in stops[1:-1]:
        e = cr.elements.new(pos); e.color = (*c, 1)
    L(sep.outputs[1], ramp.inputs["Fac"])           # the disc is turned to face -y: its generated y runs bottom to top
    # sun glint on the sea: a soft streak under the horizon
    wav = N("ShaderNodeTexWave"); wav.wave_type = "BANDS"; wav.bands_direction = "Y"; wav.inputs["Scale"].default_value = 18
    wav.inputs["Distortion"].default_value = 6; L(tc.outputs["Generated"], wav.inputs["Vector"])
    mask = N("ShaderNodeMapRange"); mask.inputs["From Min"].default_value = .40; mask.inputs["From Max"].default_value = .18
    L(sep.outputs[1], mask.inputs["Value"])
    centre = N("ShaderNodeMath"); centre.operation = "SUBTRACT"; centre.inputs[1].default_value = .5; L(sep.outputs[0], centre.inputs[0])
    ab = N("ShaderNodeMath"); ab.operation = "ABSOLUTE"; L(centre.outputs[0], ab.inputs[0])
    nar = N("ShaderNodeMapRange"); nar.inputs["From Min"].default_value = .16; nar.inputs["From Max"].default_value = .0; L(ab.outputs[0], nar.inputs["Value"])
    g1 = N("ShaderNodeMath"); g1.operation = "MULTIPLY"; L(mask.outputs[0], g1.inputs[0]); L(nar.outputs[0], g1.inputs[1])
    g2 = N("ShaderNodeMath"); g2.operation = "MULTIPLY"; L(g1.outputs[0], g2.inputs[0]); L(wav.outputs["Fac"], g2.inputs[1])
    mix = N("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "ADD"; L(g2.outputs[0], mix.inputs[0])
    L(ramp.outputs["Color"], mix.inputs[6]); mix.inputs[7].default_value = (1.0, .75, .4, 1)
    L(mix.outputs[2], em.inputs["Color"]); L(em.outputs[0], out.inputs["Surface"])
    try: m.cycles.emission_sampling = "NONE"     # a picture in a window, not a lamp: no light-sampling cost
    except Exception: pass
    m.diffuse_color = (1.0, .55, .25, 1)
    return m


def _glass():
    m = bpy.data.materials.get("Goblin dome glass")
    if m: return m
    m = bpy.data.materials.new("Goblin dome glass"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (.95, .92, .80, 1); b.inputs["Roughness"].default_value = .04
    b.inputs["Transmission Weight"].default_value = 1.0; b.inputs["IOR"].default_value = 1.2
    m.diffuse_color = (.9, .9, .85, .3)
    return m


def materials():
    """The set's own painted materials where they exist (newsroom_trading_floor.py), so the new pieces match the room."""
    get = bpy.data.materials.get
    return dict(
        brass=get("GC painted brass") or _mat("Goblin brass", (.55, .33, .10), 1, .42),
        iron=get("GC goblin iron") or _mat("Goblin iron", (.08, .075, .07), .6, .6),
        copper=get("GC painted copper") or _mat("Goblin copper", (.55, .25, .12), 1, .4),
        timber=get("GC desk top wood") or _noisy("Goblin timber", (.20, .10, .045), (.32, .17, .08), 3, stretch=(6, 1, 1)),
        plank=_noisy("Goblin crate wood", (.15, .085, .04), (.24, .14, .065), 4, stretch=(1, 1, 7)),
        stave=_noisy("Goblin barrel wood", (.12, .06, .028), (.19, .10, .045), 4, stretch=(1, 1, 9)),
        rope=_noisy("Goblin rope", (.20, .14, .07), (.32, .23, .12), 30, rough=.9, bump=.6),
        burlap=_noisy("Goblin burlap", (.15, .10, .05), (.24, .17, .085), 60, rough=.95, bump=.5),
        paper=_noisy("Goblin notice paper", (.36, .27, .15), (.50, .40, .23), 6, rough=.9, bump=.08),
        ink=_mat("Goblin notice ink", (.06, .03, .015), 0, .8),
        red=_mat("Goblin valve red", (.26, .025, .015), .3, .45),
        leaf=_noisy("Goblin palm leaf", (.07, .16, .03), (.16, .30, .05), 5, rough=.7, bump=.1),
        gold=get("Coin gold") or _mat("Goblin coin gold", (.95, .62, .16), 1, .28),
        tape=_mat("Goblin ticker tape", (.45, .41, .30), 0, .8),
        basket=_noisy("Goblin wicker", (.17, .11, .05), (.27, .18, .085), 40, rough=.9, bump=.5),
    )


# ------------------------------------------------------------------ geometry helpers
def _add(o, name, mat, parent=None):
    o.name = name; o[TAG] = True
    if mat is not None and o.type in ("MESH", "CURVE", "FONT"):
        o.data.materials.clear(); o.data.materials.append(mat)
    if parent is not None:
        o.parent = parent
    _made.append(o)
    return o


def box(name, loc, dims, mat, parent=None, rot=(0, 0, 0), bevel=.006):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot); o = bpy.context.object
    o.data.transform(Matrix.Diagonal((*dims, 1)))
    if bevel:
        bv = o.modifiers.new("bevel", "BEVEL"); bv.width = min(bevel, min(dims) * .3); bv.segments = 2
    return _add(o, name, mat, parent)


def cyl(name, loc, r, depth, mat, parent=None, rot=(0, 0, 0), verts=24, r2=None):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r, radius2=r if r2 is None else r2, depth=depth, location=loc, rotation=rot)
    o = bpy.context.object
    for p in o.data.polygons: p.use_smooth = len(p.vertices) == 4
    return _add(o, name, mat, parent)


def ring(name, loc, R, r, mat, parent=None, rot=(0, 0, 0), seg=40):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=seg, minor_segments=10, location=loc, rotation=rot)
    o = bpy.context.object; bpy.ops.object.shade_smooth()
    return _add(o, name, mat, parent)


def ball(name, loc, r, mat, parent=None, scale=(1, 1, 1), seg=12):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=max(6, seg // 2), radius=r, location=loc)
    o = bpy.context.object; o.scale = scale; bpy.ops.object.shade_smooth()
    return _add(o, name, mat, parent)


def rod(name, p, q, r, mat, parent=None, verts=12):
    p, q = Vector(p), Vector(q); v = q - p
    o = cyl(name, (p + q) / 2, r, v.length, mat, parent, verts=verts)
    o.rotation_euler = v.to_track_quat("Z", "Y").to_euler()
    return o


def tube(name, pts, r, mat, parent=None):
    """A rope or tape: a bevelled poly curve through world points."""
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r; cu.bevel_resolution = 2
    sp = cu.splines.new("NURBS"); sp.points.add(len(pts) - 1); sp.use_endpoint_u = True; sp.order_u = 3
    for pt, v in zip(sp.points, pts): pt.co = (*v, 1)
    o = bpy.data.objects.new(name, cu); bpy.context.scene.collection.objects.link(o)
    return _add(o, name, mat, parent)


def lathe(name, profile, mat, loc, seg=20, parent=None):
    """Surface of revolution about z from (radius, z) pairs: barrels, sacks, the ticker drum."""
    bm = bmesh.new(); rings = []
    for (r, z) in profile:
        rings.append([bm.verts.new((r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), z)) for k in range(seg)])
    for a, b in zip(rings, rings[1:]):
        for k in range(seg):
            bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    for rr, rev in ((rings[0], True), (rings[-1], False)):
        if profile[0 if rev else -1][0] > 1e-4:
            f = bm.faces.new(rr[::-1] if rev else rr)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.location = loc
    return _add(o, name, mat, parent)


def text(name, body, loc, size, mat, parent=None, font="serif"):
    cu = bpy.data.curves.new(name, "FONT"); cu.body = body; cu.size = size; cu.align_x = "CENTER"; cu.align_y = "CENTER"
    cu.extrude = .0008
    for p in {"serif": ("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", "C:/Windows/Fonts/georgiab.ttf"),
              "sans": ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf")}[font]:
        if os.path.exists(p):
            f = bpy.data.fonts.get(os.path.basename(p)) or bpy.data.fonts.load(p); cu.font = f; break
    o = bpy.data.objects.new(name, cu); bpy.context.scene.collection.objects.link(o)
    o.location = loc; o.rotation_euler = (math.pi / 2, 0, 0)
    return _add(o, name, mat, parent)


def pivot(name, M):
    e = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(e); e[TAG] = True
    e.empty_display_size = .1; e.matrix_world = M; _made.append(e)
    return e


# ------------------------------------------------------------------ the top of the room
def timber_beam(m):
    """A heavy painted timber beam across the top of the back wall, iron straps and rivets, two knee braces."""
    y, z = UPPER_Y - .22, 7.02
    box("Goblin beam", (0, y, z), (10.4, .40, .44), m["timber"], bevel=.02)
    for x in (-4.6, -3.0, -1.15, 1.15, 3.0, 4.6):
        box("Goblin beam strap", (x, y, z), (.10, .43, .47), m["iron"], bevel=.006)
        for dz in (-.14, .14): ball("Goblin beam rivet", (x, y - .22, z + dz), .022, m["brass"], seg=8)
    for s in (-1, 1):
        x0 = s * 3.65
        box("Goblin post", (x0, y + .02, 6.05), (.30, .34, 1.9), m["timber"], bevel=.015)
        brace = box("Goblin knee brace", (x0 - s * .55, y, 6.45), (1.25, .22, .20), m["timber"], rot=(0, s * math.radians(38), 0), bevel=.012)
        box("Goblin brace plate", (x0 - s * .12, y - .12, 6.80), (.28, .03, .28), m["iron"], bevel=.004)
    return y, z


def rope_swags(m, beam_y, beam_z):
    """Rope hung in loose swags along the beam's front from iron hooks, with a knot at every hook."""
    y = beam_y - .25; z = beam_z - .16; hooks = [-4.1, -2.35, -.95, .95, 2.35, 4.1]
    for x in hooks:
        rod("Goblin rope hook", (x, beam_y - .20, z + .04), (x, y, z + .04), .018, m["iron"])
        ball("Goblin rope knot", (x, y, z), .055, m["rope"], scale=(1, 1, 1.3), seg=12)
    for x0, x1 in zip(hooks, hooks[1:]):
        if abs(x0 + x1) < 1e-6 and abs(x0) < 1.0: continue   # leave the middle clear above the ship's wheel
        sag = .22 + .05 * abs(x1 - x0)
        pts = [(x0 + (x1 - x0) * t, y, z - sag * 4 * t * (1 - t)) for t in [i / 8 for i in range(9)]]
        tube("Goblin rope swag", pts, .026, m["rope"])
    # two loose ends hanging at the outer hooks
    for x in (hooks[0], hooks[-1]):
        tube("Goblin rope end", [(x, y, z), (x + .03, y - .02, z - .35), (x - .02, y, z - .7)], .024, m["rope"])


def porthole(m, x, z, k):
    """A brass porthole: thick ring, bolts, a dark iron backing and the harbour view through the glass."""
    y = UPPER_Y - .02; R = .42; face = (math.pi / 2, 0, 0)
    cyl(f"Goblin porthole {k} backing", (x, y + .005, z), R + .14, .03, m["iron"], rot=face, verts=40)
    cyl(f"Goblin porthole {k} view", (x, y - .02, z), R - .02, .01, _harbour(), rot=face, verts=40)
    ring(f"Goblin porthole {k} ring", (x, y - .04, z), R, .07, m["brass"], rot=face)
    ring(f"Goblin porthole {k} ring inner", (x, y - .07, z), R - .06, .025, m["brass"], rot=face)
    for j in range(10):
        a = 2 * math.pi * j / 10
        ball(f"Goblin porthole {k} bolt", (x + (R + .085) * math.cos(a), y - .07, z + (R + .085) * math.sin(a)), .022, m["iron"], seg=8)
    # a hinge and a dog-latch, like a real ship's port
    box(f"Goblin porthole {k} hinge", (x - (R + .12), y - .06, z), (.10, .05, .18), m["brass"])
    box(f"Goblin porthole {k} latch", (x + (R + .12), y - .06, z), (.08, .05, .10), m["brass"])


def ships_wheel(m, x, z):
    """A ship's wheel hung on the back wall between the portholes: wooden rim, eight spokes with handles, brass hub."""
    y = UPPER_Y - .10; R = .46; face = (math.pi / 2, 0, 0)
    ring("Goblin wheel rim", (x, y, z), R, .045, m["timber"], rot=face, seg=48)
    ring("Goblin wheel rim inner", (x, y, z), R * .62, .025, m["timber"], rot=face, seg=40)
    cyl("Goblin wheel hub", (x, y - .02, z), .10, .10, m["brass"], rot=face, verts=24)
    cyl("Goblin wheel cap", (x, y - .08, z), .05, .04, m["brass"], rot=face, verts=16)
    cyl("Goblin wheel mount", (x, y + .06, z), .06, .14, m["iron"], rot=face, verts=12)
    for j in range(8):
        a = 2 * math.pi * j / 8 + math.pi / 8
        d = Vector((math.cos(a), 0, math.sin(a)))
        rod("Goblin wheel spoke", Vector((x, y, z)) + d * .08, Vector((x, y, z)) + d * (R + .02), .022, m["timber"])
        hp = Vector((x, y, z)) + d * (R + .03); he = Vector((x, y, z)) + d * (R + .20)
        rod("Goblin wheel handle", hp, he, .028, m["timber"])
        ball("Goblin wheel handle knob", he, .036, m["timber"], seg=10)


def palm_fronds(m, base, yaw, n=6, seed=1):
    """Palm fronds drooping in from a top corner: each a spine with paired leaflets, one mesh per corner."""
    r = random.Random(seed); bm = bmesh.new()
    for f in range(n):
        ang = yaw + r.uniform(-.55, .55); L = r.uniform(1.9, 2.7); lift = r.uniform(.15, .40); drop = r.uniform(.8, 1.4)
        d = Vector((math.cos(ang), math.sin(ang) * .35, 0)); side = Vector((-d.y, d.x, 0)).normalized()
        spine = []
        for i in range(15):
            t = i / 14
            spine.append(Vector(base) + d * L * t + Vector((0, 0, lift * math.sin(math.pi * t * .8) - drop * t * t)))
        for i in range(1, 14):
            t = i / 14; p0, p1 = spine[i], spine[i + 1]; ll = .55 * (1 - .7 * t) * r.uniform(.85, 1.1)
            for s in (-1, 1):
                tip = p0 + side * s * ll + Vector((0, 0, -ll * (.55 + .4 * t))) + (p1 - p0) * 1.6
                a, b, c = bm.verts.new(p0), bm.verts.new(p1), bm.verts.new(tip)
                bm.faces.new((a, b, c))
        for i in range(14):   # the stem itself, a thin ribbon
            p0, p1 = spine[i], spine[i + 1]; w = .025 * (1 - i / 16)
            v = [bm.verts.new(p0 - side * w), bm.verts.new(p1 - side * w), bm.verts.new(p1 + side * w), bm.verts.new(p0 + side * w)]
            bm.faces.new(v)
    me = bpy.data.meshes.new("Goblin palm fronds"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("Goblin palm fronds", me); bpy.context.scene.collection.objects.link(o)
    _add(o, "Goblin palm fronds", m["leaf"])
    o.data.polygons.foreach_set("use_smooth", [False] * len(o.data.polygons))


def valve(m, x, k):
    """A red hand-wheel valve on the top copper pipe, where wow_look's steam already rises."""
    y = PIPE_Y; z = PIPE_Z
    cyl(f"Goblin valve {k} body", (x, y - .05, z), .05, .10, m["brass"], rot=(math.pi / 2, 0, 0), verts=16)
    rod(f"Goblin valve {k} stem", (x, y - .08, z), (x, y - .18, z), .012, m["iron"])
    ring(f"Goblin valve {k} wheel", (x, y - .18, z), .085, .012, m["red"], rot=(math.pi / 2, 0, 0), seg=28)
    for j in range(4):
        a = math.pi / 4 + j * math.pi / 2
        rod(f"Goblin valve {k} spoke", (x, y - .18, z), (x + .08 * math.cos(a), y - .18, z + .08 * math.sin(a)), .008, m["red"])
    ball(f"Goblin valve {k} cap", (x, y - .19, z), .018, m["brass"], seg=8)


def notice(m, x, z, lines, k, tilt=0.0):
    """A pinned paper notice: torn-edge sheet, a few lines of a goblin merchant's rules, four iron nails. No numbers."""
    y = 2.445; w, h = .78, 1.0
    root = pivot(f"Goblin notice {k}", Matrix.Translation((x, y, z)) @ Matrix.Rotation(tilt, 4, "Y"))
    bm = bmesh.new(); r = random.Random(k * 13 + 3); pts = []
    for i in range(10): pts.append((-w / 2 + w * i / 9, -h / 2 + r.uniform(-.012, .02)))
    for i in range(1, 10): pts.append((w / 2 + r.uniform(-.015, .01), -h / 2 + h * i / 9))
    for i in range(8, -1, -1): pts.append((-w / 2 + w * i / 9, h / 2 + r.uniform(-.02, .008)))
    for i in range(8, 0, -1): pts.append((-w / 2 + r.uniform(-.01, .015), -h / 2 + h * i / 9))
    bm.faces.new([bm.verts.new((u, 0, v)) for (u, v) in pts])
    me = bpy.data.meshes.new(f"Goblin notice {k} sheet"); bm.to_mesh(me); bm.free()
    sheet = bpy.data.objects.new(f"Goblin notice {k} sheet", me); bpy.context.scene.collection.objects.link(sheet)
    _add(sheet, f"Goblin notice {k} sheet", m["paper"], root)
    for (u, v, s, body) in lines:
        text(f"Goblin notice {k} text", body, (u, -.004, v), s, m["ink"], root)
    box(f"Goblin notice {k} rule", (0, -.003, h / 2 - .30), (w * .72, .001, .008), m["ink"], root, bevel=0)
    for u, v in ((-w / 2 + .06, h / 2 - .06), (w / 2 - .06, h / 2 - .06), (-w / 2 + .06, -h / 2 + .06), (w / 2 - .06, -h / 2 + .06)):
        ball(f"Goblin notice {k} nail", (u, -.01, v), .014, m["iron"], root, seg=8)


# ------------------------------------------------------------------ the floor and behind the desk
def crate(m, M, s=(.62, .62, .56), k=0):
    root = pivot(f"Goblin crate {k}", M); w, d, h = s
    box(f"Goblin crate {k} body", (0, 0, h / 2), (w - .03, d - .03, h - .03), m["plank"], root, bevel=.01)
    for dx in (-1, 1):
        for dy in (-1, 1):
            box(f"Goblin crate {k} post", (dx * (w / 2 - .03), dy * (d / 2 - .03), h / 2), (.06, .06, h), m["timber"], root, bevel=.008)
    for zz in (.04, h - .04):
        for dy in (-1, 1): box(f"Goblin crate {k} rail", (0, dy * (d / 2 - .02), zz), (w, .05, .07), m["timber"], root, bevel=.008)
    box(f"Goblin crate {k} brace", (0, -d / 2 + .005, h / 2), (math.hypot(w, h) * .82, .04, .07), m["timber"], root,
        rot=(0, math.atan2(h, w), 0), bevel=.006)
    for dx in (-1, 1):
        for zz in (.05, h - .05):
            box(f"Goblin crate {k} corner", (dx * (w / 2 - .02), -d / 2 - .002, zz), (.10, .012, .10), m["iron"], root, bevel=.003)
    return root


def barrel(m, M, h=.95, r=.36, k=0):
    root = pivot(f"Goblin barrel {k}", M)
    prof = [(r * .82, 0), (r * .93, h * .12), (r, h * .5), (r * .93, h * .88), (r * .82, h)]
    lathe(f"Goblin barrel {k} staves", prof, m["stave"], (0, 0, 0), 24, root)
    cyl(f"Goblin barrel {k} lid", (0, 0, h - .015), r * .78, .03, m["timber"], root, verts=24)
    for zz, rr in ((h * .10, r * .91), (h * .30, r * .985), (h * .70, r * .985), (h * .90, r * .91)):
        ring(f"Goblin barrel {k} hoop", (0, 0, zz), rr, .014, m["iron"], root, seg=32)
    return root


def coin_sack(m, M, s=1.0, k=0, spill=0, seed=0):
    root = pivot(f"Goblin coin sack {k}", M)
    prof = [(0, 0), (.20 * s, .01 * s), (.30 * s, .12 * s), (.31 * s, .26 * s), (.24 * s, .40 * s), (.10 * s, .50 * s), (.08 * s, .55 * s),
            (.12 * s, .64 * s), (.03 * s, .67 * s)]
    lathe(f"Goblin coin sack {k} cloth", prof, m["burlap"], (0, 0, 0), 18, root)
    ring(f"Goblin coin sack {k} tie", (0, 0, .53 * s), .085 * s, .016 * s, m["rope"], root, seg=16)
    r = random.Random(seed)
    for j in range(spill):
        a = r.uniform(-1.2, 1.2) - math.pi / 2; d = r.uniform(.33, .75) * s
        c = cyl(f"Goblin coin sack {k} coin", (d * math.cos(a), d * math.sin(a), .006), .045, .012, m["gold"], root, verts=16)
        c.rotation_euler = (r.uniform(-.25, .25), r.uniform(-.25, .25), 0)
    for j in range(spill // 2):   # a short stack beside the sack
        cyl(f"Goblin coin sack {k} stack", (.38 * s, -.14 * s, .006 + .013 * j), .045, .012, m["gold"], root, verts=16)
    return root


def rope_coil(m, loc, R=.18, turns=4, k=0):
    pts = []
    for i in range(turns * 16 + 1):
        a = 2 * math.pi * i / 16; rr = R * (1 - .10 * i / (turns * 16))
        pts.append((loc[0] + rr * math.cos(a), loc[1] + rr * math.sin(a), loc[2] + .03 + .045 * i / 16))
    tube(f"Goblin rope coil {k}", pts, .028, m["rope"])


def ticker_machine(m, M):
    """A brass stock-ticker under a glass dome on an iron column, its paper tape curling down into a wicker basket.
    The tape carries only dashes, never readable figures."""
    root = pivot("Goblin ticker machine", M)
    lathe("Goblin ticker foot", [(.30, 0), (.30, .06), (.20, .10), (.09, .16), (0, .16)], m["brass"], (0, 0, 0), 24, root)
    cyl("Goblin ticker column", (0, 0, .62), .055, .95, m["iron"], root, verts=16)
    for zz in (.30, .90): ring("Goblin ticker collar", (0, 0, zz), .06, .018, m["brass"], root, seg=20)
    lathe("Goblin ticker table", [(0, 1.08), (.26, 1.08), (.29, 1.11), (.29, 1.16), (0, 1.16)], m["brass"], (0, 0, 0), 28, root)
    cyl("Goblin ticker drum", (0, 0, 1.27), .14, .22, m["brass"], root, verts=24)
    cyl("Goblin ticker spool", (0, -.02, 1.43), .06, .20, m["tape"], root, rot=(0, math.pi / 2, 0), verts=16)
    for s in (-1, 1): cyl("Goblin ticker spool cheek", (s * .105, -.02, 1.43), .085, .012, m["brass"], root, rot=(0, math.pi / 2, 0), verts=20)
    for j in range(3):
        g = cyl("Goblin ticker gear", (-.05 + .07 * j, -.12, 1.25 + .05 * (j % 2)), .045 - .01 * (j % 2), .02, m["brass"], root,
                rot=(math.pi / 2, 0, .3 * j), verts=12)
    lathe("Goblin ticker dome", [(.27, 1.16), (.27, 1.40), (.24, 1.55), (.17, 1.65), (.08, 1.70), (0, 1.715)], _glass(), (0, 0, 0), 28, root)
    ball("Goblin ticker finial", (0, 0, 1.74), .03, m["brass"], root, seg=10)
    # the tape: out of a slot at the front, down and away in a few loose loops into the basket
    w = root.matrix_world
    pts = [w @ Vector(p) for p in ((0, -.28, 1.20), (0, -.42, 1.05), (.05, -.48, .78), (-.06, -.50, .58), (.04, -.56, .42),
                                    (-.07, -.52, .30), (.03, -.60, .24))]
    t = tube("Goblin ticker tape", [tuple(p) for p in pts], .004, m["tape"])
    t.data.extrude = .018; t.data.bevel_depth = .002
    lathe("Goblin ticker basket", [(0, 0), (.15, 0), (.20, .02), (.24, .22), (.25, .24)], m["basket"],
          (0, 0, 0), 20, pivot("Goblin ticker basket root", w @ Matrix.Translation((0, -.60, 0))))
    ring("Goblin ticker basket rim", w @ Vector((0, -.60, .24)), .25, .02, m["basket"], seg=24)


# ------------------------------------------------------------------ build
def apply(scene=None):
    """Build everything; returns a short report. Never stops a show: wow_look runs it inside its own guard."""
    if os.environ.get("GOLDCANDLE_GOBLIN_DECOR", "1") == "0":
        return "off (GOLDCANDLE_GOBLIN_DECOR=0)"
    import desk_life
    scene = scene or bpy.context.scene; arc = desk_life.desk_arc(scene); m = materials(); _made.clear(); report = {}
    by, bz = timber_beam(m)
    rope_swags(m, by, bz)
    for k, x in enumerate((-2.25, 2.25)): porthole(m, x, 5.95, k)
    ships_wheel(m, 0.0, 6.05)
    palm_fronds(m, (-4.0, 2.25, 7.15), -.25, 7, seed=3)
    palm_fronds(m, (4.0, 2.25, 7.15), math.pi + .25, 7, seed=8)
    for k, x in enumerate((-.42, .36)): valve(m, x, k)   # .36 clears the wow_look lantern in Zip's shot
    notice(m, -2.70, 4.62, [(0, .36, .17, "WANTED"), (0, .20, .075, "SHINY THINGS"), (0, .05, .075, "OF ANY KIND"),
                            (0, -.13, .060, "PAID IN GOLD"), (0, -.25, .060, "NO QUESTIONS"), (0, -.40, .042, "ASK AT THE DESK")], 0, .04)
    notice(m, 2.62, 4.62, [(0, .36, .15, "NOTICE"), (0, .17, .068, "NO CREDIT"), (0, .04, .068, "NO REFUNDS"),
                           (0, -.09, .068, "NO HAGGLING"), (0, -.22, .056, "BEFORE NOON"), (0, -.40, .040, "BY ORDER OF THE HOUSE")], 1, -.05)
    # floor corners of the wide shot, outside the desk's wings and below its top
    T = lambda x, y, rz=0.0: Matrix.Translation((x, y, 0)) @ Matrix.Rotation(rz, 4, "Z")
    crate(m, T(-1.62, -3.05, .35), k=0)
    crate(m, T(-1.58, -3.08, .22) @ Matrix.Translation((0, 0, .56)), s=(.50, .50, .42), k=1)
    rope_coil(m, (-1.56, -3.06, .98), k=0)
    coin_sack(m, T(-1.05, -3.25, .4), .9, 0, spill=6, seed=2)
    barrel(m, T(2.12, -3.0), k=0)
    coin_sack(m, T(1.55, -3.25, -.3), 1.0, 1, spill=8, seed=5)
    coin_sack(m, T(1.95, -3.45, .6), .75, 2, spill=0)
    # behind the desk's ends: barrels and a crate at each side of the room
    barrel(m, T(-3.05, .95), k=1); barrel(m, T(-2.55, 1.25, .5), h=.80, r=.31, k=2)
    crate(m, T(-3.15, .35, .2), s=(.55, .55, .50), k=2)
    barrel(m, T(2.95, .85), k=4); crate(m, T(3.10, .25, -.3), s=(.55, .55, .50), k=5)
    # against the screen wall: the ticker machine just left of Zip's spot (stand_wall.STAND_X 1.18), crates and a
    # barrel beside it. In the room shot they sit behind the desk; in Zip's own shot they fill the wall's empty foot.
    ticker_machine(m, T(.42, 2.0, .25))
    crate(m, T(-1.05, 2.18, .15), s=(.60, .50, .55), k=3)
    coin_sack(m, T(-1.0, 2.10) @ Matrix.Translation((0, 0, .55)), .7, 3, spill=0)
    crate(m, T(2.15, 2.20, -.2), s=(.55, .45, .48), k=4)
    barrel(m, T(-.40, 2.22), h=.85, r=.30, k=3)
    report["desk arc"] = (round(arc["cx"], 2), round(arc["cy"], 2))
    report["objects"] = sum(1 for o in _made if o.type in ("MESH", "CURVE", "FONT"))
    dg = bpy.context.evaluated_depsgraph_get()
    report["faces"] = sum(len(o.evaluated_get(dg).data.polygons) for o in _made if o.type == "MESH")
    print("GOBLIN DECOR", report, flush=True)
    return report
