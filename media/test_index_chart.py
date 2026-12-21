"""Index line charts (index_chart.py): drawn only from the published hourly series, and only when it gives the card's figures."""
import unittest, datetime as dt
import index_chart as ic, broadcast_v2 as v2, produce

END = 1797598800; START = END - 86400; H0, H1 = START // 3600, END // 3600


def hourly(n=None, first=H0 - 5, last=H1 + 2, skip=()):
    """A series running past both ends of the period, with some hours missing."""
    return [[h, round(30 - (h - first) * .05 + (h % 3) * .07, 2)] for h in range(first, last + 1) if h not in skip]


def scene(series, kind="daily", start=START, end=END):
    rows = ic.window(series, start // 3600, end // 3600)
    b, a = rows[0][1], rows[-1][1]
    return dict(produce.compare("MARKET INDEX", "GoldCandle 100", b, a, (a / b - 1) * 100, "x", note="100 most-traded items"), index_id="gl100")


class Window(unittest.TestCase):
    def test_plotted_points_equal_the_source_series(self):
        series = hourly(skip={H0 + 7, H0 + 8})
        s = scene(series); self.assertTrue(ic.attach(s, "daily", series, START, END))
        want = [[h, v] for h, v in series if H0 <= h <= H1]
        self.assertEqual(s["index_chart"]["rows"], want)                       # every point is a published value, none added
        self.assertEqual((want[0][1], want[-1][1]), (s["before"], s["after"]))   # the line starts and ends on the card's figures
        self.assertEqual([p for seg in ic.segments(s["index_chart"]["rows"]) for p in seg], want)   # the drawn line is those points

    def test_picks_the_recaps_own_values(self):
        series = hourly(skip={H0, H1, H1 - 1})   # no value at the start or end hour: the hour before the start, the last before the end
        rows = ic.window(series, H0, H1)
        self.assertEqual((rows[0][0], rows[-1][0]), (H0 - 1, H1 - 2))

    def test_a_figure_the_series_no_longer_gives_gets_no_chart(self):
        series = hourly(); s = scene(series); s["after"] = round(s["after"] + .02, 2)
        self.assertFalse(ic.attach(s, "daily", series, START, END)); self.assertNotIn("index_chart", s)

    def test_an_old_end_value_gets_no_chart(self):
        series = hourly(last=H1 - 4)
        self.assertIsNone(ic.window(series, H0, H1))

    def test_too_few_points_get_no_chart(self):
        series = [r for r in hourly() if r[0] % 3 == 0]
        self.assertFalse(ic.attach(scene(series), "daily", series, START, END))
        self.assertFalse(ic.attach(scene(hourly()), "alert", hourly(), START, END))

    def test_a_long_gap_breaks_the_line(self):
        rows = [[1, 5], [2, 5], [3, 5], [7, 5], [8, 5]]
        self.assertEqual([len(s) for s in ic.segments(rows)], [3, 2])
        self.assertEqual(len(ic.segments([[1, 5], [4, 5]])), 1)

    def test_weekly(self):
        series = hourly(first=H1 - 7 * 24 - 3); s = scene(series, start=END - 7 * 86400)
        self.assertTrue(ic.attach(s, "weekly", series, END - 7 * 86400, END)); self.assertEqual(len(s["index_chart"]["rows"]), 7 * 24 + 1)


class Card(unittest.TestCase):
    def test_card_draws_at_every_moment(self):
        for series in (hourly(), [[h, 40.0] for h in range(H0, H1 + 1)], [[h, 20 + (h - H0) * .3] for h in range(H0, H1 + 1)]):
            s = scene(series); self.assertTrue(ic.attach(s, "daily", series, START, END))
            im, geo = v2.card_static({}, s); self.assertTrue(geo["index"])
            words = [(0.1, 0.4, "The"), (0.5, 0.9, s["before_label"].split()[0])]
            for t in (0, .3, 1, 6): self.assertEqual(v2.draw_card_dynamic(im, geo, s, t, False, v2.card_cues(s, words)).size, im.size)

    def test_without_a_series_the_card_is_as_before(self):
        s = scene(hourly()); im, geo = v2.card_static({}, s)
        self.assertIn("bars", geo); self.assertNotIn("index", geo)


class Produce(unittest.TestCase):
    def ep(self):
        return dict(kind="daily", snapshot=END, scenes=[scene(hourly()), dict(label="TOP CRAFT", title="x")])

    def test_index_cards_get_the_chart_from_the_index_file(self):
        ep = self.ep(); produce.add_index_charts(ep, lambda: {"indexes": {"gl100": {"hourly": hourly()}}})
        self.assertIn("index_chart", ep["scenes"][0]); self.assertNotIn("index_chart", ep["scenes"][1])

    def test_no_file_leaves_the_cards_as_they_were(self):
        def broken(): raise OSError("offline")
        for load in (broken, lambda: {}, lambda: {"indexes": {"herbs": {"hourly": hourly()}}}):
            ep = self.ep(); produce.add_index_charts(ep, load); self.assertNotIn("index_chart", ep["scenes"][0])

    def test_recap_index_cards_name_their_index(self):
        now = dt.datetime(2026, 12, 17, 15, tzinfo=dt.timezone.utc); key = "2026-12-17"; end = dt.datetime(2026, 12, 17, 13, tzinfo=dt.timezone.utc).timestamp()
        r = dict(v=1, house=113, kind="daily", key=key, start=end - 86400, end=end, indexes=[["gl100", 100, 95, -5]],
                 risers=[[1, 20000, 40000, 100, 200]], fallers=[], salesKnown=False)
        ep = produce.recap_episode(r, {"1": ["Test Potion", "x"]}, "daily", key, now)
        self.assertEqual(next(s for s in ep["scenes"] if s["label"] == "MARKET INDEX")["index_id"], "gl100")


if __name__ == "__main__": unittest.main()
