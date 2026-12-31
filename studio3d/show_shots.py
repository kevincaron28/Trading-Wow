"""GoldCandle Live: the camera grammar of the shared newsroom (show_stage.py), Kevin Dec 22: "analyse the camera angles and
make sure we have the best angles, and placements, and maybe more angles".

What the show had (Dec 21): STAGE_WIDE, and per anchor CLOSE (58 mm, about 3.4 m), THREEQ and TWO (with Grix). Findings
from the set lab (set_lab.py, every camera rendered with stand-ins):
* the solo show, which is what posts by default (short format), had no wide shot at all: STAGE_WIDE was framed on the
  span of the heads, and with one head that is 1.2 m, so the "room" camera sat 1.7 m from Grix looking down at the desk;
* nothing showed the studio itself: every shot was a person against the screen wall;
* the front two-shot of Grix and Zip (Zip standing at the wall behind him) had Zip behind Grix's head, and the check
  moved that camera 2.5 m sideways to see past him;
* the big call of a story (Grix's verdict) was cut on the same close-up as everything else.

So, four kinds of shot are added or changed here; show_stage.py places them and cut() decides when each is live:
  STAGE_WIDE   the room: at least ROOM_SPAN metres of the set across at the anchors' depth, 32 mm from just above head
               height. Desk in the bottom third, anchors in the middle, lead chart, header and the arch above.
  ESTABLISH    the studio from high on the left front, 24 mm: ceiling rig, arch, vault door, harbour window, the curved
               desk and the floor inlay. The open of every show (a real newscast opens on the studio, then goes in).
  TIGHT_<id>   head and shoulders from the close-up's own direction, 75 mm, shallow focus: the verdict (the call).
  OTS_<id>     for an anchor standing at the screen wall (Zip): over Grix's shoulder, Grix's ear and cheek soft in the
               corner, the wall anchor sharp with the charts. The toss to the wall and the wall anchor's reply.

Cut plan per segment (CUTS): hook CLOSE (the headline on the host), open ESTABLISH, verdict TIGHT, toss/reply with a wall
anchor OTS, everything else as before (story singles alternate CLOSE and THREEQ from the anchor's own cams.json, two-shots
for seated guests, the sign-off on STAGE_WIDE then CLOSE_grix). The 2D camera life in show3d.py (slow push on the big
figure, drift on team shots) runs on top of all of them. GOLDCANDLE_SHOTS=classic brings back the Dec 21 cuts and the
head-span wide (the new cameras are still made, just never cut to).
"""
import os
try:
    from mathutils import Vector          # Blender; the cut plan below also runs in plain Python (the unit tests)
except ImportError:                        # pragma: no cover
    Vector = None

ROOM_SPAN = 4.5          # metres of set across the room shot at the anchors' depth (wide_b in the Dec 22 lab)
WIDE_LENS = 32
CUTS = {"open": "ESTABLISH", "verdict": "TIGHT_{speaker}"}
WALL_ROLES = ("toss", "reply", "link", "react")


def classic():
    return os.environ.get("GOLDCANDLE_SHOTS", "new").lower() == "classic"


def room_wide(aim, centre, ay, span, top):
    """STAGE_WIDE. span is the heads' spread plus 1.2 m (show_stage.py); the room shot never frames less than ROOM_SPAN."""
    if classic():
        half_w = 36 * 9 / 16 / 2 / 28
        return aim('STAGE_WIDE', Vector((centre.x, ay - span / 2 / half_w, top + 1.4)), Vector((centre.x, ay, top + .35)), 28, 8.0)
    half_w = 36 * 9 / 16 / 2 / WIDE_LENS; w = max(span, ROOM_SPAN); d = w / 2 / half_w
    # aimed behind the anchors at chart height: the counter falls in the bottom third, the header and arch in the top
    return aim('STAGE_WIDE', Vector((0.0, ay - d, top + 1.85)), Vector((0.0, ay + 1.0, top + 1.32)), WIDE_LENS, 8.0)


