import unittest, datetime as dt
import news, wowhead
from produce import base_episode, gold, speech_gold, metadata, news_ticker
UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 21, 19, 30, tzinfo=UTC)

def item(title, desc, at, cat="Forever", n=1):
    return (f"<item><title>{title}</title><link>https://www.wowhead.com/news={384300 + n}/story-{n}</link>"
            f"<description>{desc}&lt;br&gt;&lt;em&gt;&lt;a href=\"https://www.wowhead.com/news=1\"&gt;Continue reading »&lt;/a&gt;&lt;/em&gt;</description>"
            f"<category>{cat}</category><pubDate>{at}</pubDate><guid>{n}</guid></item>")
# Shaped like Wowhead's real feed of Dec 21 2026 (https://www.wowhead.com/news/rss/forever).
FEED = ("<?xml version=\"1.0\"?><rss version=\"2.0\"><channel><title>Wowhead News</title>"
        + item("Mage Buffs Coming Tomorrow with Weekly Reset in WoW: Forever",
               "Blizzard has announced that mages are getting buffs with the weekly maintenance tomorrow!", "Mon, 21 Dec 2026 12:59:46 -0600", n=17)
        + item("Blizzard Once Again Confirms No Plans for WoW Token or Boost in Forever",
               "Blizzard has addressed the rumors on social media regarding the WoW Token in Forever, once again confirming that there are no plans for the token to be added to the game.",
               "Mon, 21 Dec 2026 12:18:59 -0600", n=16)
        + item("Everything About Tier 1 Tokens in WoW: Forever - Boss Drops and Required Dungeons",
               "Six Tier Tokens can be obtained across the three raids in WoW: Forever.", "Mon, 21 Dec 2026 09:00:00 -0600", n=15)
        + item("Xbox Announces Warcraft Television Series in Development", "Xbox has announced a series.", "Mon, 21 Dec 2026 08:00:00 -0600", cat="WoW", n=14)
        + item("Another Secret Quest Chain Discovered in WoW: Forever", "Players found a quest.", "Mon, 21 Dec 2026 07:00:00 -0600", n=13)
        + item("Paladin Fixed in Yesterday's WoW: Forever Hotfixes", "The latest Forever hotfixes have been announced.", "Sun, 20 Dec 2026 12:00:00 -0600", n=12)
        + "</channel></rss>").encode()

def make(tracker=None, loader=lambda pid: None, feed=FEED, now=NOW, key="2026-12-21", cat=None, prices=None):
    return news.news_episode(tracker, loader, cat or {"1": ["Arcane Powder"]}, prices or {}, key, now, base_episode, gold, speech_gold,
                             wowhead_items=wowhead.parse(feed))

class WowheadTests(unittest.TestCase):
    def test_todays_two_announcements_make_the_show(self):
        e = make()
        self.assertEqual([s["title"] for s in e["scenes"]], ["Mage buffs at tomorrow's reset", "Still no WoW Token in Forever"])
        self.assertEqual(e["scenes"][0]["label"], "WOWHEAD REPORTS")
        self.assertEqual(e["kind"], "news"); self.assertEqual(e["key"], "2026-12-21")
        self.assertIn("Reported by Wowhead", e["scenes"][0]["note"])

    def test_own_words_never_wowhead_text(self):
        e = make(); said = " ".join(s["voice"] + " " + s["title"] for s in e["scenes"]).lower()
        for copied in ("addressed the rumors", "getting buffs with the weekly maintenance", "once again confirms", "coming tomorrow with weekly reset"):
            self.assertNotIn(copied, said)
        self.assertIn("mage players, buffs are on the way with tomorrow's weekly reset", said)
        self.assertIn("blizzard says it again", said)

    def test_only_forever_announcements_today_and_capped(self):
        e = make(); titles = " ".join(s["title"] for s in e["scenes"])
        for skipped in ("Tier", "Television", "Quest", "hotfixes"):
            self.assertNotIn(skipped, titles)
        self.assertLessEqual(len(e["scenes"]), wowhead.CAP)

    def test_hotfix_write_up_dropped_when_blizzard_post_is_read(self):
        items = wowhead.parse(FEED.replace(b"Sun, 20 Dec", b"Mon, 21 Dec"))
        self.assertIn("hotfix", [s["kind"] for s in wowhead.stories(items, NOW.replace(hour=0, minute=0), NOW, cap=9)])
        self.assertNotIn("hotfix", [s["kind"] for s in wowhead.stories(items, NOW.replace(hour=0, minute=0), NOW, covered_forum=True, cap=9)])

    def test_nothing_when_no_source_has_news(self):
        self.assertIsNone(make(feed=b"<rss><channel></channel></rss>"))
        self.assertIsNone(make(now=dt.datetime(2026, 12, 22, 7, 0, tzinfo=UTC), key="2026-12-22"))

    def test_description_credits_wowhead_and_ticker(self):
        e = make(); md = metadata(e); d = md["youtube"]["description"]
        self.assertIn("News reported by Wowhead (wowhead.com)", d)
        self.assertIn("https://www.wowhead.com/news=384317/story-17", d)
        self.assertNotIn("Full official post from Blizzard", d)
        self.assertTrue(news_ticker(e, None, {}, "2026-12-20", NOW)[0][0].startswith("WOWHEAD: "))

    def test_topics_say_nothing_they_cannot(self):
        self.assertIsNone(wowhead.topic(dict(text="A fun look at the best transmog sets. Blizzard fans love them.")))
        t = wowhead.topic(dict(text="Warlock Nerfs Coming Today in WoW: Forever. Blizzard announced warlock nerfs."))
        self.assertEqual((t["title"], t["metric"]), ("Warlock nerfs today", "NERF"))

if __name__ == "__main__":
    unittest.main()
