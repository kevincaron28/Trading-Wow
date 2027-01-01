"""Item price lines (market_chart.py, drawn by line_chart.py): only real hourly prices, and the spoken price on the tag."""
import re, unittest
from unittest.mock import patch
import market_chart as mc, line_chart as lc, broadcast_v2 as v2, produce

H = 500_000
def rows(prices, last=H, skip=()):
    return [[last - len(prices) + 1 + i, p - 5, p, 100 + i, 9, 3, p + 20] for i, p in enumerate(prices) if last - len(prices) + 1 + i not in skip]
def scene(after, before=20000, label="TOP FALLER"): return dict(label=label, title="Death Lotus", metric="−41%", tone="down", before=before, after=after,
    before_label="2g", after_label="1g", note="Estimated sales/day: 10", voice="x", before_key=None, after_key=None)
def spoken(copper):
    """produce.speech_gold's words in the tag's short style: '7 gold, 78 silver' -> '7g 78s'."""
    return re.sub(r" (gold|silver|copper)", lambda m: m.group(1)[0], produce.speech_gold(copper)).replace(",", "")


def drawn(s, t=6.0, kind="daily"):
    """(texts drawn, rows handed to the line) when the card is drawn at scene time t."""
    from PIL import ImageDraw
    texts, lines = [], []; real_text, real_layer = ImageDraw.ImageDraw.text, lc._line_layer
    def spy(d, xy, text, *a, **k): texts.append(str(text)); return real_text(d, xy, text, *a, **k)
    def layer(g, r, col): lines.append([list(p) for p in r]); return real_layer(g, r, col)
    lc._cache.clear()
    with patch.object(ImageDraw.ImageDraw, "text", spy), patch.object(lc, "_line_layer", layer):
        card, geo = v2.card_static({"kind": kind}, s); v2.draw_card_dynamic(card, geo, s, t, False)
    return texts, lines


