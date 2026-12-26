"""The guests' look pass (studio3d/team_look.py): the brow layout is pure numpy; the rest needs Blender and is checked by stills."""
import pathlib, re, unittest

import numpy as np
import team_look as T

HERE = pathlib.Path(__file__).resolve().parent


def beads(rings=65, sides=10, r=.004, mirror=1):
    """A brow as grix_look.tube_brows makes it on bumpy skin: along x, bumps in y that fold its rings into each other."""
    k = np.arange(rings); x = mirror * (.02 + .04 * k / (rings - 1)); y = -.15 + .004 * np.sin(k * .9); z = 1.4 + .004 * k / rings
    c = np.stack([x, y, z], 1); t = np.gradient(c, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True)
    a = np.cross(t, [0, 0, 1.0]); a /= np.linalg.norm(a, axis=1, keepdims=True); b = np.cross(t, a)
    u = 2 * np.pi * np.arange(sides) / sides
    v = c[:, None] + r * (np.cos(u)[None, :, None] * a[:, None] + np.sin(u)[None, :, None] * b[:, None])
    return np.vstack([v.reshape(-1, 3), c[:1], c[-1:]]), c


class Brow(unittest.TestCase):
    def rings(self, v): return v[:-2].reshape(-1, 10, 3)

    def test_one_clean_line(self):
        """Its rings go one way only (no fold back), smoothly, over the same stretch of the face and never inside the skin."""
        for m in (1, -1):
            v, c = beads(mirror=m); new = T.brow_shape(v); mid = self.rings(new).mean(1)
            self.assertEqual(new.shape, v.shape)
            self.assertTrue((np.diff(mid[:, 0]) * m > 0).all())
            d = np.diff(mid, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True)
            self.assertGreater((d[1:] * d[:-1]).sum(1).min(), .99)          # no kink: under 8 degrees between rings
            self.assertLess(abs(mid[[0, -1]] - c[[0, -1]])[:, [0, 2]].max(), .004)   # same ends along the face
            self.assertLessEqual(mid[:, 1].max(), c[:, 1].min() + .001)     # -y is out of the face: rides the outermost bump

    def test_full_at_the_nose_thin_outside(self):
        for m in (1, -1):
            v, _ = beads(mirror=m); r = self.rings(T.brow_shape(v)); size = np.linalg.norm(r - r.mean(1, keepdims=True), axis=2).max(1)
            self.assertGreater(size[8], size[-9] * 1.5)

    def test_other_shapes_are_left_alone(self):
        v = np.random.default_rng(1).random((37, 3)); self.assertTrue((T.brow_shape(v) == v).all())


class Wiring(unittest.TestCase):
    def test_switch(self):
        self.assertTrue(T.on({})); self.assertFalse(T.on({"GOLDCANDLE_TEAM_LOOK": "0"}))

    def test_grix_is_never_a_guest_and_every_guest_is_an_anchor(self):
        import news_team as N
        self.assertNotIn("grix", T.GUESTS); self.assertEqual(sorted(T.GUESTS), sorted(N.built()))
        for table in (T.HAIR_RANGE, T.HAIR_COLOUR, T.BROW_COLOUR, T.PLAIN_SHIRT): self.assertLessEqual(set(table), set(T.GUESTS))

    def test_stage_runs_it_after_the_lights_and_never_stops_for_it(self):
        s = (HERE / "show_stage.py").read_text(encoding="utf-8")
        self.assertLess(s.index("anchor_finish.apply("), s.index("team_look.apply(rigs)"))
        self.assertRegex(s, r"try:\n    import team_look\n    team_look\.apply\(rigs\)\nexcept Exception")

    def test_names_it_looks_for_exist(self):
        """It finds its materials by the names and labels the build passes give them."""
        src = "".join((HERE / f).read_text(encoding="utf-8") for f in ("grix_wardrobe.py", "grix_look.py", "anchor_style.py", "grix_goblin.py", "goblin_polish.py"))
        for name in ("Grix midnight wool", "Grix bushy brow", "grix_hair"): self.assertIn(name, src)


if __name__ == "__main__": unittest.main()
