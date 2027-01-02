"""Stills across the forced gestures of a staged show (private R&D, goldcandle-studio3d-habits.yml; more_gestures.py).
  blender -b performed.blend --python gesture_stills.py -- --log stage.log --out DIR [--size 540] [--only-peak]
Reads when each move landed from the stage's log ("STAGE emote grix bite at 12.31"), renders it through the show's own camera
of that moment, and the bite and the tap also from the side, where a hand in a face or short of the wall shows.
"""
import argparse, json, pathlib, re, sys
p = argparse.ArgumentParser()
p.add_argument('--log', type=pathlib.Path, required=True); p.add_argument('--out', type=pathlib.Path, required=True)
p.add_argument('--size', type=int, default=540); p.add_argument('--samples', type=int, default=16); p.add_argument('--only-peak', action='store_true')
AT = {"bite": (-.5, -.33, -.2, -.1, 0, .2, .33, .5, .8, 1.1), "tap": (-.35, -.15, 0, .15, .3, .6, .85), "shrug": (-.25, 0, .3, .55)}
SIDE = {"bite": (-.2, 0, .2, .5), "tap": (-.15, 0)}


def landed(text):
    """{move: (goblin, second)} from the stage's log."""
    return {m.group(2): (m.group(1), float(m.group(3))) for m in re.finditer(r"STAGE emote (\w+) (bite|tap|shrug) at ([\d.]+): \{.*frames", text)}


def main(a):
    import bpy
    from mathutils import Vector
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import render_quality as rq, show_grade
    s = bpy.context.scene; a.out.mkdir(parents=True, exist_ok=True)
    rq.apply(s, 'preview', a.size, a.samples, tag='STILLS'); show_grade.apply(s, tag='STILLS')
    s.render.image_settings.file_format = 'PNG'; s.render.use_persistent_data = True
    markers = sorted(((m.frame, m.camera) for m in s.timeline_markers if m.camera), key=lambda x: x[0])
    s.timeline_markers.clear()      # a marker's camera would win over the side view's
    rows = []
    for move, (who, land) in landed(a.log.read_text()).items():
        for view, at in (("show", AT[move]), ("side", () if a.only_peak else SIDE.get(move, ()))):
            for t in ((0,) if a.only_peak else at):
                f = max(1, min(s.frame_end, 1 + round((land + t) * 30))); s.frame_set(f)
                cam = [c for fm, c in markers if fm <= f][-1]
                if view == "side":
                    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.pose.bones.get('head') and o.users_scene
                               and ((o.matrix_world.translation.y > 1) == (who == 'zip')) and (who == 'zip' or abs(o.matrix_world.translation.x) < .5))
                    h = rig.matrix_world @ rig.pose.bones['head'].head
                    c = bpy.data.cameras.new('side'); c.lens = 50 if who != 'zip' else 30; c.sensor_width = 36; c.clip_start = .05
                    cam = bpy.data.objects.new('side', c); s.collection.objects.link(cam)
                    cam.location = h + (Vector((-1.5, -1.1, .05)) if who != 'zip' else Vector((-1.9, -.5, .5)))
                    cam.rotation_euler = ((h + Vector((0, -.1, 0)) if who != 'zip' else h + Vector((-.3, .4, -.2))) - cam.location).to_track_quat('-Z', 'Y').to_euler()
                s.camera = cam; name = "%s-%s-%+.2f.png" % (move, view, t); s.render.filepath = str(a.out / name)
                bpy.ops.render.render(write_still=True); rows.append(dict(move=move, who=who, view=view, t=t, land=land, cam=cam.name, file=name))
                print('STILLS', name, cam.name, flush=True)
    (a.out / 'stills.json').write_text(json.dumps(rows, indent=1))


if __name__ == '__main__':
    main(p.parse_args(sys.argv[sys.argv.index('--') + 1:]))
