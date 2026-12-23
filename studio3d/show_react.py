"""GoldCandle Live: listeners react to what is being said (media/ROADMAP.md item 9, Dec 21 2026).

Before this, a goblin who was not talking only wore the mood of the scene (face_track.scene_mood: "concerned" for a
whole falling story) and, since item 8 (show_gaze.py), looked at whoever spoke. Nothing in a listener's face answered
the words themselves. Now, in the shared newsroom, each listener (Zip, Mags, Fenwick, and Grix while a guest talks)
gives a short reaction keyed to the line:

* a grin on good news: a big rise, Grix's "sell" or "list now", a raid that got cheaper (raiders buy), "Heh" banter;
* a wince on a big drop (or a raid that got pricier), held about a second, the head pulling back a touch;
* a raised brow (one brow, not both) on a figure that is news but not a big move, a "buy" call, a Blizzard change count;
* a small nod when they are named ("with Zip, Fenwick and Mags", "Thanks, Zip"), when a toss hands them the floor,
  and on a plain figure or a "wait" call; a small head shake on a "skip" call.

The reaction starts a beat after the word that causes it (the figure, the item, the call, the name), never while the
listener talks, never overlaps another of their own reactions, and is gone before their next line. Listeners are a
little out of step with each other (seeded), so two goblins never nod in unison.

Render cost: none (shape-key values and head and neck rotations only). Runs in show_stage.py right after the looks
(show_gaze.py), because it nods on top of the turned head. GOLDCANDLE_REACT=0 turns it off.

plan() and curves() are plain Python (studio3d/test_react.py); apply() keys them in Blender.
"""
import math, os, random, re

FPS = 30
NAMES = {"grix": "Grix", "zip": "Zip", "mags": "Mags", "fenwick": "Fenwick"}
BIG_MOVE = 20.0          # percent: a big move (same line as face_track.BIG_MOVE)

DELAY = (0.12, 0.30)     # seconds after the word that causes it before a listener reacts (they hear it first)
ATTACK, RELEASE = 0.18, 0.42
HOLD = {"grin": 0.75, "smile": 0.6, "wince": 0.8, "brow": 0.55, "nod": 0.2, "shake": 0.2}
MIN_HOLD = 0.12
CLEAR = 0.15             # a reaction is gone this long before the listener's own line starts
GAP = 0.25               # between two reactions of one listener
PER_LINE = 2             # most reactions one listener gives to one line
REPEAT = 10.0            # the same big reaction again this soon from one listener is softened (grin -> smile -> nod)
SOFTER = {"grin": "smile", "smile": "nod", "wince": "brow", "brow": "nod"}
# Each goblin's own way: Fenwick is old and dry (a smile where the others grin), Zip is quick to grin.
TEMPER = {"fenwick": {"grin": "smile"}}

