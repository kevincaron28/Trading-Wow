"""Desk props for the Price Alert and Faction Gap title cards, modelled here from plain shapes (Blender's Python package,
free). No game art, no emblems. python studio3d/cover_props.py bell|scales out.png [height]"""
import bpy, math, sys, random
from mathutils import Vector
what, out, px = sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 900
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; random.seed(4)

def mat(name, color, metal=1.0, rough=.25, emit=0, glass=False):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Metallic"].default_value = metal; b.inputs["Roughness"].default_value = rough
    if emit: b.inputs["Emission Color"].default_value = (*color, 1); b.inputs["Emission Strength"].default_value = emit
    if glass: b.inputs["Transmission Weight"].default_value = .6
    if metal and not emit:   # small scratches and tarnish, so the metal doesn't look like plastic
        n = m.node_tree.nodes; l = m.node_tree.links
        t = n.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value = 9; t.inputs["Detail"].default_value = 8
        r = n.new("ShaderNodeMapRange"); r.inputs["To Min"].default_value = rough * .6; r.inputs["To Max"].default_value = rough * 2.1
        l.new(t.outputs["Fac"], r.inputs["Value"]); l.new(r.outputs["Result"], b.inputs["Roughness"])
        bp = n.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .06; l.new(t.outputs["Fac"], bp.inputs["Height"]); l.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m

BRASS = mat("brass", (.83, .47, .12)); DARK = mat("dark", (.30, .15, .05), 1, .4); GOLD = mat("gold", (1, .62, .12), 1, .18)
WOOD = mat("wood", (.09, .03, .012), 0, .35); RED = mat("red", (.62, .015, .015), .3, .25); BLUE = mat("blue", (.015, .09, .62), .3, .25)
LAMP = mat("lamp", (.9, .004, .002), 0, .12, .55)

def lathe(profile, m, loc=(0, 0, 0), rot=(0, 0, 0), steps=96, solid=0):
    v, f, n = [], [], len(profile)
    for i in range(steps):
        a = 2 * math.pi * i / steps
        v += [(r * math.cos(a), r * math.sin(a), z) for r, z in profile]
    for i in range(steps):
        for j in range(n - 1): f.append((i * n + j, (i + 1) % steps * n + j, (i + 1) % steps * n + j + 1, i * n + j + 1))
    me = bpy.data.meshes.new("l"); me.from_pydata(v, [], f); me.update(); o = bpy.data.objects.new("l", me); sc.collection.objects.link(o)
    o.location = loc; o.rotation_euler = rot; me.materials.append(m)
    bpy.context.view_layer.objects.active = o; o.select_set(True); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=1e-4); bpy.ops.mesh.normals_make_consistent(); bpy.ops.object.mode_set(mode="OBJECT"); bpy.ops.object.shade_smooth_by_angle(angle=.6); o.select_set(False)
    if solid: s = o.modifiers.new("s", "SOLIDIFY"); s.thickness = solid
    return o

def rod(a, b, r, m):
    a, b = Vector(a), Vector(b); d = b - a
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d.length, location=(a + b) / 2, vertices=32)
    o = bpy.context.object; o.rotation_euler = d.to_track_quat("Z", "Y").to_euler(); o.data.materials.append(m); bpy.ops.object.shade_smooth_by_angle(angle=.6); return o

def ball(loc, r, m):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=48, ring_count=24); o = bpy.context.object; o.data.materials.append(m); bpy.ops.object.shade_smooth(); return o

def coin(loc, rot):
    c = lathe([(0, 0), (.125, 0), (.13, .008), (.145, .008), (.155, .0), (.155, .045), (.145, .052), (.13, .052), (.125, .044), (0, .044)], GOLD, loc, rot, 48); return c

def bell():
    lathe([(0, 0), (.95, 0), (1, .05), (1, .16), (.92, .22), (.5, .24), (0, .24)], WOOD); lathe([(1.0, .17), (1.03, .2), (.97, .25), (.9, .23)], BRASS)
    for s in (-1, 1): rod((s * .86, 0, .2), (s * .86, 0, 2.12), .065, BRASS); ball((s * .86, 0, 2.12), .12, BRASS); ball((s * .86, 0, .28), .11, BRASS)
    rod((-.86, 0, 2.12), (.86, 0, 2.12), .06, BRASS)
    t = math.radians(20); p = Vector((0, 0, 2.12))
    def at(v): x, z = v; return p + Vector((x * math.cos(t) + z * math.sin(t), 0, -x * math.sin(t) + z * math.cos(t)))
    pr = [(.0, -.16), (.16, -.17), (.27, -.24), (.33, -.38), (.36, -.62), (.40, -.86), (.48, -1.06), (.60, -1.22), (.68, -1.30), (.69, -1.36), (.64, -1.38), (.56, -1.32), (.42, -1.1), (.34, -.8), (.28, -.4), (.0, -.26)]
    lathe(pr, BRASS, p, (0, t, 0)); 
    for z, r in ((-.92, .425), (-1.2, .59)): lathe([(r, z - .02), (r + .035, z), (r, z + .02)], DARK, p, (0, t, 0))
    rod(at((0, 0)), at((0, -.2)), .07, DARK); q = at((-.16, -1.42)); rod(at((0, -.4)), q, .03, DARK); ball(q, .13, DARK)
    # the red signal lamp on top
    lathe([(0, 0), (.3, 0), (.33, .05), (.28, .11), (0, .11)], BRASS, (0, 0, 2.17)); lathe([(.21, 0), (.24, .1), (.24, .3), (.18, .42), (.08, .48), (0, .49)], LAMP, (0, 0, 2.27))
    for i in range(6): a = i * math.pi / 3 + .3; rod((.27 * math.cos(a), .27 * math.sin(a), 2.26), (.27 * math.cos(a), .27 * math.sin(a), 2.62), .016, BRASS)
    lathe([(.25, 0), (.29, .02), (.25, .04)], BRASS, (0, 0, 2.62))
    bpy.ops.object.light_add(type="POINT", location=(0, -.6, 2.5)); bpy.context.object.data.energy = 9; bpy.context.object.data.color = (1, .08, .03)
    return (0, 0, 1.38), 3.0

