"""Gestures on the word that matters (gesture_plan.py, media/ROADMAP.md item 10). No Blender needed:
python -m unittest discover -s studio3d -p "test_gesture_plan.py" """
import os, pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gesture_plan as GP


def words(text, start, end):
    ws = text.split(); w = [len(x) + 2 for x in ws]; tot = sum(w); at = start; out = []
    for x, k in zip(ws, w):
        d = (end - start) * k / tot; out.append([at, at + d, x]); at += d
    return out


def line(voice, start, length, shot="anchor", index=0, tone="gold"):
    vs = start + 0.12
    return dict(index=index, shot=shot, start=start, length=length, vstart=vs, tone=tone,
                voice=voice, words=words(voice, vs, start + length - 0.4))


class Stress(unittest.TestCase):
    def test_the_figure_wins_then_the_item_then_a_long_word(self):
        sc = line("Linen Cloth fell 41 percent in six hours on the Horde side.", 0, 5.0)
        first = GP.stressed(sc, "Linen Cloth")[0]
        self.assertEqual((first[2], first[3]), ("41", "figure"))
        self.assertNotIn("percent", [w for _, _, w, why in GP.stressed(sc) if why == "figure"])   # "41 percent" is one stress
        sc = line("Pristine Scale is the one to watch on the board.", 0, 4.0)
        self.assertEqual(GP.stressed(sc, "Pristine Scale")[0][2:], ("Pristine", "item"))
        sc = line("Breaking news first. Zip, what's moving?", 0, 2.6)
        self.assertEqual(GP.stressed(sc)[0][3], "word")
        self.assertNotIn("Zip,", [w for _, _, w, _ in GP.stressed(sc)])

    def test_the_stroke_lands_just_before_the_word(self):
        sc = line("Today Pristine Scale fell 41 percent on Alliance.", 2.0, 5.0)
        (lands, hold, word, why), = GP.plan_line(sc, 5.0, "Pristine Scale")
        w0 = next(w[0] for w in sc["words"] if w[2] == "41")
        self.assertEqual((word, why), ("41", "figure"))
        self.assertAlmostEqual(lands, w0 - GP.LEAD, places=3)
        self.assertGreaterEqual(hold, 0.5); self.assertLessEqual(hold, 1.1)

    def test_no_gesture_after_the_body_leaves_the_screen(self):
        sc = line("Biggest gainer in 24 hours: Pristine Scale, up 49 percent at 12 gold.", 0, 7.0)
        lead = GP.plan_line(sc, 1.2, "Pristine Scale")    # cut to the chart after 1.2 s: "24" is too late
        self.assertTrue(all(l <= 1.2 - GP.LATE for l, _, _, _ in lead), lead)

    def test_wind_up_fits_before_the_word(self):
        sc = line("41 percent cheaper tonight for every raider.", 0.0, 3.0)   # the figure comes first: no room to wind up
        hits = GP.plan_line(sc, 3.0, None, prep=0.35, stroke=0.3)
        self.assertTrue(hits and hits[0][3] == "word", hits)
        self.assertGreaterEqual(hits[0][0], sc["start"] - GP.EARLY + 0.65 - 1e-6)


