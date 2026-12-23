"""Reaction cuts on charts (ROADMAP M10). Run: python studio3d/test_chart_react.py"""
import os, pathlib, sys, unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "media"))
import show3d as S3


def beat(role, shot, start, length, speaker="grix", kind="daily", fig=None, index=0):
    return dict(role=role, shot=shot, start=start, length=length, speaker=speaker, kind=kind, fig=fig, index=index)


def show():
    return [beat("open", "quad", 0, 3), beat("story", "single", 3, 8, fig=5.0), beat("story", "chart", 11, 6, fig=14.0),
            beat("toss", "two", 17, 2), beat("story", "single", 19, 8, "mags", "raid", fig=24.0), beat("sign", "quad", 27, 5)]


def cuts(beats, side=None, env="on"):
    with mock.patch.object(S3, "figure_time", lambda b: b.get("fig")), mock.patch.dict(os.environ, {"GOLDCANDLE_CHART_REACT": env}):
        return S3.react_cuts(beats, side)


class ReactCuts(unittest.TestCase):
    def test_a_chart_cuts_back_to_the_speaker_on_its_figure(self):
        b = show(); cuts(b)
        self.assertEqual(b[2]["react"], [14.35, 15.35])
        firsts = S3.first_stories(b)
        self.assertEqual(S3.shot_at(b, firsts, 14.0)[1], "chart")
        self.assertEqual(S3.shot_at(b, firsts, 14.8)[1], "single")
        self.assertEqual(S3.shot_at(b, firsts, 15.5)[1], "chart")

    def test_the_cut_renders_full_size(self):
        b = show(); cuts(b); light = set(S3.chart_frames(b, 32))
        self.assertNotIn(int(14.8 * S3.ANCHOR_FPS), light)
        self.assertIn(int(12.5 * S3.ANCHOR_FPS), light)
        self.assertIn(int(16.2 * S3.ANCHOR_FPS), light)

    def test_lead_story_chart_after_its_opening(self):
        b = show(); cuts(b)
        # Mags's first raid story opens on him for 2.6 s (lead_split), the chart from 21.6 s, the figure at 24.0 s
        self.assertEqual(b[4]["react"], [24.35, 25.35])
        self.assertNotIn("react", b[1])   # Grix's figure at 5.0 s comes 2.0 s after the chart (5.6 s): too early

    def test_no_cut_when_the_chart_has_just_come_up_or_is_about_to_go(self):
        b = show(); b[2]["fig"] = 11.8; cuts(b); self.assertNotIn("react", b[2])
        b = show(); b[2]["fig"] = 15.0; cuts(b); self.assertNotIn("react", b[2])   # cut would end 16.35, chart ends 17.0

    def test_never_on_the_chart_beside_the_goblin_or_without_a_figure(self):
        b = show(); cuts(b, side=(2, 11, 17)); self.assertNotIn("react", b[2])
        b = show(); b[2]["fig"] = None; cuts(b); self.assertNotIn("react", b[2])

    def test_only_stories_get_cuts(self):
        b = show(); b[2]["role"] = "reply"; cuts(b); self.assertNotIn("react", b[2])

    def test_switch_off(self):
        b = show(); cuts(b); self.assertIn("react", b[2])
        self.assertEqual(cuts(b, env="off"), 0); self.assertNotIn("react", b[2])
        self.assertEqual(S3.shot_at(b, S3.first_stories(b), 14.8)[1], "chart")


if __name__ == "__main__":
    unittest.main()
