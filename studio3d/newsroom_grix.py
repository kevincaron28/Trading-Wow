"""Seat the MPFB Grix at ChatGPT's GoldCandle market desk and finish the in-game newsroom.

Run after build_studio.py --keep-host (which builds ChatGPT's navy/brass set around the model):
  blender -b goldcandle-studio-alpha.blend --python newsroom_grix.py -- --out DIR [--stills]

What it adds, all original geometry (no game assets):
* places and scales Grix so his hands rest on the desk counter and his head sits in front of the
  wall, then re-aims ChatGPT's two cameras at his head and adds a three-quarter camera;
* goblin-market dressing: stacked gold coins and a lit gold candle (the GoldCandle mark) on the
  desk, brass cog emblems on the side walls, warm lantern light, a little haze-free depth of field;
* saves grix-newsroom.blend and, with --stills, renders one still per camera for review.
Private R&D only; nothing here is published.
"""
import bpy, math, argparse, sys, pathlib
from mathutils import Vector

p = argparse.ArgumentParser()
p.add_argument('--out', required=True, type=pathlib.Path)
p.add_argument('--stills', action='store_true')
p.add_argument('--size', type=int, default=540)
p.add_argument('--samples', type=int, default=20)
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:]); a.out.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene

base = next(o for o in bpy.data.objects if o.type == 'MESH' and o.data.shape_keys and 'viseme_PP' in o.data.shape_keys.key_blocks)
rig = base.find_armature() or next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
root = rig or base
COUNTER_TOP = 1.14 + 0.17 / 2   # ChatGPT's 'Desk counter' cube: centre z 1.14, height .17
COUNTER_FRONT, COUNTER_BACK = -1.02 - 1.46 / 2, -1.02 + 1.46 / 2

def world_bone(name, tail=False):
    pb = rig.pose.bones.get(name) if rig else None
    if pb is None: return None
    return rig.matrix_world @ (pb.tail if tail else pb.head)

def head_point():
    bpy.context.view_layer.update()
    h = world_bone('head'); t = world_bone('head', tail=True)
    if h is not None and t is not None: return h.lerp(t, 0.45)
    dg = bpy.context.evaluated_depsgraph_get(); ev = base.evaluated_get(dg)
    top = max((ev.matrix_world @ Vector(c)).z for c in ev.bound_box)
    return Vector((0, 0, top - 0.12 * root.scale.z))

# Scale so the head is the size ChatGPT's set was designed around (its primitive head was ~0.6 m),
# then lift/lower so the lowest hand bone rests just above the counter.
scale = 2.0
root.scale = (scale, scale, scale); root.location = (0, 0.05, 0)
bpy.context.view_layer.update()
hands = [world_bone(n, tail=True) for n in ('wrist.L', 'wrist.R')]
hands = [h for h in hands if h is not None]
if hands:
    low = min(h.z for h in hands); root.location.z += COUNTER_TOP + 0.05 - low
    fwd = sum(h.y for h in hands) / len(hands)
    if fwd < COUNTER_BACK - 0.05: pass
    elif fwd > COUNTER_BACK - 0.1: root.location.y -= fwd - (COUNTER_BACK - 0.25)
bpy.context.view_layer.update()

# Desk contact (Kevin, Dec 18: "the hands hover over the desk"). The wrist-bone guess above leaves
# the palms ~5 cm up, so finish the placement from the real skinned meshes: find the lowest point of
# Grix (hands, fingers, sleeves) that sits over the counter and drop him until it touches the top.
# Anything rigged to the same armature counts, so the news team built from this rig gets it too.
ARM_GROUPS = ('lowerarm', 'wrist', 'hand', 'finger', 'thumb', 'metacarpal', 'palm')

