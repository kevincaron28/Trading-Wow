"""GoldCandle Live: the news team looks at each other (media/ROADMAP.md item 8, Dec 21 2026).

Before this, every anchor looked at the camera the whole show, talking or listening, with small saccades around the lens
(face_track.py) and the same head sway either way (roadmap finding 4). Now, in the shared newsroom:

* a listener looks at whoever is talking for most of the line, with a few short glances away (down at the desk or back
  to the lens), and turns to the new speaker a beat after a new line starts;
* a speaker looks at the person they name ("Thanks, Zip") from just before the name until a little after it, then back
  to the camera; a toss, reply or reaction that names nobody looks at its partner for its first (or, for a toss, last)
  second;
* the eyes move first (a quick saccade), the head follows a few frames later and takes most of the turn, and the eyes
  ease back toward the middle as the head arrives, so the gaze stays on the person.

Render cost: none (only head, neck and eye rotations change). Runs in show_stage.py once everyone sits in the one
newsroom, because only there are the other anchors' heads in known places. GOLDCANDLE_GAZE=0 turns it off.

plan() and curves() are plain Python (studio3d/test_gaze.py); apply() keys the bones in Blender.
"""
import math, os, random, re

FPS = 30
NAMES = {"grix": "Grix", "zip": "Zip", "mags": "Mags", "fenwick": "Fenwick"}

EYE_SPEED = 14.0        # degrees per frame: a saccade (about 420 degrees a second) lands in two or three frames
HEAD_LAG = 4            # frames the head waits after the eyes start to move
HEAD_TAU = 0.16         # seconds: how fast the head settles on its share of the turn (90 percent in about 0.4 s)
HEAD_SHARE = (0.72, 0.5)        # share of the turn the head takes (yaw, pitch); the eyes do the rest
HEAD_MAX = (45.0, 12.0)         # degrees (yaw, pitch)
EYE_MAX = (20.0, 10.0)
BEHIND = 105.0          # someone further round than this (Zip at the wall behind the desk): turn toward them, not all the way
NECK_SHARE = 0.35       # of the head's turn, the neck takes this much (same split as perform_grix.py's sway)

LISTEN_DELAY = (0.08, 0.25)     # seconds after a new line starts before a listener's eyes go to the new speaker
GLANCE_EVERY = 3.0      # seconds of listening per glance away
GLANCE_LEN = (0.35, 0.7)
GLANCE_SHARE = 0.25     # at most this much of a line is spent glancing away
NAME_BEFORE, NAME_AFTER, NAME_HOLD = 0.3, 0.6, 0.9   # look at a named person from just before the name, at least 0.9 s
NAME_EARLY = 1.6        # a partner named this soon after the line starts is looked at from its first word
NAME_GAP = 1.5          # names closer together than this (a roll call) get one look, at the first
PARTNER_LOOK = 1.0      # seconds a toss / reply / reaction looks at its partner when the line names nobody
ADDRESS = ("toss", "reply", "react", "link")
TURN_LEAD = 0.45        # seconds before their line a speaker starts turning to the lens (Dec 23 polish)
SOLO_SHOTS = ("single", "tight", "close", "side")   # shots that cut to the speaker alone

CAMERA = "camera"


def fr(t):
    return 1 + round(t * FPS)


def _bare(word):
    w = re.sub(r"[^a-z']", "", word.lower())
    return w[:-2] if w.endswith("'s") else w.strip("'")


def named(beat, anchors):
    """(word start, word end, anchor) for each other anchor the line names, roll calls thinned to their first name."""
    by_name = {NAMES[a].lower(): a for a in anchors if a in NAMES and a != beat["speaker"]}
    hits = []
    for w0, w1, word in beat.get("words") or []:
        a = by_name.get(_bare(word))
        if a and (not hits or w0 - hits[-1][0] >= NAME_GAP):
            hits.append((float(w0), float(w1), a))
    return hits


def _speech(beat):
    words = beat.get("words") or []
    vs = float(beat.get("vstart", beat["start"]))
    ve = float(words[-1][1]) if words else vs + 0.6 * float(beat["length"])
    return vs, max(vs, ve)