def establish(aim, centre, ay, top):
    """ESTABLISH: high on the left front, the whole studio. Fixed to the set, not to the anchors."""
    # aimed low enough that the host sits in the upper middle, clear of the captions (Dec 22 sample clip: "Grix here." sat on him)
    return aim('ESTABLISH', Vector((-2.3, ay - 8.1, top + 3.4)), Vector((0.0, ay + 1.0, top + .85)), 24, 11.0)


def tight(aim, gid, h, cams_now=None, lens=65):
    """TIGHT_<gid>: along the close-up's own line (so a cut from CLOSE to TIGHT is a clean push, no jump in direction),
    nearer, longer lens, the face a little higher in frame."""
    if cams_now is not None:
        d = (Vector(cams_now.location) - h); d.z = max(d.z, .02)
    else:
        d = Vector((0, -3.4, .05))
    P = h + d.normalized() * 2.85
    # 65 mm (was 75) and aimed nearer the eyes: a news close-up keeps the whole head with a little headroom under the top
    # band; at 75 mm the Dec 22 test show cut off the top of Grix's head, which reads as film, not news
    return aim(f'TIGHT_{gid}', P, h - Vector((0, 0, .08)), lens, 2.0)


def over_shoulder(aim, gid, h_wall, h_host):
    """OTS_<gid>: behind Grix's left shoulder (screen right of him), looking up the line to the wall anchor's face. The
    host's head stays in the near corner, out of the line to the wall anchor's face."""
    to = (h_wall - h_host); flat = Vector((to.x, to.y, 0)).normalized()
    side = Vector((flat.y, -flat.x, 0))            # right of the line, seen from the host
    if (h_host + side).x < h_host.x: side = -side
    P = h_host - flat * .30 + side * 1.05 + Vector((0, 0, .42))
    T = h_wall - Vector((0, 0, .30))
    lens = max(28.0, min(40.0, 30.0 * (T - P).length / 1.9))
    return aim(f'OTS_{gid}', P, T, lens, 2.8)


END_DIST = 4.4           # metres from Grix's head where the opening crane lands (solo): Grix about a fifth of the frame
GROUP_MARGIN = 1.00      # with seated guests: metres from the outermost head to the frame's edge where the crane lands
GROUP_MIN = 3.4          # never nearer the heads' middle than this
GROUP_UP = 0.90          # metres above the heads' middle (lower than the solo landing, so the desk, not the floor, fills the bottom)
GROUP_HEAD_V = 0.46      # where the heads sit on the last frame (0 top, 1 bottom), above the captions
END_HEAD_V = 0.42        # where his head sits on the last frame (0 top, 1 bottom): above the captions (about 0.65)


def crane_end(P0, host, others=(), lens=24.0):
    """Where the opening crane lands (Dec 22 audit P6: it ended on the room with Grix about 8 percent of the frame height
    while he said hello, and an empty floor in the bottom quarter under the app's buttons). The camera comes in along its
    own line toward Grix's head and stops END_DIST away, a metre above him, aimed so his head sits at END_HEAD_V: Grix
    about a fifth of the frame, the desk front in the bottom quarter. With seated guests it stops far enough out to keep
    every head in frame with half a metre either side."""
    import math
    half_w = 36 * 9 / 16 / 2 / lens
    others = [Vector(h) for h in others]
    if others and not classic() and os.environ.get("GOLDCANDLE_GROUP_CRANE", "1") != "0":
        # Dec 24 polish (the Dec 23 raid test: Grix and Mags each about a tenth of the frame, the lower third dark floor).
        # The camera came in toward Grix and backed off until Mags fitted, so the pair sat off to one side, small. It now
        # comes in toward the middle of the seated heads and stops where the outermost head has GROUP_MARGIN to the
        # frame's edge; GOLDCANDLE_GROUP_CRANE=0 goes back to the Dec 22 landing.
        pts = [Vector(host)] + others
        C = sum(pts, Vector()) / len(pts)
        flat = Vector((P0.x - C.x, P0.y - C.y, 0)).normalized(); right = Vector((flat.y, -flat.x, 0))
        side = max(abs((h - C).dot(right)) for h in pts) + GROUP_MARGIN
        dist = max(GROUP_MIN, side / half_w)
        P1 = C + flat * dist + Vector((0, 0, GROUP_UP))
        d = (C - P1).length; tilt = (GROUP_HEAD_V - .5) * 2 * math.atan(18 / lens)
        return P1, C + Vector((0, 0, math.tan(tilt) * d))
    flat = Vector((P0.x - host.x, P0.y - host.y, 0)).normalized()
    dist = END_DIST
    for h in others:
        side = abs((h - host).dot(Vector((flat.y, -flat.x, 0)))) + .5
        dist = max(dist, side / half_w)
    up = 1.0 + .3 * (dist - END_DIST)
    P1 = host + flat * dist + Vector((0, 0, up))
    d = (host - P1).length; tilt = (END_HEAD_V - .5) * 2 * math.atan(18 / lens)
    return P1, host + Vector((0, 0, math.tan(tilt) * d))


