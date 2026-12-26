"""Polished hands for the news team and elbows below the shoulder (media/ROADMAP.md items 11 and 30).
Run: python3 studio3d/test_team_hands.py"""
import ast, math, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import arm_checks as AC  # noqa: E402


def test_who_gets_polished_hands():
    assert AC.polished_hands(None) and AC.polished_hands("") and AC.polished_hands("grix")
    assert AC.polished_hands("mags") and AC.polished_hands("fenwick")
    assert not AC.polished_hands("zip", standing_at_wall=True)          # standing gestures replace them
    assert not AC.polished_hands("mags", switch="legacy") and not AC.polished_hands("fenwick", switch=" Legacy ")
    assert AC.polished_hands("grix", switch="legacy")                    # the switch is for the team only


def test_elbow_rise():
    assert abs(AC.elbow_rise((0, 0, 1), (0, 0, 0)) + 1) < 1e-9          # hanging straight down
    assert abs(AC.elbow_rise((0, 0, 1), (1, 0, 1))) < 1e-9               # level
    assert AC.elbow_rise((0, 0, 1), (.5, 0, 1.2)) > AC.ELBOW_MAX
    assert AC.elbows_ok({"L": -.4, "R": -.2}) and not AC.elbows_ok({"L": -.4, "R": .05}) and AC.elbows_ok({})


def _solve(S, T, pole, lu=.3, lf=.3):
    """The same two-bone solve as grix_motion.Hands.solve_arm: the elbow for a hand target and a pole."""
    D = [t - s for s, t in zip(S, T)]; L = math.sqrt(sum(v * v for v in D)); d = max(abs(lu - lf) + 1e-3, min(lu + lf - 1e-3, L))
    Dn = [v / L for v in D]; ca = max(-1, min(1, (lu * lu + d * d - lf * lf) / (2 * lu * d)))
    k = sum(p * n for p, n in zip(pole, Dn)); P = [p - n * k for p, n in zip(pole, Dn)]; Pl = math.sqrt(sum(v * v for v in P))
    P = [v / Pl for v in P] if Pl > 1e-6 else [0, 0, -1]
    sa = math.sqrt(1 - ca * ca)
    return tuple(s + lu * (ca * n + sa * p) for s, n, p in zip(S, Dn, P))


def test_lower_elbow_brings_a_raised_elbow_down():
    # A seated "point" with the hand at chin height and the elbow pushed out and up: a few nudges put it under the limit.
    S = (.18, 0., 1.0); T = (.30, -.30, 1.12); pole = (1.0, .2, .6); reach = .6
    tries = 0; rise = AC.elbow_rise(S, _solve(S, T, pole))
    assert rise > AC.ELBOW_MAX
    while rise > AC.ELBOW_MAX and tries < 8:
        pole, T = AC.lower_elbow(pole, T, rise, reach); rise = AC.elbow_rise(S, _solve(S, T, pole)); tries += 1
    assert rise <= AC.ELBOW_MAX, (rise, tries)
    assert tries <= 4, tries
    assert T[2] > 1.0, T     # the hand still comes up, not dropped to the desk


def test_lag():
    assert AC.lag("wrist.L") == 0 and AC.lag("wrist.R") == AC.LAG_R
    assert AC.lag("finger2-1.L") == AC.LAG_FINGERS and AC.lag("finger2-1.R") == AC.LAG_R + AC.LAG_FINGERS
    assert AC.lag("metacarpal1.R") == AC.LAG_R + AC.LAG_FINGERS


def test_wall_gestures_keep_their_sign_memory():
    # PR 224 reused `last` for both the per-bone sign memory (a dict) and the time of the last gesture (a number), so the
    # second key of every show with Zip raised "argument of type 'int' is not iterable". It must stay a dict.
    tree = ast.parse((HERE / "stand_wall.py").read_text())
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "gestures")
    for node in ast.walk(fn):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                for name in ([t] if isinstance(t, ast.Name) else [e for e in getattr(t, "elts", []) if isinstance(e, ast.Name)]):
                    if name.id == "last":
                        assert isinstance(node.value, ast.Dict), ast.unparse(node)


def test_grix_motion_uses_the_shared_rule():
    src = (HERE / "grix_motion.py").read_text()
    assert "arm_checks.polished_hands(" in src and "polished = not scene.get('anchor_id')" not in src
    assert "HP.safe_overshoot(" in (HERE / "grix_motion.py").read_text()


def test_wrist_bend_is_limited():
    import arm_checks as AC, math
    fore = (0, -1, 0)
    a, n, cut = AC.limit_bend((0, 0, 1), (0, 1, 0), fore)          # hand folded 90 degrees up from the forearm
    ang = math.degrees(math.acos(sum(x * y for x, y in zip(a, fore))))
    assert abs(ang - AC.WRIST_MAX_DEG) < 1e-6 and abs(cut - (90 - AC.WRIST_MAX_DEG)) < 1e-6
    assert abs(sum(x * y for x, y in zip(a, n))) < 1e-9            # palm normal turned with the hand
    a2, n2, cut2 = AC.limit_bend((0, -1, .3), (0, 0, 1), fore)     # a gentle bend is left alone
    assert cut2 == 0 and a2 == (0, -1, .3)


def test_fingers_never_bend_far_up():
    import arm_checks as AC
    assert -0.10 <= AC.FINGER_LIFT_MIN < 0
    assert all(-0.12 <= c < 0 for c in AC.TAP_CURL)


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
