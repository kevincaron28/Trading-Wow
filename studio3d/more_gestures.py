"""Three more goblin gestures for the anchors (media/ROADMAP.md item 49; Kevin, Jan 2 2027: "do the show").

What the item lists and already played is written there; these are the ones nothing keyed:

* bite   Grix checks a coin between his teeth, on a call to sell (his own close-up), every other show of a kind; the shows
         between keep his push at the glasses. That call then plays on his usual close-up: on the tighter one his mouth sits
         on the market wire and the hand is under it (show_stage.py asks bitten()). The coin reaches his mouth in a breath between two clauses, when his
         mouth is stillest, comes away for a look and goes down with the hand.
* tap    Zip turns a finger to the screen wall he stands beside and taps twice as he opens his story, every other show; the
         shows between keep the fist pump, the facepalm or his open palm.
* shrug  (the pose exists) Grix shrugs when the market index hardly moved, under FLAT percent. The index is nearly always a
         full-screen card, so he only does it when that card has a cut back to him (show3d.react_cuts) or he says it on screen.

The coin is the coin flip's own (same name, so coin_check.py watches it), but it hangs on the tip of his thumb instead of
being keyed along it: whatever moves the arm later moves the coin. If the hand can't reach his mouth without touching his
face, nothing is keyed and the line plays without a move.

Render cost: none (keys only). Zip's tap is off until it looks right (GOLDCANDLE_ZIP_TAP=1). GOLDCANDLE_MORE_GESTURES=0 turns all three off and the show is as before. Planning is plain
Python (test_more_gestures.py); show_emotes.py keys them.
"""
import os, re

FPS = 30
FLAT = 1.0                # percent: an index that moved less than this hardly moved
INDEX_LABELS = ("INDEX BOARD", "MARKET INDEX", "INDICE DU MARCH\u00c9")
BIG = 10.0                # as show_emotes.BIG
STOPS = ".,:;?!\u2026"      # a word that ends in one of these is followed by a breath (word times carry no gaps of their own)
LOOK = (-.35, .2)         # seconds around that word's end in which his mouth is searched for its quietest moment
WALL_Y = 2.60             # front of the screen wall (stand_wall.WALL_Y)
COIN_R = .032             # the flip coin's radius (grix_motion._coin), in the rig's own units
COIN_IN, COIN_OUT = (-.27, -.2), (.95, 1.01)   # seconds around the bite: the coin slips into the pinch, and out of sight

SPAN = {"bite": (.75, 1.4, True), "tap": (.5, .95, True)}
SEQ = {"bite": [(-.24, "biteLook"), (0, "biteIn"), (.24, "biteIn"), (.44, "biteLook"), (.95, "biteLook")],
       "tap": [(-.15, "tapOff"), (0, "tapOn"), (.15, "tapOff"), (.3, "tapOn"), (.45, "tapOff"), (.65, "tapOff")]}
FACE = {"bite": {"eyeSquintRight": .35, "eyeSquintLeft": .2, "browDownRight": .2, "Grix_Smug": .2},
        "tap": {"browOuterUpLeft": .25, "browOuterUpRight": .2, "mouthSmileLeft": .2, "mouthSmileRight": .2}}
# the teeth on the coin's side, only while it is at his mouth (the pause): (from, to) seconds around the bite. The open vowels
# and the jaw go most of the way shut on it (JAW_SHUT), so he bites the coin instead of holding it under an open mouth.
TEETH = {"mouthUpperUpRight": .7, "mouthLowerDownRight": .4, "jawOpen": -.25,
         "viseme_aa": -.7, "viseme_E": -.5, "viseme_I": -.4, "viseme_O": -.7, "viseme_U": -.7}
JAW_SHUT = .7
TEETH_AT = (-.08, .22)


def on():
    return os.environ.get("GOLDCANDLE_MORE_GESTURES", "1").strip().lower() not in ("0", "off", "false", "no")


def tap_on():
    """Zip's tap waits: his hand hangs in front of the glass and the wrist reads bent in the still (Claude, Jan 2, 2027).
    GOLDCANDLE_ZIP_TAP=1 turns it on."""
    return on() and os.environ.get("GOLDCANDLE_ZIP_TAP", "0").strip().lower() in ("1", "on", "true", "yes")


