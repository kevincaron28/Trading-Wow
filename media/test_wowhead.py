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

ITEMS = wowhead.parse(FEED)
DAY = dt.date(2026, 12, 21)

def make(k="2026-12-21-w384317", now=NOW, forum_post=False, cat=None, prices=None):
    story = wowhead.find(ITEMS, k, now, forum_post)
    return story and news.wowhead_episode(story, cat or {"1": ["Arcane Powder"]}, prices or {}, k, base_episode, speech_gold)

# Kaivax's real post of Dec 21 2026 (us.forums.blizzard.com/en/wow/t/2457893/1), the source behind Wowhead's mage story.
MAGE_POST = {"id": 31414124, "topic_id": 2457893, "post_number": 1, "username": "Kaivax", "user_title": "Community Manager",
             "created_at": "2026-12-21T18:54:02.650Z", "cooked": (
    "<p>With scheduled weekly maintenance in each region, we’ll implement the following adjustments to increase the damage that "
    "Mages deal with several Fire and Arcane abilities, based on preliminary data.</p><h2>Classes</h2><ul><li><strong>Mage</strong><ul>"
    "<li>Pyroblast (non-periodic) base impact damage increased by 11%.</li><li>Fire Blast base damage increased by 9%.</li>"
    "<li>Fireball (non-periodic) base impact damage increased by 13%.</li><li>Scorch base damage increased by 12%</li>"
    "<li>Arcane Missiles base damage increased by 13%.</li><li>Arcane Blast base damage increased by 14%.</li>"
    "<li>Arcane Wrath base damage increased by 19%.</li></ul></li></ul><p>We will continue to monitor class performance, and we "
    "expect to make additional class changes in January, based on what we see after this adjustment.</p>")}
MAGE_TRACKER = {"posts": [{"id": 31414124, "topic_id": 2457893, "topic_title": "Mage Tuning Incoming - December 22",
                           "created_at": "2026-12-21T18:54:02.650Z", "category_id": 347}]}

