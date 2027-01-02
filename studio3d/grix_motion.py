"""Grix's body language for one episode: breathing, idle sway, and hand gestures timed to the script.

Called from perform_grix.py after the face and head performance (Claude, motion + set session, Dec 18):
    import grix_motion; grix_motion.animate(scene, rig, timeline, total, fps, seed)

Everything is solved from the rig at run time (bone lengths, shoulder, chin and resting hand positions
are measured, never hard-coded), so a smaller, hunched Grix still lands his hands in the right places.
Only arm, hand, finger, spine and clavicle bones are keyed here; the head, neck, face keys and cameras
belong to perform_grix.py.

Gestures, in plain words:
* open:  both palms come up and out, "here's today's market" (opening headline).
* shrug: wider palms-up with the shoulders raised, for a story that fell.
* rub:   hands meet under the chin and rub together, the goblin "profits!" move (stories that rose).
* point: his left hand (screen right) rises beside his head and points up and out, at the chart card.
* flip:  his right hand flips a gold GoldCandle coin and catches it (the Google Play sign-off).
* tap:   between gestures, a finger tap or a small hand shift on the desk so he is never frozen.
Breathing and sway run the whole time; they get a touch livelier while he talks.
"""
import bpy, math, random
from mathutils import Vector, Matrix, Quaternion, Euler
import hand_polish as HP
import gesture_plan as GP
import arm_checks as AC

SIDES = ("L", "R")  # MPFB default rig: +x is Grix's left (screen right in the front cameras)
CHAIN = ("upperarm01", "upperarm02", "lowerarm01", "lowerarm02", "wrist")
FINGERS = [(f"finger{i}-{j}") for i in range(1, 6) for j in range(1, 4)] + [f"metacarpal{i}" for i in range(1, 5)]
CURL = {1: (.30, .45, .40), 2: (.85, 1.05, .70), 3: (.90, 1.10, .75), 4: (.95, 1.15, .80), 5: (1.0, 1.2, .85)}  # radians at curl 1


def _pb(rig, name):
    return rig.pose.bones.get(name)


def _upd():
    bpy.context.view_layer.update()


def _rotate_about(pb, pivot, rot3):
    """Rotate a pose bone in armature space by rot3 (3x3) about pivot (armature space)."""
    m = pb.matrix.copy()
    pb.matrix = Matrix.Translation(pivot) @ rot3.to_4x4() @ Matrix.Translation(-pivot) @ m


def _ortho(along, normal):
    a = Vector(along).normalized(); n = Vector(normal)
    n = (n - a * n.dot(a)).normalized()
    return a, n, a.cross(n)


