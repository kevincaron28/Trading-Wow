"""The daily that opens on Blizzard's news (media/daily_news.py): when it does, what it says, and that nothing else changes."""
import datetime as dt, json, os, pathlib, sys, unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "studio3d")]
import daily_news as dn, news, produce as P, thumbnail, wowhead  # noqa: E402
import show_script as S  # noqa: E402

UTC = dt.timezone.utc
FIX = HERE / "fixtures" / "news-lead-2026-12-23"
NOW = dt.datetime(2026, 12, 23, 15, 7, tzinfo=UTC)
CAT = {"3824": ["Shadow Oil"], "12217": ["Dragonbreath Chili"], "3829": ["Frost Oil"]}
CHILI, ARCANUM, ROGUE = "2026-12-22-w384329", "2026-12-22-w384328", "2026-12-22-w384327"
H0 = int(dt.datetime(2026, 12, 22, 20, tzinfo=UTC).timestamp()) // 3600
H1 = int(NOW.timestamp()) // 3600


def hist(before, after): return [[h, 0, before if h <= H0 else after] for h in range(H0 - 5, H1 + 1)]


def files(prices=None, indexes=None, sold=80):
    """The public files the opening reads. prices: item -> (at the news, now)."""
    prices = prices or {}
    def get(f):
        if f == "latest/113.json": return {"items": {i: [0, p[1], 50, 0, 0, 0, sold] for i, p in prices.items()}}
        if f == "index/113.json": return {"indexes": indexes or {}}
        k = int(f.split("/")[-1].split(".")[0]); return {"items": {i: {"h": hist(*p)} for i, p in prices.items() if int(i) % 64 == k}}
    return get


INDEXES = {"gl100": {"hourly": [[H0, 100.0], [H1, 98.7]]}, "herbs": {"hourly": [[H0, 50.0], [H1, 53.0]]}, "ores": {"hourly": [[H0, 40.0], [H1, 40.2]]}}


class Base(unittest.TestCase):
    def setUp(self):
        import shutil, tempfile
        self.fix = pathlib.Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.fix)
        for f in list(FIX.iterdir()) + list((HERE / "fixtures").glob("wowhead-article-2026-12-22-*.html")): shutil.copy(f, self.fix / f.name)
        env = mock.patch.dict(os.environ, {dn.SWITCH: "on", "GOLDCANDLE_LENGTH": "short"}); env.start(); self.addCleanup(env.stop)

    def lead(self, get, made=None, now=NOW, snapshot=None): return P.news_lead(get, CAT, now, made, self.fix, snapshot)
    def daily(self): return json.loads((FIX / "daily.json").read_text())