class MotionPlan(unittest.TestCase):
    """grix_motion._plan with Blender stubbed out (it only plans; nothing is keyed)."""
    @classmethod
    def setUpClass(cls):
        import types
        cls.stubs = [n for n in ("bpy", "bpy_extras", "bpy_extras.object_utils", "mathutils") if n not in sys.modules]
        for name in cls.stubs: sys.modules[name] = types.ModuleType(name)
        m = sys.modules["mathutils"]
        for k in ("Vector", "Matrix", "Quaternion", "Euler"): setattr(m, k, getattr(m, k, object))
        sys.modules["bpy_extras.object_utils"].world_to_camera_view = getattr(sys.modules["bpy_extras.object_utils"], "world_to_camera_view", None)
        import grix_motion
        cls.M = grix_motion
        for name in cls.stubs + ["grix_motion", "hand_polish"]: sys.modules.pop(name, None)   # leave no fake Blender behind

    def show(self):
        tl = [line("Linen Cloth fell 41 percent in six hours on the Horde side of the house.", 0.0, 6.0, index=0, tone="down"),
              line("Pristine Scale is up 12 percent today.", 6.0, 4.0, shot="chart", index=1, tone="up"),
              dict(index=2, shot="listen", start=10.0, length=3.0, vstart=10.1, tone="gold", words=[]),
              dict(index=3, shot="cta", start=13.0, length=3.0, vstart=13.1, tone="gold", cut=0.6, words=[])]
        return tl, 16.0

    def test_gestures_land_on_words_and_charts_get_none(self):
        tl, total = self.show()
        for polished in (True, False):
            ev = self.M._plan(tl, total, None, *((0.5, 0.6) if polished else (0.32, 0.36)), master=None, polished=polished)
            lands = [(e[1], e[3]) for e in ev if len(e) > 3]
            w0 = next(w[0] for w in tl[0]["words"] if w[2] == "41")
            self.assertEqual(lands[0], ("shrug", round(w0 - GP.LEAD, 3)))          # a falling story: the shrug, on "41"
            self.assertFalse([e for e in ev if 6.0 <= e[0] < 10.0], ev)          # nothing on the chart beat
            self.assertIn("flip", [e[1] for e in ev])                       # the coin flip keeps its place

    def test_switch_off_is_the_old_plan(self):
        tl, total = self.show()
        os.environ["GOLDCANDLE_WORD_GESTURES"] = "0"
        try: ev = self.M._plan(tl, total, None, 0.32, 0.36)
        finally: os.environ.pop("GOLDCANDLE_WORD_GESTURES")
        self.assertTrue(all(len(e) == 3 for e in ev))   # no landing times: (start, gesture, hold) as before
        self.assertTrue([e for e in ev if 6.0 <= e[0] < 10.0])                   # the old chart point

    def test_rising_story_gets_a_second_gesture_later(self):
        sc = line("Pristine Scale jumped 49 percent today, and its sales a day doubled to 300 on the Horde side of the house.",
                  0.0, 8.0, tone="up")
        hits = GP.plan_line(sc, 8.0, "Pristine Scale", second=True)
        self.assertEqual(len(hits), 2)
        self.assertGreater(hits[1][0], hits[0][0] + hits[0][1] + 0.8)


class Visible(unittest.TestCase):
    def master(self):
        return [dict(index=0, speaker="grix", role="hook", shot="single", kind="daily", length=3.0),
                dict(index=1, speaker="grix", role="story", shot="single", kind="daily", length=6.0),
                dict(index=2, speaker="grix", role="story", shot="chart", kind="daily", length=5.0),
                dict(index=3, speaker="zip", role="story", shot="single", kind="alert", length=3.0)]

    def test_lead_story_until_its_chart_and_charts_never(self):
        tl = [line("a", 0, 3.0, index=0), line("b", 3, 6.0, index=1), line("c", 9, 5.0, shot="chart", index=2),
              dict(index=3, shot="listen", start=14, length=3.0)]
        vis = GP.visible(tl, self.master())
        self.assertEqual(vis[0], 3.0)
        self.assertAlmostEqual(vis[1], 2.4)            # min(2.6, 0.4 * 6.0): then the chart takes the screen
        self.assertNotIn(2, vis); self.assertNotIn(3, vis)
        self.assertEqual(GP.visible(tl)[1], 6.0)        # no show: an episode's anchor shot is on screen throughout

    def test_same_rule_as_show3d(self):
        try:
            import show3d
        except Exception as e:   # numpy / PIL missing: nothing to compare with
            self.skipTest(str(e))
        for b in self.master():
            for first in (True, False):
                self.assertEqual(GP.lead_split(b, first), show3d.lead_split(b, first))

    def test_switch_brings_back_the_fixed_offsets(self):
        os.environ["GOLDCANDLE_WORD_GESTURES"] = "0"
        try: self.assertFalse(GP.on())
        finally: os.environ.pop("GOLDCANDLE_WORD_GESTURES")
        self.assertTrue(GP.on())


if __name__ == "__main__":
    unittest.main()