# Face: shape-key offsets at full strength, added on top of the performance (keys a face does not have are skipped).
# One brow leads in "brow": both brows at once reads as surprise, one brow reads as "oh?".
FACE = {
    "grin":  {"mouthSmileLeft": .40, "mouthSmileRight": .44, "cheekSquintLeft": .26, "cheekSquintRight": .28,
              "eyeSquintLeft": .10, "eyeSquintRight": .10, "browOuterUpLeft": .12, "browOuterUpRight": .10,
              "Grix_Happy": .35, "Grix_EarPerk": .55},
    "smile": {"mouthSmileLeft": .22, "mouthSmileRight": .25, "cheekSquintLeft": .12, "cheekSquintRight": .13,
              "Grix_Happy": .2, "Grix_EarPerk": .25},
    "wince": {"eyeSquintLeft": .45, "eyeSquintRight": .52, "browDownLeft": .32, "browDownRight": .28, "browInnerUp": .30,
              "mouthStretchLeft": .34, "mouthStretchRight": .30, "mouthFrownLeft": .22, "mouthFrownRight": .2,
              "noseSneerLeft": .18, "noseSneerRight": .24, "Grix_Happy": -.3, "Grix_EarDroop": .55},
    "brow":  {"browOuterUpLeft": .55, "browOuterUpRight": .16, "browInnerUp": .18, "eyeWideLeft": .14,
              "Grix_EarPerk": .3},
    "nod":   {"browInnerUp": .06},
    "shake": {"browDownLeft": .12, "browDownRight": .12, "mouthPressLeft": .15, "mouthPressRight": .15},
}
# The first preview (Dec 21, listeners' own close-ups) showed these too faint to read on a phone: each kind is scaled up
# by this much on top of the values above (shape keys still stop at their slider limits).
STRENGTH = {"grin": 1.7, "smile": 1.5, "wince": 1.7, "brow": 1.7, "nod": 1.0, "shake": 1.4}
# Head: (seconds after the reaction starts, yaw, pitch) waypoints in degrees, pitch < 0 dips the chin (show_gaze's
# convention: about the anchor's left-right axis, positive raises the gaze). Each eases between waypoints.
HEAD = {
    "nod":   [(0.0, 0, 0), (0.16, 0, -5.0), (0.36, 0, 0.6), (0.52, 0, -2.6), (0.75, 0, 0)],
    "grin":  [(0.0, 0, 0), (0.2, 0, 1.6), (0.45, 0, -2.4), (0.75, 0, 0)],
    "smile": [(0.0, 0, 0), (0.22, 0, -2.4), (0.5, 0, 0)],
    "wince": [(0.0, 0, 0), (0.14, 0, 3.0), (0.9, 0, 2.2), (1.3, 0, 0)],
    "brow":  [(0.0, 0, 0), (0.2, 0, 1.4), (0.8, 0, 1.0), (1.1, 0, 0)],
    "shake": [(0.0, 0, 0), (0.14, 3.2, 0), (0.34, -3.2, 0), (0.54, 2.2, 0), (0.74, 0, 0)],
}
NECK_SHARE = 0.3
# Listeners react with the body too (roadmap M6, Dec 23): on a crash the listener leans back about an inch, on a big gain
# leans in, the chest turning about the hips (spine03, as show_emotes' chest layers) with the face's wince or grin. The
# goblins are built at twice life size and spine03 sits about 0.9 m under the top of the head, so 3 degrees back moves
# the head about 5 cm (an inch at life size); in is a little less, because a chest tipped forward carries the hands
# toward the desk. Only where the listener's body is on screen: a two-shot they are in, or the room shot. (bone degrees,
# positive back, as show_emotes.LAYER; waypoints in seconds after the reaction starts, squeezed like HEAD.)
# GOLDCANDLE_REACT_LEAN=0 (or GOLDCANDLE_EMOTES=0, every move off) keeps the reactions to the face and head.
LEAN = {"back": [(0.0, 0.0), (0.22, 3.0), (0.9, 2.6), (1.35, 0.0)],
        "in": [(0.0, 0.0), (0.3, -2.2), (0.95, -2.0), (1.4, 0.0)]}
LEAN_BONE = "spine03"

GOOD = {"sell", "flip", "craft"}                 # show_verdicts actions that read as good news for a seller
SKIP = {"skip"}
CALL = re.compile(r"^(sell|list|buy|wait|hold|skip|craft|flip)$")
FIGURE = re.compile(r"\d|percent", re.I)
GOOD_WORDS = {"heh", "nice", "wow", "jump", "running", "go", "respect"}
BAD_WORDS = {"ouch", "oof"}


def fr(t):
    return 1 + round(t * FPS)


def _bare(word):
    w = re.sub(r"[^a-z']", "", str(word).lower())
    return w[:-2] if w.endswith("'s") else w.strip("'")


def _pct(text):
    m = re.search(r"([+-−]?\d+(?:\.\d+)?)\s*(?:%|percent)", str(text or "").replace("−", "-"))
    return float(m.group(1)) if m else None