def forced():
    """Preview only (goldcandle-studio3d-habits.yml): GOLDCANDLE_GESTURE_FORCE=bite,tap,shrug plays those whatever the day
    and the line. Shows never set it."""
    return [x for x in os.environ.get("GOLDCANDLE_GESTURE_FORCE", "").split(",") if x in ("bite", "tap", "shrug")]


# ----------------------------------------------------------------------------- planning (plain Python)

def _pct(text):
    m = re.search(r"([+-]?\d+(?:[.,]\d+)?)[\s\u00a0]*(?:%|percent)", str(text or "").replace("\u2212", "-"))
    return float(m.group(1).replace(",", ".")) if m else None


def flat_market(b):
    """Whether a line is about the market index and the index hardly moved."""
    sc = b.get("scene") or {}
    if b.get("role") not in ("story", "hook") or sc.get("label") not in INDEX_LABELS: return False
    p = _pct(sc.get("metric"))
    return p is not None and abs(p) < FLAT


def turn(meta):
    """True on the shows that get the new move, False on those that keep the old one (every other day or week of a kind)."""
    import show_emotes as E
    return E.sign_place(meta) % 2 == 0


def extra(meta, b, want):
    """The new move to try before the one the line already has (`want`), or None."""
    if not on(): return None
    a, role = b.get("speaker"), b.get("role")
    if a == "grix" and role == "verdict" and b.get("shot") == "single" and b.get("verdict") == "sell" and turn(meta): return "bite"
    if tap_on() and a == "zip" and role == "story" and b.get("shot") == "single" and want in (None, "pump", "facepalm") and turn(meta): return "tap"
    if a == "grix" and want is None and flat_market(b): return "shrug"
    return None


def flat_windows(beats):
    """{beat index: (from, until, landing)} for Grix's flat index cards that cut back to him: the shrug is the cut. Without a
    cut his body isn't on screen and nothing is planned."""
    if not on(): return {}
    out = {}
    for k, b in enumerate(beats):
        r = b.get("react") or []
        if b.get("shot") != "chart" or b.get("speaker") != "grix" or len(r) < 2 or not flat_market(b): continue
        out[k] = (float(b["start"]), float(b["start"]) + float(b["length"]), round(float(r[0]) + .2, 3))
    return out


def bitten(report):
    """Beats whose bite was keyed, from show_emotes.apply_stage()'s report."""
    return {e["index"] for e in (report or {}).get("keyed") or [] if e.get("emote") == "bite" and "frames" in e}


def bite_landing(b, t0, t1):
    """The end of a clause inside [t0, t1] that leaves room for the move, a full stop before a comma, or None."""
    before, after, _ = SPAN["bite"]
    ends = [(str(w).rstrip("\"')")[-1:], float(w1)) for _, w1, w in (b.get("words") or [])[:-1]]
    fits = [(c not in ".?!", at) for c, at in ends if c and c in STOPS and t0 + before - .25 <= at <= t1 - after + .35]
    return round(min(fits)[1], 3) if fits else None


def quietest(mouth, land, fps=FPS):
    """The second near `land` (LOOK) from which his mouth is stillest for as long as the coin is at it. mouth: how open and
    busy it is, one number a frame."""
    k = max(1, round(TEETH_AT[1] * fps)); best = None
    for i in range(max(0, round((land + LOOK[0]) * fps)), min(len(mouth) - k, round((land + LOOK[1]) * fps) + 1)):
        w = (round(sum(mouth[i:i + k]), 3), abs(i / fps - land))
        if best is None or w < best[0]: best = (w, i / fps)
    return round(best[1], 3) if best else land


