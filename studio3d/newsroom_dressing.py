"""Warm, lived-in goblin market newsroom around Grix (Claude, motion + set session, Dec 18).

Called at the end of newsroom_grix.py, after grix_materials.apply() and before grix_hd.apply():
    import newsroom_dressing; newsroom_dressing.apply(head_world, cameras)

Kevin: the look is still sloppy. The set read as a cold, empty blue TV studio. This turns it into an
in-game goblin trading floor while keeping the same layout contract (desk counter, video wall, cameras):
* warm palette: cyan practicals become amber, the walls pick up warm wash and a gold glow behind Grix
  so his silhouette separates from the wall;
* depth: brass-and-wood shelves with coin sacks, crates and glowing potion bottles at the sides,
  hanging lanterns between Grix and the wall (soft bokeh in the close-up), copper pipes, a brass
  balance scale and a ledger on the desk;
* lighting: warm key, golden rim, cool-ish fill kept low for contrast, lantern practicals.
All geometry is original and procedural (no game assets, no downloaded textures). No fictional data:
nothing here shows a number or a chart.
"""
import bpy, math, random
from mathutils import Vector

RND = random.Random(1813)


def _mat(name, c, metal=0.0, rough=.45, emit=0.0, emit_c=None, alpha=None, trans=0.0):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*c, 1); b.inputs["Metallic"].default_value = metal; b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*(emit_c or c), 1); b.inputs["Emission Strength"].default_value = emit
    if trans:
        b.inputs["Transmission Weight"].default_value = trans; b.inputs["IOR"].default_value = 1.45
    return m


def _wood(name="Warm oak plank"):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; n, l = nt.nodes, nt.links
    b = n.get("Principled BSDF")
    tc = n.new("ShaderNodeTexCoord"); mp = n.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.0, 14.0, 1.0)
    wave = n.new("ShaderNodeTexWave"); wave.wave_type = "BANDS"; wave.inputs["Scale"].default_value = 3.2
    wave.inputs["Distortion"].default_value = 6.0; wave.inputs["Detail"].default_value = 3.0
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (.16, .07, .025, 1); ramp.color_ramp.elements[1].color = (.36, .17, .06, 1)
    l.new(tc.outputs["Object"], mp.inputs["Vector"]); l.new(mp.outputs["Vector"], wave.inputs["Vector"])
    l.new(wave.outputs["Fac"], ramp.inputs["Fac"]); l.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = .55
    bump = n.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = .08
    l.new(wave.outputs["Fac"], bump.inputs["Height"]); l.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def _new(o, name, m):
    o.name = name
    if m: o.data.materials.append(m)
    o["goldcandle_dressing"] = True
    return o


def cube(name, loc, dims, m, rot=(0, 0, 0), bev=.01):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot); o = bpy.context.object; o.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bev:
        md = o.modifiers.new("Bevel", "BEVEL"); md.width = bev; md.segments = 2
    return _new(o, name, m)


def cyl(name, loc, r, depth, m, verts=24, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    o = bpy.context.object; bpy.ops.object.shade_smooth(); return _new(o, name, m)


def sphere(name, loc, scale, m, seg=20):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, location=loc); o = bpy.context.object
    o.scale = scale; bpy.ops.object.shade_smooth(); return _new(o, name, m)


def point_light(name, loc, energy, color, size=.08):
    bpy.ops.object.light_add(type="POINT", location=loc); o = bpy.context.object
    o.data.energy = energy; o.data.color = color; o.data.shadow_soft_size = size; o.name = name; o["goldcandle_dressing"] = True
    return o


def area_light(name, loc, target, energy, size, color):
    bpy.ops.object.light_add(type="AREA", location=loc); o = bpy.context.object
    o.data.energy = energy; o.data.size = size; o.data.shape = "DISK"; o.data.color = color; o.name = name
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); o["goldcandle_dressing"] = True
    return o


