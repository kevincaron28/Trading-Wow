"""Grix's on-air performance for one episode, from real speech (private R&D).

Run in the newsroom file made by newsroom_grix.py:
  blender -b grix-newsroom.blend --python perform_grix.py -- --cues cues.json --plan EP --out performed.blend

* Mouth: ChatGPT's Rhubarb -> Meta viseme mapping from animate_mpfb.py (X sil, A PP, B DD, C E, D aa,
  E O, F U, G FF, H TH) at full strength (0.85 in ChatGPT's first pass), with a short approach from the previous shape, plus
  jawOpen on the open vowels so the jaw moves with the lips.
* Eyes: blinks every 2.5 to 5 s (seeded, so a re-render is identical) instead of one fixed blink.
* Brows and smile: a brow lift as each new story starts, a small smile on the sign-off.
* Head: slow sway (sum of slow sines) and a small nod at each story, on the MPFB head and neck bones.
* Cameras: wide establishing shot for the first second, close-up for the headline and for the chart
  picture-in-picture, three-quarter angle for the Google Play sign-off (timeline markers).
Writes shots.json (which camera when, where the head sits in the close-up frame for the bubble).
"""
import bpy, json, math, argparse, sys, pathlib, random, os
from mathutils import Vector, Euler
from bpy_extras.object_utils import world_to_camera_view

p = argparse.ArgumentParser()
p.add_argument('--cues', required=True, type=pathlib.Path); p.add_argument('--plan', required=True, type=pathlib.Path)
p.add_argument('--out', required=True, type=pathlib.Path)
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
scene = bpy.context.scene; FPS = 30; scene.render.fps = FPS
meta = json.loads((a.plan / 'timeline.json').read_text()); timeline = meta['timeline']; total = meta['total']
base = next(o for o in bpy.data.objects if o.type == 'MESH' and o.data.shape_keys and 'viseme_PP' in o.data.shape_keys.key_blocks)
rig = base.find_armature() or next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
keys = base.data.shape_keys.key_blocks
rnd = random.Random(meta.get('seed', 7))
fr = lambda t: 1 + round(t * FPS)

cues = json.loads(a.cues.read_text())['mouthCues']; assert cues
# ---- face: lip sync, jaw, blinks, brows, eyes and mood (grix_face.py; Dec 18). GRIX_FACE=legacy = Dec 17 driver.
if os.environ.get('GRIX_FACE', 'v2') == 'legacy':
    # ---- mouth (ChatGPT's mapping)
    mapping = {'X': 'sil', 'A': 'PP', 'B': 'DD', 'C': 'E', 'D': 'aa', 'E': 'O', 'F': 'U', 'G': 'FF', 'H': 'TH'}
    jaw = {'D': .52, 'E': .32, 'C': .2, 'F': .14, 'H': .1, 'B': .06}  # Dec 17: wider than ChatGPT's first pass, reads at phone size
    vis = [keys['viseme_' + v] for v in set(mapping.values())]
    cues = json.loads(a.cues.read_text())['mouthCues']; assert cues
    def mouth(frame, label, w=1.0):
        for k in vis:
            k.value = w if (k.name == 'viseme_' + mapping[label] and label != 'X') else 0.0; k.keyframe_insert('value', frame=frame)
        if 'jawOpen' in keys:
            keys['jawOpen'].value = jaw.get(label, 0.0) * w; keys['jawOpen'].keyframe_insert('value', frame=frame)
    prev = 'X'; last = 0.0
    for c in cues:
        t, e, lab = float(c['start']), float(c['end']), c['value']
        if t < last - 1e-3 or e <= t or lab not in mapping: raise ValueError('invalid Rhubarb cue %r' % c)
        f = fr(t); end = max(f, fr(e) - 1)
        mouth(max(1, f - 1), prev); mouth(f, lab); mouth(end, lab); prev, last = lab, e
    mouth(fr(total), 'X')

    # ---- eyes, brows, smile
    def pulse(name, t0, up, hold, down, value):
        if name not in keys: return
        k = keys[name]
        for t, v in ((t0, 0), (t0 + up, value), (t0 + up + hold, value), (t0 + up + hold + down, 0)):
            k.value = v; k.keyframe_insert('value', frame=fr(max(0, min(total, t))))
    t = 1.2
    while t < total - 0.3:
        for side in ('eyeBlinkLeft', 'eyeBlinkRight'): pulse(side, t, 0.06, 0.03, 0.1, 0.95)
        t += rnd.uniform(2.5, 5.0)
    for sc in timeline:
        if sc['shot'] != 'cta':
            for b in ('browInnerUp', 'browOuterUpLeft', 'browOuterUpRight'): pulse(b, sc['vstart'] - 0.05, 0.18, 0.5, 0.35, 0.45)
        if sc['tone'] == 'down' and sc['shot'] == 'chart':
            for b in ('browDownLeft', 'browDownRight'): pulse(b, sc['vstart'] + 0.9, 0.3, 0.8, 0.4, 0.25)
    cta = timeline[-1]
    for s in ('mouthSmileLeft', 'mouthSmileRight'): pulse(s, cta['start'], 0.4, cta['length'] - 0.6, 0.2, 0.35)
    pulse('mouthSmileLeft', 0.05, 0.3, 0.6, 0.4, 0.2); pulse('mouthSmileRight', 0.05, 0.3, 0.6, 0.4, 0.2)