def force(meta, events, anchors):
    """events with the forced preview moves in, each on a line of its goblin (any line of his long enough)."""
    beats = meta.get("timeline") or []; out = list(events)
    who = {"bite": "grix", "tap": "zip", "shrug": "grix"}
    role = {"bite": ("verdict", "aside", "hook"), "tap": ("story", "reply"), "shrug": ("story", "hook")}
    for name in forced():
        a = who[name]
        if a not in anchors: continue
        before, after = {"shrug": (.4, .85)}.get(name) or SPAN[name][:2]
        own = [(role[name].index(b["role"]), k, b) for k, b in enumerate(beats)
               if b.get("speaker") == a and b.get("role") in role[name] and float(b["length"]) > before + after + .1
               and (name != "shrug" or b.get("shot") == "chart" or b["role"] == "hook")]
        if not own: continue
        _, k, b = min(own, key=lambda x: x[:2]); t0, t1 = float(b["start"]), float(b["start"]) + float(b["length"])
        land = (bite_landing(b, t0, t1) if name == "bite" else None) or min(t0 + 1.3, t1 - after)
        ev = dict(anchor=a, emote=name, land=round(land, 3), start=round(land - before, 3), end=round(land + after, 3), index=k, why="forced")
        out = [e for e in out if e["anchor"] != a or e["end"] + .3 < ev["start"] or e["start"] > ev["end"] + .3] + [ev]
    return sorted(out, key=lambda e: e["start"])


def teeth_arrays(events, n, fps=FPS):
    """{(anchor, shape key): offset per frame}: his lip lifts off the teeth while the coin is between them."""
    out = {}
    for ev in events:
        if ev["emote"] != "bite": continue
        s, e = ev["land"] + TEETH_AT[0], ev["land"] + TEETH_AT[1]
        for i in range(max(0, int((s - .1) * fps)), min(n, int((e + .12) * fps) + 2)):
            t = i / fps; w = min(1.0, max(0.0, (t - s + .1) / .1), max(0.0, (e + .12 - t) / .12))
            for k, v in TEETH.items(): out.setdefault((ev["anchor"], k), [0.0] * n)[i] += v * w
    return out


# ----------------------------------------------------------------------------- Blender

def tap_poses(H, fit, R, A):
    """{name: pose} of Zip's tap: the right index finger out to the screen wall beside him, above his shoulder so the story's strap leaves it in
    view, and a little
    further for the tap. In the air: his reach ends about a hand's length before the glass, which his own camera, in front of
    him, can't tell. In the goblin's own space, so it follows where he stands. The arm stays bent, the elbow low."""
    from mathutils import Vector
    M = H.rig.matrix_world; R3i = M.to_3x3().normalized().inverted(); k = M.to_scale().x; x = 1 if R == "L" else -1
    S = M @ H.shoulder[R]; d = (Vector((S.x - .68, WALL_Y, S.z + .24)) - S).normalized(); up = Vector((0, 0, 1))
    out = {}
    # the forearm goes out nearly along the arm and the finger dips from cocked to nearly level: a tap is in the hand, not the shoulder
    for name, frac, lift in (("tapOff", .84, .95), ("tapOn", .93, .45)):
        along = (d + Vector((-.15, 0, 0)) + up * lift).normalized()      # a little to the side, so the finger shows from the front
        spec = dict(target=M.inverted() @ (S + d * (frac * A * k)), pole=(R3i @ Vector((0, .2, -1))) + Vector((x * .3, 0, 0)),
                    along=R3i @ along, normal=R3i @ (d * lift - up), curl=(0, 1.1, 1.2, 1.25), thumb=.9)
        out[name] = fit(name, {R: spec})
    H.apply(out["tapOn"]); tip = M @ H.rig.pose.bones["finger2-3.%s" % R].tail; H.apply(H.rest)
    print("GESTURE tap: fingertip %s, %.2f m from the wall" % (tuple(round(v, 2) for v in tip), WALL_Y - tip.y), flush=True)
    return out


def mouth_curve(face, n):
    """How open and busy the mouth is on each frame: his lip sync's own keys (jawOpen and the visemes)."""
    import show_react
    key = face.data.shape_keys; out = [0.0] * n
    for kb in key.key_blocks:
        if kb.name != "jawOpen" and not (kb.name.startswith("viseme_") and kb.name not in ("viseme_sil", "viseme_PP")): continue
        fc = show_react._shape_fcurve(key, kb.name)
        if fc is not None: out = [v + max(0.0, fc.evaluate(i + 1)) for i, v in enumerate(out)]
    return out


