"""GoldCandle Live: a signature habit each, at most one per show (media/ROADMAP.md item 12, Dec 21 2026).

Before this, every show ended on Grix's coin flip and the team had no habits of their own. Now each goblin has one
small move that is theirs, and a show gets one of them at most, so it stays a treat and shows differ from day to day:

* Grix flips his coin at the sign-off (the flip grix_motion.py already keys, kept in frame by roadmap item 3);
* Zip bounces on his toes twice at the screen wall, eager, as his line starts (heels up, toes stay on the floor);
* Mags thumps the desk with his fist as he takes the floor in a two-shot (on his figure if that line says one) or as
  Grix hands it to him ("Mags?"), the arm winding up first (his close-up shows only head and chest, so never there);
* Fenwick adjusts his monocle as he starts his news: hand up, thumb and finger on the rim, a small turn, hand down.

pick() chooses from the goblins in the show who have a moment where their body is on screen (their own line in a
single, two-shot or room shot, before a lead story cuts to its chart; Grix's sign-off after the cut to him alone). It
goes round them by date, so a guest's habit and Grix's flip take turns. When the pick is not Grix, his sign-off keeps
open palms instead of the flip (perform()).

Render cost: none. GOLDCANDLE_HABITS=0 brings back today's show (the flip at every sign-off, no other habit).
pick() and the moments are plain Python (studio3d/test_habits.py); perform() and apply_stage() key them in Blender.
"""
import datetime as dt, hashlib, json, math, os, pathlib, re

FPS = 30
ORDER = ("grix", "zip", "mags", "fenwick")
HABIT = {"grix": "flip", "zip": "bounce", "mags": "thump", "fenwick": "monocle"}
FLIP_ROOM = 2.1          # seconds of Grix alone at the sign-off that the flip needs (grix_motion: .25 + IN + 1.25)
BOUNCE = 0.66            # two bounces on the toes
THUMP_UP, THUMP_DOWN = 0.5, 0.8   # wind-up before the figure, rebound and back to rest after it
MONOCLE = 1.5            # hand up, adjust, hand down
LEAD = 0.05              # a stroke lands this long before its word (as gesture_plan.LEAD)
FIGURE = re.compile(r"\d|percent", re.I)
SHIFT = {"daily": 0, "alert": 1, "raid": 2, "news": 3, "weekly": 1, "gap": 2}


def on():
    return os.environ.get("GOLDCANDLE_HABITS", "1") != "0"


# ----------------------------------------------------------------------------- planning (plain Python)

def lead_split(b, first):
    """Same rule as show3d.lead_split: a desk's first story opens on its anchor, then the chart takes the screen."""
    if not first or b.get("role") != "story" or b.get("shot") != "single" or b["length"] < 2.2: return None
    return min(2.6, 0.4 * b["length"]) if b["length"] >= 3.5 else 0.0


def sign_split(b):
    """Same rule as show3d.sign_split: the sign-off opens on the team, then cuts to Grix alone."""
    return min(0.6, 0.25 * b["length"])


def on_screen(beats):
    """{beat index: (from, until)} show seconds in which the speaker's body is on screen during their own line."""
    firsts, out = {}, {}
    for k, b in enumerate(beats):
        if b.get("role") == "story" and b.get("shot") == "single": firsts.setdefault((b.get("kind"), b["speaker"]), k)
    for k, b in enumerate(beats):
        if b.get("shot") not in ("single", "two", "quad"): continue
        t0, t1 = float(b["start"]), float(b["start"]) + float(b["length"])
        ls = lead_split(b, firsts.get((b.get("kind"), b["speaker"])) == k)
        if ls is not None: t1 = t0 + ls
        if b.get("role") == "sign": t0 = t0 + sign_split(b)   # Grix alone after the cut
        out[k] = (t0, t1)
    return out


def _pct(text):
    m = re.search(r"([+-]?\d+(?:\.\d+)?)\s*(?:%|percent)", str(text or "").replace("\u2212", "-"))
    return abs(float(m.group(1))) if m else 0.0