class Hands:
    """Measures the rig in its anchor pose and solves arm + hand poses as local quaternions."""

    def __init__(self, rig):
        self.rig = rig
        self.bones = [b for s in SIDES for b in [f"{n}.{s}" for n in CHAIN + tuple(FINGERS)] if _pb(rig, b)]
        for b in self.bones + [n for n in ("spine01", "spine02", "spine03", "spine04", "clavicle.L", "clavicle.R") if _pb(rig, n)]:
            pb = _pb(rig, b)
            if pb.rotation_mode != "QUATERNION": pb.rotation_mode = "QUATERNION"
        _upd()
        # Solving sets bone matrices, which also writes each bone's location and scale; float error from many solves
        # piled up in the posted shows (Dec 22: Grix's little finger 12% long, Zip's fingers up to 18%). Every solve
        # starts from, and leaves, the bones' own location and scale (pose()).
        self.keep = {pb.name: (pb.location.copy(), pb.scale.copy()) for pb in rig.pose.bones}
        self.rest = self.capture()
        self.palm_sign = {}
        for s in SIDES:
            if not _pb(rig, f"wrist.{s}"): continue
            along, across, n = self.hand_frame(s, raw=True)
            self.palm_sign[s] = -1.0 if n.z > 0 else 1.0  # resting palm faces the desk (-z): that is "palm"
        self.rest_wrist = {s: _pb(rig, f"wrist.{s}").head.copy() for s in SIDES if _pb(rig, f"wrist.{s}")}
        cl = [_pb(rig, f"clavicle.{s}").head for s in SIDES if _pb(rig, f"clavicle.{s}")]
        self.chest = sum(cl, Vector()) / len(cl) if cl else Vector((0, 0, 1.4))
        self.shoulder = {s: _pb(rig, f"upperarm01.{s}").head.copy() for s in SIDES if _pb(rig, f"upperarm01.{s}")}
        hb = _pb(rig, "head")
        self.chin = hb.head.copy() if hb else self.chest + Vector((0, 0, .2))
        self.arm = {s: (_pb(rig, f"lowerarm01.{s}").head - self.shoulder[s]).length + (self.rest_wrist[s] - _pb(rig, f"lowerarm01.{s}").head).length
                    for s in self.shoulder}
        self.sw = (self.shoulder["L"] - self.shoulder["R"]).length if len(self.shoulder) == 2 else .35
        print("MOTION rig measured: chest %s chin %s shoulder width %.3f arm %s palm sign %s" % (
            tuple(round(v, 3) for v in self.chest), tuple(round(v, 3) for v in self.chin), self.sw,
            {k: round(v, 3) for k, v in self.arm.items()}, self.palm_sign), flush=True)

    def capture(self):
        return {b: _pb(self.rig, b).rotation_quaternion.copy() for b in self.bones}

    def apply(self, pose):
        for b, q in pose.items(): _pb(self.rig, b).rotation_quaternion = q
        _upd()

    def hand_frame(self, s, raw=False):
        """(along fingers, index->pinky, palm normal) for one hand in armature space."""
        r = self.rig; w = _pb(r, f"wrist.{s}").head
        mid = _pb(r, f"finger3-1.{s}") or _pb(r, f"wrist.{s}")
        along = ((mid.head if mid.name != f"wrist.{s}" else _pb(r, f"wrist.{s}").tail) - w).normalized()
        i2, i5 = _pb(r, f"finger2-1.{s}"), _pb(r, f"finger5-1.{s}")
        across = (i5.head - i2.head).normalized() if i2 and i5 else Vector((1, 0, 0))
        n = along.cross(across).normalized()
        if not raw: n *= self.palm_sign.get(s, 1.0)
        return along, across, n

    # ---- solving
    def solve_arm(self, s, target, pole, hinge=False):
        r = self.rig; S = self.shoulder[s]
        ua, la = _pb(r, f"upperarm01.{s}"), _pb(r, f"lowerarm01.{s}")
        E0, W0 = la.head.copy(), _pb(r, f"wrist.{s}").head.copy()
        lu, lf = (E0 - S).length, (W0 - E0).length
        D = Vector(target) - S; d = max(abs(lu - lf) + 1e-3, min(lu + lf - 1e-3, D.length)); Dn = D.normalized()
        ca = max(-1, min(1, (lu * lu + d * d - lf * lf) / (2 * lu * d)))
        P = Vector(pole) - Dn * Vector(pole).dot(Dn)
        P = P.normalized() if P.length > 1e-6 else Vector((0, 0, -1))
        E = S + lu * (ca * Dn + math.sqrt(1 - ca * ca) * P)
        _rotate_about(ua, S, (E0 - S).rotation_difference(E - S).to_matrix()); _upd()
        E1, W1 = la.head.copy(), _pb(r, f"wrist.{s}").head.copy()
        T = S + Dn * d
        if hinge and self._hinge(s, S, E1, T):
            return
        _rotate_about(la, E1, (W1 - E1).rotation_difference(T - E1).to_matrix()); _upd()

    def _hinge(self, s, S, E, T):
        """Bend the elbow the way an elbow bends (Kevin, Dec 24: "the coin flip animation has grix arms bend in the
        wrong way"). A real elbow is a hinge: the forearm only folds about one axis, fixed in the upper arm, and the
        plane it folds in is set by turning the whole upper arm about its own length. The old solve swung the forearm
        the shortest way to the hand, so in the coin flip it folded about 35 degrees sideways at the elbow. Here the
        upper arm turns about its length until the forearm's hinge axis (its bone X axis, which the rest pose bends
        about) is square to the plane of the arm, then the forearm folds about that axis alone. The elbow stays where
        the pole put it and the hand still reaches the target. False when the arm is too straight to have a plane."""
        r = self.rig; ua, la = _pb(r, f"upperarm01.{s}"), _pb(r, f"lowerarm01.{s}")
        u = E - S; want = u.cross(T - E)
        if u.length < 1e-6 or want.length < 1e-6 * u.length * max(1e-6, (T - E).length) * 50:
            return False
        un = u.normalized(); want.normalize()
        x = la.matrix.to_3x3().col[0].normalized()
        xp = x - un * x.dot(un); hp = want - un * want.dot(un)
        if xp.length < 1e-6 or hp.length < 1e-6:
            return False
        xp.normalize(); hp.normalize()
        phi = math.atan2(xp.cross(hp).dot(un), xp.dot(hp))
        _rotate_about(ua, S, Matrix.Rotation(phi, 3, un)); _upd()
        E1, W1 = la.head.copy(), _pb(r, f"wrist.{s}").head.copy()
        x = la.matrix.to_3x3().col[0].normalized()
        a, b = (W1 - E1), (T - E1)
        a = a - x * a.dot(x); b = b - x * b.dot(x)
        if a.length < 1e-9 or b.length < 1e-9:
            return False
        theta = math.atan2(a.cross(b).dot(x), a.dot(b))
        _rotate_about(la, E1, Matrix.Rotation(theta, 3, x)); _upd()
        return True

    def orient_hand(self, s, along, normal):
        r = self.rig; wb, fb = _pb(r, f"wrist.{s}"), _pb(r, f"lowerarm02.{s}")
        el = _pb(r, f"lowerarm01.{s}")
        if el is not None and AC.hinge_on() and s in self.shoulder:
            # Dec 24 (Kevin: "i dtill have a feeling the rotations are the erong way"): never turn the forearm past
            # palm-up or palm-down, or tip the wrist further sideways than a wrist goes (arm_checks.limit_hand)
            medial = (1.0 if self.chest.x > wb.head.x else -1.0, 0.0, 0.0)
            a2, n2, turned, tilted = AC.limit_hand(tuple(el.head - self.shoulder[s]), tuple(wb.head - el.head),
                                                    tuple(along), tuple(normal), medial, self.palm_sign.get(s, 1.0))
            along, normal = Vector(a2), Vector(n2)
        if el is not None:  # Dec 22: never fold the hand more than a wrist can (arm_checks.limit_bend)
            along, normal, cut = AC.limit_bend(tuple(along), tuple(normal), tuple(wb.head - el.head))
            along, normal = Vector(along), Vector(normal)
        a_d, n_d, c_d = _ortho(along, normal)
        a, _, n = self.hand_frame(s); a, n, c = _ortho(a, n)
        R = Matrix((a_d, n_d, c_d)).transposed() @ Matrix((a, n, c))  # maps current basis to desired
        q = R.to_quaternion()
        if fb:  # put the twist about the forearm into lowerarm02 so the wrist never corkscrews
            ax = (wb.head - fb.head).normalized()
            proj = Vector((q.x, q.y, q.z)).dot(ax) * ax
            tw = Quaternion((q.w, proj.x, proj.y, proj.z))
            if tw.magnitude > 1e-6:
                tw.normalize(); _rotate_about(fb, fb.head.copy(), tw.to_matrix()); _upd()
                a, _, n = self.hand_frame(s); a, n, c = _ortho(a, n)
                R = Matrix((a_d, n_d, c_d)).transposed() @ Matrix((a, n, c))
        _rotate_about(wb, wb.head.copy(), R); _upd()

    def curl(self, s, amounts, thumb=None):
        """amounts: curl 0..1 for fingers 2..5 (index..pinky); thumb separate."""
        r = self.rig
        # Dec 24: the fingers fold about the knuckle line, one fixed axis for the hand. Each joint used to turn about
        # its own bone crossed with the palm normal, and that axis flips once a finger has curled past pointing into
        # the palm (about 90 degrees from the knuckle), so in a fist the ring and little fingers' middle joints bent
        # 50-80 degrees backward. GOLDCANDLE_ELBOW_HINGE=0 brings the old way back with the rest of Dec 24's arm work.
        a0, _, n0 = self.hand_frame(s); knuckle = a0.cross(n0)
        fixed = AC.hinge_on() and knuckle.length > 1e-6
        for i in range(1, 6):
            c = (thumb if thumb is not None else .2) if i == 1 else amounts[i - 2]
            if c == 0: continue
            for j in range(1, 4):
                pb = _pb(r, f"finger{i}-{j}.{s}")
                if not pb: continue
                if fixed and i > 1:
                    _rotate_about(pb, pb.head.copy(), Matrix.Rotation(c * CURL[i][j - 1], 3, knuckle.normalized())); _upd()
                    continue
                _, _, n = self.hand_frame(s)
                d = (pb.tail - pb.head).normalized(); k = d.cross(n)
                if k.length < 1e-6: continue
                _rotate_about(pb, pb.head.copy(), Matrix.Rotation(c * CURL[i][j - 1], 3, k.normalized())); _upd()

    def reset_scale(self):
        """Bones back to their own location and scale (see __init__)."""
        for n, (loc, sc) in self.keep.items():
            pb = _pb(self.rig, n)
            if pb is not None: pb.location = loc; pb.scale = sc
        _upd()

    def pose(self, spec):
        """spec: {side: dict(target, pole, along, normal, curl, thumb)}; returns local quaternions."""
        self.reset_scale()
        self.apply(self.rest)
        for s, h in spec.items():
            if s not in self.shoulder: continue
            if h.get("target") is not None: self.solve_arm(s, h["target"], h["pole"], hinge=AC.hinge_on())
            if h.get("along") is not None: self.orient_hand(s, h["along"], h["normal"])
            if h.get("curl"): self.curl(s, h["curl"], h.get("thumb"))
        out = self.capture(); self.reset_scale(); self.apply(self.rest); return out


