"""Varied story sentences for raid prep, price alerts and Blizzard news (media/ROADMAP.md item 38, Dec 21).

Each card walks two or three sentence shapes, one per day (produce.shape). Over 14 days in a row: every shape says only
figures that are on its card, no shape has more words than the first shape (the line the show was timed with), two days
in a row never read the same, and the news count stays in the "N changes are listed" words show_script.news_count reads."""
import datetime as dt, re, sys, pathlib, unittest
import produce as P, news
from test_script_polish import full, CAT as RCAT, END
import test_news as TN
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "studio3d"))
import show_script as S

UTC = dt.timezone.utc
DAYS = [(dt.date(2026, 12, 17) + dt.timedelta(days=i)) for i in range(14)]
NUM = re.compile(r"\d+(?:\.\d+)?")
ADVICE = ("buy now", "sell now", "you should", "invest", "guaranteed")


def first_shape(make):
    """The same episode with every card on its first shape (the wording before item 38)."""
    keep = P.shape; P.shape = lambda key, slot, n: 0
    try:
        return make()
    finally:
        P.shape = keep


def raid(key):
    keep = P.check_recap; P.check_recap = lambda *a, **k: None
    try:
        return P.recap_episode(full(), RCAT, "raid", key, dt.datetime(2026, 12, 17, 15, tzinfo=UTC))
    finally:
        P.check_recap = keep


def alert(key):
    now = dt.datetime.fromisoformat(key + "T22:00:00+00:00")
    return P.alert_episode({"t": now.timestamp(), "items": {"1": [10, 40000, 50, 4, 35000, 20000, 300]}}, RCAT, key, now)


def news_ep(key, posts=None, title=TN.TITLE):
    day = key
    rows = [TN.row(3, at=f"{day}T19:00:00Z", title=title)]
    src = posts or TN.POSTS
    loader = lambda pid: dict(src[pid], created_at=f"{day}T19:00:00Z") if pid in src else None
    return news.news_episode(TN.tracker(*rows), loader, TN.CAT, TN.PRICES, key, dt.datetime.fromisoformat(day + "T19:30:00+00:00"),
                             P.base_episode, P.gold, P.speech_gold, shape=P.shape)


def letter(key):
    cooked = "<p>We want to share our plans for Phase 2, which opens on January 13 with new raids and recipes.</p>"
    return news_ep(key, {3: dict(TN.POSTS[3], cooked=cooked)}, title="A Letter From the WoW Forever Team")


def card_numbers(scene):
    return set(NUM.findall(" ".join(str(v) for v in scene.values() if isinstance(v, (str, int, float))) + " 24 7"))


class StoryShapes(unittest.TestCase):
    def walk(self, make, name):
        said = {}
        for i, d in enumerate(DAYS):
            key = d.isoformat(); ep = make(key); base = first_shape(lambda: make(key))
            self.assertIsNotNone(ep, (name, key))
            self.assertEqual([s["label"] for s in ep["scenes"]], [s["label"] for s in base["scenes"]], (name, key))
            for k, (s, b) in enumerate(zip(ep["scenes"], base["scenes"])):
                v = s["voice"]
                for n in NUM.findall(v): self.assertIn(n, card_numbers(s), (name, key, v))
                self.assertEqual(sorted(NUM.findall(v)), sorted(NUM.findall(b["voice"])), (name, key, v, b["voice"]))   # same figures
                self.assertLessEqual(len(v.split()), len(b["voice"].split()), (name, key, v, b["voice"]))              # never longer
                for w in ADVICE: self.assertNotIn(w, v.lower())
                said.setdefault(k, []).append((i, s["label"], v))
        return said

    def assert_varied(self, said, name, only=None):
        for k, lines in said.items():
            if only is not None and k not in only: continue
            for (i, label, a), (j, _, b) in zip(lines, lines[1:]):
                self.assertNotEqual(a, b, (name, label, DAYS[i].isoformat()))

    def test_raid_prep(self):
        self.assert_varied(self.walk(raid, "raid"), "raid")

    def test_alert(self):
        said = self.walk(alert, "alert"); self.assert_varied(said, "alert")
        # script research idea 8 (Dec 23): no fixed "Check the auction house" ending, and "seven day average" said once
        for _, _, v in said[1]: self.assertNotIn("Check the auction house", v); self.assertNotIn("seven day average", v.lower())

    def test_news_keeps_its_count_words(self):
        # The change lines are Blizzard's own words (news.spoken), read as posted; only our lines around them vary: the
        # opening scene and the two changes that name an item with our price.
        said = self.walk(news_ep, "news"); self.assert_varied(said, "news", only=(0, 1, 2))
        for d in DAYS:
            ep = news_ep(d.isoformat())
            self.assertEqual(S.news_count(ep), 3)                       # "3 changes are listed" in every shape
            line, card = S.hook(ep); self.assertTrue(line.startswith("3 changes from Blizzard"))

    def test_news_letter(self):
        self.assert_varied(self.walk(letter, "letter"), "letter")

    def test_show_numbers_still_traced(self):
        for d in DAYS[:7]:
            key = d.isoformat()
            for kind, ep in (("raid", raid(key)), ("alert", alert(key)), ("news", news_ep(key))):
                eps = {kind: ep}
                for mode in ("short", "long"):
                    self.assertTrue(S.check(S.build(eps, mode=mode), eps))


if __name__ == "__main__":
    unittest.main()
