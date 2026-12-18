"""Grix v11 look sheet: tight front, side profile and the five expression keys, for comparing against
ChatGPT's character sheet (Kevin, Dec 18). Run on grix-newsroom.blend after newsroom_grix.py:
  blender -b grix-newsroom.blend --python look_sheet.py -- --out DIR [--size 720] [--samples 20]
Private R&D only: nothing here is published.
"""
import os
import bpy, argparse, sys, pathlib
from mathutils import Vector
p = argparse.ArgumentParser(); p.add_argument('--out', required=True, type=pathlib.Path)
p.add_argument('--size', type=int, default=720); p.add_argument('--samples', type=int, default=20)
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:]); a.out.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
base = next(o for o in bpy.data.objects if o.type == 'MESH' and o.data.shape_keys and 'viseme_PP' in o.data.shape_keys.key_blocks)
kb = base.data.shape_keys.key_blocks
H = Vector(scene.get('head_world', (0, 0, 3.4)))
face = H + Vector((0, -0.02, 0.02))
scene.render.resolution_x = a.size; scene.render.resolution_y = a.size; scene.cycles.samples = a.samples
import sys as _sys, os as _os; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import cycles_gpu; cycles_gpu.use_gpu(scene, 'LOOK_SHEET')
bpy.ops.object.camera_add(); cam = bpy.context.object; cam.name = 'LOOK camera'; scene.camera = cam
cam.data.sensor_width = 36; cam.data.dof.use_dof = False
def shoot(name, offset, lens, target=None):
    t = face if target is None else target
    cam.location = t + Vector(offset); cam.rotation_euler = (t - cam.location).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = lens
    scene.render.filepath = str(a.out / f'look-{name}.png'); scene.render.image_settings.file_format = 'PNG'
    bpy.ops.render.render(write_still=True); print('LOOK still', name, flush=True)
EXPR = [k for k in ('Grix_Happy', 'Grix_Shocked', 'Grix_Smug', 'Grix_Angry', 'Grix_Laughing') if k in kb]
print('LOOK expression keys', EXPR, flush=True)
rest = {k: kb[k].value for k in EXPR}
shoot('front', (0, -2.3, 0.05), 70)
shoot('side', (-2.3, 0, 0.05), 70)  # character's right profile
shoot('three-quarter', (-1.5, -1.8, 0.10), 70)
if os.environ.get('QUICK') == '1': EXPR = [k for k in EXPR if k in ('Grix_Happy', 'Grix_Laughing')]
for k in EXPR:
    for j in EXPR: kb[j].value = 0.0
    kb[k].value = 1.0
    shoot('expr-' + k.split('_')[1].lower(), (0, -2.3, 0.05), 70)
for k, v in rest.items(): kb[k].value = v
