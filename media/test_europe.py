"""Europe in the shows (media/europe.py, media/ROADMAP.md F6)."""
import datetime as dt, unittest
import europe as eu, produce as P

T = 1797818400                       # a snapshot on the hour
NOW = dt.datetime.fromtimestamp(T + 1800, dt.timezone.utc)
FMT = dict(name=P.name, gold=P.gold, speech_gold=P.speech_gold)
CAT = {"13444": ["Major Mana Potion"], "12360": ["Arcanite Bar"], "2589": ["Linen Cloth"]}
H = T // 3600


def row(now, ago, avg=None, sold=200, listed=40):
    return [now - 100, now, listed, 10, ago, avg or ago, sold]


def setup(items, lag=0):
    """items: id -> (price now, price 24 h ago, 7-day avg). History with the reference hour and a newest hour `lag` old."""
    latest = {"t": T, "items": {i: row(n, a, w) for i, (n, a, w) in items.items()}}
    hist = {i: [[H - 30, a, a, 30, 5], [H - 24, a, a, 30, 5], [H - lag, n, n, 30, 5]] for i, (n, a, w) in items.items()}
    return latest, (lambda item: hist.get(str(item), []))


class Europe(unittest.TestCase):
    def test_biggest_move_that_held(self):
        latest, hist = setup({"13444": (92000, 60000, 62000), "12360": (150000, 260000, 250000), "2589": (13000, 12000, 12000)})
        s = eu.scene(latest, hist, CAT, NOW, FMT)
        self.assertEqual((s["label"], s["title"], s["metric"], s["tone"]), ("EUROPE", "Major Mana Potion", "+53%", "up"))
        self.assertEqual((s["before"], s["after"], s["before_key"], s["after_key"]), (60000, 92000, "24H AGO", "NOW"))
        self.assertEqual(s["voice"], "Over in Europe, PvP Horde side: Major Mana Potion rose 53 percent in 24 hours, to 9 gold, 20 silver.")
        self.assertNotIn("item", s)   # the daily's candle charts read the US house
        s = eu.scene(latest, hist, CAT, NOW, FMT, skip={"13444"})
        self.assertEqual((s["title"], s["metric"]), ("Arcanite Bar", "-42%"))
        self.assertIn("fell 42 percent in 24 hours, to 15 gold.", s["voice"])

    def test_history_lags_a_few_hours(self):
        latest, hist = setup({"13444": (92000, 60000, 62000)}, lag=3)
        self.assertIsNotNone(eu.scene(latest, hist, CAT, NOW, FMT))
        latest, hist = setup({"13444": (92000, 60000, 62000)}, lag=6)
        self.assertIsNone(eu.scene(latest, hist, CAT, NOW, FMT))                  # history too old to check

    def test_no_card_on_weak_moves(self):
        self.assertIsNone(eu.scene(*setup({"13444": (70000, 60000, 60000)}), CAT, NOW, FMT))   # under 20%
        self.assertIsNone(eu.scene(*setup({"13444": (92000, 60000, 90000)}), CAT, NOW, FMT))   # the week says it's normal
        latest, hist = setup({"13444": (92000, 60000, 62000)}); latest["items"]["13444"] = row(92000, 60000, 62000, sold=4)
        self.assertIsNone(eu.scene(latest, hist, CAT, NOW, FMT))                               # barely sells
        latest, hist = setup({"13444": (92000, 60000, 62000)}); latest["t"] = T - 6 * 3600
        self.assertIsNone(eu.scene(latest, hist, CAT, NOW, FMT))                               # old snapshot
        latest, _ = setup({"13444": (92000, 60000, 62000)})
        spiked = lambda item: [[H - 24, 60000, 60000, 30, 5], [H, 70000, 70000, 30, 5]]
        self.assertIsNone(eu.scene(latest, spiked, CAT, NOW, FMT))                             # history disagrees
        wrong_ref = lambda item: [[H - 24, 45000, 45000, 30, 5], [H, 92000, 92000, 30, 5]]
        self.assertIsNone(eu.scene(latest, wrong_ref, CAT, NOW, FMT))                          # other 24 h reference

    def test_the_daily_reads_the_eu_files(self):
        latest, hist = setup({"13444": (92000, 60000, 62000)})
        files = {"eu/items.json": CAT, "eu/latest/113.json": latest,
                 "eu/h64/113/%d.json" % (13444 % 64): {"items": {"13444": {"h": hist("13444")}}}}
        sc = P.europe_card(lambda f: files[f], NOW)(set())
        self.assertEqual((sc["label"], sc["title"]), ("EUROPE", "Major Mana Potion"))


if __name__ == "__main__":
    unittest.main()
