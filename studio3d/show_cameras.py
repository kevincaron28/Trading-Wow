"""GoldCandle Live: one anchor's camera cuts for the whole show (private R&D, runs in Blender after perform_grix.py).

  blender -b performed.blend --python show_cameras.py -- --cams cams.json --shots shots.json --out performed.blend

perform_grix.py cuts cameras for a single-anchor episode. In the show each anchor is on screen only in some beats
(show3d.py plan writes cams.json: master time -> CAM_01 wide, CAM_02 close-up, CAM_03 three-quarter), so this
replaces the timeline markers and records where the head sits in each camera's frame, which show3d.py compose
uses to crop the quad and two-shot boxes and the chart bubble.
"""
import bpy, json, sys, argparse, pathlib
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

p = argparse.ArgumentParser()
p.add_argument('--cams', required=True, type=pathlib.Path); p.add_argument('--shots', required=True, type=pathlib.Path)
p.add_argument('--out', required=True, type=pathlib.Path)
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
scene = bpy.context.scene; FPS = scene.render.fps or 30
fr = lambda t: 1 + round(t * FPS)
cams = {o.name.split(' / ')[0]: o for o in scene.objects if o.type == 'CAMERA'}
plan = [(float(t), c if c in cams else 'CAM_02') for t, c in json.loads(a.cams.read_text())]
scene.timeline_markers.clear()
for t0, cam in plan:
    m = scene.timeline_markers.new(cam, frame=fr(t0)); m.camera = cams[cam]
scene.camera = cams[plan[0][1]]
scene.frame_set(min(scene.frame_end, fr(2.0)))
hw = Vector(scene['head_world']) if 'head_world' in scene else Vector((0, 0, 2.3))
uv = {}
for name, cam in cams.items():
    v = world_to_camera_view(scene, cam, hw); uv[name] = [round(v.x, 4), round(v.y, 4)]
shots = json.loads(a.shots.read_text()) if a.shots.exists() else {}
shots.update(cameras=[dict(start=t0, camera=c) for t0, c in plan], head_uv=uv, pip_head_uv=uv.get('CAM_02', shots.get('pip_head_uv')))
a.shots.write_text(json.dumps(shots, indent=2))
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(a.out.resolve()))
print('SHOW CAMERAS', len(plan), 'cuts, head uv', uv, flush=True)
