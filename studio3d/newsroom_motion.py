"""Private newsroom motion: subtle keyed head motion and desk/camera refinement."""
import argparse
import math
import pathlib
import sys
import bpy
from mathutils import Quaternion, Vector

p=argparse.ArgumentParser()
p.add_argument("--out",required=True,type=pathlib.Path)
a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
a.out.mkdir(parents=True,exist_ok=True)
blend=a.out/"grix-newsdesk-v5.blend"
still=a.out/"grix-newsdesk-v5.png"
if blend.exists() or still.exists():
    raise RuntimeError("Use a new output folder.")
s=bpy.context.scene
rig=next(o for o in bpy.data.objects if o.type=="ARMATURE" and o.name.startswith("Grix GoldCandle"))
base=next(o for o in bpy.data.objects if o.type=="MESH" and o.data.shape_keys and "viseme_PP" in o.data.shape_keys.key_blocks)
if s.get("speech_cue_count") != 38 or s.frame_end < 200:
    raise RuntimeError("Expected the genuine private 205-frame cue animation.")
# Preserve volume at joints, for the human and fitted costume.
for o in bpy.data.objects:
    if o.type!="MESH":
        continue
    for mod in o.modifiers:
        if mod.type=="ARMATURE" and mod.object==rig:
            mod.use_deform_preserve_volume=True

s.frame_set(1)
head=rig.pose.bones["head"]
head.rotation_mode="QUATERNION"
neutral=head.rotation_quaternion.copy()
# Modest rotations in the bone's local axes; never a looping bob.
# 205 frames at 30 fps; few intentional nods and return to neutral.
# Interpolate smoothly to avoid frame-to-frame snapping.
beats=[(1,0.,0.),(30,-2.,1.),(58,1.,0.),(93,0.,-1.5),
       (120,-3.,0.),(145,1.,1.),(175,-1.,0.),(s.frame_end,0.,0.)]
for frame,nod,turn in beats:
    head.rotation_quaternion=neutral @ Quaternion((1,0,0),math.radians(nod)) @ Quaternion((0,1,0),math.radians(turn))
    head.keyframe_insert("rotation_quaternion",frame=frame,group="Private natural presenter motion")

# Bring the desk edge into a visible, stable lower portion of the vertical frame.
desk=bpy.data.objects.get("Desk front")
trim=bpy.data.objects.get("Desk gold trim")
if desk:
    desk.location=(0,-.41,1.053)
    desk.dimensions=(1.30,.10,.24)
if trim:
    trim.location=(0,-.468,1.174)
    trim.dimensions=(1.30,.018,.009)
# Distinct newsroom screen using black-blue panel with gold accent. Expand wall
# to eliminate the upper edge in the vertical frame; no invented market figures.
wall=bpy.data.objects.get("Studio wall")
if wall:
    wall.scale.z*=2.0
panel=bpy.data.objects.get("Studio glass panel")
if panel:
    panel.scale.z*=1.7
# More headroom and shoulders; shift camera target down to reveal the desk.
cam=s.camera
cam.data.lens=48
target=Vector((0,-.08,1.45))
cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
s.frame_set(1)
s.render.resolution_x=360
s.render.resolution_y=640
s.render.image_settings.file_format="PNG"
s.render.filepath=str(still.resolve())
s["status"]="Private head-motion and studio framing test; not publication approved"
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(blend.resolve()))
bpy.ops.render.render(write_still=True)
print("MOTION_RIG",len(beats),"head keys,",s.get("speech_cue_count"),"speech cues,",s.frame_end,"frames",flush=True)