def moment(beats, anchor):
    """(start, end, beat index, why) of this goblin's habit in the show, or None when no moment fits."""
    vis = on_screen(beats)
    own = [(k, b) for k, b in enumerate(beats) if b["speaker"] == anchor and k in vis]
    if anchor == "grix":
        for k, b in own:
            if b.get("role") == "sign":
                t0, t1 = vis[k]
                if t1 - t0 >= FLIP_ROOM: return (round(t0, 3), round(t1, 3), k, "sign-off")
        return None
    if anchor == "zip":
        # eager: as his reply or his story starts
        for roles in (("reply", "link"), ("story", "hook", "react", "toss")):
            for k, b in own:
                if b.get("role") not in roles: continue
                t0, t1 = vis[k]; s = max(t0, float(b.get("vstart", b["start"])) + 0.05)
                if s + BOUNCE <= t1 - 0.1: return (round(s, 3), round(s + BOUNCE, 3), k, b.get("role"))
        return None
    if anchor == "mags":
        # His close-up is head and chest: the desk and his fist only show in a two-shot or the room shot, so the thump
        # comes as he takes the floor there ("Bring gold!"), on a figure if that line says one.
        for k, b in own:
            if b.get("shot") not in ("two", "quad"): continue
            t0, t1 = vis[k]
            fits = lambda land: land - THUMP_UP >= t0 - 0.2 and land + THUMP_DOWN <= t1 + 0.4
            for w0, w1, w in b.get("words") or []:
                if FIGURE.search(str(w)) and fits(float(w0) - LEAD):
                    land = float(w0) - LEAD; return (round(land - THUMP_UP, 3), round(land + THUMP_DOWN, 3), k, "figure %s" % w)
            land = max(t0 + THUMP_UP - 0.2, float(b.get("vstart", b["start"])) + 0.3)
            if fits(land): return (round(land - THUMP_UP, 3), round(land + THUMP_DOWN, 3), k, b.get("role"))
        # or as Grix hands him the floor in a two-shot ("Over to the workbench. Mags?"): he is ready for it
        for k, b in enumerate(beats):
            if b.get("role") != "toss" or b.get("partner") != "mags" or b.get("shot") not in ("two", "quad"): continue
            t0, t1 = float(b["start"]), float(b["start"]) + float(b["length"])
            name = next((float(w0) for w0, w1, w in b.get("words") or [] if re.sub(r"[^a-z]", "", str(w).lower()) == "mags"), None)
            land = min(name - LEAD, t1 - 0.4) if name is not None else t1 - 0.4
            if land - THUMP_UP >= t0 - 0.2: return (round(land - THUMP_UP, 3), round(land + THUMP_DOWN, 3), k, "toss")
        return None
    if anchor == "fenwick":
        # as he starts his news (the hand is up before the first word and down while he reads on)
        for k, b in own:
            t0, t1 = vis[k]; s = max(t0, float(b.get("vstart", b["start"])) - 0.35)
            if s + MONOCLE <= t1: return (round(s, 3), round(s + MONOCLE, 3), k, b.get("role"))
        return None
    return None


def _day(meta):
    show = meta.get("show") or {}
    m = re.search(r"\d{4}-\d{2}-\d{2}", str(show.get("key") or show.get("date") or ""))
    if m: return dt.date.fromisoformat(m.group(0)).toordinal()
    return int(hashlib.sha1(str(meta.get("seed", 7)).encode()).hexdigest()[:6], 16)


def choice_for(meta, anchor):
    """That goblin's habit in this show, or None when it has no moment."""
    m = moment(meta.get("timeline") or [], anchor)
    if not m: return None
    s, e, k, why = m
    return dict(anchor=anchor, habit=HABIT[anchor], start=s, end=e, index=k, why=why)


def forced():
    """Preview only (goldcandle-studio3d-habits.yml): GOLDCANDLE_HABIT_FORCE=mags,fenwick keys those habits whatever
    the date picks, so one staging shows several. Shows never set it."""
    return [a for a in os.environ.get("GOLDCANDLE_HABIT_FORCE", "").split(",") if a in HABIT]


