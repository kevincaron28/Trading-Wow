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
    return aim('ESTABLISH', Vector((-2.3, ay - 8.1, top + 3.3)), Vector((0.0, ay + 1.0, top + 1.5)), 24, 11.0)


def tight(aim, gid, h, cams_now=None, lens=75):
    """TIGHT_<gid>: along the close-up's own line (so a cut from CLOSE to TIGHT is a clean push, no jump in direction),
    nearer, longer lens, the face a little higher in frame."""
    if cams_now is not None:
        d = (Vector(cams_now.location) - h); d.z = max(d.z, .02)
    else:
        d = Vector((0, -3.4, .05))
    P = h + d.normalized() * 2.85
    return aim(f'TIGHT_{gid}', P, h - Vector((0, 0, .16)), lens, 2.0)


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