def bite_mouth(rig, face, land, n):
    """His mouth shut on the coin while it is there: TEETH on the lip sync, the jaw bone JAW_SHUT of the way to where it is
    on his most closed frame. Keyed before the poses are solved, so the coin meets the teeth as they will be."""
    import show_react, show_habits as SH
    from mathutils import Quaternion
    arr = teeth_arrays([dict(anchor="grix", emote="bite", land=land)], n)
    jawkey = show_react._shape_fcurve(face.data.shape_keys, "jawOpen") if "jawOpen" in face.data.shape_keys.key_blocks else None
    shut = min(range(1, n + 1), key=jawkey.evaluate) if jawkey is not None else None
    bone = next((b.name for b in rig.pose.bones if b.name == "jaw"), None); fcs = SH._fcurves(rig)
    fc = [fcs.find('pose.bones["%s"].rotation_quaternion' % bone, index=i) for i in range(4)] if bone and fcs is not None else [None]
    jaw = 0
    if shut and all(fc):
        q0 = Quaternion([c.evaluate(shut) for c in fc]); w = [v / TEETH["mouthUpperUpRight"] for v in arr[("grix", "mouthUpperUpRight")]]
        new = {f: Quaternion([c.evaluate(f) for c in fc]) for f in range(1, n + 1) if w[f - 1] > 0}
        for f, q in new.items():
            if q.dot(q0) < 0: q.negate()
            q = q.slerp(q0, JAW_SHUT * w[f - 1]); jaw += 1
            for i, c in enumerate(fc): c.keyframe_points.insert(f, q[i], options={"FAST"}).interpolation = "LINEAR"
        for c in fc: c.update()
    done = show_react._add_face(face, {k: v for (_, k), v in arr.items()}, n)
    print("GESTURE bite mouth: %s, jaw on %d frames" % (done, jaw), flush=True)


def _lips(rig, side):
    """A point between the lips on one side of the mouth at the current frame, in the rig's space: between the spots the
    face's own lip-raise and lip-lower keys move most."""
    import bpy
    from mathutils import Vector
    face = next((o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == rig and o.data.shape_keys
                 and "viseme_PP" in o.data.shape_keys.key_blocks), None)
    if face is None: return None
    kb = face.data.shape_keys.key_blocks; word = "Left" if side > 0 else "Right"; rows = []
    for name in ("mouthUpperUp" + word, "mouthLowerDown" + word):
        k = kb.get(name)
        if k is None: return None
        d = [(p.co - q.co).length for p, q in zip(k.data, k.relative_key.data)]; top = max(d)
        if top < 1e-6: return None
        rows.append([i for i, v in enumerate(d) if v > .8 * top])
    off = [m for m in face.modifiers if m.type != "ARMATURE" and m.show_viewport]
    for m in off: m.show_viewport = False
    try:
        bpy.context.view_layer.update(); ev = face.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh()
        to = rig.matrix_world.inverted() @ face.matrix_world
        pts = [[to @ me.vertices[i].co for i in r] for r in rows]; ev.to_mesh_clear()
    finally:
        for m in off: m.show_viewport = True
        bpy.context.view_layer.update()
    c = [sum(p, Vector()) / len(p) for p in pts]; mid = c[0].lerp(c[1], .35)      # up at the top teeth
    return Vector((mid.x, min(p.y for r in pts for p in r), mid.z))


