"""Drive Grix's face in Blender from face_track curves (lip sync, jaw, blinks, brows, eyes, mood).

Works with whatever face rig the current Grix model has, so the model can keep changing:
* shape keys: any of the Meta `viseme_*` and ARKit keys that exist are used; missing ones are logged.
* jaw: if the rig has a `jaw` bone with real weights on the face, the bone opens the mouth so the
  lower teeth and tongue move with the chin (shape keys alone leave them behind); `jawOpen` adds lip
  shape on top. With no usable jaw bone, `jawOpen` does all of it.
* eyes: `eye.L` / `eye.R` bones turn the eyeballs for small saccades; axes are measured, not assumed.

Used by perform_grix.py (episodes) and face_lab.py (review sheet and close-up test clips).
Set GRIX_FACE=legacy to get the Dec 17 driver (for before/after comparisons).
"""
import bpy, json, math, pathlib, sys, wave
from mathutils import Quaternion, Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import face_track as ft

JAW_DEG = 17.0        # bone rotation at jaw = 1.0 (wide "aa")
JAW_KEY_SHARE = 0.4   # jawOpen key at jaw = 1.0 when the bone carries the opening
EYE_GAIN = 1.0


def find_face():
    base = next(o for o in bpy.data.objects
                if o.type == 'MESH' and o.data.shape_keys and 'viseme_PP' in o.data.shape_keys.key_blocks)
    rig = base.find_armature() or next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
    return base, rig


def _weighted(obj, group, cut=0.25):
    vg = obj.vertex_groups.get(group)
    if vg is None:
        return 0
    i = vg.index
    return sum(1 for v in obj.data.vertices for g in v.groups if g.group == i and g.weight >= cut)


def _tail(rig, pb):
    bpy.context.view_layer.update()
    return rig.matrix_world @ pb.tail


def _rot(pb, q0, axis, deg):
    ax = Vector((1, 0, 0)) if axis == 'X' else Vector((0, 0, 1)) if axis == 'Z' else Vector((0, 1, 0))
    pb.rotation_quaternion = q0 @ Quaternion(ax, math.radians(deg))


def calibrate(base, rig):
    """Measure what this model's rig can do; returns a JSON-able report used by apply()."""
    rep = dict(base=base.name, rig=rig.name if rig else None, keys_missing=[], jaw='shape-key', eyes=None)
    keys = base.data.shape_keys.key_blocks
    want = {'viseme_' + v for v in ft.VISEMES} | {k for m in ft.MOODS.values() for k in m} | {
        'jawOpen', 'eyeBlinkLeft', 'eyeBlinkRight', 'eyeLookDownLeft', 'eyeLookDownRight', 'browInnerUp',
        'browOuterUpLeft', 'browOuterUpRight'}
    rep['keys_missing'] = sorted(k for k in want if k not in keys)
    if not rig:
        return rep
    names = [b.name for b in rig.pose.bones]
    jaw = 'jaw' if 'jaw' in names else next((n for n in names if 'jaw' in n.lower()), None)
    if jaw:
        n = _weighted(base, jaw)
        teeth = [o.name for o in bpy.data.objects if o.type == 'MESH' and 'teeth' in o.name.lower()]
        teeth_w = {t: _weighted(bpy.data.objects[t], jaw, 0.1) for t in teeth}
        pb, q0 = _bone_q0(rig, jaw)
        best = None
        for axis in ('X',):          # bone Y runs along the jaw, so local X is the hinge
            for sign in (1, -1):
                _rot(pb, q0, axis, 10 * sign); t = _tail(rig, pb)
                pb.rotation_quaternion = q0; t0 = _tail(rig, pb)
                drop = t0.z - t.z
                if best is None or drop > best[0]: best = (drop, axis, sign)
        pb.rotation_quaternion = q0; bpy.context.view_layer.update()
        rep['jaw_bone'] = dict(name=jaw, face_verts=n, teeth_verts=teeth_w, axis=best[1], sign=best[2],
                               tail_drop_per_10deg=round(best[0], 4))
        if n >= 30 and best[0] > 0:
            rep['jaw'] = 'bone'
    eyes = {}
    for side in ('L', 'R'):
        nm = next((x for x in (f'eye.{side}', f'eye_{side}', f'Eye.{side}') if x in names), None)
        if not nm: continue
        pb, q0 = _bone_q0(rig, nm); t0 = _tail(rig, pb)
        d = {}
        for axis in ('X', 'Z'):
            _rot(pb, q0, axis, 5); d[axis] = _tail(rig, pb) - t0; pb.rotation_quaternion = q0
        pitch = max(d, key=lambda a: abs(d[a].z)); yaw = 'Z' if pitch == 'X' else 'X'
        eyes[side] = dict(bone=nm, pitch=pitch, pitch_sign=1 if d[pitch].z > 0 else -1,
                          yaw=yaw, yaw_sign=1 if d[yaw].x > 0 else -1)
    bpy.context.view_layer.update()
    rep['eyes'] = eyes or None
    return rep