def _library(H):
    """Gesture poses, measured from this Grix. Offsets scale with his own arm length and shoulders."""
    up, fwd = Vector((0, 0, 1)), Vector((0, -1, 0))
    A = sum(H.arm.values()) / max(1, len(H.arm)); sw = H.sw
    desk = sum((H.rest_wrist[s].z for s in H.rest_wrist), 0) / max(1, len(H.rest_wrist))
    chinz = H.chin.z; mid = H.chest
    lib = {"rest": H.rest}
    def side_x(s): return 1 if s == "L" else -1
    # open palms: hands come up in front of the chest, a little apart, palms up and slightly in
    spec = {}
    for s in H.shoulder:
        x = side_x(s)
        spec[s] = dict(target=Vector((x * .46 * sw, mid.y - .40 * A, desk + .56 * (chinz - desk))),
                       pole=Vector((x, .3, -1)), along=Vector((x * .45, -1, .2)), normal=Vector((-x * .4, 0, 1)),
                       curl=(.12, .14, .18, .22), thumb=.05)
    lib["open"] = H.pose(spec)
    for s in spec:
        x = side_x(s); spec[s] = dict(spec[s], target=spec[s]["target"] + Vector((x * .2 * sw, .06 * A, .1 * (chinz - desk))),
                                      along=Vector((x * .75, -1, .15)))
    lib["shrug"] = H.pose(spec)
    # rub: hands meet in front of the chest, below the chin, palms facing each other. Dec 18 live-show close-ups had
    # the fingertips inside his chin (wrists at .58 of the way up, fingers pointing up), so the wrists sit lower and
    # further out and the fingers lean forward more than up.
    zr = desk + .44 * (chinz - desk); yr = mid.y - .50 * A
    for k, sh in (("rubA", .045), ("rubB", -.045)):
        spec = {}
        for s in H.shoulder:
            x = side_x(s); o = sh * A * (1 if s == "L" else -1)
            spec[s] = dict(target=Vector((x * .055 * sw, yr + o, zr + .3 * o)), pole=Vector((x, .4, -1)),
                           along=Vector((-x * .35, -.8, .5)), normal=Vector((-x, 0, 0)), curl=(.28, .32, .36, .4), thumb=.15)
        lib[k] = H.pose(spec)
    # point: his left hand (screen right) up beside his head, index finger up and out at the chart card
    if "L" in H.shoulder:
        sL = H.shoulder["L"]
        lib["point"] = H.pose({"L": dict(target=Vector((sL.x + .08 * sw, sL.y - .30 * A, chinz + .07 * A)), pole=Vector((1, .2, -1)),
                                         along=Vector((.55, -.35, .9)), normal=Vector((-.3, -1, .1)),
                                         curl=(0, .95, 1.05, 1.1), thumb=.55)})
    # flip: right hand forward at chest height, palm up, cupped (the coin sits in it)
    if "R" in H.shoulder:
        lib["flip"] = H.pose({"R": dict(target=Vector((-.30 * sw, mid.y - .45 * A, desk + .42 * (chinz - desk))), pole=Vector((-1, .3, -1)),
                                        along=Vector((.25, -1, .05)), normal=Vector((0, 0, 1)), curl=(.3, .34, .38, .42), thumb=.3)})
        lib["flick"] = H.pose({"R": dict(target=Vector((-.30 * sw, mid.y - .47 * A, desk + .50 * (chinz - desk))), pole=Vector((-1, .3, -1)),
                                         along=Vector((.2, -.8, .55)), normal=Vector((0, .3, 1)), curl=(.15, .2, .25, .3), thumb=.1)})
    # tap: resting hands, index and middle lifted a touch (then back down = a tap)
    for s in H.shoulder:
        lib["tap" + s] = H.pose({s: dict(curl=(*AC.TAP_CURL, 0, 0), thumb=0)})
    return lib


