"""Private Grix upper-body rig and news-desk pose, using MPFB CC0 weight data."""
import argparse
import pathlib
import sys
import bpy
from mathutils import Vector, Matrix
from bl_ext.blender_org.mpfb.services.humanservice import HumanService
from bl_ext.blender_org.mpfb.services.clothesservice import ClothesService
from bl_ext.blender_org.mpfb.entities.clothes.mhclo import Mhclo

p = argparse.ArgumentParser()
p.add_argument("--data", required=True, type=pathlib.Path)
p.add_argument("--out", required=True, type=pathlib.Path)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
a.out.mkdir(parents=True, exist_ok=True)
blend = a.out / "grix-newsdesk-v4.blend"
still = a.out / "grix-newsdesk-v4.png"
if blend.exists() or still.exists():
    raise RuntimeError("Choose a new directory, never overwrite a prior render.")
s = bpy.context.scene
s.frame_set(1)
base = next(o for o in bpy.data.objects if o.type == "MESH" and o.data.shape_keys
            and "viseme_PP" in o.data.shape_keys.key_blocks)
if base.parent and base.parent.type == "ARMATURE":
    raise RuntimeError("Expected the untouched v3 model, not an already rigged mesh.")
assets = [o for o in base.children if o.type == "MESH"]
if len(assets) != 4:
    raise RuntimeError(f"Expected 4 fitted assets, got {len(assets)}")
bpy.ops.object.select_all(action="DESELECT")
base.select_set(True)
bpy.context.view_layer.objects.active = base
rig = HumanService.add_builtin_rig(base, "default", import_weights=True)
rig.name = "Grix GoldCandle / body rig"
types = {"short01":"short01", "high-poly":"high-poly", "teeth_base":"teeth_base",
         "toigo_male_suit_tie_and_j":"toigo_male_suit_tie_and_jacket"}
for obj in assets:
    tail = obj.name.split(".")[-1]
    name = types[tail]
    options = list(a.data.rglob(name+".mhclo"))
    if len(options) != 1:
        raise RuntimeError(f"Ambiguous or missing asset {name}: {options}")
    item = Mhclo()
    item.load(str(options[0]))
    if len(item.verts) != len(obj.data.vertices):
        raise RuntimeError("Asset topology does not match stored mapping.")
    ClothesService.set_up_rigging(base, obj, rig, item,
                                  interpolate_weights=True, import_subrig=False, import_weights=False)
    if not any(m.type == "ARMATURE" and m.object == rig for m in obj.modifiers):
        raise RuntimeError(f"Missing art asset armature modifier: {obj.name}")
    print("RIGGED", obj.name, len(obj.data.vertices), flush=True)
bpy.context.view_layer.update()

def aim(name, target):
    pb = rig.pose.bones[name]
    d = (pb.tail-pb.head).normalized()
    q = d.rotation_difference(Vector(target).normalized())
    pivot = pb.head.copy()
    pb.matrix = Matrix.Translation(pivot) @ q.to_matrix().to_4x4() @ Matrix.Translation(-pivot) @ pb.matrix
    bpy.context.view_layer.update()

# Relaxed presenter shoulders; forearms are angled forward toward desk.
for side in ("L", "R"):
    pb = rig.pose.bones["upperarm01."+side]
    sign = 1 if pb.tail.x > pb.head.x else -1
    aim("upperarm01."+side, (sign*.16, -.08, -.98))
    aim("lowerarm01."+side, (-sign*.18, -.97, -.05))
    print("POSED",side, tuple(round(v,3) for v in rig.pose.bones["lowerarm02."+side].tail),flush=True)

# Bright logo stays on set, desk appears at the bottom of vertical frame.
# Move the existing desk, not the actual rig. Hands will be reviewed for clipping.
desk = bpy.data.objects.get("Desk front")
trim = bpy.data.objects.get("Desk gold trim")
if desk:
    desk.location.z = 1.035
    desk.location.y = -.66
    desk.dimensions = (1.25,.10,.23)
if trim:
    trim.location.z = 1.152
    trim.location.y = -.72
    trim.dimensions = (1.25,.018,.008)
s.camera.data.lens = 54
s.render.resolution_x = 360
s.render.resolution_y = 640
s.render.image_settings.file_format = "PNG"
s.render.filepath = str(still.resolve())
s["status"] = "Private rigged upper-body pose, not approved for publishing"
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(blend.resolve()))
bpy.ops.render.render(write_still=True)
print("RIG_RENDER",len(rig.data.bones),len(base.data.shape_keys.key_blocks),str(still),flush=True)
