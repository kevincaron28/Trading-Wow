"""The daily's ALL RULESETS card (media/rulesets.py)."""
import datetime as dt, unittest
import rulesets as rs, produce as P

T = 1797818400
FMT = dict(name=P.name, gold=P.gold, speech_gold=P.speech_gold)
NOW = dt.datetime.fromtimestamp(T + 1800, dt.timezone.utc)


def row(market, avg=None, sold=300, listed=40):
    return [market - 100, market, listed, 10, market, avg or market, sold]


def snaps(prices, t=T, extra=None):
    out = {}
    for (k, _, _), p in zip(rs.RULESETS, prices):
        items = {"12803": row(p)}
        items.update((extra or {}).get(k, {}))
        out[k] = {"t": t, "items": items}
    return out


CAT = {"12803": ["Living Essence"], "7076": ["Essence of Earth"]}


class Rulesets(unittest.TestCase):
    def test_card_names_every_ruleset_and_the_cheapest(self):
        s = rs.scene(snaps([47734, 62841, 28495, 40005]), CAT, NOW, FMT)
        self.assertEqual(s["label"], "ALL RULESETS"); self.assertEqual(s["metric"], "55% LESS")
        self.assertEqual([r["key"] for r in s["rows"]], ["PvP", "Normal", "RP", "RP-PvP"])
        self.assertEqual([r["best"] for r in s["rows"]], [False, False, True, False])
        self.assertEqual([r["label"] for r in s["rows"]], ["4g 77s 34c", "6g 28s 41c", "2g 84s 95c", "4g 5c"])
        self.assertEqual(s["voice"], "One item across the rulesets, Horde side. Cheapest is RP, where Living Essence costs 2 gold, 85 silver. "
                                     "Priciest is Normal, at 6 gold, 28 silver. That's 55 percent less on RP.")
        self.assertNotIn("item", s)   # add_candles would turn it into a one-house candle card

    def test_small_spreads_and_odd_hours_make_no_card(self):
        self.assertIsNone(rs.scene(snaps([50000, 52000, 48000, 51000]), CAT, NOW, FMT))       # under 15%
        old = snaps([47734, 62841, 28495, 40005]); old["rp"]["t"] = T - 3600                    # not the same hour
        self.assertIsNone(rs.scene(old, CAT, NOW, FMT))
        self.assertIsNone(rs.scene(snaps([47734, 62841, 28495, 40005], t=T - 6 * 3600), CAT, NOW, FMT))   # stale

    def test_the_week_must_agree(self):
        s = snaps([47734, 62841, 28495, 40005]); s["rp"]["items"]["12803"] = row(28495, avg=70000)
        self.assertIsNone(rs.scene(s, CAT, NOW, FMT))   # RP's own week says it's the dearest: one odd hour

    def test_thin_markets_and_skipped_items_stay_out(self):
        s = snaps([47734, 62841, 28495, 40005]); s["normal"]["items"]["12803"] = row(62841, sold=3)
        self.assertIsNone(rs.scene(s, CAT, NOW, FMT))
        self.assertIsNone(rs.scene(snaps([47734, 62841, 28495, 40005]), CAT, NOW, FMT, skip={"12803"}))

    def test_every_price_is_read_again_from_the_history(self):
        seen = []
        s = rs.scene(snaps([47734, 62841, 28495, 40005]), CAT, NOW, FMT, in_snapshot=lambda k, i, r: seen.append(k) or k != "rp")
        self.assertIsNone(s); self.assertIn("rp", seen)

    def test_daily_keeps_the_card_first_of_its_extras(self):
        card = rs.scene(snaps([47734, 62841, 28495, 40005]), CAT, NOW, FMT)
        ep = {"scenes": [dict(label="TOP GAINER", voice="a " * 20), card, dict(label="FLIP OF THE DAY", voice="b " * 40)]}
        P.trim(ep, "daily", [ep["scenes"][2], card])
        self.assertIn(card, ep["scenes"])


if __name__ == "__main__":
    unittest.main()
