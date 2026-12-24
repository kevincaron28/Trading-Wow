"""Grix's friendly WoW look (grix_wow_look.py). No Blender needed:
python -m unittest discover -s studio3d -p "test_grix_wow_look.py" """
import os, pathlib, sys, unittest
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import grix_wow_look as W


def ears():
    """Two flat ears sticking out sideways from x=.07 to .17 at head height, plus a few face points."""
    pts, ear = [], []
    for side in (1, -1):
        for i in range(11):
            for j in range(3):
                pts.append((side * (.07 + .01 * i), 0.0, 1.0 + .01 * (j - 1))); ear.append(True)
    for i in range(5): pts.append((.01 * i - .02, -.05, 1.0)); ear.append(False)
    return np.array(pts), np.array(ear)


class Ears(unittest.TestCase):
    def test_tips_go_up_and_back_roots_stay(self):
        p, e = ears(); d = W.ear_delta(p, e)
        tip = np.argmax(p[:, 0]); root = np.argmin(np.where(e & (p[:, 0] > 0), p[:, 0], 9))
        self.assertGreater(d[tip, 2], .01)                 # tip lifts
        self.assertGreater(d[tip, 1], 0)                   # and sweeps back
        self.assertLess(np.linalg.norm(d[root]), 1e-6)     # root stays put
        self.assertTrue(np.all(d[~e] == 0))                # face untouched

    def test_both_sides_lift(self):
        p, e = ears(); d = W.ear_delta(p, e)
        self.assertGreater(d[np.argmax(p[:, 0]), 2], .01); self.assertGreater(d[np.argmin(p[:, 0]), 2], .01)

    def test_friendly_not_horns(self):
        self.assertLessEqual(W.EARS["angle"], 18)          # Kevin picked the friendly look, not the steep one
        p, e = ears(); d = W.ear_delta(p, e); t = np.argmax(p[:, 0])
        new = p[t] + d[t]; ang = np.degrees(np.arctan2(new[2] - 1.0, new[0] - .095))
        self.assertLess(ang, 25)

    def test_smooth_keeps_shape(self):
        d = np.zeros((4, 3)); d[3] = (0, 0, 1)
        out = W.smooth(d, [(0, 1), (1, 2), (2, 3)], 2)
        self.assertGreater(out[2, 2], 0); self.assertLess(out[3, 2], 1)


class Colour(unittest.TestCase):
    def test_red_pulled_back_on_ears_only(self):
        c = np.array([[.45, .30, .07, .5], [.45, .30, .07, .5], [.2, .3, .03, 0]]); e = np.array([True, False, False])
        out = W.calm_red(c, e)
        self.assertAlmostEqual(out[0, 0], .30 + .15 * W.EAR_RED)
        self.assertEqual(out[1, 0], .45); self.assertEqual(out[2, 0], .2)

    def test_skin_turns_warmer(self):
        # the Dec 22 warm look, now behind GOLDCANDLE_GRIX_SKIN=warm (Dec 24 polish: olive by default)
        self.assertLess(W.SKIN_WARM["hue"], 0); self.assertGreater(W.SKIN_WARM["hue"], -.06)


class Face(unittest.TestCase):
    def test_clamped(self):
        self.assertEqual(W.face_value(.9, .42), 1.0); self.assertEqual(W.face_value(0, .18), .18)

    def test_friendly_face(self):
        self.assertNotIn("mouthFrownLeft", W.FACE); self.assertNotIn("noseSneerLeft", W.FACE)
        self.assertLess(W.FACE["browDownLeft"], .25)

    def test_off_switch(self):
        os.environ["GOLDCANDLE_WOW_LOOK"] = "0"
        try: self.assertFalse(W.on()); self.assertEqual(W.apply({"grix": (None, None)}), {})
        finally: del os.environ["GOLDCANDLE_WOW_LOOK"]


class SoftNose(unittest.TestCase):
    def test_the_nose_edge_fades_over_a_few_rings_and_keeps_its_middle(self):
        # a strip of 40 vertices in a row; the "nose" is 15 to 25 at 0.8, the rest 0 (one-edge jump, as on Grix)
        n = 40; edges = [(i, i + 1) for i in range(n - 1)]
        a = np.zeros(n); a[15:26] = .8
        s = W.feather(a, edges, n)
        self.assertGreater(s[20], .6)                      # the middle keeps most of its colour
        self.assertTrue(0 < s[13] < s[15] < s[17])         # a ramp, not a step, on the way in
        self.assertLess(abs(s[15] - s[14]), .8 * .5)       # no jump across one edge
        self.assertLess(s[5], .01)                         # far away stays skin
        self.assertTrue(np.allclose(W.feather(a, edges, n, passes=0), a))


class Skin(unittest.TestCase):
    def test_grix_turns_olive_by_default_and_warm_comes_back_by_switch(self):
        self.assertGreater(W.SKIN["hue"], 0)                    # toward green (Dec 24 polish)
        self.assertLess(W.SKIN_WARM["hue"], 0)                  # the Dec 22 look stays one switch away
        src = open(W.__file__).read()
        self.assertIn("GOLDCANDLE_GRIX_SKIN", src)
        self.assertIn("keep pigment", src)                      # the peach nose and pink inner ears keep their colour


if __name__ == "__main__":
    unittest.main()