# ------------------------------------------------------------------ palette and light
def warm_palette():
    """Cyan practicals become amber; light strips burn warmer; the world gets a dim warm tint."""
    for m in bpy.data.materials:
        if not m.use_nodes: continue
        b = m.node_tree.nodes.get("Principled BSDF")
        if not b: continue
        if m.name.startswith(("Backlit cyan", "Muted sapphire")):
            b.inputs["Base Color"].default_value = (.42, .20, .05, 1)
            b.inputs["Emission Color"].default_value = (1.0, .52, .16, 1)
            b.inputs["Emission Strength"].default_value = 1.6 if m.name.startswith("Backlit") else .25
        if m.name.startswith("Gold light strip"):
            b.inputs["Emission Strength"].default_value = 2.2
    w = bpy.context.scene.world
    if w:
        w.use_nodes = True; bg = w.node_tree.nodes.get("Background")
        if bg: bg.inputs["Color"].default_value = (.035, .022, .014, 1); bg.inputs["Strength"].default_value = .6


def _tint(m, rgb, fac=1.0):
    """Recolour a material's base colour to a warm tone, through a multiply node when a texture feeds it."""
    if m is None or not m.use_nodes: return
    nt = m.node_tree; b = nt.nodes.get("Principled BSDF")
    if b is None: return
    inp = b.inputs["Base Color"]
    if not inp.is_linked:
        c = inp.default_value; inp.default_value = (*(c[i] * (1 - fac) + rgb[i] * fac for i in range(3)), 1); return
    src = inp.links[0].from_socket
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"; mix.inputs[0].default_value = fac
    nt.links.new(src, mix.inputs[6]); mix.inputs[7].default_value = (*rgb, 1); nt.links.new(mix.outputs[2], inp)


def warm_panels():
    """Navy walls become dark lacquered mahogany and oxblood; the video wall glass turns smoky amber-black."""
    for name, rgb in (("Midnight navy", (.075, .03, .018)), ("Embossed satin navy", (.12, .035, .025)),
                      ("Dark brushed panel", (.06, .035, .022)), ("Dark blue fabric", (.16, .05, .03)),
                      ("Studio acoustic panel", (.12, .06, .035)), ("Screen substrate", (.018, .015, .013))):
        _tint(bpy.data.materials.get(name), rgb, 1.0 if name != "Dark brushed panel" else .85)


def relight(H):
    hx, hy, hz = H
    for o in bpy.data.objects:
        if o.type != "LIGHT": continue
        if o.name == "Key": o.data.color = (1.0, .82, .62); o.data.energy *= 1.12
        elif o.name == "Fill": o.data.color = (.80, .84, .95); o.data.energy *= .62
        elif o.name == "Rim": o.data.color = (1.0, .74, .38); o.data.energy *= 1.25
        elif o.name in ("Wall wash left", "Wall wash right", "Low wall gradient", "Backdrop"):
            o.data.color = (1.0, .62, .30); o.data.energy *= 1.6
        elif o.name == "Lantern":
            o.data.color = (1.0, .64, .30)
    # A warm kicker from low on the counter (desk-lamp bounce) and a golden halo on the wall behind him.
    area_light("Desk bounce", (hx, hy - 1.15, hz - .95), (hx, hy, hz - .15), 70, 1.6, (1.0, .70, .40))