def crane(cam, f0, f1, push=.12, drop=.35, host=None, others=()):
    """ESTABLISH moves like a studio crane over its segment: in toward the desk and down, eased in and out (a real move in 3D,
    so the set's depth shows; show3d.py's 2D camera life still adds its drift on top). Keys only this camera's location
    and rotation. With host (Grix's head) the move lands on crane_end(); without it, the Dec 22 short push."""
    if classic() or cam is None or f1 <= f0 + 2: return None
    P0 = Vector(cam.location); fwd = cam.matrix_world.to_3x3() @ Vector((0, 0, -1))
    T0 = P0 + fwd * (cam.data.dof.focus_distance or 8.0)
    if host is not None:
        P1, T1 = crane_end(P0, Vector(host), [Vector(h) for h in others], cam.data.lens)
        import bpy
        secs = (f1 - f0) / (bpy.context.scene.render.fps or 30); far = CRANE_SPEED * secs
        if (P1 - P0).length > far:                  # start nearer on the same line, so the move keeps a jib's pace
            P0 = P1 + (P0 - P1).normalized() * far
    else:
        P1 = P0 + fwd * (push * (cam.data.dof.focus_distance or 8.0)) - Vector((0, 0, drop)); T1 = T0
    cam.animation_data_clear()
    for f, P, T in ((f0, P0, T0), (f1, P1, T1)):
        cam.location = P; cam.rotation_euler = (T - P).to_track_quat('-Z', 'Y').to_euler()
        cam.keyframe_insert('location', frame=f); cam.keyframe_insert('rotation_euler', frame=f)
    if host is not None:                       # focus rides the move, so Grix stays sharp as the camera comes in
        cam.data.dof.focus_distance = (Vector(host) - P0).length; cam.data.dof.keyframe_insert('focus_distance', frame=f0)
        cam.data.dof.focus_distance = (Vector(host) - P1).length; cam.data.dof.keyframe_insert('focus_distance', frame=f1)
        for fc in cam.data.animation_data.action.fcurves:
            for k in fc.keyframe_points: k.interpolation = 'BEZIER'; k.easing = 'AUTO'
    for fc in cam.animation_data.action.fcurves:
        for k in fc.keyframe_points: k.interpolation = 'BEZIER'; k.easing = 'AUTO'
    cam.location = P0; cam.rotation_euler = (T0 - P0).to_track_quat('-Z', 'Y').to_euler()
    return round((P1 - P0).length, 2)


# Dec 22 evening (Kevin: "make sure the camera angles and camera movement match professional news broadcasts"). A
# newsroom's robotic pedestals hold the anchor's read locked off and move only with a reason: the open, a new story,
# the headline number, the goodbye. Every move is slow (a push of a few percent over a second and a half or more) and
# eased; nothing snaps, nothing sways. So: the hook and the first shot of each new story push in slowly, and lean in
# a little more on the headline number; every other single, two-shot and room shot holds still.
SLOW_PUSH = 0.05         # the hook and a story's first shot creep in this share of their distance over the shot
PUNCH = 0.05             # and lean in this much more when the first number in the shot is said
PUNCH_SECONDS = 1.5      # over a second and a half: a slow, eased lean, not a snap zoom
MOVE_MIN = 2.5           # a shot shorter than this holds still (a move needs time to read as one)
TIGHT_FROM = 1.06        # the verdict's TIGHT settles in from a little further out
TIGHT_SECONDS = 1.2
GROUP_PUSH = 0.0         # two-shots and the room shot hold still (pedestals lock off on two-shots)
MIN_SHOT = 1.5           # no shot shorter than this: a cut that would leave one is dropped (the Dec 22 sign-off flashed 0.6 s)
CRANE_SPEED = 0.7        # the opening crane averages at most this many metres a second (a studio jib, not a drone)
PULL_BACK = 0.45         # the sign-off's close-up pulls back this much, the goodbye wide (less if that brings anyone else in)