def _grix_points():
    """World points of everything skinned to Grix's rig, split into arms/hands and the rest."""
    import numpy as np
    dg = bpy.context.evaluated_depsgraph_get(); arms, rest = [], []
    for o in bpy.data.objects:
        if o.type != 'MESH' or o.hide_render: continue
        if not (o.parent == rig or any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers) or o == base): continue
        ev = o.evaluated_get(dg); me = ev.to_mesh(); n = len(me.vertices)
        if n:
            co = np.empty(n * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
            M = np.array(ev.matrix_world); w = co @ M[:3, :3].T + M[:3, 3]
            arm = np.zeros(n, bool)
            gi = {g.index for g in o.vertex_groups if any(k in g.name.lower() for k in ARM_GROUPS)}
            if gi and n == len(o.data.vertices):
                for v in o.data.vertices:
                    if sum(g.weight for g in v.groups if g.group in gi) > .5: arm[v.index] = True
            arms.append(w[arm]); rest.append(w[~arm])
        ev.to_mesh_clear()
    return (np.concatenate(arms) if arms else np.zeros((0, 3))), (np.concatenate(rest) if rest else np.zeros((0, 3)))

def desk_contact(gap=0.003):
    """Hands and forearms rest on the counter top; the body stays behind the counter's back edge."""
    desk = bpy.data.objects.get('Desk counter')
    if desk is not None:
        bb = [desk.matrix_world @ Vector(c) for c in desk.bound_box]
        top = max(v.z for v in bb); bot = min(v.z for v in bb); x0, x1 = min(v.x for v in bb), max(v.x for v in bb)
        y0, y1 = min(v.y for v in bb), max(v.y for v in bb)
    else:
        top, x0, x1, y0, y1 = COUNTER_TOP, -2.06, 2.06, COUNTER_FRONT, COUNTER_BACK; bot = top - .17
    def over(w): return (w[:, 0] > x0) & (w[:, 0] < x1) & (w[:, 1] > y0) & (w[:, 1] < y1) & (w[:, 2] > bot)  # not the boots
    for it in range(4):
        arms, rest = _grix_points()
        a = arms[over(arms)] if len(arms) else arms
        if not len(a):
            print('NEWSROOM desk contact: no hands over the counter, kept wrist placement', flush=True); return None
        drop = top + gap - float(a[:, 2].min()); root.location.z += drop; bpy.context.view_layer.update()
        # Body (jacket front, belly) must not sink into the counter: step Grix back behind its edge.
        arms, rest = _grix_points()
        r = rest[over(rest) & (rest[:, 2] < top + .01)] if len(rest) else rest
        back = (y1 + .012 - float(r[:, 1].min())) if len(r) else 0.
        print('NEWSROOM desk contact pass %d: hands to top %.3f (moved %.3f), body back %.3f' % (it, top, drop, back), flush=True)
        if back <= .002 and abs(drop) < .002: break
        if back > .002: root.location.y += back; bpy.context.view_layer.update()
    a = arms[over(arms)]
    print('NEWSROOM desk contact hands lowest %.3f over counter %d pts, body clear of edge' % (float(a[:, 2].min()) if len(a) else -1, len(a)), flush=True)
    return True
if rig is not None:
    desk_contact()
H = head_point()
print('NEWSROOM host scale %.2f location %s head %s hands %s' % (scale, tuple(round(v, 3) for v in root.location), tuple(round(v, 3) for v in H), [tuple(round(v, 2) for v in h) for h in hands]), flush=True)

def mat(name, c, metal=0, rough=.4, emit=0):
    m = bpy.data.materials.new(name); m.use_nodes = True; n = m.node_tree.nodes.get('Principled BSDF')
    n.inputs['Base Color'].default_value = (*c, 1); n.inputs['Metallic'].default_value = metal; n.inputs['Roughness'].default_value = rough
    if emit: n.inputs['Emission Color'].default_value = (*c, 1); n.inputs['Emission Strength'].default_value = emit
    return m
gold = mat('Coin gold', (.95, .62, .16), 1.0, .28)
brass = mat('Cog brass', (.62, .38, .1), .9, .35)
wax = mat('Candle gold wax', (.85, .55, .12), .2, .3)
flame = mat('Candle flame', (1.0, .62, .18), 0, .5, 18)

def cyl(name, loc, r, depth, m, verts=40, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name; o.data.materials.append(m)
    bpy.ops.object.shade_smooth(); return o

# Coin stacks and the GoldCandle candle on the desk, at the anchor's right and left.
z0 = COUNTER_TOP
for i, (x, y, n) in enumerate(((1.35, -1.25, 9), (1.62, -1.05, 6), (1.18, -0.95, 4), (-1.55, -1.2, 7))):
    for k in range(n):
        cyl('Gold coin', (x + 0.008 * math.sin(k * 1.7 + i), y + 0.008 * math.cos(k * 2.3), z0 + 0.012 + k * 0.024), 0.085, 0.022, gold)
cyl('GoldCandle candle', (-1.25, -0.95, z0 + 0.17), 0.055, 0.34, wax)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.03, location=(-1.25, -0.95, z0 + 0.38)); fl = bpy.context.object
fl.name = 'Candle flame'; fl.scale = (1, 1, 1.9); fl.data.materials.append(flame)
bpy.ops.object.light_add(type='POINT', location=(-1.25, -1.0, z0 + 0.42)); cl = bpy.context.object
cl.name = 'Candle glow'; cl.data.energy = 25; cl.data.color = (1, .66, .3); cl.data.shadow_soft_size = 0.05

# Brass cog emblems on the angled side walls (goblin engineering, original design).
def cog(name, loc, rot_z, r=0.55, teeth=14):
    hub = cyl(name, loc, r, 0.08, brass, 48, (math.pi / 2, 0, rot_z))
    for k in range(teeth):
        ang = 2 * math.pi * k / teeth
        bpy.ops.mesh.primitive_cube_add(size=1)
        t = bpy.context.object; t.name = name + ' tooth'; t.dimensions = (0.16, 0.08, 0.16); t.data.materials.append(brass)
        t.parent = hub; t.location = (math.cos(ang) * (r + 0.05), math.sin(ang) * (r + 0.05), 0); t.rotation_euler = (0, 0, ang)
    cyl(name + ' hole', (0, 0, 0), r * 0.35, 0.1, mat('Cog shadow', (.01, .015, .025), 0, .6), 32).parent = hub
    return hub
for side in (-1, 1):
    c = cog('Brass cog', (side * 4.1, 1.55, 3.9), side * 0.33)
    c2 = cog('Brass cog small', (side * 3.55, 1.38, 3.05), side * 0.33, 0.3, 10)

# Warm lantern practicals either side of the wall.
for side in (-1, 1):
    bpy.ops.object.light_add(type='POINT', location=(side * 3.1, 2.2, 4.4)); o = bpy.context.object
    o.name = 'Lantern'; o.data.energy = 220; o.data.color = (1, .7, .35); o.data.shadow_soft_size = 0.3

# Cameras: ChatGPT's two, re-aimed at the real head, plus a three-quarter angle.
def aim(cam, loc, target, lens, fstop=None, focus=None):
    cam.location = loc; cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = lens
    cam.data.sensor_width = 36
    if fstop:
        cam.data.dof.use_dof = True; cam.data.dof.aperture_fstop = fstop; cam.data.dof.focus_distance = (Vector(target) - Vector(loc)).length if focus is None else focus
    return cam
cams = {o.name: o for o in bpy.data.objects if o.type == 'CAMERA'}
def get_cam(name):
    if name in cams: return cams[name]
    bpy.ops.object.camera_add(); c = bpy.context.object; c.name = name; cams[name] = c; return c
hx, hy, hz = H
aim(get_cam('CAM_01 / Anchor wide'), (0, hy - 6.4, hz + 0.25), (0, hy, hz - 0.95), 50, 5.6)
# Close and three-quarter cameras look slightly below the head so the face sits in the upper-middle of the
# Shorts frame, clear of the lower-third strap and the CTA card; focus stays on the face.
_face = Vector((0, hy, hz + 0.06))
_c2 = (0, hy - 3.4, hz + 0.12); _c3 = (2.9, hy - 4.3, hz + 0.2)
aim(get_cam('CAM_02 / Presenter close'), _c2, (0, hy, hz - 0.27), 58, 2.2, (_face - Vector(_c2)).length)
aim(get_cam('CAM_03 / Three-quarter'), _c3, (0, hy, hz - 0.55), 58, 3.2, (_face - Vector(_c3)).length)
scene.camera = cams['CAM_02 / Presenter close']
scene['head_world'] = list(H)

# Light the real host (ChatGPT's lights were placed for the primitive head at z 2.6).
for o in bpy.data.objects:
    if o.type == 'LIGHT' and o.name in ('Key', 'Fill', 'Rim'):
        off = {'Key': (-2.2, -3.2, 2.2), 'Fill': (2.4, -2.8, 0.9), 'Rim': (0.6, 1.8, 2.2)}[o.name]
        o.location = (hx + off[0], hy + off[1], hz + off[2])
        o.rotation_euler = (Vector(H) - o.location).to_track_quat('-Z', 'Y').to_euler()
        o.data.energy = {'Key': 520, 'Fill': 220, 'Rim': 700}[o.name]

scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'; scene.cycles.samples = a.samples; scene.cycles.use_denoising = True
import sys as _sys, os as _os; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import cycles_gpu; cycles_gpu.use_gpu(scene, 'NEWSROOM_GRIX')
scene.view_settings.view_transform = 'AgX'
try: scene.view_settings.look = 'AgX - Medium High Contrast'
except Exception: pass
scene.render.resolution_x = a.size; scene.render.resolution_y = round(a.size * 16 / 9); scene.render.resolution_percentage = 100
# Materials and textures (Claude, Dec 17 evening): goblin skin, eyes, suit, walnut desk, metal, stone.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import grix_materials
grix_materials.apply(H, cams.get('CAM_02 / Presenter close'))
import goblin_polish; goblin_polish.painted_skin()  # Dec 22: hand-painted game finish on the goblin skin (GOLDCANDLE_GOBLIN_POLISH=0 off)
# Render-time high definition (Claude, Dec 18): subdivision + smooth shading after the rig, cleaner denoise.
if a.stills:  # 'before' close-up exactly as episodes rendered until now (720 px, 16 samples, no subdivision)
    _size, _samples = scene.render.resolution_x, scene.cycles.samples
    scene.camera = cams['CAM_02 / Presenter close']; scene.render.resolution_x = 720; scene.render.resolution_y = 1280; scene.cycles.samples = 16
    scene.render.filepath = str(a.out / 'newsroom-presenter-close-before-hd.png'); scene.render.image_settings.file_format = 'PNG'
    bpy.ops.render.render(write_still=True); print('NEWSROOM still before HD', flush=True)
    scene.render.resolution_x = _size; scene.render.resolution_y = round(_size * 16 / 9); scene.cycles.samples = _samples
# Set dressing. Default (Dec 18, Kevin): the Bloomberg-style goblin trading floor (newsroom_trading_floor.py).
# GOLDCANDLE_SET=market brings back the earlier warm goblin market look (newsroom_dressing.py).
import os
try:
    if os.environ.get('GOLDCANDLE_SET', 'trading').lower() == 'market':
        import newsroom_dressing; newsroom_dressing.apply(H, cams)
    else:
        import newsroom_trading_floor; newsroom_trading_floor.apply(H, cams)
except Exception as e:  # never lose an episode over set dressing
    import traceback; traceback.print_exc(); print('DRESSING skipped:', e, flush=True)
import grix_hd
grix_hd.apply(scene)
scene['status'] = 'private R&D: MPFB Grix at the GoldCandle market desk; not broadcast-approved'
bpy.ops.wm.save_as_mainfile(filepath=str(a.out / 'grix-newsroom.blend'))
print('NEWSROOM saved', a.out / 'grix-newsroom.blend', flush=True)
if a.stills:
    for name in ('CAM_01 / Anchor wide', 'CAM_02 / Presenter close', 'CAM_03 / Three-quarter'):
        scene.camera = cams[name]; slug = name.split(' / ')[1].lower().replace(' ', '-').replace('three-quarter', 'three-quarter')
        scene.render.filepath = str(a.out / f'newsroom-{slug}.png'); scene.render.image_settings.file_format = 'PNG'
        bpy.ops.render.render(write_still=True); print('NEWSROOM still', name, flush=True)
