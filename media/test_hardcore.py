"""Hardcore from day one (media/hardcore.py, media/ROADMAP.md F1)."""
import datetime as dt, unittest
import hardcore as hc, produce as P

FMT = dict(name=P.name, gold=P.gold, speech_gold=P.speech_gold)
OPEN_H = int(hc.OPENS.timestamp()) // 3600
CAT = {"13444": ["Major Mana Potion"], "12360": ["Arcanite Bar"], "2589": ["Linen Cloth"]}
META = {"houses": [{"id": 113, "realm": "pvp", "faction": "horde"}, {"id": 126, "realm": "hc", "faction": "alliance"},
                   {"id": 127, "realm": "hc", "faction": "horde"}]}


def at(days, hours=0):
    return hc.OPENS + dt.timedelta(days=days, hours=hours)


def row(market, sold=200, listed=40):
    return [market - 100, market, listed, 10, market, market, sold]


def setup(prices, now, opens=None, first_hour=1, listed_first=20):
    """latest file and history for items -> (opening, now) prices."""
    t = int(now.timestamp()) // 3600 * 3600
    latest = {"t": t, "items": {i: row(p[1]) for i, p in prices.items()}}
    hist = {i: [[OPEN_H + first_hour, p[0] - 50, p[0], listed_first, 5], [t // 3600, p[1] - 50, p[1], 40, 10]] for i, p in prices.items()}
    return latest, (lambda item: hist.get(str(item), []))


class Hardcore(unittest.TestCase):
    def test_launch_week_only(self):
        self.assertIsNone(hc.day(at(0, -1)))
        self.assertEqual(hc.day(at(0)), 1)
        self.assertEqual(hc.day(at(2, 5)), 3)
        self.assertEqual(hc.day(at(6, 23)), 7)
        self.assertIsNone(hc.day(at(7)))
        self.assertEqual(hc.OPENS.isoformat(), "2027-02-04T23:00:00+00:00")   # 3 PM PST

    def test_horde_house_first(self):
        self.assertEqual(hc.house(META), (127, "horde"))
        self.assertEqual(hc.house({"houses": [{"id": 126, "realm": "hc", "faction": "alliance"}]}), (126, "alliance"))
        self.assertIsNone(hc.house({"houses": [{"id": 113, "realm": "pvp", "faction": "horde"}]}))
        self.assertIsNone(hc.house(None))

    def test_the_biggest_move_since_opening_leads(self):
        now = at(2, 3)
        latest, hist = setup({"13444": (40000, 92000), "12360": (300000, 150000), "2589": (12000, 13000)}, now)
        s = hc.scene(latest, hist, CAT, now, FMT)
        self.assertEqual(s["label"], "HARDCORE WEEK"); self.assertEqual(s["title"], "Major Mana Potion")
        self.assertEqual(s["metric"], "+130%"); self.assertEqual(s["tone"], "up")
        self.assertEqual((s["before"], s["after"], s["before_key"], s["after_key"]), (40000, 92000, "OPENING HOUR", "NOW"))
        self.assertEqual(s["voice"], "Hardcore, day three. Major Mana Potion opened at 4 gold. Now it's 9 gold, 20 silver. "
                                     "It more than doubled since the doors opened.")
        self.assertNotIn("item", s)   # the daily's candle charts read the PvP house, not Hardcore's
        self.assertEqual(s["icon_item"], "13444")
        s = hc.scene(latest, hist, CAT, now, FMT, skip={"13444"})
        self.assertEqual((s["title"], s["metric"]), ("Arcanite Bar", "-50%"))
        self.assertIn("It is down 50 percent", s["voice"])

    def test_no_card_outside_the_week_or_on_weak_data(self):
        now = at(1)
        prices = {"13444": (40000, 92000)}
        latest, hist = setup(prices, now)
        self.assertIsNotNone(hc.scene(latest, hist, CAT, now, FMT))
        self.assertIsNone(hc.scene(*setup(prices, at(8)), CAT, at(8), FMT))                       # after the week
        stale, _ = setup(prices, now); stale["t"] -= 6 * 3600
        self.assertIsNone(hc.scene(stale, hist, CAT, now, FMT))                                    # old snapshot
        self.assertIsNone(hc.scene(*setup(prices, now, first_hour=7), CAT, now, FMT))              # no opening hour price
        self.assertIsNone(hc.scene(*setup(prices, now, listed_first=2), CAT, now, FMT))            # opened on 2 listings
        self.assertIsNone(hc.scene(*setup({"13444": (40000, 46000)}, now), CAT, now, FMT))         # under 25%
        thin, _ = setup(prices, now); thin["items"]["13444"] = row(92000, sold=3)
        self.assertIsNone(hc.scene(thin, hist, CAT, now, FMT))                                     # barely sells
        moved, _ = setup(prices, now); moved["items"]["13444"] = row(95000)
        self.assertIsNone(hc.scene(moved, hist, CAT, now, FMT))                                    # not this snapshot's price

    def test_the_daily_carries_the_card_in_launch_week(self):
        calls = []
        card = P.hardcore_card(lambda f: calls.append(f) or {}, CAT, at(-1))
        self.assertIsNone(card); self.assertEqual(calls, [])          # before Feb 4 nothing extra is even read
        now = at(1, 2)
        latest, hist = setup({"13444": (40000, 92000)}, now)
        files = {"meta.json": META, "latest/127.json": latest,
                 "h64/127/%d.json" % (13444 % 64): {"items": {"13444": {"h": hist("13444")}}}}
        sc = P.hardcore_card(lambda f: files[f], CAT, now)(set())
        self.assertEqual((sc["label"], sc["metric"], sc["hardcore_day"]), ("HARDCORE WEEK", "+130%", 2))
        self.assertIsNone(P.hardcore_card(lambda f: {"houses": []} if f == "meta.json" else files[f], CAT, now)(set()))


if __name__ == "__main__":
    unittest.main()