def _key(rig, pose, frame, bones=None):
    for b, q in pose.items():
        if bones and b not in bones: continue
        pb = rig.pose.bones[b]; pb.rotation_quaternion = HP.same_sign(rig, b, frame, q); pb.keyframe_insert("rotation_quaternion", frame=frame)


# Wind-up and stroke (gesture_plan.py, ROADMAP item 10): the arm lifts part of the way in PREP seconds, then the stroke
# lands on the stressed word in STROKE seconds. Grix's polished hands move a little slower than the team's.
PREP, STROKE = {True: .35, False: .22}, {True: .30, False: .22}
PREP_SHARE = .35   # how far toward the gesture the arm lifts in the wind-up (the hand keeps its resting shape)


def _plan(timeline, total, rnd, IN=.32, OUT=.36, master=None, polished=False):
    """Gesture events (start seconds, name, hold seconds) timed to the story beats. A gesture on a stressed word
    (gesture_plan.py) carries a fourth value, when it lands: it starts its wind-up at `start` and arrives then; the
    others reach their pose at start + IN. GOLDCANDLE_WORD_GESTURES=0: the Dec 18 fixed offsets, chart beats included."""
    words = GP.on()
    vis = GP.visible(timeline, master) if words else {}
    names = GP.titles(timeline, master) if words else {}
    lead = PREP[polished] + STROKE[polished]
    ev = []
    for i, sc in enumerate(timeline):
        t0, L, v = sc["start"], sc["length"], sc.get("vstart", sc["start"])
        if sc.get("point_at"):
            # Beside the chart card (show3d.py side_window, ROADMAP item 13): open the story, then point at the card as its
            # figure is said. The hand is up before the word and holds through it.
            if sc["shot"] == "anchor" and sc["point_at"][0] - (v + .35) > 2.4: ev.append((max(1.15, v + .35), "open", min(1.0, L * .2)))
            for at in sc["point_at"]: ev.append((max(t0 + .1, at - IN - .15), "point", 1.1))
            continue
        if sc["shot"] == "anchor":
            g = "shrug" if sc.get("tone") == "down" else "open"
            if words and sc.get("words"):
                hits = GP.plan_line(sc, vis.get(i, 0.0), names.get(i), PREP[polished], STROKE[polished],
                                    second=sc.get("tone") == "up")
                for k, (lands, hold, _, _) in enumerate(hits):
                    ev.append((lands - lead, g if k == 0 else "rub", hold, lands))
                continue
            ev.append((max(1.15, v + .35), g, min(1.1, L * .25)))
            if sc.get("tone") == "up": ev.append((v + L * .55, "rub", min(1.6, L * .3)))
        elif sc["shot"] == "chart":
            if words: continue   # the body is a blurred circle behind the card (roadmap finding 5)
            g = "rub" if (sc.get("tone") == "up" and i % 2 == 0) else "point"
            ev.append((t0 + .35, g, min(2.4, max(.9, L * .5))))
        elif sc["shot"] == "cta":
            # The coin flip is framed for the close-up: in the live show it waits for the cut from the team shot (sc["cut"]).
            cut = sc.get("cut", 0); left = L - cut
            if cut >= 1.5: ev.append((t0 + .1, "open", max(.1, cut - IN - OUT - .3)))
            if left >= .25 + IN + 1.25: ev.append((t0 + cut + (.02 if cut else .25), "flip", 1.25))
            if not cut or left < .25 + IN + 1.25: ev.append((t0 + cut + (1.9 if not cut else .1), "open", min(1.0, max(.4, left - 2.6))))
    # keep events apart and inside the episode; a gesture on a word is dropped rather than moved off its word
    out, last = [], -9
    flip = next((e[0] for e in ev if e[1] == "flip"), None)
    for e in sorted(ev, key=lambda e: e[0]):
        t, g, h = e[:3]; lands = e[3] if len(e) > 3 else None
        reach = (lands - t) if lands is not None else IN
        if lands is not None and t < last + .1: continue
        t = max(t, last + .25)
        if flip is not None and g != "flip" and t < flip < t + reach + h + OUT + .27: continue   # the coin flip keeps its moment
        if t + reach + OUT + .02 > total or t < 0: continue
        out.append((t, g, h) if lands is None else (t, g, h, lands)); last = t + reach + h + OUT + .02
    return out


