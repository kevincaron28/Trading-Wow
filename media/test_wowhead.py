import unittest, datetime as dt, pathlib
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

# A Wowhead article's own change list (wowhead.article_parts of its page): markup with [spell=ID] and the page's names.
ARTICLE = ("Intro text.[quote][ul][li][spell=133] base damage increased by 13%[/li][/ul][/quote]", {("spell", "133"): "Fireball"})


def make(k="2026-12-21-w384317", now=NOW, forum_post=False, cat=None, prices=None, article=ARTICLE):
    story = wowhead.find(ITEMS, k, now, forum_post)
    return story and news.wowhead_episode(story, cat or {"1": ["Arcane Powder"]}, prices or {}, k, base_episode, speech_gold, article=article)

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
        # no matching post (another class, or none at all) and no list in the article: no Short (Kevin, Dec 23: no filler)
        for tr in (None, {"posts": [dict(MAGE_TRACKER["posts"][0], topic_title="Warrior Tuning")]}):
            post = dict(MAGE_POST, cooked=MAGE_POST["cooked"].replace("Mage", "Warrior").replace("Pyroblast", "Execute"))
            self.assertIsNone(news.wowhead_episode(story, {}, {}, "2026-12-21-w384317", base_episode, speech_gold, tr, {31414124: post}.get))
            e = news.wowhead_episode(story, {}, {}, "2026-12-21-w384317", base_episode, speech_gold, tr, {31414124: post}.get, article=ARTICLE)
            self.assertEqual(e["scenes"][1]["voice"], "Fireball base damage increased by 13%.")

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
        ep = news.wowhead_episode(s, {}, {}, "2026-12-21-w384318", base_episode, speech_gold, article=ARTICLE)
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
        self.assertIsNone(news.wowhead_episode(s, {}, {}, "2026-12-22-w384328", base_episode, speech_gold, {"posts": []}, {}.get))


FIX = pathlib.Path(__file__).resolve().parent / "fixtures"


def dec22(key, title, desc, at):
    s = dict(title=title, text=title + ". " + desc, link=f"https://www.wowhead.com/news={key[-6:]}/x", cats=["Forever"],
             at=dt.datetime.fromisoformat(at))
    s.update(wowhead.topic(s)); return s


DEC22 = {
    "2026-12-22-w384329": ("Nerfs to Dragonbreath Chili and Oil Consumables in WoW: Forever",
                           "There are some nerfs to Dragonbreath Chili and Oil consumables in WoW: Forever.", "2026-12-22T20:31:02+00:00"),
    "2026-12-22-w384327": ("Another Solo Farm Bites the Dust - Rogue DMT Nerfed",
                           "Another solo farm nerf has been reported, this time targeting Rogues soloing the Dire Maul Tribute run.", "2026-12-22T18:40:03+00:00"),
    "2026-12-22-w384328": ("Arcanum of Rapidity Enchant Buffed for Casters in WoW: Forever Hotfix",
                           "In the latest hotfixes, the Arcanum of Rapidity enchant has been buffed for casters!", "2026-12-22T19:20:00+00:00"),
}


class ArticleChangesTests(unittest.TestCase):
    """Kevin, Dec 23: "the rogue hotfix video still doesnt have details on what the hotfixes are ... on wow head sites all
    patch notes changes etc are always shown", then "verify you got all changes from the article". The test pages keep
    only the articles' [quote] change lists and the page's names, saved from the real pages on Dec 23."""
    def episode(self, key):
        page = (FIX / f"wowhead-article-{key}.html").read_text()
        return news.wowhead_episode(dec22(key, *DEC22[key]), {}, {}, key, base_episode, speech_gold, {"posts": []}, {}.get,
                                    article=wowhead.article_parts(page))

    def test_names_come_from_the_page(self):
        markup, names = wowhead.article_parts((FIX / "wowhead-article-2026-12-22-w384329.html").read_text())
        self.assertEqual(names[("item", "3824")], "Shadow Oil"); self.assertEqual(names[("spell", "350026")], "Shadow Bolt")
        self.assertIn("[quote]", markup)

    def test_dragonbreath_short_matches_the_article_list(self):
        # Kevin's capture of the article: Shadow Oil - Shadow Bolt 0.56, Dragonbreath Chili 1, Frost Oil - Frostbolt 0.269,
        # Arcane Infused Gem - Arcane Detonation 1; then eight other effects.
        ep = self.episode("2026-12-22-w384329")
        self.assertTrue(ep["full_list"])
        items, others = ep["scenes"][1], ep["scenes"][2]
        # Script research idea 2 (Dec 23): the line names the items, the rows keep the old values
        self.assertEqual(items["voice"], "Four items no longer scale with spell power: Shadow Oil's Shadow Bolt, Dragonbreath Chili, "
                         "Frost Oil's Frostbolt and Arcane Infused Gem's Arcane Detonation. Spell power gear and consumables no longer make them hit harder.")
        self.assertEqual([(r["key"], r["label"]) for r in items["rows"]],
                         [("Shadow Oil · Shadow Bolt", "was 0.56"), ("Dragonbreath Chili", "was 1"), ("Frost Oil · Frostbolt", "was 0.269"),
                          ("Arcane Infused Gem · Arcane Detonation", "was 1")])
        self.assertEqual(others["voice"], "Eight more effects no longer scale with spell power: Venomhide Poison, Lightning Shield, "
                         "Zulian Slice, Bloodfang, Serpent's Hiss, Fireball, Blessing of Shahram and Chain Lightning.")
        self.assertNotIn("was 0", items["voice"] + others["voice"])
        self.assertEqual(len(others["rows"]), 8)

    def test_rogue_short_says_what_changed(self):
        ep = self.episode("2026-12-22-w384327")
        self.assertEqual(ep["scenes"][0]["voice"], "Rogue players, nerfs just went live.")
        self.assertEqual(ep["scenes"][1]["voice"], "Cho'Rush the Observer is now immune to Sap.")

    def test_arcanum_short_says_it_in_plain_words(self):
        sc = self.episode("2026-12-22-w384328")["scenes"][1]
        self.assertEqual(sc["voice"], "Arcanum of Rapidity Enchant now gives 1% ranged and melee attack speed and 1% spell haste. "
                         "Its tooltip now reads Haste +1%, not Attack Speed +1%.")
        self.assertNotIn("Apply Aura", sc["voice"])

    def test_no_listed_change_means_no_short(self):
        s = dec22("2026-12-22-w384327", *DEC22["2026-12-22-w384327"])
        self.assertIsNone(news.wowhead_episode(s, {}, {}, "2026-12-22-w384327", base_episode, speech_gold, {"posts": []}, {}.get,
                                               article=("No quote block here.", {})))


