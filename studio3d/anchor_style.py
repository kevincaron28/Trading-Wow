"""Per-anchor colours and preview stills for the GoldCandle news team (news_team.py).

Run on the newsroom file after newsroom_grix.py (whose grix_materials pass builds the skin, suit and
eye shaders); this only re-tints those shaders, so each anchor keeps Grix's full material quality:
  blender -b grix-newsroom.blend --python anchor_style.py -- --out DIR [--size 1080] [--samples 32]
Writes DIR/<id>-front.png, <id>-three-quarter.png, <id>-desk.png and <id>-newsroom.blend.
Private R&D only: nothing here is published.
"""
import bpy, argparse, sys, pathlib, json
from mathutils import Vector
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import news_team

p = argparse.ArgumentParser(); p.add_argument('--out', required=True, type=pathlib.Path)
p.add_argument('--size', type=int, default=1080); p.add_argument('--samples', type=int, default=32)
p.add_argument('--no-render', action='store_true')
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:]); a.out.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
ID = scene.get('anchor_id'); SPEC = news_team.ANCHORS[ID]
base = next(o for o in bpy.data.objects if o.type == 'MESH' and o.data.shape_keys and 'viseme_PP' in o.data.shape_keys.key_blocks)
report = {"anchor": ID, "name": SPEC['name'], "changed": []}


def note(*x):
    s = " ".join(str(v) for v in x); report["changed"].append(s); print("STYLE", s, flush=True)


def bsdf(m):
    return next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m and m.use_nodes else None


def tint_base_color(m, hue, sat, val, label):
    b = bsdf(m); nt = m.node_tree
    if b is None or nt.nodes.get(label): return False
    sock = b.inputs['Base Color']
    hs = nt.nodes.new('ShaderNodeHueSaturation'); hs.name = hs.label = label
    hs.inputs['Hue'].default_value = hue; hs.inputs['Saturation'].default_value = sat; hs.inputs['Value'].default_value = val
    if sock.is_linked: nt.links.new(sock.links[0].from_socket, hs.inputs['Color'])
    else: hs.inputs['Color'].default_value = sock.default_value
    nt.links.new(hs.outputs['Color'], sock)
    return True


# 0. Hands on the desk (Kevin, Dec 18: "the hands hover over the desk"). newsroom_grix.py rests the wrist
# bones 5 cm above the counter, so the palms float. Lower the whole anchor until the lowest hand vertex
# touches the counter top, and move the stored head point with it.
COUNTER_TOP = 1.14 + 0.17 / 2


def seat_hands():
    rig = base.find_armature() or next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
    root = rig or base
    bpy.context.view_layer.update()
    wr = [rig.matrix_world @ rig.pose.bones[n].tail for n in ('wrist.L', 'wrist.R') if rig and n in rig.pose.bones]
    if not wr: note('hands', 'no wrist bones'); return
    dg = bpy.context.evaluated_depsgraph_get(); ev = base.evaluated_get(dg); me = ev.to_mesh()
    mw = base.matrix_world; R = .16 * root.scale.z
    low = None
    for v in me.vertices:
        w = mw @ v.co
        if any((w - c).length < R and w.y <= c.y + .02 * root.scale.z for c in wr):
            low = w.z if low is None else min(low, w.z)
    ev.to_mesh_clear()
    if low is None: note('hands', 'no hand vertices found'); return
    drop = low - (COUNTER_TOP + .004)
    root.location.z -= drop
    if 'head_world' in scene:
        hw = list(scene['head_world']); hw[2] -= drop; scene['head_world'] = hw
    bpy.context.view_layer.update()
    note('hands', 'lowest hand %.3f, counter %.3f, lowered %.3f m' % (low, COUNTER_TOP, drop))


try: seat_hands()
except Exception as e: note('hands', 'FAILED', repr(e))


# 1. Skin: the base mesh's own materials (brow strands keep the hair shader).
s = SPEC['skin']
for slot in base.material_slots:
    m = slot.material
    if m and not m.get('grix_hair') and tint_base_color(m, s['hue'], s['sat'], s['val'], 'GC anchor skin tone'):
        note('skin', m.name, s)

# 1b. Review (Dec 18): smoother, more stylised skin. Fine bump/normal detail on the skin reads as
# "corrugated rubber", so keep only 30% of it. Monocle lens: no refraction so the eye stays readable.
for slot in base.material_slots:
    m = slot.material
    if not (m and m.use_nodes and not m.get('grix_hair')): continue
    for n in m.node_tree.nodes:
        if n.type in ('BUMP', 'NORMAL_MAP') and not n.inputs['Strength'].is_linked:
            n.inputs['Strength'].default_value *= .3; note('skin smooth', m.name, n.type)
lens = bpy.data.materials.get('Grix monocle lens')
if lens and lens.use_nodes:
    lb = bsdf(lens)
    if lb:
        lb.inputs['IOR'].default_value = 1.0
        if 'Alpha' in lb.inputs: lb.inputs['Alpha'].default_value = .15
        note('monocle', 'IOR 1.0')

# 2. Suit: the wardrobe palette nodes (grix_wardrobe._palette_finish, grix_look.suit_details) by label.
SUIT = {  # label -> (input index, spec key)
    'Grix midnight wool': (1, 'wool'), 'Grix champagne shirt': (2, 'shirt'), 'Grix antiqued silk': (1, 'tie'),
    'Grix muted bronze embroidery': (2, 'embroidery'), 'Grix woven gold signature': (2, 'signature'),
    'Grix purple vest': (2, 'vest'), 'Grix gold trim': (2, 'trim')}