class WhatItSays(Base):
    def test_the_item_the_news_is_about(self):
        s = self.lead(files({"12217": (1200, 960), "3824": (12000, 11000)}))
        self.assertEqual((s["title"], s["metric"], s["tone"]), ("Dragonbreath Chili nerfed", "−20%", "down"))
        self.assertEqual(s["hook"], "Dragonbreath Chili nerfed, and it's down 20 percent since.")
        self.assertEqual(s["voice"], "Blizzard nerfed Dragonbreath Chili and Oil Consumables. Four items no longer scale with "
                                     "spell power. Since then, Shadow Oil is down 8.3 percent.")
        s = self.lead(files({"12217": (1200, 960)}))
        self.assertTrue(s["voice"].endswith("spell power. Dragonbreath Chili now trades near 9 silver, 60 copper."), s["voice"])
        # the real Dec 23 moves: the item in the headline leads, the bigger ones follow
        s = self.lead(files({"12217": (1000, 937), "3829": (3440, 5065), "3824": (10000, 7170)}))
        self.assertEqual((s["metric"], s["hook"]), ("−6.3%", "Dragonbreath Chili nerfed, and it's down 6.3 percent since."))
        self.assertTrue(s["voice"].endswith("Since then, Frost Oil is up 47 percent and Shadow Oil is down 28 percent."), s["voice"])
        s = self.lead(files({"12217": (1000, 1000), "3829": (3440, 5065)}))
        self.assertEqual((s["metric"], s["hook"]), ("NERF", "Dragonbreath Chili nerfed, and Frost Oil is up 47 percent since."))
        self.assertIn("not why", s["note"])

    def test_prices_stop_at_the_dailys_own_snapshot(self):
        # the cards say "prices as of" the daily's snapshot, so a later hour is not read
        h = hist(1200, 1000); h[-1][2] = h[-2][2] = 600; base = files({"12217": (1200, 1000)})
        get = lambda f: {"items": {"12217": {"h": h}}} if f == f"h64/113/{12217 % 64}.json" else base(f)
        self.assertEqual(self.lead(get)["metric"], "−50%")
        self.assertEqual(self.lead(get, snapshot=(H1 - 3) * 3600)["metric"], "−17%")

    def test_no_item_moved_reads_the_indexes(self):
        s = self.lead(files({}, INDEXES))
        self.assertEqual((s["title"], s["metric"]), ("Dragonbreath Chili nerfed", "NERF"))
        self.assertTrue(s["voice"].endswith("Since then, herbs are up 6 percent, and the GoldCandle one hundred is down 1.3 percent."))
        self.assertEqual(s["hook"], "Dragonbreath Chili nerfed. Here's what prices did since.")

    def test_no_prices_still_tells_the_news(self):
        s = self.lead(files()); self.assertNotIn("Since then", s["voice"]); self.assertEqual(s["hook"], "Dragonbreath Chili nerfed, and today's biggest movers.")

    def test_an_item_that_hardly_sells_or_one_odd_hour_is_no_move(self):
        self.assertNotIn("move", self.lead(files({"12217": (1200, 960)}, sold=2)))
        at = dt.datetime(2026, 12, 22, 20, 31, tzinfo=UTC)
        self.assertIsNone(dn.item_move(hist(1200, 1210)[:-1] + [[H1, 0, 600]], at, NOW))
        self.assertIsNone(dn.item_move([[H0, 0, 1200], [H1 - 6, 0, 900], [H1 - 5, 0, 900]], at, NOW))   # no price now

    def test_news_told_the_day_before_is_still_true(self):
        self.assertEqual(dn.news_line("Mage buffs", "Mage players, buffs are on the way with tomorrow's weekly reset. More.", [{}]), "Blizzard announced Mage buffs.")
        self.assertEqual(dn.news_line("Rogue nerfs", "Rogue players, nerfs just went live.", [{}]), "Rogue players, nerfs went live.")
        self.assertEqual(dn.WHEN.sub("", "Mage buffs tomorrow"), "Mage buffs"); self.assertEqual(dn.WHEN.sub("", "Rogue nerfs now"), "Rogue nerfs")