class NarrowCard(unittest.TestCase):
    """Dec 26 on air, the card beside the goblin: "END OF DAY PRICE" printed over "START OF DAY", both over the line."""
    def texts(self, s, size=None):
        from PIL import ImageDraw
        texts = []; real = ImageDraw.ImageDraw.text
        def spy(d, xy, text, *a, **k): texts.append(str(text)); return real(d, xy, text, *a, **k)
        lc._cache.clear()
        with patch.object(ImageDraw.ImageDraw, "text", spy):
            card, geo = v2.card_static({"kind": "daily"}, s, size); v2.draw_card_dynamic(card, geo, s, 6.0, False, [(5.9, "before"), (5.9, "after")])
        return texts

    def test_words_only_where_they_clear_the_line(self):
        peak = [78000] * 6 + [257600] * 2 + [90000, 80000, 82000, 79000, 78500, 70000, 69000, 72000, 90000, 130000, 130000, 137000, 120000, 114100, 113900, 113000, 110000]
        s = dict(scene(114100, before=78000, label="TOP GAINER"), metric="+46%", before_label="7g 80s", after_label="11g 41s")
        self.assertTrue(mc.attach(s, "daily", rows(peak), H * 3600)); self.assertTrue(s["price_line"].get("end_hours"))
        narrow = self.texts(s, (520, 700)); wide = self.texts(s)
        self.assertNotIn("LATEST PRICE", narrow); self.assertIn("LATEST PRICE", wide); self.assertIn("24 HOURS AGO", wide)
        self.assertNotIn("24 HOURS AGO", narrow); self.assertIn("11g 41s", narrow)
        for t in narrow + wide: self.assertNotRegex(t, r"(START|END) OF DAY")

    def test_no_room_no_name(self):
        from PIL import Image, ImageDraw
        d = ImageDraw.Draw(Image.new("RGBA", (8, 8))); f = v2.font(28); every = [(x, 40 + (x // 6 % 3) * 30, 40 + (x // 6 % 3) * 30) for x in range(0, 300, 6)]
        self.assertIsNone(lc.clear_spot(d, "7-DAY AVG", f, 70, 0, 290, 0, 140, every, lc.CLEAR))
        self.assertIsNotNone(lc.clear_spot(d, "7-DAY AVG", f, 70, 0, 290, 0, 140, every))      # the wide card keeps its nearest place
        self.assertIsNotNone(lc.clear_spot(d, "7-DAY AVG", f, 70, 0, 290, 0, 140, [(5, 10, 10)], lc.CLEAR))


class WeekBehind(unittest.TestCase):
    """Jan 1 (ROADMAP P30a): Dec 31's "biggest gainer", +55% to 17 gold, had averaged 16g 60s all week."""
    def made(self, week, day, before, **more):
        prices = week + day; up = day[-1] > before
        s = dict(scene(day[-1], before=before, label="TOP GAINER" if up else "TOP FALLER"), metric="+55%" if up else "−33%", tone="up" if up else "down",
                 voice=f"Test rose, to {produce.speech_gold(day[-1])}.", **more)
        self.assertTrue(mc.attach(s, "daily", rows(prices), H * 3600)); mc.true_extreme(s, "daily", produce.speech_gold)
        return s, mc.add_week(s, rows(prices), H * 3600, produce.speech_gold, produce.gold)

    def test_a_jump_back_to_normal_says_so(self):
        s, did = self.made([180000] * 130 + [110000] * 20, [110000] * 10 + [240000] + [115000] * 6 + [170000] * 8, 110000)
        usual = s["week"]["usual"]; self.assertTrue(did); self.assertEqual(s["week"]["how"], "usual")
        self.assertIn(produce.speech_gold(usual), s["voice"]); self.assertIn("usual", s["voice"]); self.assertNotIn("those 24 hours", s["voice"])
        self.assertIn(produce.gold(usual), s["note"]); self.assertIn("10 sold/day", s["note"])
        c = s["price_line"]; self.assertEqual(c["span"][1] - c["span"][0], 168); self.assertEqual(c["start"], usual); self.assertEqual(c["day"], H - 24)
        self.assertEqual(mc.beyond(s)["high"], 240000)   # "the day's high" still means the day
        import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "studio3d"))
        import show_script as S, show_verdicts as V
        self.assertIn(produce.speech_gold(usual), S.after_hook("daily", s)); v = V.verdict("daily", s)
        self.assertEqual((v.rule, v.action), ("up_usual", "wait"))

    def test_a_real_peak_keeps_the_sell_call(self):
        s, did = self.made([30000] * 150, [30000] * 15 + [47000] * 10, 30000)
        self.assertTrue(did); self.assertEqual(s["week"]["how"], "over"); self.assertIn("usual", s["voice"])
        import show_verdicts as V; self.assertEqual(V.verdict("daily", s).action, "sell")

    def test_a_drop_back_to_normal_is_no_bargain(self):
        s, did = self.made([20000] * 145, [30000] * 15 + [20000] * 10, 30000)
        import show_verdicts as V; self.assertTrue(did); self.assertEqual(V.verdict("daily", s).rule, "down_usual")

    def test_a_young_item_keeps_its_day(self):
        s, did = self.made([30000] * 40, [30000] * 15 + [47000] * 10, 30000)
        self.assertFalse(did); self.assertEqual(s["price_line"]["kind"], "daily"); self.assertNotIn("week", s)

    def test_the_other_mover_only_shows_it(self):
        prices = [30000] * 165 + [47000] * 10; s = dict(scene(47000, before=30000, label="TOP GAINER"), tone="up", voice="Test rose, to 4 gold, 70 silver. It dipped to 2 gold in those 24 hours.")
        self.assertTrue(mc.attach(s, "daily", rows(prices), H * 3600)); self.assertTrue(mc.add_week(s, rows(prices), H * 3600, produce.speech_gold, produce.gold, say=False))
        self.assertEqual(s["voice"], "Test rose, to 4 gold, 70 silver."); self.assertIn("Usual price this week", s["note"])

    def test_switch_and_other_shows(self):
        import os
        with patch.dict(os.environ, GOLDCANDLE_WEEK_LINE="off"): self.assertFalse(self.made([30000] * 150, [30000] * 15 + [47000] * 10, 30000)[1])
        s = scene(47000, before=30000, label="PRICE WATCH"); self.assertTrue(mc.attach(s, "alert", rows([30000] * 150 + [47000] * 20), H * 3600))
        self.assertFalse(mc.add_week(s, rows([30000] * 150 + [47000] * 20), H * 3600, produce.speech_gold, produce.gold))

    def test_the_card_draws_the_week_in_grey_and_the_day_in_colour(self):
        s, _ = self.made([180000] * 130 + [110000] * 20, [110000] * 17 + [170000] * 8, 110000)
        texts, lines = drawn(s); self.assertEqual(len(lines), 2)
        self.assertLess(lines[0][-1][0], lines[1][-1][0]); self.assertEqual(lines[1][0][0], H - 24)
        self.assertNotIn("LATEST PRICE", texts); self.assertIn("17g", texts)


class Line(unittest.TestCase):
    def test_plotted_points_are_exactly_the_source_series(self):
        prices = [10000 + 37 * i for i in range(40)]; src = rows(prices, skip={H - 9, H - 10, H - 11, H - 12, H - 30})
        s = scene(prices[-1]); self.assertTrue(mc.attach(s, "daily", src, H * 3600))
        want = [[r[0], r[2]] for r in src if r[0] >= H - 24]
        self.assertEqual(s["price_line"]["rows"], want)                                  # the period's real hourly prices, none added
        self.assertEqual([p for seg in lc.segments(want) for p in seg], want)            # the drawn pieces are those points
        self.assertEqual([len(seg) for seg in lc.segments(want)], [12, 9])               # a 4-hour hole breaks the line
        self.assertEqual(drawn(s)[1], [want])                                            # and the line is drawn from them alone

    def test_latest_price_tag_is_the_spoken_price(self):
        for price in (77777, 4512, 2_499_999, 1_234_567, 10000, 129_950):
            s = scene(price, before=price * 2); self.assertTrue(mc.attach(s, "daily", rows([price * 2] * 30 + [price] * 10), H * 3600))
            self.assertEqual(mc.spoken_price(price), spoken(price))
            self.assertIn(spoken(price), drawn(s)[0])

    def test_a_recap_price_is_marked_when_the_last_hour_differs(self):
        s = scene(11000); self.assertTrue(mc.attach(s, "daily", rows([20000] * 33 + [11000] * 5 + [9000] * 2), H * 3600))
        c = s["price_line"]
        self.assertEqual((c["spoken"], c["end_name"], c["end_hours"], c["rows"][-1][1]), (11000, "LATEST PRICE", [H - 6, H], 9000))
        texts = drawn(s)[0]; self.assertIn("1g 10s", texts); self.assertNotIn("90s", texts); self.assertIn("LATEST PRICE", texts)

    def test_a_price_the_rows_do_not_give_gets_no_line(self):
        s = scene(15000); self.assertFalse(mc.attach(s, "daily", rows([10000] * 40), H * 3600)); self.assertNotIn("price_line", s)

    def test_old_or_thin_data_gets_no_line(self):
        self.assertFalse(mc.attach(scene(10000), "daily", rows([10000] * 40, last=H - 6), H * 3600))
        self.assertFalse(mc.attach(scene(10000), "daily", rows([10000] * 8), H * 3600))

    def test_nothing_after_the_storys_cutoff(self):
        s = scene(100); self.assertTrue(mc.attach(s, "daily", rows([100] * 30 + [999] * 10, last=H + 10), H * 3600))
        self.assertEqual(s["price_line"]["rows"][-1], [H, 100])

    def test_an_alert_shows_its_average_and_never_a_recap_price(self):
        s = scene(9000); self.assertTrue(mc.attach(s, "alert", rows([20000] * 200 + [9000]), H * 3600))
        c = s["price_line"]; self.assertEqual((c["start"], c["start_name"], len(c["rows"])), (20000, "7-DAY AVERAGE", 169))
        self.assertFalse(mc.attach(scene(11000), "alert", rows([20000] * 33 + [11000] * 5 + [9000] * 2), H * 3600))

    def test_start_line_is_the_cards_own_start_figure(self):
        s = scene(30000, before=20000, label="TOP GAINER"); self.assertTrue(mc.attach(s, "weekly", rows([20000] * 100 + [30000] * 80), H * 3600))
        self.assertEqual((s["price_line"]["start"], s["price_line"]["start_name"], s["price_line"]["span"]), (20000, "START OF WEEK", [H - 168, H]))
        self.assertIn("START OF WEEK", drawn(s, kind="weekly")[0])

    def test_an_older_plan_with_candles_still_draws_a_line_of_its_closes(self):
        old = dict(scene(9000), candles=dict(kind="daily", size=1, end=H * 3600, rows=[[H - 29 + i, 1, 2, 0, 9000 + i, 5] for i in range(30)], ma=[None] * 30))
        self.assertEqual(mc.chart(old)["rows"][-1], [H, 9029])
        old["after"] = 9029; self.assertEqual(drawn(old)[1], [[[H - 29 + i, 9000 + i] for i in range(30)]])

    def test_card_draws_at_every_moment_and_is_never_still(self):
        for prices in ([10000] * 40, [5_000_000 + i * 90_000 for i in range(40)], [40 + i % 3 for i in range(40)]):
            s = scene(prices[-1], before=prices[0] or 1); self.assertTrue(mc.attach(s, "daily", rows(prices), H * 3600))
            im, geo = v2.card_static({}, s)
            for t in (0, .3, 1, 6): self.assertEqual(v2.draw_card_dynamic(im, geo, s, t, False).size, im.size)
            pics = [v2.draw_card_dynamic(im, geo, s, 2 + i * .5, False).tobytes() for i in range(7)]
            self.assertTrue(all(a != b for a, b in zip(pics, pics[1:])))

    def test_the_voice_lights_the_tag(self):
        s = scene(11000); self.assertTrue(mc.attach(s, "daily", rows([20000] * 33 + [11000] * 7), H * 3600))
        card, geo = v2.card_static({}, s)
        dark = v2.draw_card_dynamic(card, geo, s, 4.0, False, [])
        lit = v2.draw_card_dynamic(card, geo, s, 4.0, False, [(3.9, "after")])
        tag = mc.draw(dark.copy(), geo["line_box"], s["price_line"], 1.0, v2.font)["tag"]
        self.assertNotEqual(dark.crop(tuple(map(int, tag))).tobytes(), lit.crop(tuple(map(int, tag))).tobytes())


class TrueExtreme(unittest.TestCase):
    """Dec 26 on air: "now about 11 gold. That is its daily high", under a line that had been at 25 gold the night before."""
    def go(self, prices, after, voice, kind="daily"):
        s = dict(scene(after, before=78000, label="TOP GAINER"), metric="+46%", voice=voice)
        self.assertTrue(mc.attach(s, kind, rows(prices), H * 3600)); return s, mc.true_extreme(s, kind, produce.speech_gold)

    def test_a_peak_the_sparkline_missed_takes_the_claim_back(self):
        s, changed = self.go([78000] * 20 + [257600] * 2 + [114100] * 8, 114100, "X rose, to 11 gold, 41 silver. That is its daily high.")
        self.assertTrue(changed); self.assertEqual(s["voice"], "X rose, to 11 gold, 41 silver. It touched 25 gold, 76 silver in those 24 hours.")
        import sys, pathlib; sys.path.append(str(pathlib.Path(__file__).resolve().parent.parent / "studio3d"))
        import show_script as S, show_verdicts as V
        self.assertEqual(S.after_hook("daily", s), "The day's biggest gainer, now 11 gold, 41 silver. It touched 25 gold, 76 silver in those 24 hours.")
        s["spark"] = [7, 8, 9, 114100]
        self.assertIsNone(V.extreme("daily", s)); self.assertEqual(V.rule("daily", s)[0], "sell_thin")
        self.assertEqual(V.extreme("daily", {k: v for k, v in s.items() if k != "price_line"}), ("daily", "high"))   # no line: as before

    def test_a_small_step_past_it_only_drops_the_words(self):
        s, changed = self.go([78000] * 20 + [120000] * 2 + [114100] * 8, 114100, "X rose. That is its daily high.")
        self.assertTrue(changed); self.assertEqual(s["voice"], "X rose.")

    def test_a_low_an_hour_ago_is_not_now(self):
        """Dec 27 on air: Fel Crystal, "Now about 18 gold. That is its daily low.", an hour after 17g 40s."""
        s, changed = self.go([206800] * 8 + [190000] * 18 + [177500, 177400, 174900, 174000, 177400], 177499, "Fel Crystal fell 17 percent. Now about 18 gold. That is its daily low.")
        self.assertTrue(changed); self.assertEqual(s["voice"], "Fel Crystal fell 17 percent. Now about 18 gold.")

    def test_a_real_high_or_low_stays(self):
        for prices, after, voice in (([78000] * 20 + [114500] + [114100] * 8, 114100, "X rose. That is its daily high."),
                                     ([78000] * 20 + [50100] * 9, 50100, "X fell. That is its daily low."), ([78000] * 20 + [50100] * 9, 50100, "X fell.")):
            s, changed = self.go(prices, after, voice); self.assertFalse(changed); self.assertEqual(s["voice"], voice)

    def test_the_low_and_the_french_line(self):
        s, _ = self.go([78000] * 20 + [30000] * 2 + [50100] * 8, 50100, "X fell. That is its daily low.")
        self.assertEqual(s["voice"], "X fell. It dipped to 3 gold in those 24 hours.")
        s, _ = self.go([78000] * 20 + [257600] * 2 + [114100] * 8, 114100, "X monte. C'est son plus haut de la semaine.")
        self.assertEqual(s["voice"], "X monte.")


if __name__ == "__main__": unittest.main()
