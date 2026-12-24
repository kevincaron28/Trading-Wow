"""Grix's hair at the ears (grix_hair_ears.py, ROADMAP A7). No Blender needed:
python -m unittest discover -s studio3d -p "test_grix_hair_ears.py" """
import os, pathlib, sys, unittest
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import grix_hair_ears as H


class Basics(unittest.TestCase):
    def test_smoothstep(self):
        self.assertEqual(H.smoothstep(-1, 0, 1), 0); self.assertEqual(H.smoothstep(2, 0, 1), 1)
        self.assertAlmostEqual(float(H.smoothstep(.5, 0, 1)), .5)

    def test_nearest_dist(self):
        p = np.array([[0, 0, 0], [3, 0, 0]], float); q = np.array([[1, 0, 0], [3, 4, 0]], float)
        np.testing.assert_allclose(H.nearest_dist(p, q, chunk=1), [1, 2])
        self.assertTrue(np.isinf(H.nearest_dist(p, np.zeros((0, 3)))).all())

    def test_ear_zone_from_move(self):
        z = H.ear_zone(np.array([[0, 0, 0], [0, 0, .01], [0, 0, H.HAIR["zone"][0] / 2]]))
        self.assertEqual(z[0], 0); self.assertEqual(z[1], 1); self.assertEqual(z[2], 0)

    def test_switch(self):
        old = os.environ.get("GOLDCANDLE_GRIX_HAIR_EARS")
        try:
            os.environ["GOLDCANDLE_GRIX_HAIR_EARS"] = "0"; self.assertFalse(H.on())
            os.environ.pop("GOLDCANDLE_GRIX_HAIR_EARS"); self.assertTrue(H.on())
        finally:
            if old is not None: os.environ["GOLDCANDLE_GRIX_HAIR_EARS"] = old


class Scalp(unittest.TestCase):
    def line(self):
        """Skin along x: an ear from x=.10 out, skull points inward."""
        x = np.linspace(0, .2, 41); pts = np.stack([x, 0 * x, 0 * x], 1)
        zone = (x >= .10).astype(float)
        return pts, zone

    def test_paint_gone_on_ear_back_on_skull(self):
        pts, zone = self.line(); k = H.scalp_keep(pts, zone)
        self.assertTrue(np.all(k[zone > .5] == 0))                    # no smudge on the swung ear
        self.assertAlmostEqual(k[0], 1.0)                             # skull far off keeps its paint
        near = np.argmin(np.abs(pts[:, 0] - (.10 - H.HAIR["scalp_reach"] / 2)))
        self.assertTrue(0 < k[near] < 1)                              # a soft edge, not a hard cut

    def test_smoothing_only_fades(self):
        pts, zone = self.line(); e = [(i, i + 1) for i in range(len(pts) - 1)]
        self.assertTrue(np.all(H.scalp_keep(pts, zone, edges=e) <= H.scalp_keep(pts, zone) + 1e-12))

    def test_bare_paint_fades_near_ear_only(self):
        dist = np.array([0, .01, .02, .2]); cov = np.array([False, False, True, False])
        k = H.bare_keep(cov, dist)
        self.assertEqual(k[0], 0); self.assertEqual(k[1], 0)           # uncovered next to the ear: gone
        self.assertEqual(k[2], 1)                                      # a hair card over it: stays
        self.assertEqual(k[3], 1)                                      # far from the ears: untouched


class Hair(unittest.TestCase):
    def test_cards_clear_the_ear_and_top_stays(self):
        ear = np.array([[.10, 0, 1.0], [.12, 0, 1.02]])
        hair = np.array([[.10, 0, 1.005],      # right on the ear root
                         [0, 0, 1.12],         # top of the head
                         [.08, 0, .90],        # lowest side card, below the ear root
                         [-.08, 0, .90]])      # same on the other side, no root height given
        k = H.hair_keep(hair, ear, (1.0, None))
        self.assertEqual(k[0], 0); self.assertEqual(k[1], 1); self.assertEqual(k[2], 0)
        self.assertEqual(k[3], 1)


class Temples(unittest.TestCase):
    def arm(self):
        y = np.linspace(-.17, -.05, 61)
        return np.stack([.09 + 0 * y, y, 1.6 + 0 * y], 1)

    def test_cut_at_hair_line_plus_tuck(self):
        line = -.10
        cut = H.temple_cut(self.arm(), lambda st: st[:, 1] >= line)
        self.assertGreaterEqual(cut, line); self.assertLess(cut, line + H.HAIR["tuck"] + .004)

    def test_no_hair_keeps_arm(self):
        self.assertIsNone(H.temple_cut(self.arm(), lambda st: np.zeros(len(st), bool)))

    def test_never_shorter_than_min(self):
        cut = H.temple_cut(self.arm(), lambda st: np.ones(len(st), bool))
        self.assertGreaterEqual(cut, -.17 + H.HAIR["min_arm"] * .12 - 1e-9)

    def test_tri_cover(self):
        tri = np.array([[[0, 0], [1, 0], [0, 1]]], float)
        np.testing.assert_array_equal(H.tri_cover([[.2, .2], [.9, .9], [-.1, 0]], tri), [True, False, False])
        self.assertFalse(H.tri_cover([[0, 0]], np.zeros((0, 3, 2))).any())


class Tips(unittest.TestCase):
    def test_the_arm_end_bends_into_the_skin_and_the_hinge_stays(self):
        # Dec 24 polish: a straight wire from the hinge (x=.04) out to x=.10, 1 cm above a flat skin at z=0
        xs = np.linspace(.04, .10, 61); ring = [(0, .001), (0, -.001), (.001, 0), (-.001, 0)]
        P = np.array([(x, -.10 + dy, .01 + dz) for x in xs for dy, dz in ring])
        arm = np.ones(len(P), bool)
        gx, gy = np.meshgrid(np.linspace(0, .12, 49), np.linspace(-.12, -.08, 9))
        skin = np.c_[gx.ravel(), gy.ravel(), np.zeros(gx.size)]
        D = H.tip_sink(P, arm, skin)
        Q = P + D
        hinge = np.abs(P[:, 0] - .04) < 1e-6; tip = np.abs(P[:, 0] - .10) < 1e-6
        self.assertLess(np.abs(D[hinge]).max(), 1e-6)                  # the hinge doesn't move
        self.assertLess(Q[tip][:, 2].mean(), 0.0)                       # the tip ends under the skin
        self.assertGreater(Q[np.abs(P[:, 0] - .07) < 1e-6][:, 2].mean(), .005)   # the middle still stands off it
        self.assertFalse(H.tip_sink(P, np.zeros(len(P), bool), skin).any())


if __name__ == "__main__":
    unittest.main()