else:
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import grix_face
    face = grix_face.perform(cues, timeline, total, plan_dir=a.plan, seed=meta.get('seed', 7),
                             render_step=max(1, round(FPS / meta.get('anchor_fps', FPS))))
    (a.out.parent / 'face-report.json').write_text(json.dumps(face, indent=2))

# ---- head and neck motion on top of the anchor pose
import re
beats = []
for sc in timeline:
    for w0, w1, word in sc.get('words', []):
        if re.search(r"\d|percent|gold|record|doubled|tripled|biggest|alert", word, re.I) and (not beats or w0 - beats[-1] > 0.9): beats.append(w0 - 0.04)
# A listener's head moves less than a talker's (Dec 21, media/ROADMAP.md finding 4: the sway was the same either way).
# In a show, other anchors' lines come as "listen" scenes; an episode with one anchor has none, so nothing changes there.
own = [(sc['start'], sc['start'] + sc['length']) for sc in timeline if sc['shot'] != 'listen']


def calm(tt, quiet=0.6, ease=0.4):
    if not own or len(own) == len(timeline): return 1.0
    d = min(0.0 if s <= tt <= e else min(abs(tt - s), abs(tt - e)) for s, e in own)
    return 1.0 - (1.0 - quiet) * min(1.0, d / ease)


if rig:
    for name, amp in (('head', 1.0), ('neck01', 0.5)):
        pb = rig.pose.bones.get(name)
        if not pb: continue
        q0 = pb.rotation_quaternion.copy() if pb.rotation_mode == 'QUATERNION' else pb.rotation_euler.to_quaternion()
        pb.rotation_mode = 'QUATERNION'
        ph = [rnd.uniform(0, 6.28) for _ in range(6)]
        for f in range(1, fr(total) + 1, 3):
            tt = (f - 1) / FPS
            yaw = amp * (2.2 * math.sin(tt * 0.55 + ph[0]) + 0.9 * math.sin(tt * 1.3 + ph[1]))
            pitch = amp * (1.2 * math.sin(tt * 0.7 + ph[2]) + 0.5 * math.sin(tt * 1.9 + ph[3]))
            roll = amp * (0.8 * math.sin(tt * 0.45 + ph[4]))
            for sc in timeline:  # a small nod as each story starts
                d = tt - sc['vstart']
                if 0 <= d < 0.6: pitch += amp * 3.0 * math.sin(math.pi * d / 0.6)
                # bad news sinks the head to one side; he leans into it and comes back up for the next story
                if sc.get('tone') == 'down' and 0 <= d < sc['length']:
                    w = min(1.0, d / 0.5, max(0.0, sc['length'] - d) / 0.4); roll += amp * 2.6 * w; pitch += amp * 1.4 * w
            for b in beats:      # a short beat on numbers and key words
                d = tt - b
                if 0 <= d < 0.36: pitch += amp * 1.7 * math.sin(math.pi * d / 0.36)
            k = calm(tt); yaw, pitch, roll = yaw * k, pitch * k, roll * k
            dq = Euler((math.radians(pitch), math.radians(roll), math.radians(yaw)), 'XYZ').to_quaternion()
            pb.rotation_quaternion = q0 @ dq; pb.keyframe_insert('rotation_quaternion', frame=f)

# ---- body: breathing, sway and hand gestures timed to the script (grix_motion.py, motion + set session)
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import grix_motion
import show_habits; show_habits.perform(grix_motion, a.plan, scene)   # his coin flip only when it is the show's habit (ROADMAP item 12)
try:
    # the show's own beats (SHOW/timeline.json) say when the body is on screen and which item a line is about
    import gesture_plan
    gestures = grix_motion.animate(scene, rig, timeline, total, FPS, meta.get('seed', 7), bpy.data.materials.get('Coin gold'),
                                   master=gesture_plan.master_beats(a.plan))
except Exception as e:  # never lose an episode over body motion
    import traceback; traceback.print_exc(); print('MOTION skipped:', e, flush=True); gestures = []

# ---- cameras on timeline markers
cams = {o.name.split(' / ')[0]: o for o in scene.objects if o.type == 'CAMERA'}
plan = [(0.0, 'CAM_01')] + [(min(1.0, timeline[0]['length'] * 0.3), 'CAM_02')]
for sc in timeline[1:]:
    plan.append((sc['start'], 'CAM_03' if sc['shot'] == 'cta' else 'CAM_02'))
scene.timeline_markers.clear()
for t0, cam in plan:
    m = scene.timeline_markers.new(cam, frame=fr(t0)); m.camera = cams[cam]
scene.camera = cams['CAM_01']
scene.frame_start = 1; scene.frame_end = fr(total)
# Where the head sits in the close-up, for the chart bubble.
scene.frame_set(fr(timeline[1]['start']) if len(timeline) > 1 else 1)
hw = Vector(scene['head_world']) if 'head_world' in scene else Vector((0, 0, 2.3))
uv = world_to_camera_view(scene, cams['CAM_02'], hw)
shots = dict(fps=FPS, total=total, cameras=[dict(start=t0, camera=c) for t0, c in plan], pip_head_uv=[uv.x, uv.y],
             gestures=[dict(start=t0, gesture=g, hold=h) for t0, g, h in gestures])
(a.out.parent / 'shots.json').write_text(json.dumps(shots, indent=2))
scene['speech_cue_count'] = len(cues); scene['status'] = 'private R&D: performance from real speech, review required'
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(a.out.resolve()))
print('PERFORM', len(cues), 'cues,', scene.frame_end, 'frames, cameras', plan, 'head uv', tuple(round(v, 3) for v in uv), flush=True)
