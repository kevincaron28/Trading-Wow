"""Guests' resting hands on the curved desk (stage_hands.py, roadmap A5). No Blender needed:
python -m unittest discover -s studio3d -p "test_stage_hands.py" """
import math, os, pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import stage_hands as SH

HERE = pathlib.Path(__file__).resolve().parent


def axis_angle(axis, angle):
    n = math.sqrt(sum(a * a for a in axis)); h = angle / 2
    return (math.cos(h),) + tuple(a / n * math.sin(h) for a in axis)


class DeskTop(unittest.TestCase):
    PROFILE = [(3.80, 1.225), (3.90, 1.225), (3.95, 1.215), (4.00, 1.155)]   # flat, then the rounded back edge

    def test_flat_and_bevel(self):
        self.assertAlmostEqual(SH.top_at(self.PROFILE, 3.85), 1.225)
        self.assertAlmostEqual(SH.top_at(self.PROFILE, 3.925), 1.220)
        self.assertLess(SH.top_at(self.PROFILE, 3.99), 1.19)

    def test_off_the_desk(self):
        self.assertIsNone(SH.top_at(self.PROFILE, 4.05))
        self.assertIsNone(SH.top_at(self.PROFILE, 3.5))
        self.assertIsNone(SH.top_at([], 3.9))

    def test_missed_ray(self):
        self.assertAlmostEqual(SH.top_at([(3.8, 1.2), (3.9, None)], 3.85), 1.2)


class Weights(unittest.TestCase):
    def test_rest_gets_all_gesture_none(self):
        self.assertEqual(SH.rest_weight(0.0), 1.0)
        self.assertEqual(SH.rest_weight(SH.NEAR), 1.0)
        self.assertEqual(SH.rest_weight(math.radians(45)), 0.0)

    def test_smooth_between(self):
        ws = [SH.rest_weight(math.radians(a)) for a in range(2, 21)]
        self.assertTrue(all(a >= b for a, b in zip(ws, ws[1:])))
        self.assertTrue(0.4 < SH.rest_weight((SH.NEAR + SH.FAR) / 2) < 0.6)


class Quaternions(unittest.TestCase):
    def close(self, q, p, tol=1e-6):
        self.assertLess(SH.quat_angle(q, p), tol + 1e-7)

    def test_angle_ignores_sign(self):
        q = axis_angle((0, 0, 1), .5)
        self.assertAlmostEqual(SH.quat_angle(q, tuple(-v for v in q)), 0.0, places=6)
        self.assertAlmostEqual(SH.quat_angle(q, (1, 0, 0, 0)), .5, places=6)

    def test_power(self):
        q = axis_angle((1, 2, 3), .8)
        self.close(SH.quat_pow(q, .5), axis_angle((1, 2, 3), .4))
        self.close(SH.quat_pow(q, 0), (1, 0, 0, 0))
        self.close(SH.quat_pow(tuple(-v for v in q), 1), q)

    def test_rest_key_lands_on_new_rest(self):
        old, new = axis_angle((0, 1, 0), .3), axis_angle((1, 0, .2), -.4)
        self.close(SH.carry(old, old, new, 1.0), new)
        self.close(SH.carry(tuple(-v for v in old), old, new, 1.0), new)       # a key stored with the other sign

    def test_gesture_key_untouched(self):
        old, new, g = axis_angle((0, 1, 0), .3), axis_angle((1, 0, 0), -.4), axis_angle((0, 0, 1), 1.2)
        self.assertEqual(SH.carry(g, old, new, 0.0), g)

    def test_tap_keeps_its_curl(self):
        # a finger tap is the rest with a little extra curl: on the new rest it keeps that same extra curl
        old, new, curl = axis_angle((1, 0, 0), .2), axis_angle((1, 0, 0), .5), axis_angle((1, 0, 0), -.15)
        tap = SH.quat_mul(old, curl)
        self.close(SH.carry(tap, old, new, 1.0), SH.quat_mul(new, curl))

    def test_sign_kept(self):
        old, new = axis_angle((0, 0, 1), .1), axis_angle((0, 0, 1), .3)
        q = tuple(-v for v in old)
        out = SH.carry(q, old, new, 1.0)
        self.assertGreater(sum(a * b for a, b in zip(out, q)), 0)


class Reach(unittest.TestCase):
    def test_moves_in_toward_the_centre(self):
        # Fenwick, Dec 22: heel at r 4.01, back edge 4.00; shoulder 30 cm behind and 30 cm over the wrist
        centre = (0.0, -4.29); wrist = (0.0, -0.28, 1.35); shoulder = (0.0, 0.02, 1.65)
        d = SH.reach_in(wrist, shoulder, centre, 4.01, 3.93, arm_len=.634)
        self.assertAlmostEqual(d, .08, places=3)

    def test_never_straightens_the_arm(self):
        centre = (0.0, -4.29); wrist = (0.0, -0.28, 1.35); shoulder = (0.0, 0.02, 1.65)
        d = SH.reach_in(wrist, shoulder, centre, 4.01, 3.5, arm_len=.5)
        p = (wrist[0], wrist[1] - d, wrist[2])
        self.assertLessEqual(math.dist(p, shoulder), SH.REACH * .5 + 1e-6)
        self.assertGreater(d, 0)

    def test_already_over_the_desk(self):
        self.assertEqual(SH.reach_in((0, -.5, 1.3), (0, 0, 1.6), (0, -4.29), 3.8, 3.93, .6), 0.0)


class Stretches(unittest.TestCase):
    def test_runs(self):
        self.assertEqual(SH.runs([1, 1, 0, 0, 1, 0, 1, 1, 1]), [(0, 1), (4, 4), (6, 8)])
        self.assertEqual(SH.runs([]), [])
        self.assertEqual(SH.runs([0, 0]), [])

    def test_plant_frames_keep_both_ends(self):
        self.assertEqual(SH.plant_frames(10, 17), [10, 13, 16, 17])
        self.assertEqual(SH.plant_frames(5, 5), [5])
        self.assertEqual(SH.plant_frames(1, 7), [1, 4, 7])

    def test_lift(self):
        self.assertEqual(SH.lift_needed([(1, .01), (7, .02)]), 0.0)
        self.assertAlmostEqual(SH.lift_needed([(1, .003), (7, -.012)]), .015)
        self.assertEqual(SH.lift_needed([(1, -.5)]), SH.LIFT_CAP)
        self.assertEqual(SH.lift_needed([]), 0.0)

    def test_stats(self):
        self.assertEqual(SH.stats([(1, .03), (2, .01), (3, .02)]), dict(frames=3, median=.02, lowest=.01, highest=.03))
        self.assertIsNone(SH.stats([]))


class Wiring(unittest.TestCase):
    def test_off_switch(self):
        os.environ["GOLDCANDLE_GUEST_HANDS"] = "0"
        try: self.assertFalse(SH.on())
        finally: del os.environ["GOLDCANDLE_GUEST_HANDS"]
        self.assertTrue(SH.on())

    def test_stage_runs_it_after_the_emotes_and_leaves_grix(self):
        src = (HERE / "show_stage.py").read_text()
        self.assertIn("stage_hands.apply(", src)
        self.assertLess(src.index("show_emotes.apply_stage("), src.index("stage_hands.apply("))
        self.assertLess(src.index("stage_hands.apply("), src.index("def in_frame("))   # before the checks
        import inspect
        self.assertIn("grix", inspect.signature(SH.apply).parameters["skip"].default)


if __name__ == "__main__":
    unittest.main()