class WhenItOpensOnNews(Base):
    def test_only_a_story_that_had_its_short(self):
        get = files({}, INDEXES)
        self.assertEqual(self.lead(get, {ROGUE})["title"], "Rogue nerfs")
        self.assertEqual(self.lead(get, {ROGUE, ARCANUM})["title"], "Arcanum of Rapidity buffed")
        self.assertIsNone(self.lead(get, set()))

    def test_a_fresh_story_is_left_to_its_own_short_and_an_old_one_is_over(self):
        at = dt.datetime(2026, 12, 22, 20, 31, 2, tzinfo=UTC)
        self.assertEqual(self.lead(files(), now=at + dt.timedelta(hours=2, minutes=50))["title"], "Arcanum of Rapidity buffed")
        self.assertIsNone(self.lead(files(), now=at + dt.timedelta(hours=28)))
        # every story gets one daily: what one evening leaves out, the next one takes
        due = lambda now: dn._due(at, now); day = dt.timedelta(days=1)
        for h in range(0, 24): self.assertGreaterEqual(due(at + dt.timedelta(hours=h)) + due(at + dt.timedelta(hours=h) + day), 1)

    def test_no_news_or_a_source_down_is_the_usual_daily(self):
        (self.fix / "wowhead-forever.xml").write_text("<rss><channel></channel></rss>"); self.assertIsNone(self.lead(files()))
        (self.fix / "wowhead-forever.xml").unlink(); (self.fix / "forum-groups_blizzard-tracker_posts.json").unlink()
        self.assertIsNone(self.lead(files()))

        def down(f): raise OSError("down")
        self.setUp(); self.assertIsNone(self.lead(down))

    def test_the_forum_post_itself(self):
        post = json.loads((HERE / "fixtures" / "forum-post-31387334.json").read_text()); pid = post["id"]
        at = news.when(post["created_at"])
        row = dict(id=pid, topic_id=post["topic_id"], topic_title="WoW: Forever Hotfixes - December 18, 2026", created_at=post["created_at"], category_id=352, post_number=post["post_number"])
        (self.fix / "forum-groups_blizzard-tracker_posts.json").write_text(json.dumps({"posts": [row]}))
        (self.fix / f"forum-posts_{pid}.json").write_text(json.dumps(post))
        s = self.lead(files(), {at.date().isoformat()}, at + dt.timedelta(hours=12))
        self.assertEqual(s["title"], "New hotfixes"); self.assertIsNone(s["news"]["wowhead"])
        self.assertTrue(s["voice"].startswith("Blizzard posted new hotfixes for WoW Forever."), s["voice"])

    def test_the_switch_follows_the_test_dates(self):
        t = [dict(switch=dn.SWITCH, start="2027-01-01", end="2027-01-07")]
        at = lambda *a: dt.datetime(*a, tzinfo=UTC)
        self.assertFalse(dn.on(at(2027, 1, 1, 4), "test", t)); self.assertTrue(dn.on(at(2027, 1, 1, 22, 35), "test", t))
        self.assertTrue(dn.on(at(2027, 1, 8, 3), "test", t)); self.assertFalse(dn.on(at(2027, 1, 8, 22, 35), "test", t))
        self.assertFalse(dn.on(at(2027, 1, 2), "off", t)); self.assertFalse(dn.on(at(2027, 1, 2), "test", []))
        with mock.patch.dict(os.environ, {dn.SWITCH: "off"}): self.assertIsNone(P.news_lead(lambda f: 1 / 0, CAT, NOW))   # reads nothing


class TheShow(Base):
    def show(self, lead):
        ep = self.daily()
        if lead: ep["news_lead"] = lead
        show = S.build({"daily": ep}); S.check(show, {"daily": ep}); return ep, show["beats"]

    def test_news_first_then_the_same_market_stories(self):
        for get in (files({"12217": (1200, 960), "3824": (12000, 11000)}), files({}, INDEXES), files()):
            lead = self.lead(get); _, was = self.show(None); ep, now = self.show(lead)
            self.assertEqual([b["speaker"] for b in now[:3]], ["grix", "grix", "fenwick"])
            self.assertEqual((now[0]["voice"], now[0]["strap"], now[2]["strap"]), (lead["hook"], "BLIZZARD NEWS", "BLIZZARD NEWS"))
            titles = lambda beats: [b["scene"]["title"] for b in beats if b["role"] == "story" and b["scene"].get("label") != dn.LABEL]
            self.assertEqual(titles(now), titles(was))                           # no market story is dropped for it
            self.assertEqual(now[3]["scene"]["title"], ep["scenes"][0]["title"])
            self.assertIn("more than doubled", now[3]["voice"])                  # the hook didn't say its figure, so the story does
            self.assertFalse([b for b in now if b["role"] == "verdict" and b["scene"].get("label") == dn.LABEL])   # no call on Blizzard's news

    def test_the_daily_without_news_is_word_for_word_the_same_length_rules(self):
        self.assertEqual(S.target({"daily": self.daily()}, "short"), S.MORE_LENGTH["daily"][0])
        self.assertEqual(S.hard_max("short", {"daily": {**self.daily(), "news_lead": {}}}), S.MORE_LENGTH["daily"][1])

    def test_title_and_description(self):
        ep = self.daily(); ep["news_lead"] = self.lead(files({"12217": (1200, 960)}))
        self.assertEqual(thumbnail.title(ep), "Gold News | Dragonbreath Chili nerfed: price drops 20% since | WoW Forever, Dec 23")
        text = P.metadata(ep)["youtube"]["description"]
        self.assertIn("https://www.wowhead.com/news=384329/forever", text); self.assertIn("Major Rejuvenation Potion", text)
        self.assertNotIn("Blizzard", P.metadata(self.daily())["youtube"]["title"])


if __name__ == "__main__":
    unittest.main()