def figure_at(b):
    """Show second when the beat's first number is said (a price, a percent), or None. Words: [start, end, word]."""
    for w in b.get("words") or []:
        if any(ch.isdigit() for ch in str(w[2])): return float(w[0])
    return None


def figure_in(beats, t0, t1):
    """The first number said inside a camera segment, early and late enough for a punch-in to start and finish there
    (a segment can hold two beats, and a beat can open on its number), or None."""
    for b in beats:
        if b["start"] + b["length"] <= t0 or b["start"] >= t1: continue
        for w in b.get("words") or []:
            t = float(w[0])
            if t0 + .4 <= t <= t1 - PUNCH_SECONDS - .1 and any(ch.isdigit() for ch in str(w[2])): return t
    return None


def move_keys(kind, t0, t1, fig=None, pull=PULL_BACK):
    """[(second, distance factor)] for one camera segment: 1 is where the camera was placed, below 1 is nearer.
    kind: single, tight, group or pullback (plain Python, so the unit tests can read the moves)."""
    if t1 <= t0 + .2: return []
    if kind == "tight":
        return [(t0, TIGHT_FROM), (min(t1, t0 + TIGHT_SECONDS), 1.0)]
    if kind == "group":
        return [(t0, 1.0), (t1, 1 - GROUP_PUSH)] if GROUP_PUSH else []
    if kind == "pullback":
        return [(t0, 1.0), (t1, 1 + pull)]
    if t1 - t0 < MOVE_MIN: return []
    keys = [(t0, 1.0)]
    slow = lambda t: 1 - SLOW_PUSH * (t - t0) / (t1 - t0)
    if fig is not None and t0 + .1 < fig - .15 and fig + PUNCH_SECONDS < t1:
        fa, fb = fig - .15, fig - .15 + PUNCH_SECONDS
        keys += [(fa, slow(fa)), (fb, slow(fb) - PUNCH), (t1, slow(t1) - PUNCH)]
    else:
        keys.append((t1, slow(t1)))
    return keys


def segment_kind(cam, role, last, opens_beat=True):
    """How a camera segment moves (None = it holds still). A single moves only when it is the hook or the first shot of a
    story; the sign-off's last close-up pulls back."""
    if cam.startswith("ESTABLISH") or cam.startswith("CAM_") or cam.startswith("OTS_"): return None
    if cam.startswith("TIGHT_"): return "tight"
    if cam.startswith(("TWO_", "STAGE_WIDE")): return "group"
    if cam.startswith(("CLOSE_", "THREEQ_")):
        if last and role == "sign": return "pullback"
        return "single" if opens_beat and role in ("hook", "story") else None
    return None


