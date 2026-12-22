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


if __name__ == "__main__":
    unittest.main()