# ------------------------------------------------------------------ props
def lantern(name, loc, brass, glass, scale=1.0, light=60):
    x, y, z = loc; s = scale
    cyl(name + " chain", (x, y, z + .55 * s), .006 * s, 1.0 * s, brass, 8)
    cyl(name + " cap", (x, y, z + .14 * s), .085 * s, .05 * s, brass, 24)
    cyl(name + " base", (x, y, z - .14 * s), .075 * s, .04 * s, brass, 24)
    cyl(name + " glass", (x, y, z), .065 * s, .24 * s, glass, 24)
    # a small flame inside: the only hot spot, so AgX keeps the glass amber instead of burning it to white
    flame = _mat("Lantern flame", (1.0, .42, .08), 0, .5, 7.0, (1.0, .38, .06))
    sphere(name + " flame", (x, y, z - .02 * s), (.022 * s, .022 * s, .045 * s), flame, 12)
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        cyl(name + " bar", (x + .07 * s * math.cos(a), y + .07 * s * math.sin(a), z), .006 * s, .27 * s, brass, 8)
    point_light(name + " light", (x, y, z), light, (1.0, .55, .22), .04 * s)


def coin_pile(name, loc, gold, n=26, r=.12):
    x, y, z = loc
    for k in range(n):
        a = RND.uniform(0, 6.28); d = r * math.sqrt(RND.random()); h = (1 - d / r) * r * .9
        cyl(name, (x + d * math.cos(a), y + d * math.sin(a), z + .006 + h * RND.random()), .028, .007, gold, 20,
            (RND.uniform(-.5, .5), RND.uniform(-.5, .5), 0))


def sack(name, loc, cloth, rope, s=1.0):
    x, y, z = loc
    sphere(name, (x, y, z + .13 * s), (.13 * s, .12 * s, .14 * s), cloth)
    sphere(name + " neck", (x, y, z + .27 * s), (.05 * s, .05 * s, .045 * s), cloth, 12)
    cyl(name + " tie", (x, y, z + .245 * s), .052 * s, .018 * s, rope, 16)


def bottle(name, loc, glass, liquid, s=1.0):
    x, y, z = loc
    sphere(name + " body", (x, y, z + .07 * s), (.06 * s, .06 * s, .07 * s), glass, 16)
    sphere(name + " potion", (x, y, z + .06 * s), (.052 * s, .052 * s, .05 * s), liquid, 14)
    cyl(name + " neck", (x, y, z + .16 * s), .018 * s, .08 * s, glass, 12)
    cyl(name + " cork", (x, y, z + .205 * s), .02 * s, .025 * s, _mat("Cork", (.35, .2, .09), 0, .8), 10)


def shelf_unit(side, x, y, z0, rot_z, mats):
    """A wall shelf with three boards: coin sacks, crates, potions and coin piles."""
    wood, brass, gold, cloth, rope, glass, pots = mats
    for k in range(3):
        z = z0 + k * .62
        cube("Shelf board", (x, y, z), (1.5, .36, .045), wood, (0, 0, rot_z))
        cube("Shelf brass lip", (x - math.sin(rot_z) * .18, y - math.cos(rot_z) * .18, z + .02), (1.52, .02, .035), brass, (0, 0, rot_z))
    for dx in (-.74, .74):
        cube("Shelf upright", (x + dx * math.cos(rot_z), y + dx * math.sin(rot_z), z0 + .62), (.06, .36, 1.42), wood, (0, 0, rot_z))
    def at(u, k, h=0.0):
        return (x + u * math.cos(rot_z), y + u * math.sin(rot_z), z0 + k * .62 + .025 + h)
    sack("Coin sack", at(-.45, 0), cloth, rope, 1.1); sack("Coin sack", at(-.18, 0), cloth, rope, .85)
    coin_pile("Shelf coins", at(.35, 0), gold, 22, .14)
    for u in (-.5, -.3, -.1, .12):
        bottle("Potion", at(u, 1), glass, pots[RND.randrange(len(pots))], RND.uniform(.85, 1.15))
    cube("Crate", at(.45, 1, .12), (.3, .26, .24), wood, (0, 0, rot_z + .08))
    coin_pile("Shelf coins", at(-.35, 2), gold, 16, .11)
    sack("Coin sack", at(.25, 2), cloth, rope, .9)


