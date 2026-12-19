"""Thumbnail portraits of Grix (media/thumb-art/<look>.jpg, used by media/thumbnail.py). Made by hand, not in CI:
  blender -b performed.blend --python studio3d/thumb_art.py -- --out DIR [--looks raid,news] [--size 1080]

Takes a finished show stage, picks a pose from the performance, sets one clear expression, hides every screen and sign that
carries a number, and puts something on the desk that says which show it is: coins, a ledger, potions, a scroll, a bell.
Original shapes, free tools, no outside assets."""
import argparse, math, pathlib, random, re, sys
import bpy
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import face_track, render_quality as rq

# look -> (frame of the performance for body and hands, mood, props, rim light colour)
LOOKS = {
    "daily-up": (560, "excited", "coins", (1.0, .72, .28)), "daily-down": (820, "worried", "coins", (.95, .16, .08)),
    "weekly-up": (900, "excited", "ledger", (1.0, .72, .28)), "weekly-down": (330, "worried", "ledger", (.95, .16, .08)),
    "alert-up": (700, "excited", "bell", (1.0, .30, .08)), "alert-down": (700, "worried", "bell", (.95, .12, .06)),
    "raid": (1010, "warm", "potions", (.35, .95, .45)), "news": (560, "pleased", "scroll", (.35, .62, 1.0))}
DATA = re.compile(r"^(Header (label|right)|Item |Chart |Candles |Close trace|Last price|Axis|Bar|Baseline|Row |Brand |.*ticker (item|sep|scroll)|Market (headline|item)|Date and market|Facts|Network (word|sub)|WOW steam)", re.I)
DESK_Z = 1.225
SPEECH = re.compile(r"viseme_|eye(Blink|Look|Squint|Wide)|jaw|mouth(Smile|Frown|Press|Stretch)|brow(Down|Inner|Outer)|cheekSquint|noseSneer|Grix_")

p = argparse.ArgumentParser(); p.add_argument("--out", type=pathlib.Path, required=True); p.add_argument("--looks", default=",".join(LOOKS))
p.add_argument("--size", type=int, default=1080); p.add_argument("--samples", type=int, default=96)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:]); a.out.mkdir(parents=True, exist_ok=True)
s = bpy.context.scene


def mat(name, rgb, metal=0.0, rough=.5, emit=0.0, glass=0.0):
    m = bpy.data.materials.new("Thumb " + name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    for k, v in (("Base Color", (*rgb, 1)), ("Metallic", metal), ("Roughness", rough), ("Emission Color", (*rgb, 1)), ("Emission Strength", emit), ("Transmission Weight", glass)):
        if k in b.inputs: b.inputs[k].default_value = v
    return m


GOLD = mat("gold", (.95, .60, .14), 1, .24); BRASS = mat("brass", (.80, .46, .14), 1, .30); LEATHER = mat("leather", (.16, .045, .02), 0, .55)
PAPER = mat("paper", (.82, .66, .40), 0, .8); WAX = mat("wax", (.55, .02, .02), 0, .3); CORK = mat("cork", (.32, .17, .07), 0, .9); INK = mat("ink", (.05, .025, .012), 0, .8)
made = []


def keep(o, m, smooth=True):
    o.data.materials.clear(); o.data.materials.append(m); made.append(o)
    if smooth: o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    return o


def cyl(r, h, loc, m, rot=(0, 0, 0), n=40, bevel=0.0):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=loc, rotation=rot, vertices=n); o = keep(bpy.context.object, m, False)
    if bevel: b = o.modifiers.new("b", "BEVEL"); b.width = bevel; b.segments = 2
    return o


def lathe(profile, loc, m, n=40):
    """Turn (radius, height) points around the upright axis."""
    v = [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z) for r, z in profile for i in range(n)]
    f = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(len(profile) - 1) for i in range(n)]
    me = bpy.data.meshes.new("Thumb lathe"); me.from_pydata(v, [], f); me.update(); o = bpy.data.objects.new("Thumb lathe", me); s.collection.objects.link(o); o.location = loc
    return keep(o, m)


def box(size, loc, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot); o = keep(bpy.context.object, m, False); o.scale = size
    b = o.modifiers.new("b", "BEVEL"); b.width = .008; b.segments = 2; return o


def coins(heights, y=-1.34):
    rnd = random.Random(7)
    for x, n in heights:
        for i in range(n):
            cyl(.062, .016, (x + rnd.uniform(-.006, .006), y + rnd.uniform(-.006, .006), DESK_Z + .009 + i * .0175), GOLD, bevel=.004)


