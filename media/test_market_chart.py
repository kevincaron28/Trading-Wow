import unittest
import market_chart as mc, broadcast_v2 as v2

H = 500_000
def rows(prices, last=H, **kw): return [[last - len(prices) + 1 + i, p - 5, p, 100 + i, 9, 3, p + 20] for i, p in enumerate(prices)]
def scene(after, before=20000): return dict(label="TOP FALLER", title="Death Lotus", metric="−41%", tone="down", before=before, after=after,
    before_label="2g", after_label="1g", note="Estimated sales/day: 10", voice="x", before_key=None, after_key=None)


class Chart(unittest.TestCase):
    def test_candles_follow_the_app(self):
        c = mc.candles([[H, 90, 100, 7, 1, 0, 400], [H - 1, 95, 110, 5, 1, 0, 120]], H * 3600)
        self.assertEqual(c, [[H - 1, 110, 120, 95, 110, 5], [H, 110, 150, 90, 100, 7]])   # opens at the last close; the wick stops at 1.5x

    def test_nothing_after_the_storys_cutoff(self):
        self.assertEqual(mc.candles(rows([100] * 30, last=H + 10), H * 3600)[-1][0], H)

    def test_four_hour_candles_end_at_the_cutoff(self):
        c = mc.candles(rows(list(range(1000, 1040))), H * 3600, 4)
        self.assertEqual((c[-1][0], c[-1][4], len(c)), (H - 3, 1039, 10))

    def test_a_price_the_rows_do_not_give_gets_no_candles(self):
        s = scene(15000); self.assertFalse(mc.attach(s, "daily", rows([10000] * 40), H * 3600)); self.assertNotIn("candles", s)

    def test_old_data_gets_no_candles(self):
        self.assertFalse(mc.attach(scene(10000), "daily", rows([10000] * 40, last=H - 6), H * 3600))

    def test_a_recap_price_is_marked_when_the_last_hour_differs(self):
        s = scene(11000); self.assertTrue(mc.attach(s, "daily", rows([20000] * 33 + [11000] * 5 + [9000] * 2), H * 3600))
        self.assertEqual((s["candles"]["level"], s["candles"]["level_name"], s["candles"]["rows"][-1][4]), (11000, "END OF DAY PRICE", 9000))

    def test_an_alert_shows_its_average_and_never_a_recap_price(self):
        s = scene(9000); self.assertTrue(mc.attach(s, "alert", rows([20000] * 60 + [9000]), H * 3600)); self.assertEqual(s["candles"]["level_name"], "7-DAY AVERAGE")
        self.assertFalse(mc.attach(scene(11000), "alert", rows([20000] * 33 + [11000] * 5 + [9000] * 2), H * 3600))

    def test_card_draws_at_every_moment(self):
        for prices in ([10000] * 40, [5_000_000 + i * 90_000 for i in range(40)], [40 + i % 3 for i in range(40)]):
            s = scene(prices[-1]); self.assertTrue(mc.attach(s, "daily", rows(prices), H * 3600))
            im, geo = v2.card_static({}, s)
            for t in (0, .3, 1, 6): self.assertEqual(v2.draw_card_dynamic(im, geo, s, t, False).size, im.size)


if __name__ == "__main__": unittest.main()