class WowheadTests(unittest.TestCase):
    def test_mage_story_says_every_buff_from_blizzards_post(self):
        # Kevin, Dec 22 (item 50): "it mentions there are mage buffs but doesnt say what are the actuall buffs".
        story = wowhead.find(ITEMS, "2026-12-21-w384317", NOW)
        ep = news.wowhead_episode(story, {}, {}, "2026-12-21-w384317", base_episode, speech_gold, MAGE_TRACKER, {31414124: MAGE_POST}.get)
        lead, buffs = ep["scenes"]
        self.assertEqual(lead["voice"], "Mage players, buffs are on the way with tomorrow's weekly reset.")
        self.assertEqual(buffs["voice"], "Mage damage goes up: Pyroblast impact 11 percent, Fire Blast 9, Fireball impact 13, Scorch 12, "
                         "Arcane Missiles 13, Arcane Blast 14, and Arcane Wrath 19 percent. For the auction house: stronger mages can "
                         "mean more of them in raids, and more demand for their gear.")
        self.assertEqual((buffs["label"], buffs["title"], buffs["metric"]), ("MAGE", "Damage up 9% to 19%", "BUFF"))
        self.assertEqual(ep["blizzard"], "https://us.forums.blizzard.com/en/wow/t/2457893/1")
        self.assertIn("Full official post from Blizzard: https://us.forums.blizzard.com/en/wow/t/2457893/1", metadata(ep)["youtube"]["description"])
        # no matching post (another class, or none at all): one honest line, no guessing
        for tr in (None, {"posts": [dict(MAGE_TRACKER["posts"][0], topic_title="Warrior Tuning")]}):
            post = dict(MAGE_POST, cooked=MAGE_POST["cooked"].replace("Mage", "Warrior").replace("Pyroblast", "Execute"))
            e = news.wowhead_episode(story, {}, {}, "2026-12-21-w384317", base_episode, speech_gold, tr, {31414124: post}.get)
            self.assertEqual(len(e["scenes"]), 1); self.assertTrue(e["scenes"][0]["voice"].endswith("The exact changes aren't on Blizzard's forums yet."))

    def test_todays_two_announcements_each_get_a_short(self):
        self.assertEqual(wowhead.due(ITEMS, NOW), ["2026-12-21-w384316", "2026-12-21-w384317"])
        mage, token = make(), make("2026-12-21-w384316")
        self.assertEqual(mage["scenes"][0]["title"], "Mage buffs tomorrow")
        self.assertEqual(token["scenes"][0]["title"], "No WoW Token for Forever")
        self.assertEqual((mage["kind"], mage["key"], mage["filename"]), ("news", "2026-12-21-w384317", "goldcandle-113-news-2026-12-21-w384317"))
        self.assertEqual(mage["scenes"][0]["label"], "WOWHEAD REPORTS")
        self.assertIn("Reported by Wowhead • 18:59 UTC", mage["scenes"][0]["note"])

    def test_own_words_never_wowhead_text(self):
        said = " ".join(s["voice"] + " " + s["title"] for k in ("2026-12-21-w384317", "2026-12-21-w384316") for s in make(k)["scenes"]).lower()
        for copied in ("addressed the rumors", "getting buffs with the weekly maintenance", "once again confirms", "coming tomorrow with weekly reset"):
            self.assertNotIn(copied, said)
        self.assertIn("mage players, buffs are on the way with tomorrow's weekly reset", said)
        self.assertIn("blizzard says it again", said)

    def test_only_forever_announcements_and_capped(self):
        titles = " ".join(s["title"] for s in wowhead.day_stories(ITEMS, DAY, cap=9))
        for skipped in ("Tier", "Television", "Quest"):
            self.assertNotIn(skipped, titles)
        # other news (not a nerf, buff or hotfix): oldest first, at most CAP a day, however the feed is ordered
        ah = lambda n, h: item(f"Auction House Change {n} in WoW: Forever", "Blizzard announced an auction house change.", f"Mon, 21 Dec 2026 {h}:00:00 -0600", n=20 + n)
        more = wowhead.parse(FEED.replace(b"</channel>", (ah(1, "13") + ah(2, "10")).encode() + b"</channel>"))
        other = [wowhead.key(s) for s in wowhead.day_stories(more, DAY) if not s["urgent"]]
        self.assertEqual(other, ["2026-12-21-w384322", "2026-12-21-w384316"])
        self.assertIsNone(wowhead.find(more, "2026-12-21-w384321", NOW))
        self.assertIsNotNone(wowhead.find(more, "2026-12-21-w384317", NOW))   # the mage buffs are a balance change: always in

    def test_hotfix_write_up_dropped_when_blizzard_posted(self):
        extra = wowhead.parse(FEED.replace(b"Sun, 20 Dec", b"Mon, 21 Dec"))
        self.assertIn("hotfix", [s["kind"] for s in wowhead.day_stories(extra, DAY, cap=9)])
        self.assertNotIn("hotfix", [s["kind"] for s in wowhead.day_stories(extra, DAY, forum_post=True, cap=9)])

    def test_a_day_to_make_it_then_gone(self):
        self.assertIsNotNone(make(now=dt.datetime(2026, 12, 22, 18, 0, tzinfo=UTC)))
        self.assertIsNone(make(now=dt.datetime(2026, 12, 22, 19, 30, tzinfo=UTC)))
        self.assertEqual(wowhead.due(ITEMS, dt.datetime(2026, 12, 23, 0, 0, tzinfo=UTC)), [])
        self.assertIsNone(make("2026-12-21-w999999"))
        with self.assertRaises(ValueError): wowhead.find(ITEMS, "2026-12-21", NOW)

    def test_description_credits_wowhead_and_ticker(self):
        e = make(); md = metadata(e); d = md["youtube"]["description"]
        self.assertIn("News reported by Wowhead (wowhead.com)", d)
        self.assertIn("https://www.wowhead.com/news=384317/story-17", d)
        self.assertNotIn("Full official post from Blizzard", d)
        self.assertTrue(news_ticker(e, None, {}, "2026-12-20", NOW)[0][0].startswith("WOWHEAD: "))
        self.assertTrue(md["episode_id"].endswith("-w384317"))

    def test_topics_say_nothing_they_cannot(self):
        self.assertIsNone(wowhead.topic(dict(text="A fun look at the best transmog sets. Blizzard fans love them.")))
        t = wowhead.topic(dict(text="Warlock Nerfs Coming Today in WoW: Forever. Blizzard announced warlock nerfs."))
        self.assertEqual((t["title"], t["metric"]), ("Warlock nerfs today", "NERF"))

    def test_artifact_names_accept_story_keys(self):
        import ready_post
        self.assertTrue(ready_post.ARTIFACT_RE.match("goldcandle-live-news-2026-12-21-w384317"))
        self.assertFalse(ready_post.ARTIFACT_RE.match("goldcandle-live-news-2026-12-21-x1"))

    def test_balance_changes_always_qualify_and_go_first(self):
        # Dec 21, 22:40 UTC: Wowhead's "Eighth Boss of Barrow Deeps Nerfed" (no "Blizzard" in it) came after the day's 2.
        nerf = item("Eighth Boss of Barrow Deeps Nerfed in WoW: Forever",
                    "The raid nerfs continue, as the eighth boss of Barrow Deeps has just been nerfed!", "Mon, 21 Dec 2026 16:40:30 -0600", n=18)
        items = wowhead.parse(FEED.replace(b"</channel>", nerf.encode() + b"</channel>"))
        later = dt.datetime(2026, 12, 22, 1, 10, tzinfo=UTC)
        self.assertEqual(wowhead.due(items, later), ["2026-12-21-w384316", "2026-12-21-w384317", "2026-12-21-w384318"])
        s = wowhead.find(items, "2026-12-21-w384318", later)
        self.assertEqual((s["title"], s["metric"], s["urgent"]), ("Barrow Deeps nerfed", "NERF", True))
        self.assertIn("just made the eighth boss of Barrow Deeps easier", s["voice"])   # which boss (item 50)
        ep = news.wowhead_episode(s, {}, {}, "2026-12-21-w384318", base_episode, speech_gold)
        self.assertTrue(ep["urgent"])
        self.assertFalse(wowhead.find(items, "2026-12-21-w384316", later)["urgent"])   # no token: news, not a balance change