def pick(meta):
    """The show's one habit: dict(anchor, habit, start, end, index, why), or None (switch off, or no moment fits).
    meta: the show's timeline.json. Same input, same pick, so each anchor's own job agrees with the stage."""
    if not on(): return None
    beats = meta.get("timeline") or []
    anchors = meta.get("anchors") or sorted({b["speaker"] for b in beats})
    cands = [(a, m) for a in ORDER if a in anchors for m in [moment(beats, a)] if m]
    if not cands: return None
    kind = (meta.get("show") or {}).get("host") or (beats[0].get("kind") if beats else "daily")
    a = cands[(_day(meta) + SHIFT.get(kind, 0)) % len(cands)][0]
    return choice_for(meta, a)


def show_meta(plan_dir):
    """The show's timeline.json next to an anchor's plan folder (SHOW/anchors/<id>/), or None for a lone episode."""
    try:
        meta = json.loads((pathlib.Path(plan_dir).resolve().parent.parent / "timeline.json").read_text())
        return meta if isinstance(meta.get("timeline"), list) and meta.get("anchors") else None
    except Exception:
        return None


def bounce_curve(t):
    """Height (0..1 of the full rise) of Zip's two bounces, t seconds after they start."""
    pts = [(0, 0), (.12, 1), (.27, .05), (.40, .8), (.56, 0), (BOUNCE, 0)]
    if t <= 0 or t >= BOUNCE: return 0.0
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if t0 <= t <= t1:
            u = (t - t0) / (t1 - t0); u = u * u * (3 - 2 * u); return v0 + (v1 - v0) * u
    return 0.0


# ----------------------------------------------------------------------------- Blender

def perform(grix_motion, plan_dir, scene):
    """In perform_grix.py, before the body is keyed: unless the flip is the show's habit, his sign-off keeps open palms
    instead of the coin flip. That includes a sign-off too short for it (under FLIP_ROOM): Jan 1's daily had 2.02 s, the
    flip was keyed anyway and a salute over it (coin_check.py). Lone episodes (no show around them) keep the flip. Never
    stops an episode."""
    try:
        return _perform(grix_motion, plan_dir, scene)
    except Exception as e:
        print("HABITS skipped: %r" % e, flush=True); return None


def _perform(grix_motion, plan_dir, scene):
    if (scene.get("anchor_id") or "grix") != "grix" or not on(): return None
    meta = show_meta(plan_dir)
    if meta is None: return None
    choice = pick(meta)
    if choice is not None and choice["anchor"] == "grix":
        print("HABITS grix: coin flip at the sign-off (%s)" % choice, flush=True); return choice
    orig = grix_motion._plan

    def plan(*args, **kw):
        return [(e[0], "open") + tuple(e[2:]) if e[1] == "flip" else e for e in orig(*args, **kw)]
    grix_motion._plan = plan
    print("HABITS grix: open palms at the sign-off; %s" % ("the habit is %s's %s" % (choice["anchor"], choice["habit"])
                                                          if choice else "no room for the coin flip"), flush=True)
    return choice


def _fcurves(obj):
    ad = obj.animation_data or obj.animation_data_create()
    if ad.action is None: return None
    try:
        return ad.action.fcurves
    except AttributeError:
        from bpy_extras import anim_utils
        return anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot).fcurves


def _quiet(rig, bones, f0, f1):
    """Remove these bones' rotation keys strictly between frames f0 and f1, after keying what the curves show at f0 and
    f1, so the habit starts and ends on the pose that was there."""
    import bpy
    fcs = _fcurves(rig)
    if fcs is None: return
    for b in bones:
        pb = rig.pose.bones.get(b)
        if pb is None: continue
        for f in (f0, f1):
            vals = [fc.evaluate(f) for fc in [fcs.find('pose.bones["%s"].rotation_quaternion' % b, index=i) for i in range(4)] if fc]
            if len(vals) == 4:
                pb.rotation_quaternion = vals; pb.keyframe_insert('rotation_quaternion', frame=f)
        for i in range(4):
            fc = fcs.find('pose.bones["%s"].rotation_quaternion' % b, index=i)
            if fc is None: continue
            for kp in [kp for kp in fc.keyframe_points if f0 < kp.co.x < f1][::-1]: fc.keyframe_points.remove(kp)
            fc.update()