def props(kind):
    z = DESK_Z
    if kind == "coins":
        coins([(-.52, 11), (-.38, 6), (.40, 8), (.54, 14)]); coins([(-.46, 3), (.47, 4)], -1.48)
        for x, y, r in ((-.30, -1.50, .2), (.31, -1.52, 1.1)): cyl(.062, .016, (x, y, z + .05), GOLD, (1.15, .1, r), bevel=.004)
    elif kind == "ledger":
        x, y, turn = -.40, -1.36, .16   # an open account book
        box((.54, .36, .018), (x, y, z + .012), LEATHER, (0, 0, turn))
        for side in (-1, 1):
            c, sn = math.cos(turn), math.sin(turn); px, py = x + side * .125 * c, y + side * .125 * sn
            box((.245, .33, .035), (px, py, z + .042), PAPER, (0, -side * .10, turn))
            for i in range(6):
                off = .115 - i * .046; box((.17 if i % 3 else .12, .010, .003), (px - off * sn, py + off * c, z + .0635), INK if i % 3 else WAX, (0, -side * .10, turn))
        coins([(.40, 10), (.54, 6)])
    elif kind == "potions":
        for x, y, k, rgb in ((-.50, -1.32, 1.15, (.75, .01, .015)), (-.31, -1.46, .85, (.02, .45, .05)), (.36, -1.44, .9, (.28, .02, .62)), (.54, -1.32, 1.2, (.01, .10, .70))):
            lathe([(r * k, h * k) for r, h in ((0, .004), (.07, .004), (.092, .03), (.098, .075), (.082, .125), (.040, .165), (.030, .18), (.030, .235), (.040, .24), (.040, .255), (.028, .255))], (x, y, z), mat("flask", rgb, 0, .08, .12, .35))
            cyl(.027 * k, .05 * k, (x, y, z + .27 * k), CORK); cyl(.043 * k, .016 * k, (x, y, z + .185 * k), BRASS)
    elif kind == "scroll":
        box((.44, .40, .006), (-.36, -1.38, z + .05), PAPER, (.28, 0, .12))
        for dy, dz in ((-.20, .0), (.20, .11)): cyl(.030, .50, (-.36, -1.38 + dy, z + .035 + dz), PAPER, (0, math.pi / 2, .12)); cyl(.016, .58, (-.36, -1.38 + dy, z + .035 + dz), BRASS, (0, math.pi / 2, .12))
        for i in range(5): box((.32 if i < 4 else .18, .012, .003), (-.36 - (0 if i < 4 else .07), -1.28 - i * .05, z + .085 - i * .0145), INK, (.28, 0, .12))
        cyl(.045, .018, (-.22, -1.52, z + .025), WAX, (.28, 0, 0), bevel=.006); coins([(.50, 7), (.38, 3)])
    elif kind == "bell":
        lathe([(0, .235), (.035, .232), (.060, .21), (.072, .16), (.082, .09), (.108, .04), (.130, .012), (.130, 0), (.112, 0)], (.44, -1.38, z + .05), GOLD); cyl(.145, .03, (.44, -1.38, z + .015), LEATHER, bevel=.006)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=.026, location=(.44, -1.38, z + .30)); keep(bpy.context.object, BRASS); coins([(-.50, 9), (-.37, 5)])


for o in s.objects:
    if DATA.match(o.name): o.hide_render = True
base = next(o for o in bpy.data.objects if o.type == "MESH" and o.data.shape_keys and "viseme_PP" in o.data.shape_keys.key_blocks)
action = base.data.shape_keys.animation_data.action; moodkeys = {k for m in face_track.MOODS.values() for k in m}
cam = s.objects["CLOSE_grix"]; s.camera = cam; cam.data.lens = 36; cam.data.shift_y = .05; cam.data.dof.use_dof = True
rim = bpy.data.objects.new("Thumb rim", bpy.data.lights.new("Thumb rim", "AREA")); s.collection.objects.link(rim); rim.location = (1.9, .3, 2.7); rim.data.size = 1.1
rim.rotation_euler = (Vector((0, -.9, 2.0)) - rim.location).to_track_quat("-Z", "Y").to_euler()
rim2 = bpy.data.objects.new("Thumb rim 2", rim.data); s.collection.objects.link(rim2); rim2.location = (-1.9, .3, 2.7)
rim2.rotation_euler = (Vector((0, -.9, 2.0)) - rim2.location).to_track_quat("-Z", "Y").to_euler()
rq.apply(s, "final", a.size, a.samples, tag="THUMB"); s.render.image_settings.file_format = "PNG"
now = None
for look in a.looks.split(","):
    frame, mood, kind, rgb = LOOKS[look]
    base.data.shape_keys.animation_data.action = action; s.frame_set(frame); kb = base.data.shape_keys.key_blocks
    now = now or {k.name: k.value for k in kb}; base.data.shape_keys.animation_data.action = None
    for k in kb: k.value = 0.0 if k.name in moodkeys or SPEECH.match(k.name) else now[k.name]   # the body's pose, a fresh face
    if "jawOpen" in kb: kb["jawOpen"].value = .30 if mood == "excited" else 0.0
    if mood == "worried":   # his brows slant down by nature; let them up, so the picture reads as worry, not anger
        for n, v in (("eyebrows-angle-down", 0.0), ("eyebrows-angle-up", .6)):
            if n in kb: kb[n].value = v
    elif "eyebrows-angle-up" in kb: kb["eyebrows-angle-up"].value = 0.0
    for k, v in face_track.MOODS[mood].items():
        if k in kb: kb[k].value = min(1.0, v * 1.15)
    for o in made: bpy.data.objects.remove(o, do_unlink=True)
    made.clear(); props(kind)
    for o in made: o.location.x *= .9; o.location.y += .07   # whole in the frame, clear of his hands
    rim.data.color = rgb; rim.data.energy = 110
    s.render.filepath = str(a.out / f"{look}.png"); bpy.ops.render.render(write_still=True); print("THUMB", look, flush=True)