def mood(b):
    """good, bad, news or plain for one line, only from the verified scene it is about (tone and metric) and its words.
    A raid desk speaks for the raider, who buys: a raid item that got cheaper is good news there."""
    sc = b.get("scene") or {}
    tone = sc.get("tone") or b.get("tone") or "gold"
    p = _pct(sc.get("metric"))
    if p is None: p = _pct(b.get("voice"))
    big = p is not None and abs(p) >= BIG_MOVE
    if b.get("kind") == "raid" and tone in ("up", "down"):
        tone = "down" if tone == "up" else "up"
    if tone == "up": return "good" if big else "up"
    if tone == "down": return "bad" if big else "down"
    return "news" if p is not None else "plain"


def verdict_action(b):
    """The call in a verdict line: show_script stores show_verdicts' action; older plans only have the words."""
    if b.get("verdict"):
        import show_verdicts
        return show_verdicts.ACTION.get(b["verdict"], b["verdict"])   # an action ("sell"), or a rule name ("sell_high")
    for _, _, w in b.get("words") or []:
        m = CALL.match(_bare(w))
        if m: return {"list": "sell", "hold": "wait"}.get(m.group(1), m.group(1))
    return None


def _speech(b):
    ws = b.get("words") or []
    vs = float(b.get("vstart", b["start"]))
    ve = float(ws[-1][1]) if ws else vs + 0.6 * float(b["length"])
    return vs, max(vs, ve)


def _word(b, test):
    for w0, w1, w in b.get("words") or []:
        if test(w): return float(w0)
    return None


def _item_word(b):
    """First word of the item the line is about (the verified scene's title), if the line says it."""
    title = [_bare(x) for x in str((b.get("scene") or {}).get("title") or "").split() if len(_bare(x)) > 2]
    return _word(b, lambda w: _bare(w) in title) if title else None


def _named(b, anchors):
    by = {NAMES[a].lower(): a for a in anchors if a in NAMES and a != b["speaker"]}
    out = []
    for w0, w1, w in b.get("words") or []:
        a = by.get(_bare(w))
        if a and a not in [x for _, x in out]: out.append((float(w0), a))
    return out


def triggers(b, anchors):
    """(seconds, anchor, kind) for one line: what each listener reacts to and when (the word that causes it)."""
    spk, role = b["speaker"], b.get("role")
    listeners = [a for a in anchors if a != spk]
    vs, ve = _speech(b)
    m = mood(b)
    out = []
    fig = _word(b, lambda w: FIGURE.search(w)) or _item_word(b)
    by_mood = {"good": "grin", "up": "smile", "bad": "wince", "down": "brow", "news": "brow", "plain": "nod"}
    names = _named(b, anchors)
    if role in ("open", "sign"):
        for t, a in names: out.append((t, a, "nod"))
        for a in listeners:
            if role == "sign" or a not in [x for _, x in names]:
                out.append((vs + 0.55 * (ve - vs) if role == "sign" else ve - 0.3, a, "smile"))
    elif role == "toss":
        p = b.get("partner")
        t = next((t for t, a in names if a == p), None)
        if p in listeners: out.append((t if t is not None and t > vs + 0.3 else max(vs, ve - 0.45), p, "nod"))
    elif role in ("reply", "link"):
        p = b.get("partner") if b.get("partner") in listeners else "grix"
        if p in listeners:
            # the reply only teases the story ("Big one, Grix!"): interest, unless it says the mood itself (a raid's
            # "Cheaper night", "Bring gold") or a figure
            kind = "brow" if b.get("kind") == "news" and fig is not None else by_mood.get(m, "nod") \
                if (fig is not None or b.get("kind") == "raid") else "brow"
            if kind == "smile" and role == "link": kind = "brow"   # "that's on my raid list": interest, not joy
            out.append((fig if fig is not None else vs + 0.5 * (ve - vs), p, kind))
    elif role == "react":
        p = b.get("partner")
        if p in listeners:
            first = _bare((b.get("words") or [[0, 0, ""]])[0][2])
            kind = "grin" if first in GOOD_WORDS or m == "good" else "wince" if first in BAD_WORDS or m == "bad" else None
            if kind: out.append((vs, p, kind))
            for t, a in names:
                if a == p: out.append((t, p, "nod"))
    elif role == "verdict":
        act = verdict_action(b)
        t = _word(b, lambda w: CALL.match(_bare(w))) or (vs + 0.6 * (ve - vs))
        kind = "grin" if act in GOOD else "shake" if act in SKIP else "brow" if act == "buy" else "nod"
        if b.get("kind") == "raid" and act == "buy": kind = "nod"   # raiders buy every week: no news in that
        for a in listeners: out.append((t, a, kind))
    elif role in ("story", "hook"):
        t = fig if fig is not None else vs + 0.45 * (ve - vs)
        kind = by_mood.get(m, "nod")
        if role == "hook" and kind == "smile": kind = "brow"
        for a in listeners: out.append((t, a, kind))
    if b.get("shot") in ("two", "quad"):
        # A team shot cuts away when its short line ends ("Big one, Grix!" is about a second): the reaction peaks on
        # screen, while the line is still on air, even if the word that causes it comes at the very end.
        end = float(b["start"]) + float(b["length"]) - ATTACK - DELAY[1] - 0.15
        out = [(max(vs, min(t, end)), a, k) for t, a, k in out]
    return out