def _busy(rig, bones, f, rest, tol=0.004):
    """True while these bones are away from their resting pose at frame f (a gesture is under way)."""
    fcs = _fcurves(rig)
    if fcs is None: return False
    from mathutils import Quaternion
    for b in bones:
        fc = [fcs.find('pose.bones["%s"].rotation_quaternion' % b, index=i) for i in range(4)]
        if not all(fc) or b not in rest: continue
        q = Quaternion([c.evaluate(f) for c in fc])
        if 1 - abs(q.dot(rest[b])) > tol: return True
    return False


def _window(rig, bones, rest, f0, f1, end, most=60):
    """Widen [f0, f1] until the arm is at rest on both sides (about 10 degrees), so a gesture the habit replaces goes as a
    whole. None when the arm is still busy `most` frames out: the habit is left out rather than cut into a gesture."""
    a, b = f0, f1
    while a > 2 and _busy(rig, bones, a, rest):
        a -= 1
        if f0 - a > most: return None
    while b < end - 1 and _busy(rig, bones, b, rest):
        b += 1
        if b - f1 > most: return None
    return a, b


def _start_signs(rig, bones, f):
    """The curves' own quaternions at frame f: new keys follow their sign, so no bone swings the long way round."""
    from mathutils import Quaternion
    fcs = _fcurves(rig); out = {}
    if fcs is None: return out
    for b in bones:
        fc = [fcs.find('pose.bones["%s"].rotation_quaternion' % b, index=i) for i in range(4)]
        if all(fc): out[b] = Quaternion([c.evaluate(f) for c in fc])
    return out


def _key_pose(rig, pose, f, last):
    for b, q in pose.items():
        pb = rig.pose.bones.get(b)
        if pb is None: continue
        q = q.copy()
        if b in last and q.dot(last[b]) < 0: q.negate()
        last[b] = q
        pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = q; pb.keyframe_insert('rotation_quaternion', frame=f)


def _hands(scene, rig):
    import grix_motion as GM
    scene.frame_set(1)
    return GM, GM.Hands(rig)


def _hand_len(rig, s):
    w = rig.pose.bones.get("wrist.%s" % s); tip = rig.pose.bones.get("finger3-3.%s" % s)
    return (tip.tail - w.head).length if w and tip else .08


def thump(scene, rig, choice):
    """Mags: right fist winds up and comes down on the desk on his figure, a small rebound, then back to rest."""
    from mathutils import Vector
    GM, H = _hands(scene, rig); s = "R" if "R" in H.shoulder else next(iter(H.shoulder))
    x = 1 if s == "L" else -1; A = H.arm[s]; L = _hand_len(rig, s); W = H.rest_wrist[s]
    fist = dict(curl=(1.05, 1.15, 1.2, 1.25), thumb=.6)
    up = H.pose({s: dict(target=W + Vector((x * .04 * A, -.10 * A, .34 * A)), pole=Vector((x, .3, -1)),
                         along=Vector((x * .2, -1, .25)), normal=Vector((0, 0, -1)), **fist)})
    # knuckles down: the curled fingers sit under the palm, so the wrist stays this far above the desk
    hit = H.pose({s: dict(target=W + Vector((x * .02 * A, -.06 * A, .42 * L)), pole=Vector((x, .3, -1)),
                          along=Vector((x * .2, -1, -.1)), normal=Vector((0, 0, -1)), **fist)})
    bones = [b for b in H.bones if b.endswith("." + s)]
    rest = {b: H.rest[b] for b in bones}
    fr = lambda t: 1 + round(t * FPS)
    land = choice["start"] + THUMP_UP
    win = _window(rig, bones, rest, fr(choice["start"]), fr(choice["end"]), scene.frame_end)
    if win is None: H.apply(H.rest); scene.frame_set(1); return dict(skipped="arm busy around the moment")
    f0, f1 = win
    _quiet(rig, bones, f0, f1)
    last = _start_signs(rig, bones, f0); sub = lambda p: {b: p[b] for b in bones}
    _key_pose(rig, sub(H.rest), max(f0, fr(land - THUMP_UP)), last)
    _key_pose(rig, sub(up), fr(land - .2), last)
    _key_pose(rig, sub(hit), fr(land), last)
    _key_pose(rig, {b: hit[b].slerp(up[b], .18) for b in bones}, fr(land + .1), last)
    _key_pose(rig, sub(hit), fr(land + .22), last)
    _key_pose(rig, sub(hit), fr(land + .45), last)
    _key_pose(rig, sub(H.rest), min(f1, fr(land + THUMP_DOWN)), last)
    H.apply(H.rest); scene.frame_set(1)
    return dict(side=s, lands=round(land, 2), frames=(f0, f1))