def plan(beats, anchors, seed=7):
    """Who each anchor looks at, as change points: {anchor: [(seconds, target), ...]}, target = CAMERA, another
    anchor's id, or ("glance", yaw, pitch) for a short look away (degrees from the camera)."""
    anchors = list(anchors)
    out = {}
    for a in anchors:
        rnd = random.Random("%s|%s" % (seed, a))
        ev = [(0.0, CAMERA)]
        prev_t0, prev_spk = 0.0, None
        for b in beats:
            t0, t1 = float(b["start"]), float(b["start"]) + float(b["length"])
            spk = b["speaker"]
            if spk == a:
                looks = [(max(t0, w0 - NAME_BEFORE), min(t1, max(w1 + NAME_AFTER, w0 + NAME_HOLD)), who)
                         for w0, w1, who in named(b, anchors)]
                partner = b.get("partner")
                vs, ve = _speech(b)
                if looks and looks[0][2] == partner and looks[0][0] - vs < NAME_EARLY:
                    # "On it, Grix.": a name early in the line keeps the eye contact from the first word
                    looks[0] = (max(t0, vs - 0.15),) + looks[0][1:]
                # Dec 23 polish: the cut to a speaker lands on the first frame of their line, and the turn to the lens took
                # about 0.4 s, so the shot opened on a head in profile still looking at the last speaker. A line shot on the
                # speaker alone, after someone else's line, that doesn't open on a look at someone now starts its turn
                # TURN_LEAD before the line (never before the previous line has run 0.3 s): the head is on the lens at the cut.
                lead = t0 if (b.get("shot") not in SOLO_SHOTS or prev_spk in (None, a) or (looks and looks[0][0] - t0 < 0.5)) else max(prev_t0 + 0.3, t0 - TURN_LEAD)
                ev.append((min(t0, lead), CAMERA))
                if looks and b.get("role") == "toss" and looks[-1][2] == partner:
                    looks[-1] = looks[-1][:1] + (t1, partner)      # a toss that names its partner hands over: hold to the end
                if not looks and b.get("role") in ADDRESS and partner in anchors and partner != a:
                    if b["role"] == "toss":   # hands over at the end of the line
                        looks = [(max(t0, vs, ve - PARTNER_LOOK), min(t1, ve + 0.25), partner)]
                    else:                     # answers the one who spoke to them, then turns to the viewers
                        looks = [(max(t0, vs - 0.15), min(t1, vs + min(PARTNER_LOOK, 0.45 * (ve - vs) + 0.3)), partner)]
                for k, (s, e, who) in enumerate(looks):
                    if k + 1 < len(looks): e = min(e, looks[k + 1][0])
                    if e - s < 0.3: continue
                    ev.append((s, who))
                    # a look that runs to the end of the line holds into the next one (no flick to the lens and back)
                    if e < t1 - 0.3: ev.append((e, CAMERA))
            elif spk in anchors:
                s = t0 + rnd.uniform(*LISTEN_DELAY)
                ev.append((s, spk))
                span = t1 - s
                n = int(span / GLANCE_EVERY) if span > 2.4 else 0
                budget = GLANCE_SHARE * span
                lo, hi = s + 0.8, t1 - 0.5
                for i in range(n):
                    d = min(rnd.uniform(*GLANCE_LEN), budget)
                    if d < 0.3: break
                    # one glance in each equal slice of the line, so two never overlap
                    a0 = lo + (hi - lo) * i / n; a1 = lo + (hi - lo) * (i + 1) / n - d
                    if a1 <= a0: continue
                    g0 = rnd.uniform(a0, a1)
                    where = CAMERA if rnd.random() < 0.3 else ("glance", round(rnd.uniform(-6, 6), 1), -9.0)
                    ev += [(g0, where), (g0 + d, spk)]
                    budget -= d
            else:
                ev.append((t0, CAMERA))
            prev_t0, prev_spk = t0, spk
        # later entries at the same moment win; drop repeats
        ev.sort(key=lambda x: x[0])
        clean = []
        for t, tg in ev:
            if clean and abs(clean[-1][0] - t) < 1e-6: clean[-1] = (t, tg)
            else: clean.append((t, tg))
        flat = []
        for t, tg in clean:
            if not flat or flat[-1][1] != tg: flat.append((round(t, 3), tg))
        out[a] = flat
    return out


def target_at(events, t):
    cur = CAMERA
    for t0, tg in events:
        if t0 <= t + 1e-9: cur = tg
        else: break
    return cur


def angle_to(head, forward, other):
    """(yaw, pitch) in degrees from an anchor's camera direction to another head; yaw > 0 turns to the anchor's left
    (counterclockwise seen from above)."""
    fx, fy = forward[0], forward[1]; n = math.hypot(fx, fy) or 1.0; fx, fy = fx / n, fy / n
    dx, dy, dz = other[0] - head[0], other[1] - head[1], other[2] - head[2]
    yaw = math.degrees(math.atan2(fx * dy - fy * dx, fx * dx + fy * dy))
    pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
    return yaw, pitch


def _clip(v, m):
    return max(-m, min(m, v))


