"""New on the auction house (media/new_items.py, media/ROADMAP.md F5)."""
import datetime as dt, unittest
import new_items as ni, produce as P

T = 1797818400                       # Dec 21 2026 03:00 UTC, a Sunday evening in Toronto
NOW = dt.datetime.fromtimestamp(T + 1800, dt.timezone.utc)
H = T // 3600
FMT = dict(name=P.name, gold=P.gold, speech_gold=P.speech_gold)
CAT = {"13444": ["Major Mana Potion"], "12360": ["Arcanite Bar"], "2589": ["Linen Cloth"]}


def row(market, sold=200, listed=40):
    return [market - 100, market, listed, 10, market, market, sold]


def setup(items):
    """items: id -> (first price, hours since first seen, price now, sold a day)."""
    new = {"t": T, "items": {i: [H - ago, first] for i, (first, ago, _, _) in items.items()}}
    latest = {"t": T, "items": {i: row(now, sold) for i, (_, _, now, sold) in items.items()}}
    hist = {i: [[H - ago, first, first, 5, 1], [H, now, now, 40, 10]] for i, (first, ago, now, _) in items.items()}
    return new, latest, (lambda item: hist.get(str(item), []))


class NewItems(unittest.TestCase):
    def test_busiest_new_item_leads(self):
        new, latest, hist = setup({"13444": (150000, 50, 92000, 300), "12360": (300000, 30, 260000, 40)})
        s = ni.scene(new, latest, hist, CAT, NOW, FMT)
        self.assertEqual((s["label"], s["title"], s["metric"]), ("NEW THIS WEEK", "Major Mana Potion", "9g 20s"))
        self.assertEqual((s["before"], s["after"], s["before_key"], s["after_key"]), (150000, 92000, "FIRST SEEN", "NOW"))
        self.assertEqual(s["voice"], "New on the auction house this week: Major Mana Potion. It first listed on Friday at 15 gold. "
                                     "Now it's 9 gold, 20 silver, with 300 sold in the last day.")
        self.assertNotIn("item", s)
        self.assertEqual(ni.scene(new, latest, hist, CAT, NOW, FMT, skip={"13444"})["title"], "Arcanite Bar")

    def test_today_and_yesterday(self):
        self.assertEqual(ni.when(H - 1, NOW), "today")
        self.assertEqual(ni.when(H - 26, NOW), "yesterday")

    def test_no_card_on_weak_or_mismatched_data(self):
        args = {"13444": (150000, 50, 92000, 300)}
        new, latest, hist = setup(args)
        self.assertIsNone(ni.scene(*setup({"13444": (150000, 50, 92000, 4)}), CAT, NOW, FMT))       # barely sells
        self.assertIsNone(ni.scene(*setup({"13444": (150000, 200, 92000, 300)}), CAT, NOW, FMT))    # older than a week
        old = dict(new, t=T - 3600); self.assertIsNone(ni.scene(old, latest, hist, CAT, NOW, FMT))  # not the same snapshot
        moved = {"t": T, "items": {"13444": row(95000)}}
        self.assertIsNone(ni.scene(new, moved, hist, CAT, NOW, FMT))                               # not this snapshot's price
        self.assertIsNone(ni.scene(None, latest, hist, CAT, NOW, FMT))                             # no new/ file yet

    def test_the_daily_reads_new_and_latest(self):
        new, latest, hist = setup({"13444": (150000, 50, 92000, 300)})
        files = {"new/113.json": new, "latest/113.json": latest, "h64/113/%d.json" % (13444 % 64): {"items": {"13444": {"h": hist("13444")}}}}
        self.assertEqual(P.new_card(lambda f: files[f], CAT, NOW)(set())["title"], "Major Mana Potion")


if __name__ == "__main__":
    unittest.main()