def tv_moves(cuts, beats, heads, fr, end_t, clear=None):
    """Real TV-news moves on the 3D cameras (Kevin, Dec 22: "camera zooms like real tv news broadcasts"): a slow push in
    on an anchor's close-up while they talk, a quick punch-in when the first number is said, the verdict's tight shot
    settling in, two-shots and the room shot drifting in, and the last close-up of the sign-off pulling back. Every move
    runs along the line from the camera to the subject's head, so the head stays where it was in frame (captions and the
    picture-in-picture positions from head_uv hold) and focus follows. Cameras are keyed per segment, so one camera used
    twice starts each segment from where it was placed. cuts: [(second, camera, speaker)]. clear(cam, P) says whether
    a pulled-back spot keeps everyone else out of frame. Returns {camera: [moves]} for the log."""
    import bpy
    if classic(): return {}
    done = {}
    for i, (t0, cam, spk) in enumerate(cuts):
        t1 = cuts[i + 1][0] if i + 1 < len(cuts) else end_t
        b = next((x for x in beats if x["start"] <= t0 + 1e-6 < x["start"] + x["length"]), None) or {}
        kind = segment_kind(cam, b.get("role"), i == len(cuts) - 1, abs(t0 - b.get("start", t0)) < .05)
        ob = bpy.data.objects.get(cam)
        if not kind or ob is None: continue
        who = cam.split("_", 1)[-1]
        P0 = Vector(ob.location); fwd = ob.matrix_world.to_3x3() @ Vector((0, 0, -1)); fd0 = ob.data.dof.focus_distance or 4.0
        H = Vector(heads[who]) if who in heads else P0 + fwd * fd0
        d0 = (H - P0).length; u = (H - P0) / d0
        pull = PULL_BACK
        if kind == "pullback" and clear is not None:
            while pull > .05 and not clear(cam, H - u * d0 * (1 + pull)): pull -= .05
        keys = move_keys(kind, t0, t1, figure_in(beats, t0, t1) if kind == "single" else None, pull)
        if not keys: continue
        for t, k in keys:
            ob.location = H - u * d0 * k; ob.keyframe_insert("location", frame=fr(t))
            ob.data.dof.focus_distance = max(.3, fd0 + (k - 1) * d0); ob.data.dof.keyframe_insert("focus_distance", frame=fr(t))
        ob.location = P0; ob.data.dof.focus_distance = fd0
        done.setdefault(cam, []).append("%s %.1f-%.1f s %s" % (kind, t0, t1, "/".join("%.2f" % k for _, k in keys)))
    for ob in [bpy.data.objects[c] for c in done]:
        for ad in (ob.animation_data, ob.data.animation_data):
            if ad and ad.action:
                for fc in ad.action.fcurves:
                    for kp in fc.keyframe_points:
                        kp.interpolation = "BEZIER"; kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
    return done


WALL_LEVEL = 0.30        # the screen wall's brightness on shots of seated anchors in front of it (1 = as built)
LIT_WALL_CAMS = ("ESTABLISH", "STAGE_WIDE", "OTS_", "CAM_")   # the wall is the picture here: full brightness


def wall_level(cam_name, standing=()):
    """How bright the screen wall plays on this camera (Dec 22 audit P8: seated anchors' heads sat on the busy, lit charts
    with nothing to separate them). A real studio runs its video wall down for close shots; here the wall drops to
    WALL_LEVEL on every single, three-quarter, tight and two-shot of a seated anchor, and stays full on the room shots,
    the over-the-shoulder and on the shots of an anchor standing at the wall (there the charts are the story)."""
    if classic() or cam_name.startswith(LIT_WALL_CAMS): return 1.0
    who = cam_name.split("_", 1)[-1]
    return 1.0 if who in standing else WALL_LEVEL