for m in bpy.data.materials:
    if not m.use_nodes: continue
    hit = False
    for n in m.node_tree.nodes:
        k = SUIT.get(n.label) or SUIT.get(n.name)
        if k and n.type in ('MIX_RGB', 'MIX'):
            i, key = k
            n.inputs[i].default_value = SPEC['suit'][key]; hit = True
    if hit:
        b = bsdf(m)
        if b is not None and 'Sheen Tint' in b.inputs and not b.inputs['Sheen Tint'].is_linked:
            b.inputs['Sheen Tint'].default_value = SPEC['suit']['sheen']
        note('suit', m.name)


# 2b. Eyes (v3): brighter goblin amber. grix_materials.eyes multiplies the eye texture by (1, .78, .30).
if SPEC.get('eye_color'):
    for m in bpy.data.materials:
        if not m.use_nodes: continue
        for n in m.node_tree.nodes:
            if n.type in ('MIX_RGB', 'MIX'):
                for i in (2, 7):
                    if i < len(n.inputs) and hasattr(n.inputs[i], 'default_value'):
                        # On the newer Mix node input 2 is the float A socket, so skip anything that isn't a colour.
                        try: v = tuple(n.inputs[i].default_value)
                        except TypeError: continue
                        if len(v) == 4 and abs(v[0] - 1.0) < 1e-3 and abs(v[1] - .78) < 1e-3 and abs(v[2] - .30) < 1e-3:
                            n.inputs[i].default_value = SPEC['eye_color']; note('eyes', m.name, SPEC['eye_color'])


# 3. Hair: the CC0 hair mesh keeps its strand texture and alpha; colour comes from its luminance.
def hair_material(m, colour):
    m = m.copy(); m['grix_hair'] = True; nt = m.node_tree; b = bsdf(m)
    if b is None: return m
    sock = b.inputs['Base Color']
    src = sock.links[0].from_socket if sock.is_linked else None
    # Read the strand texture itself (dress() already pushed the linked colour to near-black).
    tex = next((n for n in nt.nodes if n.type == 'TEX_IMAGE' and n.image and not any(k in n.image.name.lower() for k in ('normal', '_nm', 'bump'))), None)
    lum_in = tex.outputs['Color'] if tex else src
    mix = nt.nodes.new('ShaderNodeMixRGB'); mix.blend_type = 'MULTIPLY'; mix.inputs[0].default_value = 1.0
    mix.inputs[2].default_value = colour
    if lum_in is not None:
        bw = nt.nodes.new('ShaderNodeRGBToBW'); nt.links.new(lum_in, bw.inputs[0])
        mr = nt.nodes.new('ShaderNodeMapRange'); mr.clamp = True
        mr.inputs['From Min'].default_value = 0.0; mr.inputs['From Max'].default_value = .6
        mr.inputs['To Min'].default_value = .30; mr.inputs['To Max'].default_value = 1.15
        nt.links.new(bw.outputs[0], mr.inputs['Value'])
        cx = nt.nodes.new('ShaderNodeCombineXYZ')
        for j in range(3): nt.links.new(mr.outputs['Result'], cx.inputs[j])
        nt.links.new(cx.outputs[0], mix.inputs[1])
    else:
        mix.inputs[1].default_value = (1, 1, 1, 1)
    nt.links.new(mix.outputs[0], sock)
    for k, v in (('Roughness', .42), ('Metallic', 0.), ('Specular IOR Level', .40), ('Coat Weight', .05)):
        if k in b.inputs and not b.inputs[k].is_linked: b.inputs[k].default_value = v
    return m


slug = (SPEC.get('hair') or '').lower()
for o in bpy.data.objects:
    if o.type == 'MESH' and slug and slug in o.name.lower():
        for slot in o.material_slots:
            if slot.material and slot.material.use_nodes:
                slot.material = hair_material(slot.material, SPEC['hair_color'])
        note('hair', o.name, SPEC['hair_color'])
for m in bpy.data.materials:
    if m.name.startswith('Grix bushy brows'):
        b = bsdf(m)
        if b: b.inputs['Base Color'].default_value = SPEC['brow_color']; note('brows', m.name)

bpy.ops.wm.save_as_mainfile(filepath=str(a.out / f'{ID}-newsroom.blend'))
(a.out / f'{ID}-style.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
if a.no_render: raise SystemExit(0)

# 4. Stills: face front and three-quarter (portrait 4:5), and the show's own three-quarter desk camera (9:16).
scene.cycles.samples = a.samples
H = Vector(scene.get('head_world', (0, 0, 3.4))); face = H + Vector((0, -0.02, -0.04))
bpy.ops.object.camera_add(); cam = bpy.context.object; cam.name = 'TEAM look camera'
cam.data.sensor_width = 36; cam.data.dof.use_dof = False


def shoot(name, offset, lens, w, h, camera=None):
    scene.render.resolution_x = w; scene.render.resolution_y = h; scene.render.resolution_percentage = 100
    if camera is None:
        cam.location = face + Vector(offset); cam.rotation_euler = (face - cam.location).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = lens
        camera = cam
    scene.camera = camera
    scene.render.filepath = str(a.out / f'{ID}-{name}.png'); scene.render.image_settings.file_format = 'PNG'
    bpy.ops.render.render(write_still=True); print('STYLE still', name, flush=True)


W = a.size; Hp = round(W * 5 / 4)
shoot('front', (0, -2.9, 0.06), 60, W, Hp)
shoot('three-quarter', (-1.9, -2.25, 0.12), 60, W, Hp)
desk = next((o for o in bpy.data.objects if o.type == 'CAMERA' and o.name.startswith('CAM_03')), None)
if desk is not None: shoot('desk', None, None, W, round(W * 16 / 9), desk)