# Every kind of Wowhead story the news Shorts make, from real articles (titles and summaries as the feed gave them).
KINDS = {
    "2026-12-21-w384316": ("Blizzard Once Again Confirms No Plans for WoW Token or Boost in Forever",
                           "Blizzard has addressed the rumors on social media regarding the WoW Token in Forever, once again confirming that there are no plans for the token to be added to the game.",
                           "2026-12-21T18:18:59+00:00", "policy"),
    "2026-12-21-w384317": ("Mage Buffs Coming Tomorrow with Weekly Reset in WoW: Forever",
                           "Blizzard has announced that mages are getting buffs with the weekly maintenance tomorrow!", "2026-12-21T18:59:46+00:00", "class"),
    "2026-12-21-w384318": ("Eighth Boss of Barrow Deeps Nerfed in WoW: Forever",
                           "The raid nerfs continue, as the eighth boss of Barrow Deeps has just been nerfed!", "2026-12-21T22:40:30+00:00", "raid"),
    "2026-12-22-w384321": ("Another Mage Gold Farm Removed - Shaper's Terrace Hotfixed in WoW: Forever",
                           "Shortly after last week's Krol'dok Stronghold fix, the Mage gold farm in Shaper's Terrace has now been hotfixed in WoW: Forever.",
                           "2026-12-22T02:58:16+00:00", "hotfix"),
    "2026-12-22-w384296": ("Rare Mount Drop from Hyjal Summit Renamed in WoW: Forever",
                           "There's a rare mount that drops from the final boss of the Hyjal Summit raid, and it has just been renamed!", "2026-12-22T15:00:00+00:00", None),
    "2026-12-22-w384325": ("Complete Stratholme and Scholomance for This Week's Gold Quest in WoW: Forever",
                           "For the first time in WoW: Forever, the weekly gold quest asks players to complete Stratholme and Scholomance!", "2026-12-22T16:27:09+00:00", None),
}
KINDS.update({k: (*v, wowhead.topic(dec22(k, *v))["kind"]) for k, v in DEC22.items()})


class EveryKindTests(unittest.TestCase):
    """Kevin, Dec 23: "make sure this works for every alert and wont break in the future". Each saved article: its Short says
    every change the article lists (by name and value), or, for a change story with no list, no Short is made."""
    def test_every_saved_article(self):
        seen = set()
        for key, (title, desc, at, kind) in KINDS.items():
            with self.subTest(key=key):
                s = dict(title=title, text=title + ". " + desc, link=f"https://www.wowhead.com/news={key[-6:]}/x", cats=["Forever"],
                         at=dt.datetime.fromisoformat(at))
                tp = wowhead.topic(s)
                self.assertEqual(tp and tp["kind"], kind)
                if not tp: continue
                s.update(tp); seen.add(kind)
                markup, names = wowhead.article_parts((FIX / f"wowhead-article-{key}.html").read_text())
                listed = wowhead.article_changes(markup, names)
                ep = news.wowhead_episode(s, {}, {}, key, base_episode, speech_gold, {"posts": []}, {}.get, article=(markup, names))
                if kind in news.DETAIL_KINDS and not listed:
                    self.assertIsNone(ep); continue
                # every thing is said or on a row, and every old value is on its row (script research idea 2, Dec 23: the
                # line names the things, the card's rows keep each old value)
                said = " ".join(f"{sc['voice']} {' '.join(r['key'] + ' ' + str(r.get('label', '')) for r in sc.get('rows', []))}" for sc in ep["scenes"])
                for c in listed:
                    for part in (c["thing"], c["spell"], c["value"].replace("was ", "").replace("by ", "").rstrip("%")):
                        if part and not c["effect"]: self.assertIn(part, said, c["text"])
                self.assertNotIn("Wowhead has", said)
        self.assertEqual(seen, {"policy", "class", "raid", "hotfix", "craft"})

if __name__ == "__main__":
    unittest.main()