def scales():
    lathe([(0, 0), (.72, 0), (.76, .05), (.74, .14), (.5, .2), (.22, .28), (.12, .42), (0, .42)], BRASS)
    lathe([(.09, .4), (.13, .5), (.08, .62), (.065, 1.3), (.075, 1.9), (.13, 2.0), (.08, 2.1), (.07, 2.36), (0, 2.38)], BRASS); ball((0, 0, 2.5), .15, GOLD)
    t = math.radians(11); L = 1.18; c = Vector((0, -.02, 2.3))
    for s, enamel, n, H in ((-1, RED, 26, 1.12), (1, BLUE, 7, 1.12)):
        e = c + Vector((s * L * math.cos(t), 0, s * L * math.sin(t)))       # the left pan (more coins) hangs lower
        rod(c, e, .045, BRASS); m = (c + e) / 2; ball(m, .075, BRASS); ball(e, .09, BRASS)
        o = lathe([(0, .0), (.17, .0), (.2, .02), (.2, .07), (.17, .09), (0, .09)], BRASS, e + Vector((0, -.05, 0)), (math.pi / 2, 0, 0)); lathe([(0, 0), (.15, 0), (.13, .04), (0, .055)], enamel, e + Vector((0, -.135, 0)), (math.pi / 2, 0, 0))
        b = e - Vector((0, 0, H)); R = .6
        for i in range(4):
            a = i * math.pi / 2 + math.pi / 4; q = b + Vector((R * .97 * math.cos(a), R * .97 * math.sin(a), 0)); d = q - e; k = 22
            for j in range(k):   # chain links
                x = e + d * ((j + .5) / k); bpy.ops.mesh.primitive_torus_add(major_radius=.027, minor_radius=.008, location=x, major_segments=16, minor_segments=8)
                g = bpy.context.object; g.scale = (1, 1, 1); g.rotation_euler = (d.to_track_quat("X", "Z").to_matrix().to_4x4() @ __import__("mathutils").Matrix.Rotation(math.pi / 2 * (j % 2), 4, "X")).to_euler(); g.data.materials.append(BRASS)
        lathe([(0, -.2), (.25, -.18), (.45, -.1), (.57, 0), (.61, .02), (.63, 0), (.6, -.04), (.47, -.15), (.26, -.235), (0, -.255)], BRASS, b)
        lathe([(.605, -.03), (.645, -.01), (.645, .015), (.605, .03)], enamel, b)
        for i in range(n):
            a = random.random() * 6.28; lay = i / n; r = .36 * (1 - lay * .75) * math.sqrt(random.random()); coin(b + Vector((r * math.cos(a), r * math.sin(a), -.12 + (i * .021 if n > 9 else i * .02))), (random.uniform(-.3, .3), random.uniform(-.3, .3), 0))
    return (0, 0, 1.3), 3.05

centre, span = bell() if what == "bell" else scales()
def area(loc, e, col, size):
    bpy.ops.object.light_add(type="AREA", location=loc); o = bpy.context.object; o.data.energy = e; o.data.color = col; o.data.size = size
    o.rotation_euler = (Vector(centre) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
area((-3, -4, 5), 260, (1, .8, .55), 1.6); area((4, -2, 3.5), 150, (1, .6, .3), 1); area((0, 3.5, 4), 260, (1, .62, .3), 2)
if what == "scales": area((-4, -1, 1.5), 130, (1, .1, .06), 1.2); area((4, -1, 1.5), 150, (.1, .3, 1), 1.2)
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; nt = w.node_tree   # a warm striped room to reflect
g = nt.nodes.new("ShaderNodeTexNoise"); g.inputs["Scale"].default_value = 3.5; rmp = nt.nodes.new("ShaderNodeValToRGB"); rmp.color_ramp.elements[0].position = .42; rmp.color_ramp.elements[0].color = (.012, .006, .003, 1); rmp.color_ramp.elements[1].position = .7; rmp.color_ramp.elements[1].color = (.9, .45, .16, 1)
tc = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(tc.outputs["Generated"], g.inputs["Vector"]); nt.links.new(g.outputs["Fac"], rmp.inputs["Fac"]); nt.links.new(rmp.outputs["Color"], nt.nodes["Background"].inputs["Color"]); nt.nodes["Background"].inputs["Strength"].default_value = .7
cam = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cam); sc.collection.objects.link(co); sc.camera = co; cam.lens = 70
W = 1.0 if what == "bell" else 1.2; fov = 2 * math.atan(18 / 70); D = (span * max(1, W)) / (2 * math.tan(fov / 2)) * 1.05
co.location = Vector(centre) + Vector((0, -D * math.cos(.16), D * math.sin(.16))); co.rotation_euler = (Vector(centre) - co.location).to_track_quat("-Z", "Y").to_euler()
sc.render.engine = "CYCLES"; sc.cycles.samples = 64; sc.cycles.use_denoising = True; sc.render.film_transparent = True; sc.render.threads_mode = "FIXED"; sc.render.threads = 2
sc.render.resolution_x = int(px * W); sc.render.resolution_y = px; sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"; sc.render.filepath = out; bpy.ops.render.render(write_still=True)