def pipes(copper, brass):
    for side in (-1, 1):
        x = side * 3.0
        cyl("Copper pipe", (x, 2.35, 3.2), .045, 5.6, copper, 20)
        cyl("Copper pipe elbow run", (side * 2.35, 2.35, 5.95), .045, 1.3, copper, 20, (0, math.pi / 2, 0))
        for z in (1.4, 2.7, 4.0, 5.3):
            cyl("Pipe clamp", (x, 2.35, z), .06, .05, brass, 20)
        cyl("Pressure gauge", (x - side * .02, 2.27, 2.05), .085, .03, brass, 32, (math.pi / 2, 0, 0))
        cyl("Gauge face", (x - side * .02, 2.252, 2.05), .07, .006, _mat("Gauge face", (.85, .78, .6), 0, .4), 32, (math.pi / 2, 0, 0))


def desk_props(H, gold, brass, wood):
    """A brass balance scale and a leather ledger on the counter, clear of Grix's hands."""
    top = 1.14 + .17 / 2
    x, y = 1.05, -.72
    cyl("Scale base", (x, y, top + .015), .09, .03, brass, 32)
    cyl("Scale post", (x, y, top + .2), .012, .36, brass, 12)
    cyl("Scale beam", (x, y, top + .38), .008, .42, brass, 8, (0, math.pi / 2, 0))
    for dx, dz in ((-.2, .02), (.2, -.02)):
        cyl("Scale pan", (x + dx, y, top + .25 + dz), .075, .012, brass, 32)
        for k in range(3):
            a = k * 2 * math.pi / 3
            p = Vector((x + dx + .06 * math.cos(a), y + .06 * math.sin(a), top + .25 + dz))
            q = Vector((x + dx, y, top + .38))
            v = q - p
            bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=.0025, depth=v.length, location=(p + q) / 2)
            o = bpy.context.object; o.rotation_euler = v.to_track_quat("Z", "Y").to_euler(); _new(o, "Scale string", brass)
    coin_pile("Scale coins", (x - .2, y, top + .26), gold, 7, .04)
    leather = _mat("Ledger leather", (.17, .045, .03), 0, .6)
    paper = _mat("Ledger paper", (.86, .78, .6), 0, .7)
    cube("Ledger cover", (-1.0, -.78, top + .012), (.42, .3, .02), leather, (0, 0, .18), .006)
    cube("Ledger pages", (-1.0, -.78, top + .028), (.4, .28, .014), paper, (0, 0, .18), .002)
    cyl("Quill", (-.86, -.66, top + .05), .004, .3, _mat("Quill", (.9, .85, .75), 0, .5), 6, (0, math.radians(80), .9))


