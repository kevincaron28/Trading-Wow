"""Face review for Grix (private R&D): a pose sheet and close-up test clips, never published.

Pose sheet, in the newsroom file (before any performance):
  blender -b grix-newsroom.blend --python face_lab.py -- sheet --out DIR [--size 420]
  -> DIR/pose-*.png + DIR/poses.json (every Rhubarb mouth shape, the Dec 17 wide-open mouth for
     comparison, each mood, a blink) and DIR/face-calibration.json (what the rig offers).
Clip frames, in a performed file (perform_grix.py output):
  blender -b performed.blend --python face_lab.py -- clip --start 0 --end 6 --shard 0 --shards 4 --out DIR
  -> DIR/frame-00001.png ... rendered at the episode's 15 fps through a face close-up camera.
"""
import bpy, json, math, pathlib, sys, argparse
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import face_track as ft, grix_face

argv = sys.argv[sys.argv.index('--') + 1:]
p = argparse.ArgumentParser(); p.add_argument('mode', choices=('sheet', 'clip'))
p.add_argument('--out', type=pathlib.Path, required=True); p.add_argument('--size', type=int, default=420)
p.add_argument('--samples', type=int, default=16); p.add_argument('--start', type=float, default=0.0)
p.add_argument('--end', type=float, default=6.0); p.add_argument('--shard', type=int, default=0)
p.add_argument('--shards', type=int, default=1); p.add_argument('--step', type=int, default=2)
a = p.parse_args(argv); a.out.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
base, rig = grix_face.find_face()


def face_camera():
    bpy.context.view_layer.update()
    pb = rig.pose.bones.get('head') if rig else None
    if pb:
        h0, h1 = rig.matrix_world @ pb.head, rig.matrix_world @ pb.tail
        L = (h1 - h0).length; centre = h0.lerp(h1, 0.38)
    else:
        centre = Vector(scene.get('head_world', (0, 0, 2.3))); L = 0.5
    cam_data = bpy.data.cameras.new('CAM_FACE'); cam = bpy.data.objects.new('CAM_FACE / Lip sync close-up', cam_data)
    scene.collection.objects.link(cam)
    lens, frame = 85.0, 2.3 * L
    d = frame * lens / 36.0
    cam.location = (centre.x, centre.y - d, centre.z + 0.08 * L)
    cam.rotation_euler = (centre - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam_data.lens = lens; cam_data.sensor_width = 36; cam_data.clip_start = 0.01
    print('FACELAB camera centre', tuple(round(v, 3) for v in centre), 'head bone', round(L, 3), 'distance', round(d, 3), flush=True)
    return cam


def setup_render(cam):
    scene.camera = cam
    scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'; scene.cycles.samples = a.samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x = scene.render.resolution_y = a.size; scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'; scene.render.use_persistent_data = True
    try:
        import grix_hd; grix_hd.cycles(scene)
    except Exception as e:
        print('HD cycles settings skipped', e, flush=True)


cam = face_camera(); setup_render(cam)
scene.timeline_markers.clear()

if a.mode == 'sheet':
    cal = grix_face.calibrate(base, rig)
    (a.out / 'face-calibration.json').write_text(json.dumps(cal, indent=2))
    print('FACELAB calibration', json.dumps(cal), flush=True)
    for idb in (base.data.shape_keys, rig):
        if idb is not None and idb.animation_data: idb.animation_data.action = None
    poses = [('rest', ft.static_pose('X')),
             ('legacy-aa (Dec 17 widest)', dict({'viseme_' + v: 0.0 for v in ft.VISEMES}, viseme_aa=1.0, jaw=0.0, _legacy_jaw=0.52))]
    poses += [(f'{s} {d}', ft.static_pose(s)) for s, d in (('A', 'M B P'), ('B', 'K S T'), ('C', 'EH'), ('D', 'AA wide'),
                                                            ('E', 'AO'), ('F', 'OO'), ('G', 'F V'), ('H', 'L'))]
    poses += [(f'mood {m}', ft.static_pose(mood=m)) for m in ('excited', 'pleased', 'worried', 'concerned', 'warm')]
    poses += [('excited + AA', ft.static_pose('D', 'excited')), ('worried + EH', ft.static_pose('C', 'worried')),
              ('blink', dict(ft.static_pose('X'), eyeBlinkLeft=1.0, eyeBlinkRight=1.0))]
    done = []
    for i, (label, ch) in enumerate(poses):
        legacy = ch.pop('_legacy_jaw', None)
        if legacy is not None:   # Dec 17 driver: shape keys only, jawOpen .52, no jaw bone
            grix_face.pose_static(base, rig, dict(cal, jaw='shape-key'), dict(ch, jaw=0.0))
            base.data.shape_keys.key_blocks['jawOpen'].value = legacy
        else:
            grix_face.pose_static(base, rig, cal, ch)
        f = a.out / f'pose-{i:02d}.png'; scene.render.filepath = str(f)
        bpy.ops.render.render(write_still=True); done.append(dict(file=f.name, label=label))
        print('FACELAB pose', i, label, flush=True)
    (a.out / 'poses.json').write_text(json.dumps(done, indent=2))
else:
    f0, f1 = ft.fr(a.start), min(scene.frame_end, ft.fr(a.end))
    frames = list(range(f0, f1 + 1, a.step))
    per = math.ceil(len(frames) / a.shards); mine = frames[a.shard * per:(a.shard + 1) * per]
    for f in mine:
        scene.frame_set(f); k = frames.index(f) + 1
        scene.render.filepath = str(a.out / f'frame-{k:05d}.png'); bpy.ops.render.render(write_still=True)
        print(f'FACELAB clip frame {k}/{len(frames)} (timeline frame {f})', flush=True)