def animate(scene, rig, timeline, total, fps=30, seed=7, coin_material=None, master=None):
    if rig is None:
        print("MOTION skipped: no rig", flush=True); return []
    rnd = random.Random(seed + 101)
    fr = lambda t: 1 + round(t * fps)
    end = fr(total)
    scene.frame_set(1)
    # Polished hands (hand_polish.py) for Grix and, since Dec 21, Mags and Fenwick at the desk (ROADMAP item 11).
    # Zip at the screen wall gets his standing gestures from stand_wall.py, which replace these; GC_TEAM_HANDS=legacy
    # gives the team the older gestures below.
    import os, arm_checks
    polished = arm_checks.polished_hands(scene.get('anchor_id'), bool(scene.get('gc_wall_library')),
                                         os.environ.get('GC_TEAM_HANDS', ''))
    print("MOTION hands for %s: %s" % (scene.get('anchor_id') or 'grix', 'polished' if polished else 'legacy'), flush=True)
    H = Hands(rig); lib = HP.library(H) if polished else _library(H)
    put = HP.key if polished else _key
    arm_bones = set(H.bones)
    IN, OUT = (HP.IN, HP.OUT) if polished else (.32, .36)
    events = _plan(timeline, total, rnd, IN, OUT, master, polished)
    arm_chain = {b for b in arm_bones if b.startswith(("upperarm", "lowerarm01", "clavicle"))}
    _key(rig, lib["rest"], 1)
    busy = []; over = {}; tossed = []
    for e in events:
        t, g, hold = e[:3]; lands = e[3] if len(e) > 3 else None
        a, b = fr(t), fr(t + IN)
        if lands is not None and g not in ("rub", "flip"):
            # wind-up, then the stroke lands on the word: rest -> arm lifted part of the way (hand as it rests, so no
            # fingertip dips into the desk) -> the pose on the word -> hold -> home
            prep = {k: (q.slerp(lib[g][k], PREP_SHARE) if k in arm_chain else q) for k, q in lib["rest"].items()}
            put(rig, lib["rest"], a); put(rig, prep, fr(lands - STROKE[polished])); b = fr(lands)
            if polished:
                if g not in over: over[g] = HP.safe_overshoot(H, lib["rest"], lib[g])   # elbow-checked, as below
                put(rig, over[g], b); put(rig, lib[g], fr(lands + HP.SETTLE))
                if hold > .7: put(rig, _mix(lib[g], lib["rest"], .09), fr(lands + hold * .6))
            else:
                put(rig, lib[g], b)
                if hold > .7: put(rig, _mix(lib[g], lib["rest"], .12), fr(lands + hold * .5))
            c = fr(lands + hold); put(rig, lib[g], c)
            put(rig, lib["rest"], c + round(OUT * fps))
            busy.append((t - .3, lands + hold + OUT + .3))
            continue
        if lands is not None: t = lands - IN; a, b = fr(t), fr(lands)   # a rub on a word: it starts rubbing there
        if g == "rub":
            put(rig, lib["rest"], a); f = b; k = 0
            step = 9 if polished else 5   # frames per half circle
            while f < fr(t + IN + hold):
                put(rig, lib["rubA" if k % 2 == 0 else "rubB"], f); f += step; k += 1
            c = f - step
        elif g == "flip":
            put(rig, lib["rest"], a); put(rig, lib["flip"], b)
            put(rig, lib["flip"], fr(t + IN + .15)); put(rig, lib["flick"], fr(t + IN + .27))
            put(rig, lib["flip"], fr(t + IN + .5)); put(rig, lib["flip"], fr(t + IN + hold - .1))
            c = fr(t + IN + hold - .1)
            tossed.append(t + IN + .27)
        elif polished:
            put(rig, lib["rest"], a)
            if g not in over: over[g] = HP.safe_overshoot(H, lib["rest"], lib[g])
            put(rig, over[g], b); put(rig, lib[g], fr(t + IN + HP.SETTLE))
            # the pose keeps drifting a little while he holds it, so it never freezes
            if hold > .7: put(rig, _mix(lib[g], lib["rest"], .09), fr(t + IN + hold * .6))
            c = fr(t + IN + hold); put(rig, lib[g], c)
        else:
            _key(rig, lib["rest"], a); _key(rig, lib[g], b)
            # a small beat inside the hold so the pose never freezes
            if hold > .7: _key(rig, _mix(lib[g], lib["rest"], .12), fr(t + IN + hold * .5))
            c = fr(t + IN + hold); _key(rig, lib[g], c)
        put(rig, lib["rest"], c + round(OUT * fps))
        busy.append((t - .3, t + IN + hold + OUT + .3))
    # idle finger taps in the gaps
    t = 2.0
    while t < total - 1:
        if not any(a <= t <= b for a, b in busy) and not any(a <= t + .5 <= b for a, b in busy):
            s = rnd.choice([s for s in SIDES if "tap" + s in lib])
            _key(rig, lib["rest"], fr(t)); _key(rig, lib["tap" + s], fr(t + .12)); _key(rig, lib["rest"], fr(t + .26))
            if rnd.random() < .5: _key(rig, lib["tap" + s], fr(t + .38)); _key(rig, lib["rest"], fr(t + .52))
        t += rnd.uniform(2.2, 4.0)
    _key(rig, lib["rest"], end)
    _breathe(scene, rig, timeline, total, fps, rnd)
    # The coin last, along the hand as it really moves: baked before the way home was keyed, it stayed up in the air for a
    # moment while the hand went down without it (Jan 1 2027, coin_check.py).
    for t in tossed: _coin(scene, rig, H, fps, t, .62, coin_material, on_thumb=polished)
    print("MOTION gestures", [tuple(round(x, 2) if isinstance(x, float) else x for x in e) for e in events], flush=True)
    return [e[:3] for e in events]