def wall_dimmer(scene, cuts, standing=(), wall_y=2.2, half_x=3.6, z_lo=1.3, z_hi=3.95):
    """Keys the screen wall's light per cut (wall_level). cuts: [(frame, camera name)]. Every glowing material on the wall's
    screens, tickers and chart text (objects whose middle is on the wall plane, below the header display), stepped at the
    cuts (constant keys), so no shot changes brightness while it is on air. A material the wall shares with something
    else (the desk monitors use the same screen glass) gets a wall-only copy first, so only the wall dims. Returns how
    many materials it keys."""
    import bpy
    if classic() or not cuts: return 0
    bpy.context.view_layer.update()
    def mid(o):
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]; return sum(bb, Vector()) / 8
    def glow(m):
        if not (m and m.use_nodes): return []
        out = []
        for n in m.node_tree.nodes:
            if n.type == 'EMISSION' and n.inputs['Strength'].default_value > 0: out.append(n.inputs['Strength'])
            elif n.type == 'BSDF_PRINCIPLED' and n.inputs['Emission Strength'].default_value > 0: out.append(n.inputs['Emission Strength'])
        return out
    wall = []
    for o in scene.objects:
        if o.type not in ('MESH', 'FONT', 'CURVE') or not o.material_slots: continue
        c = mid(o)
        if c.y > wall_y and abs(c.x) < half_x and z_lo < c.z < z_hi: wall.append(o)
    wall_set = set(wall); users = {}
    for o in scene.objects:
        for sl in getattr(o, 'material_slots', []):
            if sl.material: users.setdefault(sl.material.name, set()).add(o in wall_set)
    copies = {}
    for o in wall:
        for sl in o.material_slots:
            m = sl.material
            if not glow(m) or m.name.endswith(' (wall)'): continue
            if users.get(m.name) != {True}:
                if m.name not in copies:
                    copies[m.name] = m.copy(); copies[m.name].name = m.name + ' (wall)'
                sl.link = 'OBJECT'; sl.material = copies[m.name]
            else:
                copies.setdefault(m.name, m)
    mats = list({id(m): m for m in copies.values()}.values())
    socks = [s for m in mats for s in glow(m)]
    base = [s.default_value for s in socks]
    for f, cam in cuts:
        k = wall_level(cam, standing)
        for s, b in zip(socks, base):
            s.default_value = b * k; s.keyframe_insert('default_value', frame=f)
    for m in mats:
        ad = m.node_tree.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for kp in fc.keyframe_points: kp.interpolation = 'CONSTANT'
    for s, b in zip(socks, base): s.default_value = b
    # Dec 26 (Kevin's polish pick): dimmed, the wall's big words and bars still read behind a seated anchor's head
    # ("-3.0%", "861 sold", a flat green bar). On those shots they leave the frame; the soft chart lines stay.
    # Dec 27: the same on the close shots of the anchor standing at the wall (wall_quiet): there the camera cropped the bars
    # to one flat slab behind his arm and the words to "ARKET NOW". His wall stays at full light, the graphics carry the numbers.
    quiet = [o for o in wall if quiet_on_close(o)]
    for o in quiet:
        for f, cam in cuts:
            o.hide_render = wall_quiet(cam, standing); o.keyframe_insert('hide_render', frame=f)
        ad = o.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for kp in fc.keyframe_points: kp.interpolation = 'CONSTANT'
    scene["gc_wall_quiet"] = len(quiet)
    return len(mats)


SINGLES = ("CLOSE_", "THREEQ_", "TIGHT_")
QUIET_SHAPES = ("Bar", "Bar top")   # the chart builder's bar shapes (newsroom_trading_floor.bars)


def wall_quiet(cam_name, standing=()):
    """Whether the wall's words and bars leave the frame on this camera: on every shot with the wall dimmed, and on every
    single of the anchor standing at it, where they only show in cropped pieces."""
    if classic(): return False
    return wall_level(cam_name, standing) < 1.0 or cam_name.startswith(SINGLES)


def quiet_on_close(o):
    """Whether a wall object leaves the frame on a dimmed (close) shot: every word and number, and the bars."""
    return o.type == 'FONT' or o.name.split('.')[0] in QUIET_SHAPES


def pair(aim, name, h1, h2, centre, lens=40, fill=.72, down=.35, up=.25):
    """TWO_<id> for seated anchors (Dec 22 roadmap item 47): the old pair camera looked straight down the room from in front
    of the two, so the third anchor's shoulder and the wall anchor crowded the frame. Both anchors sit on the curved desk
    facing its centre, so the camera now stands on the line from the pair's middle to that centre: both faces three-quarter
    on, the other side of the desk out of frame, the two filling about 72 percent of the width on a 40 mm lens."""
    mid = (h1 + h2) / 2; to = Vector((centre.x - mid.x, centre.y - mid.y, 0)).normalized()
    span = max(.9, (h1 - h2).length); half_w = 36 * 9 / 16 / 2 / lens; d = span / fill / 2 / half_w
    # f/2.2 (was 4.0): the two sharp, the charts behind them soft (Dec 22 audit P8, with wall_level)
    return aim(name, mid + to * d + Vector((0, 0, up)), mid - Vector((0, 0, down)), lens, 2.2)


WALL_AIM = 0.26          # how far under the wall anchor's head his own shots look, in metres