def plan(beats, anchors, seed=7):
    """{anchor: [(start, end, kind), ...]} in show seconds; end includes the release."""
    anchors = list(anchors)
    own = {a: [(_speech(b)[0], float(b["start"]) + float(b["length"])) for b in beats if b["speaker"] == a] for a in anchors}
    raw = []
    for b in beats:
        per = {}
        for t, a, kind in sorted(triggers(b, anchors), key=lambda x: x[0]):
            if per.get(a, 0) >= PER_LINE: continue
            per[a] = per.get(a, 0) + 1
            raw.append((t, a, kind, b.get("role")))
    out = {a: [] for a in anchors}
    rnd = {a: random.Random("%s|react|%s" % (seed, a)) for a in anchors}
    last = {a: {} for a in anchors}
    for t, a, kind, role in sorted(raw, key=lambda x: x[0]):
        kind = TEMPER.get(a, {}).get(kind, kind)
        if role not in ("verdict", "react"):   # the call and the banter keep their reaction; the stories vary
            while kind in SOFTER and t - last[a].get(kind, -1e9) < REPEAT: kind = SOFTER[kind]
        s = t + rnd[a].uniform(*DELAY)
        span = ATTACK + HOLD[kind] + RELEASE
        if kind in HEAD: span = max(span, HEAD[kind][-1][0])
        e = s + span
        # never while they talk, gone before their next line
        nxt = min([v for v, _ in own[a] if v > s - 1e-6] or [1e9])
        if any(v - 0.05 <= s <= end for v, end in own[a]): continue
        if e > nxt - CLEAR:
            cut = (nxt - CLEAR) - e
            if HOLD[kind] + cut < MIN_HOLD or kind in ("nod", "shake"): continue
            e = nxt - CLEAR
        if out[a] and s < out[a][-1][1] + GAP: continue
        out[a].append((round(s, 3), round(e, 3), kind)); last[a][kind] = t
    return out


def lean_on():
    """The lean is one of the body moves: GOLDCANDLE_EMOTES=0 (every move off) stops it too."""
    return os.environ.get('GOLDCANDLE_REACT_LEAN', '1') != '0' and os.environ.get('GOLDCANDLE_EMOTES', '1') != '0'


def _in_shot(b, a):
    """True when listener a's body is in the beat's shot: a two-shot of speaker and partner, or the room."""
    return b.get("shot") == "quad" or (b.get("shot") == "two" and a in (b.get("speaker"), b.get("partner")))


