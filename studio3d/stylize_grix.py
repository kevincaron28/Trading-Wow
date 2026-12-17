"""Original goblin art-direction pass for the private MPFB rig.
Adds a neutral sculpt offset to all expression keys, preserving deltas.
Only writes a new preview and blend; never changes the source or production.
"""
import argparse
import math
import pathlib
import sys

import bpy
from mathutils import Vector

p = argparse.ArgumentParser()
p.add_argument("--out", required=True, type=pathlib.Path)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
a.out.mkdir(parents=True, exist_ok=True)
blend = a.out / "grix-studio-v3.blend"
still = a.out / "grix-studio-v3.png"
if blend.exists() or still.exists():
    raise RuntimeError("Use a new preview directory; refusing to overwrite existing artwork")
s = bpy.context.scene
s.frame_set(1)
b = next(o for o in bpy.data.objects if o.type == 'MESH' and o.data.shape_keys
         and 'viseme_PP' in o.data.shape_keys.key_blocks)
keys = b.data.shape_keys.key_blocks
basis = keys[0]
ear_group = b.vertex_groups.get("ears")
if not ear_group:
    raise RuntimeError("Expected MPFB ears vertex group")

def smooth(lo, hi, x):
    t = max(0., min(1., (x-lo)/(hi-lo)))
    return t*t*(3.-2.*t)

# Neutral sculpt offsets preserve every existing facial key delta and all timings.
# Source mesh is meter-scale with its ears near x=+/-0.088, z=1.53.
offsets = {}
for v in b.data.vertices:
    co = basis.data[v.index].co
    x, y, z = co
    if any(g.group == ear_group.index and g.weight > 0 for g in v.groups):
        t = smooth(.059, .088, abs(x))
        sign = 1 if x >= 0 else -1
        if t > 0:
            offsets[v.index] = Vector((sign*.084*t, .008*t, .030*t))
if len(offsets) < 60:
    raise RuntimeError("Ear geometry not recognized; no model written")
old_delta = {k.name: (k.data[next(iter(offsets))].co - basis.data[next(iter(offsets))].co).copy()
             for k in keys if k != basis}
for key in keys:
    for i, d in offsets.items():
        key.data[i].co += d
for key in keys:
    if key == basis:
        continue
    i=next(iter(offsets))
    if (key.data[i].co-basis.data[i].co-old_delta[key.name]).length > 1e-5:
        raise RuntimeError("Expression delta was not preserved")

# Restrained resting expressions, not keyed mouth or blink channels.
for name, value in (("browDownLeft", .22), ("browDownRight", .22),
                    ("browOuterUpLeft", .10), ("browOuterUpRight", .10),
                    ("mouthSmileLeft", .07), ("mouthSmileRight", .07)):
    if name in keys:
        keys[name].value = value

# Shift overly bright wardrobe and hair texture to a more deliberate palette.
def tone_material(mat, sat, val):
    if not mat.use_nodes:
        return
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bs = next((n for n in nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bs is None:
        return
    color = bs.inputs['Base Color']
    if color.is_linked:
        original = color.links[0].from_socket
        node = nodes.new('ShaderNodeHueSaturation')
        node.inputs['Saturation'].default_value = sat
        node.inputs['Value'].default_value = val
        links.new(original, node.inputs['Color'])
        links.new(node.outputs['Color'], color)
    else:
        color.default_value = tuple(c*val for c in color.default_value[:3])+(1,)
for o in bpy.data.objects:
    if o.type != 'MESH':
        continue
    if 'suit_tie' in o.name:
        for m in o.data.materials:
            tone_material(m, .22, .44)
    if 'short01' in o.name:
        for m in o.data.materials:
            tone_material(m, .45, .28)
skin = b.data.materials[0].node_tree.nodes.get('Principled BSDF')
skin.inputs['Base Color'].default_value = (.065,.165,.035,1)
skin.inputs['Roughness'].default_value = .53

# Enlarge the full set wall so its edge cannot intrude on the vertical safe area.
wall=bpy.data.objects.get("Studio wall")
if wall:
    wall.scale.z *= 2.8
panel=bpy.data.objects.get("Studio glass panel")
if panel:
    panel.scale.z *= 2.6
# A real, unobstructed set logo positioned above the subject; no duplicate ticker.
gold=bpy.data.materials.get("Muted brushed brass")
bpy.ops.object.text_add(location=(0, .33, 1.84), rotation=(math.pi/2,0,0))
logo=bpy.context.object
logo.name="Original GoldCandle set lettering"
logo.data.body="GOLDCANDLE"
logo.data.align_x='CENTER'
logo.data.align_y='CENTER'
logo.data.size=.055
logo.data.extrude=.0004
if gold:
    logo.data.materials.append(gold)
# Frame the broader ears. Preserve the existing animation and private resolution.
s.camera.data.lens=59
s.render.resolution_x=360
s.render.resolution_y=640
s.render.image_settings.file_format='PNG'
s.render.filepath=str(still.resolve())
s['status']='Private Grix art direction v3; not approved or publishable'
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(blend.resolve()))
bpy.ops.render.render(write_still=True)
print("STYLIZED_EAR_VERTICES",len(offsets),"KEYS",len(keys),"SAVED",str(blend),flush=True)