def _monocle_centre(scene, rig, f):
    """The monocle ring's centre at frame f, in armature space (it is skinned to the head, so it follows the head)."""
    import bpy
    from mathutils import Vector
    rings = [o for o in scene.objects if o.type == 'MESH' and 'monocle' in o.name.lower() and o.find_armature() == rig]
    if not rings: return None
    scene.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get(); ev = rings[0].evaluated_get(dg); me = ev.to_mesh()
    c = sum((ev.matrix_world @ v.co for v in me.vertices), Vector()) / max(1, len(me.vertices))
    ev.to_mesh_clear()
    return rig.matrix_world.inverted() @ c


def monocle(scene, rig, choice):
    """Fenwick: his hand comes up from the outside, thumb and index on the monocle's rim, a small turn, then down."""
    from mathutils import Vector
    fr = lambda t: 1 + round(t * FPS)
    t0 = choice["start"]; f_at = fr(t0 + .6)
    c = _monocle_centre(scene, rig, f_at)
    if c is None: return dict(skipped="no monocle on this rig")
    GM, H = _hands(scene, rig)
    hb = rig.pose.bones.get("head")
    x = 1 if c.x >= (hb.head.x if hb else 0) else -1          # the monocle's side (+x is his left)
    s = "L" if x > 0 else "R"
    if s not in H.shoulder: return dict(skipped="no arm on the monocle's side")
    L = _hand_len(rig, s); r = .022 * (H.sw / .35)
    along = Vector((-x * .3, -.25, .92)).normalized()           # fingers up and a little in, toward the rim
    rim = c + Vector((x * r, -.004, -.25 * r))                  # outer, lower edge of the rim
    spec = lambda off, curl, thumb, tilt=0.0: {s: dict(target=rim + off - along * .9 * L, pole=Vector((x, .45, -1)),
                                                        along=(along + Vector((-x * tilt, 0, 0))).normalized(),
                                                        normal=Vector((-x, -.2, 0)), curl=curl, thumb=thumb)}
    reach = H.pose(spec(Vector((x * .03 * L, -.02 * L, -.08 * L)), (.35, .6, .8, .9), .25))
    pinch = H.pose(spec(Vector(), (.6, .85, .95, 1.0), .55))
    turn = H.pose(spec(Vector((0, 0, .012 * L)), (.6, .85, .95, 1.0), .55, tilt=.12))
    bones = [b for b in H.bones if b.endswith("." + s)]
    rest = {b: H.rest[b] for b in bones}
    win = _window(rig, bones, rest, fr(t0), fr(t0 + MONOCLE), scene.frame_end)
    if win is None: H.apply(H.rest); scene.frame_set(1); return dict(skipped="arm busy around the moment")
    f0, f1 = win
    _quiet(rig, bones, f0, f1)
    last = _start_signs(rig, bones, f0); sub = lambda p: {b: p[b] for b in bones}
    _key_pose(rig, sub(H.rest), max(f0, fr(t0)), last)
    _key_pose(rig, sub(reach), fr(t0 + .4), last)
    _key_pose(rig, sub(pinch), fr(t0 + .55), last)
    _key_pose(rig, sub(turn), fr(t0 + .72), last)
    _key_pose(rig, sub(pinch), fr(t0 + .9), last)
    _key_pose(rig, sub(reach), fr(t0 + 1.02), last)
    _key_pose(rig, sub(H.rest), min(f1, fr(t0 + MONOCLE)), last)
    H.apply(H.rest); scene.frame_set(1)
    return dict(side=s, monocle=tuple(round(v, 3) for v in c), frames=(f0, f1))


