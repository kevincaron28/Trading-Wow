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


class LongHolds(unittest.TestCase):
    # Dec 26 (Kevin's polish pick): the daily's index board held about 10 s, the raid prep shopping list about 9 s
    def long_show(self, fig=None):
        b = show(); b[2].update(length=10.0, fig=fig); b[3]["start"] = 21; return b

    def test_a_long_card_gets_a_break_near_the_middle(self):
        b = self.long_show()
        b[2]["words"] = [[11.2, 11.6, "The"], [11.6, 12.4, "index"], [12.4, 13.0, "fell."], [13.3, 14.0, "Bars"],
                         [14.0, 15.6, "lead"], [15.6, 16.1, "it."], [16.5, 17.0, "Ore"], [17.0, 18.5, "held"], [18.5, 20.5, "steady"]]
        cuts(b); r = b[2]["react"]
        self.assertEqual(len(r), 2); self.assertAlmostEqual(sum(r) / 2, 16.0); self.assertAlmostEqual(r[1] - r[0], S3.BREAK_LEN)
        firsts = S3.first_stories(b)
        self.assertEqual(S3.shot_at(b, firsts, 16.2)[1], "single"); self.assertEqual(S3.shot_at(b, firsts, 18.0)[1], "chart")

    def test_no_stretch_of_a_long_card_holds_past_the_limit(self):
        for fig in (None, 12.0, 19.0):
            b = self.long_show(fig); cuts(b); r = b[2]["react"]
            edges = [11.0] + r + [21.0]
            self.assertLessEqual(max(edges[i + 1] - edges[i] for i in range(0, len(edges), 2)), S3.LONG_HOLD, fig)

    def test_a_short_card_keeps_one_cut_at_most(self):
        b = show(); cuts(b); self.assertEqual(len(b[2]["react"]), 2)


class NothingSaidOffScreen(unittest.TestCase):
    """Jan 1 (ROADMAP P30-2): on Dec 31 the card left at "1 gold, 18 silver", the price it was showing."""
    def card(self, text, scene, step=.38, length=None):
        b = show(); ws = text.split(); b[2].update(length=length or len(ws) * step + .6, scene=scene, words=[[11.2 + i * step, 11.2 + (i + 1) * step - .02, w] for i, w in enumerate(ws)])
        b[2]["fig"] = next((w[0] for w in b[2]["words"] if "percent" in w[2]), None); b[3]["start"] = 11 + b[2]["length"]; cuts(b); return b[2]

    HIDE = dict(title="Fel Hide", metric="−33%", before_label="1g 75s", after_label="1g 18s")
    BOARD = dict(title="GoldCandle indexes", metric="−0.6%", rows=[dict(key="GoldCandle 100", label="−0.6%"), dict(key="Elemental mats", label="+3.7%"), dict(key="Consumables", label="−2.1%")])

    def test_no_cut_ever_covers_a_figure_or_a_name_on_the_card(self):
        for text, scene in (("Fel Hide dropped 33 percent, to 1 gold, 18 silver. It dipped to 1 gold, 6 silver in those 24 hours.", self.HIDE),
                            ("Fel Hide dropped 33 percent, to 1 gold, 18 silver. This week it usually sells for 1 gold, 31 silver.", self.HIDE),
                            ("The market fell 0.6 percent over the last day, and here is who moved it: elemental mats up 3.7, consumables down 2.1.", self.BOARD),
                            ("Busiest on the list: Elemental mats 3 gold; Consumables 5 gold, 12 silver; GoldCandle 100, 14 gold.", self.BOARD)):
            for step in (.3, .38, .46):
                b = self.card(text, scene, step); r = b.get("react") or []
                for x, y in zip(r[::2], r[1::2]):
                    self.assertGreaterEqual(y - x, S3.QUIET_MIN - .002)
                    said = [w for a, e, w in b["words"] if a < y and e > x and S3.on_card(scene, w)]
                    self.assertFalse(said, (text, step, said))

    def test_it_still_cuts_when_there_is_a_quiet_moment(self):
        b = self.card("Fel Hide dropped 33 percent, to 1 gold, 18 silver. This week it usually sells for 1 gold, 31 silver.", self.HIDE)
        at = {w: a for a, _, w in b["words"]}; self.assertEqual(len(b["react"]), 2); self.assertTrue(at["This"] - .1 <= b["react"][0] < at["for"])

    def test_a_card_read_from_end_to_end_keeps_the_screen(self):
        b = self.card("Elemental mats 3 gold, 12 silver; Consumables 5 gold, 12 silver; GoldCandle 100, 14 gold, 2 silver; Elemental 3 gold; Consumables 5 gold.", self.BOARD, .42)
        self.assertNotIn("react", b)


class Transitions(unittest.TestCase):
    # Dec 26, Kevin on the Dec 25 price alert: "alot of transitions"
    def alert(self):
        return [beat("hook", "single", 0, 6.5), beat("open", "quad", 6.5, 3.2), beat("story", "single", 9.7, 6.3, "zip", "alert"),
                beat("story", "chart", 16.0, 6.4, "zip", "alert", fig=17.0), beat("story", "chart", 22.4, 6.0, "zip", "alert", fig=24.0),
                beat("verdict", "single", 28.4, 4.0), beat("sign", "quad", 32.4, 4.2)]

    def test_brass_shutter_only_when_another_anchor_takes_over(self):
        self.assertEqual(S3.wipe_cuts(self.alert()), [9.7, 28.4])

    def test_shutters_keep_their_distance(self):
        b = self.alert(); b[5]["start"] = 12.0   # Grix back 2.3 s after Zip came in: a straight cut
        self.assertEqual(S3.wipe_cuts(b), [9.7])

    def test_no_reaction_cut_between_two_cards_of_the_same_anchor(self):
        b = self.alert(); cuts(b)
        self.assertNotIn("react", b[3])   # hands straight to the next card
        self.assertIn("react", b[4])      # the last card keeps its cut on the figure


if __name__ == "__main__":
    unittest.main()