def goal(target, angles):
    """Where the whole gaze (head and eyes together) should point, in degrees from the camera."""
    if target == CAMERA or target is None: return 0.0, 0.0
    if isinstance(target, (tuple, list)): return float(target[1]), float(target[2])
    yaw, pitch = angles.get(target, (0.0, 0.0))
    reach = HEAD_MAX[0] + EYE_MAX[0]
    if abs(yaw) > BEHIND: yaw = math.copysign(0.9 * reach, yaw)
    return _clip(yaw, reach), _clip(pitch, HEAD_MAX[1] + EYE_MAX[1])


def curves(events, angles, total, fps=FPS):
    """Per 30 fps frame: head_yaw, head_pitch, eye_yaw, eye_pitch (degrees, added on top of the existing motion).
    angles: {anchor: (yaw, pitch)} from this anchor's head (angle_to)."""
    n = 1 + round(total * fps)
    G = [goal(target_at(events, i / fps), angles) for i in range(n)]
    alpha = 1 - math.exp(-1.0 / (fps * HEAD_TAU))
    out = {k: [0.0] * n for k in ("head_yaw", "head_pitch", "eye_yaw", "eye_pitch")}
    line = [0.0, 0.0]; head = [0.0, 0.0]
    for i in range(n):
        lagged = G[max(0, i - HEAD_LAG)]
        for c in (0, 1):
            step = G[i][c] - line[c]                         # eyes: a quick, speed-limited saccade
            line[c] += _clip(step, EYE_SPEED)
            hg = _clip(HEAD_SHARE[c] * lagged[c], HEAD_MAX[c])   # head: waits, then eases in
            head[c] += (hg - head[c]) * alpha
        out["head_yaw"][i], out["head_pitch"][i] = round(head[0], 3), round(head[1], 3)
        out["eye_yaw"][i] = round(_clip(line[0] - head[0], EYE_MAX[0]), 3)
        out["eye_pitch"][i] = round(_clip(line[1] - head[1], EYE_MAX[1]), 3)
    return out


def summary(events, beats, anchor, total):
    """Share of each listened line spent on its speaker, and the looks while talking (for the stage log)."""
    listen, on = 0.0, 0.0
    step = 0.05
    for b in beats:
        if b["speaker"] == anchor: continue
        t = float(b["start"])
        while t < float(b["start"]) + float(b["length"]):
            listen += step; on += step * (target_at(events, t) == b["speaker"]); t += step
    looks = [tg for _, tg in events if isinstance(tg, str) and tg != CAMERA]
    return dict(on_speaker=round(on / listen, 2) if listen else None, changes=len(events), looks=len(looks))


# ----------------------------------------------------------------------------- Blender

def _fcurves(rig, bone, pb):
    import bpy  # noqa: F401
    ad = rig.animation_data or rig.animation_data_create()
    path = 'pose.bones["%s"].rotation_quaternion' % bone

    def find():
        act = ad.action
        if act is None: return [None] * 4
        try:
            fcs = act.fcurves
        except AttributeError:
            from bpy_extras import anim_utils
            fcs = anim_utils.action_get_channelbag_for_slot(act, ad.action_slot).fcurves
        return [fcs.find(path, index=i) for i in range(4)]
    got = find()
    if any(f is None for f in got):
        pb.keyframe_insert('rotation_quaternion', frame=1)
        got = find()
    return got


def _turn(rig, bone, yaw, pitch, up_w, side_w, n):
    """Add a turn (degrees per frame, about the world's up and the anchor's left-right axis) to one bone's keys."""
    from mathutils import Quaternion
    pb = rig.pose.bones.get(bone)
    if pb is None: return False
    if pb.rotation_mode != 'QUATERNION':
        q = pb.rotation_euler.to_quaternion() if pb.rotation_mode != 'AXIS_ANGLE' else Quaternion(
            pb.rotation_axis_angle[1:], pb.rotation_axis_angle[0])
        pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = q
    fcs = _fcurves(rig, bone, pb)
    if any(f is None for f in fcs): return False
    to_arm = rig.matrix_world.to_3x3().normalized().inverted()
    to_bone = pb.bone.matrix_local.to_3x3().normalized().inverted()
    up = (to_bone @ (to_arm @ up_w)).normalized(); side = (to_bone @ (to_arm @ side_w)).normalized()
    old = [[fc.evaluate(f) for f in range(1, n + 1)] for fc in fcs]
    new, prev = [], None
    for i in range(n):
        q = Quaternion((old[0][i], old[1][i], old[2][i], old[3][i]))
        if yaw[i] or pitch[i]:
            q = Quaternion(up, math.radians(yaw[i])) @ Quaternion(side, math.radians(pitch[i])) @ q
        if prev is not None and q.dot(prev) < 0: q.negate()
        new.append(q); prev = q
    for c, fc in enumerate(fcs):
        kp = fc.keyframe_points; kp.clear(); kp.add(n)
        co = []
        for i in range(n): co += [i + 1, new[i][c]]
        kp.foreach_set('co', co); kp.foreach_set('handle_left', co); kp.foreach_set('handle_right', co)
        for k in kp: k.interpolation = 'LINEAR'
        fc.update()
    return True