def _mix(p, q, w):
    return {b: p[b].slerp(q[b], w) for b in p}


def _breathe(scene, rig, timeline, total, fps, rnd):
    """Breathing (chest and shoulders rise), slow sway, and a little lean into each story."""
    fr = lambda t: 1 + round(t * fps)
    spine = [(n, w) for n, w in (("spine03", .35), ("spine02", .6), ("spine01", .45)) if rig.pose.bones.get(n)]
    clav = [rig.pose.bones.get(f"clavicle.{s}") for s in SIDES]
    base = {n: rig.pose.bones[n].rotation_quaternion.copy() for n, _ in spine}
    cbase = {c.name: c.rotation_quaternion.copy() for c in clav if c}
    ph = [rnd.uniform(0, 6.28) for _ in range(6)]
    period = rnd.uniform(3.6, 4.4)
    # Which way of pitching the spine lowers the resting hands, measured on this rig (one degree, then put back).
    wr = [b for b in (rig.pose.bones.get(f"wrist.{s}") for s in SIDES) if b]
    def wrist_z():
        bpy.context.view_layer.update(); return sum(b.head.z for b in wr) / max(1, len(wr))
    z0 = wrist_z()
    for n, w in spine:
        rig.pose.bones[n].rotation_quaternion = base[n] @ Euler((math.radians(-w), 0, 0), "XYZ").to_quaternion()
    down = 1.0 if wrist_z() < z0 else -1.0   # +1: a positive pitch lowers the hands
    for n, _ in spine: rig.pose.bones[n].rotation_quaternion = base[n]
    for c in clav:   # and which way the shoulder shrug goes up
        if c: c.rotation_quaternion = cbase[c.name] @ Euler((0, 0, math.radians(1.0 * (1 if c.name.endswith("L") else -1))), "XYZ").to_quaternion()
    shrug = 1.0 if wrist_z() >= z0 else -1.0
    for c in clav:
        if c: c.rotation_quaternion = cbase[c.name]
    bpy.context.view_layer.update()
    talking = lambda tt: any(sc.get("vstart", sc["start"]) <= tt <= sc["start"] + sc["length"] for sc in timeline)
    for f in range(1, fr(total) + 1, 3):
        tt = (f - 1) / fps
        br = math.sin(2 * math.pi * tt / period + ph[0])
        en = 1.35 if talking(tt) else 1.0
        lean = 0.0
        for sc in timeline:
            d = tt - sc.get("vstart", sc["start"])
            if 0 <= d < 1.2: lean += 1.4 * math.sin(math.pi * d / 1.2)
        for n, w in spine:
            # The resting hands hang off the chest, so any forward pitch pushes them into the desk (Dec 18: 1-2 cm
            # dips on 7 of 40 checked frames). Breathing only lifts the chest back from its resting pose, and the lean
            # into a story comes from the upper chest alone, small enough to stay within the hands' gap. `down` turns
            # these into the rig's own direction, so "lift" always lifts.
            pitch = down * (w * .9 * (br - 1) / 2 + (.25 * lean if n == "spine03" else 0.0))
            roll = w * en * (.9 * math.sin(tt * .41 + ph[1]) + .35 * math.sin(tt * 1.07 + ph[2]))
            yaw = w * en * (1.1 * math.sin(tt * .33 + ph[3]) + .4 * math.sin(tt * .9 + ph[4]))
            pb = rig.pose.bones[n]
            pb.rotation_quaternion = base[n] @ Euler((math.radians(-pitch), math.radians(yaw), math.radians(roll)), "XYZ").to_quaternion()
            pb.keyframe_insert("rotation_quaternion", frame=f)
        for c in clav:
            if not c: continue
            lift = shrug * 1.1 * (br + 1) / 2
            c.rotation_quaternion = cbase[c.name] @ Euler((0, 0, math.radians(lift * (1 if c.name.endswith("L") else -1))), "XYZ").to_quaternion()
            c.keyframe_insert("rotation_quaternion", frame=f)


