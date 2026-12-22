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
LAG_R, LAG_FINGERS = 2, 2  # frames: the right hand a beat behind the left, fingers behind their hand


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
