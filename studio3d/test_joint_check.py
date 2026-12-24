"""Natural joint limits for the anchors' arms (Kevin, Dec 24: "the coin flip animation has grix arms bend in the wrong
way, make sure animations dont revers hand or arm bends in un natural ways"). Run: python3 studio3d/test_joint_check.py"""
import pathlib, sys, unittest
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import arm_checks as AC
import joint_check as J


class Elbow(unittest.TestCase):
    S, E = (0, 0, 0), (0, 0, -1)            # upper arm hanging down, hinge axis +x

    def test_a_normal_fold(self):
        fold, off, back = AC.elbow_bend(self.S, self.E, (0, 1, -1), (1, 0, 0))
        self.assertAlmostEqual(fold, 90.0, places=3); self.assertAlmostEqual(off, 0.0, places=3); self.assertFalse(back)
        self.assertTrue(AC.elbow_ok(fold, off, back))

    def test_backward_elbow_fails(self):
        fold, off, back = AC.elbow_bend(self.S, self.E, (0, -1, -1), (1, 0, 0))
        self.assertTrue(back); self.assertFalse(AC.elbow_ok(fold, off, back))

    def test_sideways_fold_fails(self):
        # the Dec 24 coin flip: the forearm folded about 35 degrees out of the elbow's hinge plane
        import math
        t = math.radians(35)
        fold, off, back = AC.elbow_bend(self.S, self.E, (math.sin(t), math.cos(t), -1), (1, 0, 0))
        self.assertAlmostEqual(off, 35.0, places=1); self.assertFalse(back)
        self.assertFalse(AC.elbow_ok(fold, off, back))
        fold, off, back = AC.elbow_bend(self.S, self.E, (math.sin(.1), math.cos(.1), -1), (1, 0, 0))
        self.assertTrue(AC.elbow_ok(fold, off, back))

    def test_straight_arm_has_no_plane(self):
        self.assertEqual(AC.elbow_bend(self.S, self.E, (0, .01, -2), (1, 0, 0))[1:], (0.0, False))

    def test_switch(self):
        self.assertTrue(AC.hinge_on({})); self.assertFalse(AC.hinge_on({"GOLDCANDLE_ELBOW_HINGE": "0"}))


class Fingers(unittest.TestCase):
    def test_sign(self):
        palm = (0, 0, -1)                    # palm faces down, fingers along -y
        self.assertGreater(J.finger_bend((0, -1, 0), (0, -.7, -.7), palm), 40)    # curls toward the palm
        self.assertLess(J.finger_bend((0, -1, 0), (0, -.7, .7), palm), -40)       # bends back
        self.assertAlmostEqual(J.finger_bend((0, -1, 0), (0, -1, 0), palm), 0.0)


class Judge(unittest.TestCase):
    def s(self, **k):
        d = dict(frame=1, side="R", fold=90.0, off=2.0, backward=False, wrist=40.0, finger=-5.0); d.update(k); return d

    def test_clean_frames_pass(self):
        r = J.judge([self.s(), self.s(frame=3, side="L")])
        self.assertTrue(r["ok"]); self.assertEqual(r["checked"], 2)

    def test_each_limit_is_caught(self):
        for bad in (dict(backward=True), dict(off=AC.ELBOW_OFF_MAX + 1), dict(fold=AC.ELBOW_FLEX_MAX + 1),
                    dict(wrist=AC.WRIST_MAX_DEG + J.WRIST_SLACK + 1), dict(finger=-J.FINGER_BACK_MAX - 1)):
            r = J.judge([self.s(), self.s(frame=5, **bad)])
            self.assertFalse(r["ok"], bad); self.assertEqual(r["bad"][0][0], 5)

    def test_strict_switch(self):
        self.assertFalse(J.strict({})); self.assertTrue(J.strict({"GOLDCANDLE_JOINT_STRICT": "1"}))


class Wiring(unittest.TestCase):
    def test_every_gesture_solve_folds_as_a_hinge(self):
        src = (HERE / "grix_motion.py").read_text()
        self.assertIn('self.solve_arm(s, h["target"], h["pole"], hinge=AC.hinge_on())', src)
        self.assertIn("def _hinge(self, s, S, E, T):", src)

    def test_the_show_runs_the_check_after_all_arm_keys(self):
        src = (HERE / "show_stage.py").read_text()
        for before in ("show_emotes.apply_stage(", "stage_hands.apply("):
            self.assertLess(src.index(before), src.index("joint_check.sweep("))
        self.assertLess(src.index("joint_check.sweep("), src.index("# Camera plan from the show"))


if __name__ == "__main__":
    unittest.main()