def leans(beats, events):
    """{anchor: [(start, end, 'back' or 'in')]}: a lean with each listener reaction to a crash or a big gain (mood bad or
    good), while that listener is in the shot. events: plan()'s reactions; the lean starts and ends with the reaction."""
    out = {a: [] for a in events}
    if not lean_on(): return out
    for a, evs in events.items():
        for s, e, kind in evs:
            b = next((x for x in beats if float(x["start"]) <= s < float(x["start"]) + float(x["length"])), None)
            if kind in ("nod", "shake") or b is None or b["speaker"] == a or not _in_shot(b, a): continue
            m = mood(b)
            first = _bare((b.get("words") or [[0, 0, ""]])[0][2])
            if m == "bad" or (b.get("role") == "react" and first in BAD_WORDS and kind == "wince"): way = "back"
            elif m == "good" or (b.get("role") == "react" and first in GOOD_WORDS and kind == "grin"): way = "in"
            else: continue
            out[a].append((s, e, way))   # with the reaction, so it too is gone before the listener's next line
    return out


def lean_curve(events, total, fps=FPS):
    """Chest pitch per frame (index 0 = frame 1) for one listener's leans, degrees (positive back)."""
    n = 1 + round(total * fps); out = [0.0] * n
    for s, e, way in events:
        pts = LEAN[way]; k = min(1.0, (e - s) / pts[-1][0])
        for i in range(max(0, int(s * fps)), min(n, int(math.ceil(e * fps)) + 1)):
            u = (i / fps - s) / k
            for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
                if t0 <= u <= t1:
                    out[i] += v0 + (v1 - v0) * _ease((u - t0) / max(1e-6, t1 - t0)); break
    return [round(v, 3) for v in out]


def _ease(u):
    u = max(0.0, min(1.0, u)); return u * u * (3 - 2 * u)


def envelope(s, e, kind, t):
    """0..1 face weight of one reaction at time t."""
    if t <= s or t >= e: return 0.0
    hold_end = max(s + ATTACK, e - RELEASE)
    if t < s + ATTACK: return _ease((t - s) / ATTACK)
    if t < hold_end: return 1.0
    return _ease((e - t) / max(1e-6, e - hold_end))


def head_at(s, e, kind, t):
    """(yaw, pitch) in degrees of one reaction's head move at time t (squeezed to fit when the reaction was cut short)."""
    pts = HEAD.get(kind)
    if not pts or t <= s or t >= e: return 0.0, 0.0
    k = min(1.0, (e - s) / pts[-1][0])
    u = (t - s) / k
    for (t0, y0, p0), (t1, y1, p1) in zip(pts, pts[1:]):
        if t0 <= u <= t1:
            w = _ease((u - t0) / max(1e-6, t1 - t0))
            return y0 + (y1 - y0) * w, p0 + (p1 - p0) * w
    return 0.0, 0.0


def curves(events, total, rnd=None, fps=FPS):
    """Per 30 fps frame (index 0 = frame 1): {'face': {shape key: offset}, 'yaw': [...], 'pitch': [...]}."""
    n = 1 + round(total * fps)
    face, yaw, pitch = {}, [0.0] * n, [0.0] * n
    for s, e, kind in events:
        gain = 1.0 if rnd is None else rnd.uniform(0.85, 1.1)
        for i in range(max(0, int(s * fps)), min(n, int(math.ceil(e * fps)) + 1)):
            t = i / fps
            w = envelope(s, e, kind, t) * gain
            if w > 0:
                for k, v in FACE[kind].items():
                    arr = face.setdefault(k, [0.0] * n); arr[i] += v * w * STRENGTH[kind]
            y, p = head_at(s, e, kind, t)
            yaw[i] += y * gain; pitch[i] += p * gain
    return dict(face={k: [round(v, 4) for v in arr] for k, arr in face.items()},
                yaw=[round(v, 3) for v in yaw], pitch=[round(v, 3) for v in pitch])


def summary(events):
    kinds = {}
    for _, _, k in events: kinds[k] = kinds.get(k, 0) + 1
    return dict(count=len(events), kinds=kinds)


# ----------------------------------------------------------------------------- Blender

def _shape_fcurve(key, name):
    """The value curve of one shape key (made with one key at frame 1 when the face has none for it)."""
    ad = key.animation_data or key.animation_data_create()
    path = 'key_blocks["%s"].value' % name

    def find():
        act = ad.action
        if act is None: return None
        try:
            fcs = act.fcurves
        except AttributeError:
            from bpy_extras import anim_utils
            fcs = anim_utils.action_get_channelbag_for_slot(act, ad.action_slot).fcurves
        return fcs.find(path)
    fc = find()
    if fc is None:
        key.key_blocks[name].keyframe_insert('value', frame=1); fc = find()
    return fc


