"""Colour grade and soft focus switches (studio3d/show_grade.py). Run: python3 studio3d/test_show_grade.py"""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import show_grade as G


class Grade(unittest.TestCase):
    def test_singles_open_up_team_and_room_stay_sharp(self):
        self.assertEqual(G.focus_stop(2.4), 1.32)    # close-up
        self.assertEqual(G.focus_stop(3.2), 1.76)    # three-quarter
        self.assertEqual(G.focus_stop(2.0), G.FOCUS_MIN)   # tight: never below the floor
        for f in (4.0, 8.0, 11.0, None, 0):          # two-shot, stage wide, establishing, no depth of field
            self.assertIsNone(G.focus_stop(f))

    def test_switches(self):
        self.assertEqual(G.plan({}), dict(grade=True, focus=True))
        self.assertEqual(G.plan({"GOLDCANDLE_GRADE": "0", "GOLDCANDLE_SOFT_FOCUS": "off"}), dict(grade=False, focus=False))

    def test_render_ranges_applies_it_after_quality(self):
        src = (pathlib.Path(__file__).resolve().parent / "render_ranges.py").read_text()
        self.assertLess(src.index("rq.apply("), src.index("show_grade.apply("))

    def test_vignette_covers_a_tall_frame(self):
        # Dec 24: the oval was Blender's default 20% x 10% mask, a small lighter oval on Grix's face
        w, h = G.vignette_size(1080, 1920)
        self.assertEqual(w, G.VIGNETTE_SIZE[0])
        self.assertAlmostEqual(h, G.VIGNETTE_SIZE[1] * 1920 / 1080, places=3)   # height is measured against width
        self.assertGreater(h, 1.4)
        self.assertEqual(G.vignette_blur(1080, 1920), (270, 480))

    def test_size_goes_to_sockets_not_the_node_box(self):
        src = (pathlib.Path(__file__).resolve().parent / "show_grade.py").read_text()
        self.assertNotIn('"width", "Size"', src)
        self.assertIn('n not in ("width", "height")', src)

    def test_frame_keeps_todays_level(self):
        self.assertAlmostEqual(G.FRAME_LEVEL, 0.78)
        self.assertEqual(G.BLOOM_THRESHOLD, 1.0)


if __name__ == "__main__":
    unittest.main()