def bounce(scene, rig, choice):
    """Zip at the wall: two quick rises onto his toes. The whole figure goes up; each foot turns about the ankle so the
    ball of the foot stays on the floor, and the toes turn back so they stay flat."""
    from mathutils import Vector, Matrix
    import bpy
    fr = lambda t: 1 + round(t * FPS)
    scene.frame_set(1)
    pb = rig.pose.bones
    feet = {s: pb.get("foot.%s" % s) for s in ("L", "R")}
    if not all(feet.values()): return dict(skipped="no foot bones")
    toes = {s: [b for b in pb if b.name.startswith("toe") and b.name.endswith("-1.%s" % s)] for s in feet}
    if not all(toes.values()): return dict(skipped="no toe bones")
    head = pb.get("head")
    height = ((head.tail.z if head else 1.0) - min(f.head.z for f in feet.values())) * rig.matrix_world.to_scale().z
    lift = .045 * height                                         # world metres at the top of a bounce
    lift_arm = lift / rig.matrix_world.to_scale().z
    for b in [feet[s] for s in feet] + [t for s in toes for t in toes[s]]: b.rotation_mode = 'QUATERNION'   # converts
    bpy.context.view_layer.update()
    rest = {b.name: b.rotation_quaternion.copy() for s in feet for b in [feet[s]] + toes[s]}
    full = {}
    for s, foot in feet.items():
        A = foot.head.copy(); B = sum((t.head for t in toes[s]), Vector()) / len(toes[s])
        d = Vector((B.x - A.x, B.y - A.y, 0))
        if d.length < 1e-4: return dict(skipped="flat foot")
        th = math.asin(min(.6, lift_arm / d.length))
        axis = d.normalized().cross(Vector((0, 0, 1)))
        R = Matrix.Rotation(th, 3, axis)
        if (R @ (B - A)).z > (B - A).z: R = Matrix.Rotation(-th, 3, axis)
        m = foot.matrix.copy(); foot.matrix = Matrix.Translation(A) @ R.to_4x4() @ Matrix.Translation(-A) @ m
        bpy.context.view_layer.update()
        for t in toes[s]:
            P = t.head.copy(); m = t.matrix.copy()
            t.matrix = Matrix.Translation(P) @ R.inverted().to_4x4() @ Matrix.Translation(-P) @ m
            bpy.context.view_layer.update()
        full.update({b.name: b.rotation_quaternion.copy() for b in [foot] + toes[s]})
    for name, q in rest.items(): pb[name].rotation_quaternion = q
    bpy.context.view_layer.update()
    z0 = rig.location.z
    f_a, f_b = fr(choice["start"]), fr(choice["start"] + BOUNCE)
    for f in sorted({1, f_a - 1, f_b + 1, scene.frame_end} | set(range(f_a, f_b + 1))):
        w = bounce_curve((f - 1) / FPS - choice["start"])
        rig.location.z = z0 + lift * w; rig.keyframe_insert('location', index=2, frame=f)
        for name in rest:
            q = rest[name].slerp(full[name], w)
            pb[name].rotation_quaternion = q; pb[name].keyframe_insert('rotation_quaternion', frame=f)
    rig.location.z = z0; scene.frame_set(1)
    return dict(lift_m=round(lift, 3), toes=len(toes["L"]) + len(toes["R"]))


def apply_stage(scene, meta, rigs):
    """In show_stage.py, after the looks: key the show's habit on the guest who has it. rigs: {id: (rig, face)}."""
    if not on():
        print('STAGE habits: off (GOLDCANDLE_HABITS=0)', flush=True); return dict(off=True)
    choices = [c for c in (choice_for(meta, a) for a in forced()) if c] if forced() else [pick(meta)]
    print('STAGE habits: pick %s' % choices, flush=True)
    out = []
    for choice in choices:
        if choice is None or choice["anchor"] == "grix" or choice["anchor"] not in rigs: continue
        fn = {"bounce": bounce, "thump": thump, "monocle": monocle}[choice["habit"]]
        rep = fn(scene, rigs[choice["anchor"]][0], choice)
        print('STAGE habits %s %s: %s' % (choice["anchor"], choice["habit"], rep), flush=True)
        out.append(dict(choice=choice, report=rep))
    return dict(choices=choices, keyed=out)