def _add_face(face, offsets, n):
    key = face.data.shape_keys; done = []
    for name, off in offsets.items():
        kb = key.key_blocks.get(name)
        if kb is None or not any(off): continue
        fc = _shape_fcurve(key, name)
        if fc is None: continue
        lo, hi = kb.slider_min, kb.slider_max
        vals = [min(hi, max(lo, fc.evaluate(f) + off[f - 1])) for f in range(1, n + 1)]
        kp = fc.keyframe_points; kp.clear(); kp.add(n)
        co = []
        for i in range(n): co += [i + 1, vals[i]]
        kp.foreach_set('co', co); kp.foreach_set('handle_left', co); kp.foreach_set('handle_right', co)
        for k in kp: k.interpolation = 'LINEAR'
        fc.update(); done.append(name)
    return done


def apply(scene, meta, rigs, heads, cams=None):
    """Key every listener's reactions. meta: the show's timeline.json; rigs: {id: (rig, face)}; heads: {id: world head};
    cams: {id: that anchor's own close-up camera}, for which way the face points. Returns a report."""
    if os.environ.get('GOLDCANDLE_REACT', '1') == '0':
        print('STAGE react: off (GOLDCANDLE_REACT=0)', flush=True); return dict(off=True)
    from mathutils import Vector
    import show_gaze
    beats = meta['timeline']
    anchors = [a for a in heads if rigs.get(a)]
    n = scene.frame_end; total = (n - 1) / FPS
    events = plan(beats, anchors, meta.get('seed', 7))
    body = leans(beats, events)               # roadmap M6: lean back on a crash, in on a big gain
    up = Vector((0, 0, 1)); rep = {}
    for a in anchors:
        rig, face = rigs[a]
        c = curves(events[a], total, random.Random("%s|gain|%s" % (meta.get('seed', 7), a)))
        done = _add_face(face, {k: v[:n] for k, v in c['face'].items()}, n) if face is not None and face.data.shape_keys else []
        cam = (cams or {}).get(a)
        fwd = (cam.location - heads[a]) if cam is not None else Vector((0, -1, 0))
        fwd.z = 0; fwd = fwd.normalized() if fwd.length > 1e-6 else Vector((0, -1, 0))
        side = fwd.cross(up).normalized()
        bones = []
        if rig.type == 'ARMATURE' and (any(c['pitch']) or any(c['yaw'])):
            neck = rig.pose.bones.get('neck01') is not None
            k = (1 - NECK_SHARE) if neck else 1.0
            if neck and show_gaze._turn(rig, 'neck01', [v * NECK_SHARE for v in c['yaw'][:n]],
                                        [v * NECK_SHARE for v in c['pitch'][:n]], up, side, n):
                bones.append('neck01')
            if show_gaze._turn(rig, 'head', [v * k for v in c['yaw'][:n]], [v * k for v in c['pitch'][:n]], up, side, n):
                bones.append('head')
        lean = lean_curve(body[a], total) if body.get(a) else None
        if lean and rig.type == 'ARMATURE' and any(lean) and rig.pose.bones.get(LEAN_BONE) is not None:
            bf = rig.matrix_world.to_3x3() @ Vector((0, -1, 0)); bf.z = 0     # the body's own forward, as show_emotes
            bf = bf.normalized() if bf.length > 1e-6 else fwd
            if show_gaze._turn(rig, LEAN_BONE, [0.0] * n, lean[:n], up, bf.cross(up).normalized(), n):
                bones.append(LEAN_BONE)
        rep[a] = dict(summary(events[a]), keys=len(done), bones=bones, leans=[(s, w) for s, _, w in body.get(a, [])][:6],
                      first=[(s, k) for s, _, k in events[a][:6]])
        print('STAGE react %s: %s' % (a, rep[a]), flush=True)
    scene.frame_set(1)
    return rep