def market_board():
    """The video wall becomes an old exchange board: rows of warm lit slots, no figures. Out of focus behind Grix
    it reads as soft amber bokeh; in the wide it reads as a trading-floor board."""
    wall = bpy.data.objects.get("Market video wall")
    if wall is None: return
    loc = wall.matrix_world.translation; dims = wall.dimensions; sx, sz = dims.x * .97, dims.z * .92
    m = bpy.data.materials.new("Exchange board slots"); m.use_nodes = True; nt = m.node_tree; n, l = nt.nodes, nt.links
    for x in list(n): n.remove(x)
    out = n.new("ShaderNodeOutputMaterial"); em = n.new("ShaderNodeEmission"); tc = n.new("ShaderNodeTexCoord")
    metres = n.new("ShaderNodeMapping"); metres.inputs["Scale"].default_value = (sx, sz, 1.0)
    br = n.new("ShaderNodeTexBrick"); br.offset = .5; br.offset_frequency = 2; br.squash = 1.0
    br.inputs["Scale"].default_value = 1.0; br.inputs["Mortar Size"].default_value = .05; br.inputs["Brick Width"].default_value = .36
    br.inputs["Row Height"].default_value = .13; br.inputs["Bias"].default_value = .35
    br.inputs["Color1"].default_value = (1.0, .58, .18, 1); br.inputs["Color2"].default_value = (.07, .035, .015, 1)
    br.inputs["Mortar"].default_value = (.004, .003, .002, 1)
    noise = n.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 2.5
    mix = n.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"; mix.inputs[0].default_value = .45
    grad = n.new("ShaderNodeTexGradient"); grad.gradient_type = "SPHERICAL"; mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.3, 2.2, 1.0)
    mul = n.new("ShaderNodeMath"); mul.operation = "MULTIPLY_ADD"; mul.inputs[1].default_value = .9; mul.inputs[2].default_value = .15
    l.new(tc.outputs["Object"], metres.inputs["Vector"]); l.new(metres.outputs["Vector"], br.inputs["Vector"])
    l.new(metres.outputs["Vector"], noise.inputs["Vector"])
    l.new(br.outputs["Color"], mix.inputs[6]); l.new(noise.outputs["Color"], mix.inputs[7])
    l.new(tc.outputs["Object"], mp.inputs["Vector"]); l.new(mp.outputs["Vector"], grad.inputs["Vector"])
    l.new(grad.outputs["Fac"], mul.inputs[0]); l.new(mul.outputs[0], em.inputs["Strength"])
    l.new(mix.outputs[2], em.inputs["Color"]); l.new(em.outputs[0], out.inputs["Surface"])
    bpy.ops.mesh.primitive_plane_add(size=1, location=(loc.x, loc.y - dims.y / 2 - .006, loc.z), rotation=(math.pi / 2, 0, 0))
    o = bpy.context.object; o.scale = (sx, sz, 1); _new(o, "Exchange board", m)
    o.visible_shadow = False


def apply(H, cams=None):
    H = Vector(H)
    warm_palette(); warm_panels(); relight(H)
    wood = _wood(); brass = bpy.data.materials.get("Cog brass") or _mat("Dressing brass", (.62, .38, .1), .9, .35)
    gold = bpy.data.materials.get("Coin gold") or _mat("Dressing gold", (.95, .62, .16), 1.0, .28)
    copper = _mat("Aged copper", (.55, .22, .10), .9, .38)
    cloth = _mat("Burlap sack", (.36, .25, .13), 0, .85)
    rope = _mat("Sack rope", (.5, .38, .2), 0, .8)
    glass = _mat("Bottle glass", (.85, .9, .85), 0, .05, trans=1.0)
    pots = [_mat("Potion green", (.2, .9, .25), 0, .2, 3.0, (.25, 1.0, .3)), _mat("Potion red", (.9, .1, .08), 0, .2, 2.5, (1.0, .15, .1)),
            _mat("Potion blue", (.15, .35, 1.0), 0, .2, 2.5, (.2, .45, 1.0)), _mat("Potion amber", (1.0, .55, .1), 0, .2, 2.5)]
    mats = (wood, brass, gold, cloth, rope, glass, pots)
    for side in (-1, 1):
        shelf_unit(side, side * 2.15, 2.30, 1.25, 0.0, mats)
    pipes(copper, brass)
    desk_props(H, gold, brass, wood)
    market_board()
    lglass = _mat("Lantern glass", (.02, .01, .005), 0, .35, 2.0, (1.0, .42, .06))  # dark base: the lamp inside must not burn it white
    hx, hy, hz = H
    # two lanterns just past his ear tips in the close-up (soft bokeh at f/2.2), two wider ones for the wide shot
    for (x, y, z, s) in ((-.62, hy + 1.7, hz + .5, .9), (.66, hy + 1.9, hz + .42, .9), (-2.4, hy + .4, hz + .9, 1.1),
                         (2.55, hy + .2, hz + .8, 1.1)):
        lantern("Hanging lantern", (x, y, z), brass, lglass, s, 45)
    n = sum(1 for o in bpy.data.objects if o.get("goldcandle_dressing"))
    print("DRESSING warm goblin market newsroom:", n, "objects", flush=True)
    return n
