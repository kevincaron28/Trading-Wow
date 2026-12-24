"""Pure arm and hand rules shared by grix_motion, hand_polish and stand_wall (media/ROADMAP.md items 11 and 30).

No bpy here, so the rules are tested in plain Python (test_team_hands.py).

* Who gets the polished hands (hand_polish.py): Grix always; Mags and Fenwick at the desk too since Dec 21 (item 11).
  An anchor standing at the screen wall (Zip, stand_wall.py) gets his standing gestures instead, which replace the
  seated ones after perform_grix.py, so solving the seated library for him would only cost time.
  GC_TEAM_HANDS=legacy brings back the team's older seated gestures (a switch for comparing stills).
* Elbows stay below the shoulder (PR 224 for the standing poses, Dec 21 for the seated ones too): above it, MPFB's
  skinning folds the sleeve and upper arm like a rubber tube. Rise = (elbow height - shoulder height) / upper arm length.
"""
import math

ELBOW_MAX = -0.12          # about 7 degrees below level (same limit as stand_wall.py)
WRIST_MAX_DEG = 60.0       # most the hand may bend away from the forearm (Kevin, Dec 22: "weird arm or hand bending")
FINGER_LIFT_MIN = -0.06    # most a finger may bend up (backward) at rest, in curl units (Dec 22: fingers bending upwards)
TAP_CURL = (-.10, -.06)    # the idle finger tap: index and middle lift a touch from the knuckle (was -.25/-.18)
LAG_R, LAG_FINGERS = 2, 2  # frames: the right hand a beat behind the left, fingers behind their hand
ELBOW_OFF_MAX = 12.0       # most the forearm may fold out of the elbow's hinge plane, in degrees (Dec 24: the coin
                           # flip folded 32-37 degrees sideways; a real elbow folds about one axis only)
ELBOW_FLEX_MAX = 150.0     # most an elbow folds


def hinge_on(env=None):
    """Gesture poses fold the elbow as a hinge (grix_motion.Hands._hinge). GOLDCANDLE_ELBOW_HINGE=0 brings back the
    old shortest-swing solve, for comparing stills."""
    import os
    env = os.environ if env is None else env
    return str(env.get("GOLDCANDLE_ELBOW_HINGE", "1")).strip().lower() not in ("0", "off", "false", "no")


def elbow_bend(shoulder, elbow, wrist, hinge):
    """(fold in degrees, degrees out of the hinge plane, backward) for one arm. hinge is the forearm's hinge axis (its
    bone X axis) in the same space. Backward means the forearm folds the other way round the hinge (a reversed
    elbow); out of plane means it swings sideways at the elbow."""
    def sub(a, b): return [x - y for x, y in zip(a, b)]
    def dot(a, b): return sum(x * y for x, y in zip(a, b))
    def cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
    def norm(a):
        n = math.sqrt(dot(a, a)); return [x / n for x in a] if n > 1e-12 else [0.0, 0.0, 0.0]
    u, f, h = norm(sub(elbow, shoulder)), norm(sub(wrist, elbow)), norm(hinge)
    fold = math.degrees(math.acos(max(-1.0, min(1.0, dot(u, f)))))
    c = cross(u, f); cn = math.sqrt(dot(c, c))
    if cn < math.sin(math.radians(5)):      # nearly straight: no plane to be out of
        return fold, 0.0, False
    c = [x / cn for x in c]
    along = dot(c, h)
    off = math.degrees(math.acos(max(-1.0, min(1.0, abs(along)))))
    return fold, off, along < 0


def elbow_ok(fold, off, backward, off_max=ELBOW_OFF_MAX, fold_max=ELBOW_FLEX_MAX):
    return (not backward) and off <= off_max and fold <= fold_max


def polished_hands(anchor_id, standing_at_wall=False, switch=""):
    """True when this anchor's seated gestures come from hand_polish (Grix's polished library)."""
    if not anchor_id or anchor_id == "grix":
        return True
    if standing_at_wall:
        return False
    return (switch or "").strip().lower() != "legacy"


def elbow_rise(shoulder, elbow):
    """(elbow z - shoulder z) / upper arm length; negative is below the shoulder."""
    d = [e - s for s, e in zip(shoulder, elbow)]
    n = math.sqrt(sum(v * v for v in d))
    return d[2] / n if n > 1e-9 else -1.0


def elbows_ok(rises, limit=ELBOW_MAX):
    return max(rises.values(), default=-1.0) <= limit


def lower_elbow(pole, target, rise, reach, limit=ELBOW_MAX):
    """One nudge for a pose whose elbow is too high: the pole (where the elbow points) turns down and in, and the hand
    target drops a little, in proportion to how far over the limit the elbow is. Returns (pole, target) as tuples."""
    over = max(0.0, rise - limit)
    px, py, pz = pole
    pole = (px * .75, py * .9, pz - .45 - over)
    tx, ty, tz = target
    target = (tx, ty, tz - (.02 + .25 * over) * reach)
    return pole, target


def lag(bone):
    """Frames a key of this bone comes after the pose's own frame."""
    right = bone.endswith(".R")
    finger = bone.startswith(("finger", "metacarpal"))
    return (LAG_R if right else 0) + (LAG_FINGERS if finger else 0)


def limit_bend(along, normal, fore, max_deg=WRIST_MAX_DEG):
    """Turn a wanted hand direction (along fingers, palm normal) toward the forearm until it bends at most max_deg
    from it. Returns (along, normal, degrees removed). A hand folded 90 degrees back at the wrist (open palms, shrugs)
    reads as broken; a real wrist bends about 60 to 70 degrees at most."""
    def unit(v):
        n = math.sqrt(sum(c * c for c in v)); return tuple(c / n for c in v) if n > 1e-9 else tuple(v)
    def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    def dot(a, b): return sum(x * y for x, y in zip(a, b))
    def rot(v, k, t):  # Rodrigues: v turned by t about unit axis k
        c, s_ = math.cos(t), math.sin(t); kv = cross(k, v); kd = dot(k, v)
        return tuple(v[i] * c + kv[i] * s_ + k[i] * kd * (1 - c) for i in range(3))
    a, f = unit(along), unit(fore)
    ang = math.degrees(math.acos(max(-1.0, min(1.0, dot(a, f)))))
    if ang <= max_deg: return tuple(along), tuple(normal), 0.0
    k = cross(f, a)
    if math.sqrt(dot(k, k)) < 1e-9: return tuple(along), tuple(normal), 0.0
    k = unit(k); t = -math.radians(ang - max_deg)
    return rot(a, k, t), rot(tuple(normal), k, t), ang - max_deg