def wall_singles(aim, gid, h):
    """CLOSE_ and THREEQ_ for an anchor standing at the screen wall (Zip), Dec 22 roadmap item 46. The old close-up stood
    about 5 m out, so its line to the wall ran through the seated anchors: show_stage.py's check moved it 1.1 m (and the
    three-quarter 1.4 m) in every team show and still found someone's ear in frame. Both now stand inside the desk line,
    between the seated anchors and the wall, on short lenses: nothing between the camera and the wall anchor, the charts
    behind. CLOSE is nearly frontal from screen left (he turns 24 degrees toward the lead chart there), THREEQ from right.
    Both look WALL_AIM under his head (Dec 27; it was .50, which put his forehead under the captions)."""
    aim(f'CLOSE_{gid}', h + Vector((-0.70, -1.70, 0.10)), h + Vector((-0.20, 0, -WALL_AIM)), 28, 3.5)
    aim(f'THREEQ_{gid}', h + Vector((0.85, -1.35, 0.10)), h + Vector((-0.20, 0, -WALL_AIM)), 30, 3.2)


def off_camera(cam_name, gid, standing=()):
    """Whether anchor `gid` leaves the picture on this camera: on a single of the anchor standing at the wall, everyone else.
    Those cameras stand between the seated anchors and the wall (wall_singles), as near as 11 cm to Grix's ear when he turns
    to listen: on Dec 27 it swung through Zip's price-alert shot as a blurred yellow streak over his mouth."""
    if classic() or not cam_name.startswith(SINGLES): return False
    who = cam_name.split("_", 1)[-1]
    return who in standing and gid != who


def clear_singles(scene, cuts, standing, rigs):
    """Keys off_camera() at every cut (constant keys) on all that hangs on each anchor's rig, except his lights. Only the camera stops seeing
    him: his shadow and the light he bounces stay, so the shot is lit as before. cuts: [(frame, camera name)], rigs: {anchor:
    rig object}. Runs last, when every brow, button and earring is in place. Returns {anchor: objects keyed}."""
    done = {}
    for gid, rig in rigs.items():
        marks = [(f, off_camera(cam, gid, standing)) for f, cam in cuts]
        if not any(off for _, off in marks): continue
        for o in scene.objects:
            if o.type not in ('MESH', 'CURVE', 'FONT') or not hangs_on(o, rig): continue
            for f, off in marks:
                o.visible_camera = not off; o.keyframe_insert('visible_camera', frame=f)
            for fc in o.animation_data.action.fcurves:
                if fc.data_path == 'visible_camera':
                    for kp in fc.keyframe_points: kp.interpolation = 'CONSTANT'
            done[gid] = done.get(gid, 0) + 1
    return done


def hangs_on(o, rig):
    """Whether an object belongs to a rig: its child at any depth, or bent by it (an armature modifier or constraint)."""
    p = o
    while p is not None:
        if p == rig: return True
        p = p.parent
    return (any(m.type == 'ARMATURE' and m.object == rig for m in getattr(o, 'modifiers', ()))
            or any(getattr(c, 'target', None) == rig for c in getattr(o, 'constraints', ())))


def tidy_cuts(plan, min_shot=None):
    """[(second, camera, speaker)] sorted, with repeats merged and no shot shorter than MIN_SHOT: a cut that comes too
    soon after the one before replaces it (the later camera is the one the beat asked for)."""
    min_shot = MIN_SHOT if min_shot is None else min_shot
    out = []
    for t, c, s in sorted(plan, key=lambda x: x[0]):
        if out and out[-1][1] == c: continue
        if not classic() and out and t - out[-1][0] < min_shot and len(out) > 1:
            out.pop()
            if out and out[-1][1] == c: continue
        out.append((t, c, s))
    return out


def cut(b, heads, standing):
    """The camera for a beat when the grammar says something other than the usual (None = show_stage.py's own rule)."""
    if classic(): return None
    role, spk = b.get('role'), b.get('speaker')
    want = CUTS.get(role)
    if want == "ESTABLISH": return "ESTABLISH"
    if want and spk in heads and b.get('shot') == 'single': return want.format(speaker=spk)
    if role in WALL_ROLES and b.get('shot') == 'two':
        other = spk if spk != 'grix' else b.get('partner')
        if other in standing and 'grix' in heads: return f'OTS_{other}'
    return None


def must_see(cam, subjects):
    """Faces a cut must keep in frame (show_stage.py stops a show that loses one): an over-the-shoulder only promises the
    far face; the host's head is a soft shape in the corner."""
    if cam.startswith('OTS_'): return {cam[4:]}
    return subjects