def _bone_q0(rig, name):
    pb = rig.pose.bones[name]
    if pb.rotation_mode != 'QUATERNION':
        q = pb.rotation_euler.to_quaternion() if pb.rotation_mode != 'AXIS_ANGLE' else Quaternion(
            Vector(pb.rotation_axis_angle[1:]), pb.rotation_axis_angle[0])
        pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = q
    return pb, pb.rotation_quaternion.copy()


def pose_static(base, rig, cal, channels):
    """Set one pose with no keyframes (review sheet). Unlisted face keys go to 0."""
    keys = base.data.shape_keys.key_blocks
    driven = _driven_keys(keys)
    for k in driven: keys[k].value = 0.0
    for k, v in channels.items():
        if k in keys: keys[k].value = v
    j = channels.get('jaw', 0.0)
    if 'jawOpen' in keys: keys['jawOpen'].value = j * (JAW_KEY_SHARE if cal['jaw'] == 'bone' else 0.95)
    if cal['jaw'] == 'bone':
        jb = cal['jaw_bone']; pb, q0 = _bone_q0(rig, jb['name'])
        if '_q0' not in jb: jb['_q0'] = list(q0)
        _rot(pb, Quaternion(jb['_q0']), jb['axis'], jb['sign'] * JAW_DEG * j)
    bpy.context.view_layer.update()


def _driven_keys(keys):
    names = {'viseme_' + v for v in ft.VISEMES} | {k for m in ft.MOODS.values() for k in m} | {
        'jawOpen', 'eyeBlinkLeft', 'eyeBlinkRight', 'eyeLookDownLeft', 'eyeLookDownRight',
        'browInnerUp', 'browOuterUpLeft', 'browOuterUpRight'}
    names |= {k.name for k in keys if k.name.startswith('viseme_')}
    return [k for k in names if k in keys]


def _key_series(target, prop, values, start=1, index=-1):
    """Keyframe a per-frame series, skipping frames inside flat runs."""
    n = len(values)
    for i, v in enumerate(values):
        if 0 < i < n - 1 and abs(v - values[i - 1]) < 1e-4 and abs(values[i + 1] - v) < 1e-4:
            continue
        if index >= 0:
            getattr(target, prop)[index] = v
        else:
            setattr(target, prop, v)
        target.keyframe_insert(prop, frame=start + i, index=index)


def _clear(id_data, prefixes):
    ad = id_data.animation_data
    if not ad or not ad.action: return 0
    try:
        fcs = ad.action.fcurves
    except AttributeError:
        return 0
    gone = [fc for fc in fcs if fc.data_path.startswith(prefixes)]
    for fc in gone: fcs.remove(fc)
    return len(gone)


def read_env(wav_path):
    try:
        with wave.open(str(wav_path), 'rb') as w:
            rate, n, width, chans = w.getframerate(), w.getnframes(), w.getsampwidth(), w.getnchannels()
            raw = w.readframes(n)
        if width != 2: return None
        import array
        x = array.array('h'); x.frombytes(raw)
        return ft.loudness([v / 32768.0 for v in x[::chans]], rate)
    except Exception as e:
        print('FACE loudness unavailable:', e, flush=True)
        return None


