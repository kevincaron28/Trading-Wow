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
        along, palm = (0, -1, 0), (0, 0, -1)            # fingers forward, palm faces down
        k = (1, 0, 0)                                   # along x palm
        self.assertGreater(J.finger_bend(along, (0, -.7, -.7), k), 40)    # curls toward the palm
        self.assertLess(J.finger_bend(along, (0, -.7, .7), k), -40)       # bends back
        self.assertAlmostEqual(J.finger_bend(along, along, k), 0.0)

    def test_a_curled_finger_still_measures_right(self):
        # Dec 24: measured about the palm normal, a knuckle bent 80 degrees made the next joint read as bent back
        k = (1, 0, 0)
        prev = (0, -.17, -.98)                          # first bone pointing almost straight into the palm
        self.assertGreater(J.finger_bend(prev, (0, .5, -.87), k), 30)     # the middle joint keeps curling: positive


class Turn(unittest.TestCase):
    # right arm: upper arm hanging, forearm forward (-y); the body's middle is +x
    U, F, MED = (0, 0, -1), (0, -1, 0), (1, 0, 0)

    def test_forearm_turn_directions(self):
        self.assertAlmostEqual(AC.forearm_turn(self.U, self.F, (1, 0, 0), self.MED), 0.0)     # palm in, thumb up
        self.assertAlmostEqual(AC.forearm_turn(self.U, self.F, (0, 0, 1), self.MED), 90.0)    # palm up
        self.assertAlmostEqual(AC.forearm_turn(self.U, self.F, (0, 0, -1), self.MED), -90.0)  # palm down
        self.assertAlmostEqual(abs(AC.forearm_turn(self.U, self.F, (-1, 0, 0), self.MED)), 180.0)   # palm out: impossible
        self.assertIsNone(AC.forearm_turn(self.U, (0, 0, -1), (1, 0, 0), self.MED))          # straight elbow

    def test_left_arm_mirrors(self):
        self.assertAlmostEqual(AC.forearm_turn(self.U, self.F, (-1, 0, 0), (-1, 0, 0)), 0.0)
        self.assertAlmostEqual(AC.forearm_turn(self.U, self.F, (0, 0, 1), (-1, 0, 0)), 90.0)

    def test_limit_turns_the_palm_back(self):
        for palm, want in (((-1, 0, .1), AC.SUPINATION_MAX), ((-1, 0, -.1), -AC.PRONATION_MAX)):
            a, n, turned, _ = AC.limit_hand(self.U, self.F, (0, -1, 0), palm, self.MED)
            self.assertAlmostEqual(AC.forearm_turn(self.U, self.F, n, self.MED), want, places=3)
        a, n, turned, tilted = AC.limit_hand(self.U, self.F, (0, -1, 0), (.3, 0, 1), self.MED)
        self.assertEqual((turned, tilted), (0.0, 0.0))

    def test_wrist_tip_limit_both_hands(self):
        for hand in (1.0, -1.0):
            for along in ((-.7, -.7, 0), (.7, -.7, 0)):
                a, n, _, _ = AC.limit_hand(self.U, self.F, along, (0, 0, -1), self.MED, hand)
                u = AC.wrist_angles(self.F, a, n, hand)[1]
                self.assertTrue(-AC.RADIAL_MAX - .1 <= u <= AC.ULNAR_MAX + .1, (hand, along, u))


class Judge(unittest.TestCase):
    def s(self, **k):
        d = dict(frame=1, side="R", fold=90.0, off=2.0, backward=False, wrist=40.0, finger=-5.0); d.update(k); return d

    def test_clean_frames_pass(self):
        r = J.judge([self.s(), self.s(frame=3, side="L")])
        self.assertTrue(r["ok"]); self.assertEqual(r["checked"], 2)

    def test_each_limit_is_caught(self):
        for bad in (dict(backward=True), dict(off=AC.ELBOW_OFF_MAX + 1), dict(fold=AC.ELBOW_FLEX_MAX + 1),
                    dict(wrist=AC.WRIST_MAX_DEG + J.WRIST_SLACK + 1), dict(finger=-J.FINGER_BACK_MAX - 1),
                    dict(turn=-173.0), dict(turn=AC.SUPINATION_MAX + J.TURN_SLACK + 1),
                    dict(ulnar=AC.ULNAR_MAX + J.TILT_SLACK + 1), dict(ulnar=-AC.RADIAL_MAX - J.TILT_SLACK - 1)):
            r = J.judge([self.s(), self.s(frame=5, **bad)])
            self.assertFalse(r["ok"], bad); self.assertEqual(r["bad"][0][0], 5)

    def test_strict_switch(self):
        self.assertFalse(J.strict({})); self.assertTrue(J.strict({"GOLDCANDLE_JOINT_STRICT": "1"}))


class Wiring(unittest.TestCase):
    def test_every_gesture_solve_folds_as_a_hinge(self):
        src = (HERE / "grix_motion.py").read_text()
        self.assertIn('self.solve_arm(s, h["target"], h["pole"], hinge=AC.hinge_on())', src)
        self.assertIn("def _hinge(self, s, S, E, T):", src)

    def test_the_hand_is_limited_before_it_is_set(self):
        src = (HERE / "grix_motion.py").read_text()
        self.assertLess(src.index("AC.limit_hand("), src.index("AC.limit_bend("))

    def test_coin_flip_is_a_fist_with_the_elbow_down(self):
        src = (HERE / "hand_polish.py").read_text()
        i = src.index('("flip", ')
        self.assertIn("fist = (", src[i - 200:i]); self.assertIn("pole=Vector((-.25, .7, -1))", src[i:i + 600])

    def test_the_settle_never_turns_the_forearm_past_its_pose(self):
        src = (HERE / "hand_polish.py").read_text()
        self.assertIn('TURN_BONES = ("lowerarm02", "wrist")', src)
        i = src.index("def overshoot(")
        self.assertIn("if b.startswith(TURN_BONES)", src[i:i + 600])

    def test_the_show_runs_the_check_after_all_arm_keys(self):
        src = (HERE / "show_stage.py").read_text()
        for before in ("show_emotes.apply_stage(", "stage_hands.apply("):
            self.assertLess(src.index(before), src.index("joint_check.sweep("))
        self.assertLess(src.index("joint_check.sweep("), src.index("# Camera plan from the show"))


class FixPass(unittest.TestCase):
    def test_fix_pass_lands_inside_the_limits_and_leaves_wrong_poses_to_the_report(self):
        # Dec 26 (Kevin's polish pick): Mags's elbow 13 degrees sideways, his forearm -95, Zip's 106
        import arm_checks as AC
        import joint_check as J
        assert J.FIX_OFF_TO < AC.ELBOW_OFF_MAX and J.FIX_TURN_IN > 0
        assert AC.SUPINATION_MAX + J.TURN_SLACK < 106.1 <= AC.SUPINATION_MAX + J.FIX_TURN_MAX       # Zip: fixed
        assert -AC.PRONATION_MAX - J.FIX_TURN_MAX <= -95.2 < -AC.PRONATION_MAX - J.TURN_SLACK     # Mags: fixed


if __name__ == "__main__":
    unittest.main()
