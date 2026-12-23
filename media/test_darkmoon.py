"""Darkmoon Faire week (media/darkmoon.py, media/ROADMAP.md W11, with the event calendar F4)."""
import datetime as dt, json, os, pathlib, tempfile, unittest
import darkmoon as dm, produce as P

T = 1797818400                       # Dec 21 2026 03:00 UTC
NOW = dt.datetime.fromtimestamp(T + 1800, dt.timezone.utc)
H = T // 3600
FMT = dict(name=P.name, gold=P.gold, speech_gold=P.speech_gold)
CAT = {"19277": ["Portals Deck"], "19279": ["Three of Portals"], "19228": ["Beasts Deck"]}
SPAN = {"start": "2026-12-20", "end": "2026-12-26", "source": "https://worldofwarcraft.blizzard.com/news/1"}
EVENT = {"id": "darkmoon-faire", "spans": [SPAN], "items": [19228, 19277, 19279]}


def row(market, sold=20, listed=30):
    return [market - 100, market, listed, 10, market, market, sold]


def setup(prices):
    latest = {"t": T, "items": {i: row(p, s) for i, (p, s) in prices.items()}}
    hist = {i: [[H, p, p, 30, 10]] for i, (p, _) in prices.items()}
    return latest, (lambda item: hist.get(str(item), []))


class Darkmoon(unittest.TestCase):
    def test_busiest_card_on_posted_days(self):
        latest, hist = setup({"19279": (22595, 65), "19277": (299900, 1), "19228": (1089998, 4)})
        s = dm.scene(latest, hist, CAT, NOW, FMT, EVENT)
        self.assertEqual((s["label"], s["title"], s["metric"]), ("DARKMOON CARDS", "Beasts Deck", "108g 99s 98c"))
        self.assertEqual(s["voice"], "Darkmoon Faire week, card collectors. Beasts Deck is at 109 gold, with 4 sold in the last day.")
        self.assertEqual(dm.scene(latest, hist, CAT, NOW, FMT, EVENT, skip={"19228"})["title"], "Three of Portals")  # the deck sold once

    def test_no_card_without_blizzard_dates(self):
        latest, hist = setup({"19279": (22595, 65)})
        self.assertIsNone(dm.scene(latest, hist, CAT, NOW, FMT, dict(EVENT, spans=[])))                         # no dates posted
        self.assertIsNone(dm.scene(latest, hist, CAT, NOW, FMT, dict(EVENT, spans=[dict(SPAN, source="")])))     # no source
        self.assertIsNone(dm.scene(latest, hist, CAT, NOW + dt.timedelta(days=9), FMT, EVENT))                   # after the span
        os.environ["GOLDCANDLE_DARKMOON"] = "off"
        try: self.assertIsNone(dm.scene(latest, hist, CAT, NOW, FMT, EVENT))
        finally: del os.environ["GOLDCANDLE_DARKMOON"]

    def test_the_shipped_calendar_has_no_faire_dates_yet(self):
        e = dm.calendar()
        self.assertEqual(e["spans"], [])
        self.assertIn(19277, e["items"])
        self.assertIsNone(P.darkmoon_card(lambda f: {}, CAT, NOW))   # off the Faire's days: no card, no file read

    def test_the_daily_reads_latest_on_faire_days(self):
        latest, hist = setup({"19279": (22595, 65)})
        files = {"latest/113.json": latest, "h64/113/%d.json" % (19279 % 64): {"items": {"19279": {"h": hist("19279")}}}}
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d) / "events.json"
            path.write_text(json.dumps({"events": [EVENT]}))
            old = dm.CALENDAR; dm.CALENDAR = path
            try:
                dm.calendar.__defaults__ = (path,)
                self.assertEqual(P.darkmoon_card(lambda f: files[f], CAT, NOW)(set())["title"], "Three of Portals")
            finally:
                dm.CALENDAR = old; dm.calendar.__defaults__ = (old,)


if __name__ == "__main__":
    unittest.main()