def story(title, desc, at="2026-12-22T19:20:00+00:00"):
    return dict(title=title, text=title + ". " + desc, link="https://www.wowhead.com/news=384328/x", cats=["Forever"],
                at=dt.datetime.fromisoformat(at))


class SaysTheChangeTests(unittest.TestCase):
    """Kevin, Dec 22: "the patch notes and updates episodes actually list the updates or notes, latest episode didnt
    state the patch notes" (the Short read "Blizzard pushed new hotfixes for Forever. Wowhead has the full list")."""
    def test_the_headline_names_what_changed(self):
        self.assertEqual(wowhead.subject("Arcanum of Rapidity Enchant Buffed for Casters in WoW: Forever Hotfix"),
                         {"what": "Arcanum of Rapidity Enchant", "verb": "buffed", "extra": "for casters"})
        self.assertEqual(wowhead.subject("Nerfs to Dragonbreath Chili and Oil Consumables in WoW: Forever")["what"], "Dragonbreath Chili and Oil Consumables")
        self.assertEqual(wowhead.subject("Another Mage Gold Farm Removed - Shaper's Terrace Hotfixed in WoW: Forever")["what"], "Shaper's Terrace")
        self.assertEqual(wowhead.subject("Paladin Fixed in Yesterday's WoW: Forever Hotfixes")["extra"], "")
        self.assertIsNone(wowhead.subject("New Forever Hotfixes for December 22"))

    def test_a_hotfix_short_says_the_change_or_is_not_made(self):
        tp = wowhead.topic(story("Arcanum of Rapidity Enchant Buffed for Casters in WoW: Forever Hotfix",
                                 "In the latest hotfixes, the Arcanum of Rapidity enchant has been buffed for casters!"))
        self.assertEqual((tp["kind"], tp["title"], tp["metric"]), ("hotfix", "Arcanum of Rapidity buffed", "BUFF"))
        self.assertTrue(tp["voice"].startswith("In a Forever hotfix, Blizzard buffed Arcanum of Rapidity Enchant for casters. "))
        self.assertNotIn("Wowhead", tp["voice"])
        self.assertLessEqual(len(tp["title"]), wowhead.CARD)
        self.assertIsNone(wowhead.topic(story("New Forever Hotfixes for December 22", "Blizzard has deployed new hotfixes.")))
        self.assertIsNone(wowhead.topic(story("WoW: Forever Patch 1.60.2 Patch Notes", "Blizzard posted the patch notes.")))

    def test_a_crafting_story_names_the_thing(self):
        tp = wowhead.topic(story("Nerfs to Dragonbreath Chili and Oil Consumables in WoW: Forever",
                                 "There are some nerfs to Dragonbreath Chili and Oil consumables in WoW: Forever."))
        self.assertEqual((tp["kind"], tp["title"]), ("craft", "Dragonbreath Chili nerfed"))
        self.assertIn("Blizzard nerfed Dragonbreath Chili and Oil Consumables", tp["voice"])

    def test_blizzards_own_line_is_read_when_the_hotfix_thread_has_it(self):
        s = story("Arcanum of Rapidity Enchant Buffed for Casters in WoW: Forever Hotfix",
                  "In the latest hotfixes, the Arcanum of Rapidity enchant has been buffed for casters!")
        s.update(wowhead.topic(s))
        cooked = ("<p><strong>December 22, 2026</strong></p><p><strong>Items</strong></p><ul>"
                  "<li>Arcanum of Rapidity now also grants 12 spell power, up from 0.</li>"
                  "<li>Fixed an issue where Dire Maul Tribute chests could be looted twice.</li></ul>")
        post = {"id": 9, "topic_id": 2403040, "post_number": 30, "username": "Kaivax", "staff": True, "created_at": "2026-12-22T19:00:00Z", "cooked": cooked}
        tr = {"posts": [{"id": 9, "topic_id": 2403040, "topic_title": "WoW: Forever Hotfixes - December 22, 2026",
                         "created_at": "2026-12-22T19:00:00Z", "category_id": 352}]}
        ep = news.wowhead_episode(s, {"1": ["Arcanum of Rapidity"]}, {}, "2026-12-22-w384328", base_episode, speech_gold, tr, {9: post}.get)
        voices = " ".join(sc["voice"] for sc in ep["scenes"])
        self.assertIn("12 spell power", voices); self.assertNotIn("Dire Maul", voices)
        self.assertEqual(ep["blizzard"], "https://us.forums.blizzard.com/en/wow/t/2403040/30")
        ep = news.wowhead_episode(s, {}, {}, "2026-12-22-w384328", base_episode, speech_gold, {"posts": []}, {}.get)
        self.assertTrue(ep["scenes"][0]["voice"].startswith("In a Forever hotfix, Blizzard buffed Arcanum of Rapidity Enchant for casters."))

if __name__ == "__main__":
    unittest.main()