def _coin(scene, rig, H, fps, t0, dur, material, on_thumb=False):
    """A gold coin tossed from the right palm: up, three flips, caught. Positions follow the animated hand."""
    if "R" not in H.shoulder: return
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=.032, depth=.006)
    coin = bpy.context.object; coin.name = "GoldCandle flip coin"
    if material: coin.data.materials.append(material)
    bpy.ops.object.shade_smooth()
    bev = coin.modifiers.new("Coin rim", "BEVEL"); bev.width = .0015; bev.segments = 2
    mw = rig.matrix_world; sc = mw.to_scale().x
    coin.scale = (sc, sc, sc)
    fr = lambda t: 1 + round(t * fps)
    show, gone = fr(t0 - .32), fr(t0 + dur + .55)
    for f in range(show, gone + 1):
        scene.frame_set(f)
        w = rig.pose.bones["wrist.R"]; m3 = rig.pose.bones.get("finger3-1.R")
        _, _, n = H.hand_frame("R")
        palm = (w.head * .45 + (m3.head if m3 else w.tail) * .55) + n * .018
        th = rig.pose.bones.get("finger1-3.R") if on_thumb else None
        if th is not None:   # the polished flip is a fist: the coin sits flat on the thumbnail (hand_polish, Dec 24)
            palm = th.tail + (mw.inverted().to_3x3() @ Vector((0, 0, 1))).normalized() * (.012 / max(1e-6, sc))
        p = mw @ palm
        tt = (f - 1) / fps - t0
        spin = 0
        if 0 <= tt <= dur:
            u = tt / dur; p = p + Vector((0, 0, 4 * .30 * u * (1 - u) * sc / 2)); spin = 3 * 2 * math.pi * u
        # the coin appears in his palm, flips, and is palmed away (a goblin's sleight of hand)
        g = min(1, max(0, (f - show) / 5), max(0, (gone - f) / 6))
        coin.location = p; coin.rotation_euler = (spin, 0, 0); coin.scale = (sc * g,) * 3
        for path in ("location", "rotation_euler", "scale"): coin.keyframe_insert(path, frame=f)
    for f, hide in ((1, True), (show, False), (gone + 1, True)):
        coin.hide_render = hide; coin.keyframe_insert("hide_render", frame=f)
    scene.frame_set(1)