EYE_BONES = ('eye.L', 'eye.R', 'eye_L', 'eye_R', 'Eye.L', 'Eye.R')


def _forwards(scene, rigs, heads, cams):
    """The way each anchor's face points with no gaze added: the eye bones (tail ahead of the eyeball), averaged over a
    few frames so sway and saccades cancel; the anchor's own close-up camera when the eyes can't tell."""
    from mathutils import Vector
    acc = {a: Vector() for a in rigs}
    end = scene.frame_end
    for f in sorted({1 + round(k * (end - 1) / 7) for k in range(8)}):
        scene.frame_set(f)
        for a, rig in rigs.items():
            for b in [b for b in EYE_BONES if b in rig.pose.bones][:2]:
                pb = rig.pose.bones[b]; d = rig.matrix_world @ pb.tail - rig.matrix_world @ pb.head
                d.z = 0
                if d.length > 1e-6: acc[a] += d.normalized()
    out = {}
    for a in rigs:
        cam = cams.get(a)
        fb = (cam.location - heads[a]) if cam is not None else Vector((0, -1, 0))
        fb.z = 0; fb = fb.normalized() if fb.length > 1e-6 else Vector((0, -1, 0))
        if acc[a].length < 1e-6 or acc[a].normalized().dot(fb) < 0.5: out[a] = (fb, 'camera')
        else: out[a] = (acc[a].normalized(), 'eyes')
    return out


def apply(scene, meta, rigs, heads, cams=None):
    """Key the looks into every anchor in the shared newsroom. meta: the show's timeline.json; rigs: {id: (rig, face)};
    heads: {id: world head position}; cams: {id: that anchor's own close-up camera}. Returns a report."""
    if os.environ.get('GOLDCANDLE_GAZE', '1') == '0':
        print('STAGE gaze: off (GOLDCANDLE_GAZE=0)', flush=True); return dict(off=True)
    from mathutils import Vector
    beats = meta['timeline']; anchors = [a for a in heads if rigs.get(a) and rigs[a][0].type == 'ARMATURE']
    n = scene.frame_end; total = (n - 1) / FPS
    events = plan(beats, anchors, meta.get('seed', 7))
    fh = _forwards(scene, {a: rigs[a][0] for a in anchors}, heads, cams or {})
    fwd = {a: v[0] for a, v in fh.items()}; how = {a: v[1] for a, v in fh.items()}
    scene.frame_set(1)
    rep = {}
    up = Vector((0, 0, 1))
    for a in anchors:
        rig = rigs[a][0]
        angles = {b: angle_to(heads[a], fwd[a], heads[b]) for b in anchors if b != a}
        c = curves(events[a], angles, total)
        side = fwd[a].cross(up).normalized()       # turning about this raises the gaze
        neck = rig.pose.bones.get('neck01') is not None
        hy = [v * (1 - NECK_SHARE) if neck else v for v in c['head_yaw']]
        hp = [v * (1 - NECK_SHARE) if neck else v for v in c['head_pitch']]
        done = []
        if neck and _turn(rig, 'neck01', [v * NECK_SHARE for v in c['head_yaw']], [v * NECK_SHARE for v in c['head_pitch']], up, side, n):
            done.append('neck01')
        eye_bones = [b for b in EYE_BONES if b in rig.pose.bones][:2]
        if not eye_bones:   # no eye bones: the head carries the whole look
            hy = [h + e for h, e in zip(hy, c['eye_yaw'])]; hp = [h + e for h, e in zip(hp, c['eye_pitch'])]
        if _turn(rig, 'head', hy, hp, up, side, n): done.append('head')
        for b in eye_bones:
            if _turn(rig, b, c['eye_yaw'], c['eye_pitch'], up, side, n): done.append(b)
        rep[a] = dict(summary(events[a], beats, a, total), forward=how[a], bones=done,
                      angles={b: [round(v, 1) for v in ang] for b, ang in angles.items()},
                      max_head=round(max(map(abs, c['head_yaw'])), 1), max_eye=round(max(map(abs, c['eye_yaw'])), 1))
        print('STAGE gaze %s: %s' % (a, rep[a]), flush=True)
    scene.frame_set(1)
    return rep
