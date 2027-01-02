"""Preview helper (never used by a show): key an anchor's body motion again on a performed anchor file from a kept show
run, so a change to grix_motion.py / gesture_plan.py can be judged in the shared newsroom without rebuilding anyone.

  blender -b performed.blend --python motion_redo.py -- --plan SHOW/anchors/<id> --out redone.blend --events events.json

Removes the arm, hand, finger, spine and clavicle keys that grix_motion.animate made (head, neck, face and eyes stay as
perform_grix keyed them), and the coin, then runs grix_motion.animate again with this checkout's code from the rig's
frame-1 pose (its resting pose). GOLDCANDLE_WORD_GESTURES picks the old or the new timing, as in a show.
"""
import bpy, sys, json, argparse, pathlib
p = argparse.ArgumentParser()
p.add_argument('--plan', required=True, type=pathlib.Path); p.add_argument('--out', required=True, type=pathlib.Path)
p.add_argument('--events', required=True, type=pathlib.Path)
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import grix_motion, gesture_plan

scene = bpy.context.scene; FPS = 30
base = next(o for o in bpy.data.objects if o.type == 'MESH' and o.data.shape_keys and 'viseme_PP' in o.data.shape_keys.key_blocks)
rig = base.find_armature() or next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
meta = json.loads((a.plan / 'timeline.json').read_text())
BODY = ('upperarm', 'lowerarm', 'wrist', 'finger', 'metacarpal', 'spine0', 'clavicle')
scene.frame_set(1)
ad = rig.animation_data
try:
    fcs = ad.action.fcurves
except AttributeError:
    from bpy_extras import anim_utils
    fcs = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot).fcurves
gone = [fc for fc in fcs if fc.data_path.startswith('pose.bones["') and fc.data_path.split('"')[1].startswith(BODY)]
for fc in gone: fcs.remove(fc)
for o in [o for o in bpy.data.objects if o.name.startswith('GoldCandle flip coin')]:
    bpy.data.objects.remove(o, do_unlink=True)
try:
    import hand_polish; hand_polish._LAST.clear(); hand_polish._CURVES.clear()
except Exception:
    pass
print('REDO removed', len(gone), 'body curves', flush=True)
import show_habits; show_habits.perform(grix_motion, a.plan, scene)   # the coin flip only when a show would play it
ev = grix_motion.animate(scene, rig, meta['timeline'], meta['total'], FPS, meta.get('seed', 7), bpy.data.materials.get('Coin gold'),
                         master=gesture_plan.master_beats(a.plan))
a.events.write_text(json.dumps([dict(start=t, gesture=g, hold=h) for t, g, h in ev]))
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(a.out.resolve()))
print('REDO saved', a.out, len(ev), 'gestures', flush=True)