def bite_poses(scene, rig, H, land):
    """(poses, coin) for the bite, solved at the frame it lands on, where his head then is. coin: the coin's place on the tip
    of his thumb. (None, why) when the hand can't get there cleanly."""
    import arm_checks as AC, hand_polish as HP, show_emotes as E
    from mathutils import Vector, Matrix
    scene.frame_set(1 + round(land * FPS))
    s = "R"; x = -1; pb = rig.pose.bones
    kept = H.shoulder[s]; H.apply(H.rest); H.shoulder[s] = pb["upperarm01.R"].head.copy()
    try:
        mouth = _lips(rig, x)
        if mouth is None: return None, "no lips found"
        thumb, index = pb["finger1-3.R"], pb["finger2-3.R"]; A, r = H.arm[s], COIN_R
        # the pinch: the curl of index and thumb that leaves about a coin and two fingertips between them
        best = None
        for c in (.45, .6, .75, .9):
            for t in (.3, .5, .7, .9):
                H.apply(H.pose({s: dict(curl=(c, c + .2, c + .32, c + .42), thumb=t)}))
                g = abs((thumb.tail - index.tail).length - .9 * r)
                if best is None or g < best[0]: best = (g, c, t)
        _, c, t = best; curl = (c, c + .2, c + .32, c + .42)
        out_dir = Vector((x * .60, -.55, -.58)).normalized()     # out of his mouth: to his right, forward and down, clear of the nose

        def reach(at, along, normal):
            spec = dict(target=at - along * .7 * HP_len, pole=Vector((x * .7, .25, -1)), along=along, normal=normal, curl=curl, thumb=t)
            for _ in range(12):
                pose = H.pose({s: spec}); H.apply(pose)
                miss = at - (thumb.tail + index.tail) / 2; rise = HP.elbow_rises(H, [s]).get(s, -1); H.apply(H.rest)
                if rise > AC.ELBOW_MAX:
                    spec["pole"] = Vector(AC.lower_elbow(tuple(spec["pole"]), tuple(spec["target"]), rise, A)[0])
                elif miss.length < .004: break
                spec["target"] = spec["target"] + miss * .9
            return pose, miss.length, rise
        HP_len = (pb["finger3-1.R"].head - pb["wrist.R"].head).length * 2
        along, normal = Vector((.35, .12, .93)).normalized(), Vector((.9, .45, 0))
        body = E._BodyCheck(rig); seen = []
        for k in range(7):        # out along the coin a little at a time until no finger is in his face
            pose, miss, rise = reach(mouth + out_dir * (1.2 + .12 * k) * r, along, normal)
            n = body.inside(H, pose); seen.append(n)
            if n == 0: break
        H.apply(pose); at = mouth + out_dir * .72 * r
        flat = (Vector((0, -1, 0)) + out_dir * out_dir.y).normalized()      # square to out_dir, its face to the viewer
        side = out_dir.cross(flat).normalized()
        W = rig.matrix_world @ (Matrix.Translation(at) @ Matrix((side, out_dir, flat)).transposed().to_4x4())
        tip = rig.matrix_world @ thumb.matrix @ Matrix.Translation((0, thumb.bone.length, 0))
        H.apply(H.rest)
        look, miss2, rise2 = reach(mouth + Vector((x * .45, -.75, -.55)).normalized() * (.24 * A), along, normal)
        rep = dict(mouth=tuple(round(v, 3) for v in mouth), inside=seen, miss=round(miss, 4), elbow=round(rise, 2), look_miss=round(miss2, 4),
                   look_elbow=round(rise2, 2), look_inside=body.inside(H, look), pinch=(c, t), gap=round(best[0], 4), arm=round(A, 3))
        print("GESTURE bite: %s" % rep, flush=True)
        if seen[-1] > 0 or miss > .012 or max(rise, rise2) > AC.ELBOW_MAX + .05: return None, "no clean reach %s" % rep
        return {"biteIn": pose, "biteLook": look}, tip.inverted() @ W
    finally:
        H.apply(H.rest); H.shoulder[s] = kept; scene.frame_set(1)


def bite_coin(scene, rig, land, place):
    """The flip's coin on the tip of his thumb, shown from just before the pinch closes until the hand goes down."""
    import bpy, coin_check
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=COIN_R, depth=.006)
    coin = bpy.context.object; coin.name = coin_check.NAME
    gold = bpy.data.materials.get("Coin gold")
    if gold: coin.data.materials.append(gold)
    bpy.ops.object.shade_smooth()
    bev = coin.modifiers.new("Coin rim", "BEVEL"); bev.width = .0015; bev.segments = 2
    coin.parent = rig; coin.parent_type = "BONE"; coin.parent_bone = "finger1-3.R"
    loc, rot, size = place.decompose()
    coin.location = loc; coin.rotation_mode = "QUATERNION"; coin.rotation_quaternion = rot
    fr = lambda t: max(1, 1 + round((land + t) * FPS))
    for t, g in ((COIN_IN[0], 0), (COIN_IN[1], 1), (COIN_OUT[0], 1), (COIN_OUT[1], 0)):
        coin.scale = size * max(g, .001); coin.keyframe_insert("scale", frame=fr(t))
    for f, hide in ((1, True), (fr(COIN_IN[0]), False), (fr(COIN_OUT[1]) + 1, True)):
        coin.hide_render = hide; coin.keyframe_insert("hide_render", frame=f)
    return coin