def apply(base, rig, cal, ch):
    """Keyframe all channels (frame 1 = index 0)."""
    keys = base.data.shape_keys.key_blocks
    prefs = bpy.context.preferences.edit; old = prefs.keyframe_new_interpolation_type
    prefs.keyframe_new_interpolation_type = 'LINEAR'
    try:
        driven = _driven_keys(keys)
        _clear(base.data.shape_keys, tuple(f'key_blocks["{k}"]' for k in driven))
        n = len(ch['jaw'])
        used = []
        for k in driven:
            if k == 'jawOpen':
                share = JAW_KEY_SHARE if cal['jaw'] == 'bone' else 0.95
                vals = [j * share for j in ch['jaw']]
            else:
                vals = ch.get(k, [0.0] * n)
            _key_series(keys[k], 'value', vals); used.append(k)
        if rig and cal['jaw'] == 'bone':
            jb = cal['jaw_bone']; pb, q0 = _bone_q0(rig, jb['name'])
            _clear(rig, (f'pose.bones["{jb["name"]}"]',))
            ax = Vector((1, 0, 0)) if jb['axis'] == 'X' else Vector((0, 0, 1))
            qs = [q0 @ Quaternion(ax, math.radians(jb['sign'] * JAW_DEG * j)) for j in ch['jaw']]
            for comp in range(4):
                _key_series(pb, 'rotation_quaternion', [q[comp] for q in qs], index=comp)
            used.append('bone:' + jb['name'])
        if rig and cal.get('eyes'):
            for side, e in cal['eyes'].items():
                pb, q0 = _bone_q0(rig, e['bone'])
                _clear(rig, (f'pose.bones["{e["bone"]}"]',))
                axp = Vector((1, 0, 0)) if e['pitch'] == 'X' else Vector((0, 0, 1))
                axy = Vector((1, 0, 0)) if e['yaw'] == 'X' else Vector((0, 0, 1))
                qs = [q0 @ Quaternion(axp, math.radians(e['pitch_sign'] * p * EYE_GAIN)) @
                      Quaternion(axy, math.radians(e['yaw_sign'] * y * EYE_GAIN))
                      for p, y in zip(ch['eye_pitch'], ch['eye_yaw'])]
                for comp in range(4):
                    _key_series(pb, 'rotation_quaternion', [q[comp] for q in qs], index=comp)
                used.append('bone:' + e['bone'])
    finally:
        prefs.keyframe_new_interpolation_type = old
    return used


def perform(cues, timeline, total, plan_dir=None, seed=7, render_step=2):
    """Build and key the whole face performance; returns the report (also printed as FACE ...)."""
    base, rig = find_face()
    try:
        import grix_ears; grix_ears.ensure(base)
    except Exception as e:  # ears that cannot act are no reason to lose an episode
        print('EARS skipped:', e, flush=True)
    cal = calibrate(base, rig)
    metrics, env = {}, None
    if plan_dir:
        ep = pathlib.Path(plan_dir) / 'episode.json'
        if ep.exists():
            scenes = json.loads(ep.read_text()).get('scenes', [])
            metrics = {i: s.get('metric') for i, s in enumerate(scenes)}
        for name in ('voice16k.wav', 'voice.wav'):
            if (pathlib.Path(plan_dir) / name).exists():
                env = read_env(pathlib.Path(plan_dir) / name); break
    ch = ft.build(cues, timeline, total, metrics=metrics, env=env, seed=seed, render_step=render_step)
    used = apply(base, rig, cal, ch)
    moods = [ft.scene_mood(sc, metrics.get(i)) for i, sc in enumerate(timeline)]
    rep = dict(cal, used=used, moods=moods, loudness=bool(env), frames=len(ch['jaw']),
               jaw_peak=max(ch['jaw']), blinks=sum(1 for i in range(1, len(ch['eyeBlinkLeft']))
                                                  if ch['eyeBlinkLeft'][i] >= .99 > ch['eyeBlinkLeft'][i - 1]))
    print('FACE', json.dumps(rep), flush=True)
    return rep
