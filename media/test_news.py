import unittest, datetime as dt
import news
from produce import base_episode, gold, speech_gold, metadata
UTC=dt.timezone.utc
NOW=dt.datetime(2026,12,18,19,30,tzinfo=UTC)
TITLE="WoW: Forever Hotfixes - December 18, 2026"
# Shaped like Blizzard's real hotfix posts: bold paragraphs as sections, a date line, nested class lists.
COOKED=("<h2><a class=\"anchor\" href=\"#x\"></a><strong>Hotfixes</strong></h2><hr><p><strong>December 18, 2026</strong></p>"
        "<p><strong>Classes</strong></p><ul><li><strong>Shaman</strong><ul><li><strong>Elemental</strong><ul>"
        "<li>Fixed an issue where Shamans could not cast Earth Shock while moving.</li></ul></li></ul></li></ul>"
        "<p><strong>Items</strong></p><ul><li>Test Potion now has a 2 minute cooldown, up from 1 minute.</li>"
        "<li>Black Lotus drop rate increased in Burning Steppes.</li></ul>")
POSTS={
    3:{"id":3,"topic_id":7,"post_number":6,"username":"Kaivax","staff":True,"user_title":"Community Manager","created_at":"2026-12-18T19:00:00Z","cooked":COOKED},
    4:{"id":4,"topic_id":7,"post_number":5,"username":"PlayerOne","created_at":"2026-12-18T18:30:00Z","cooked":"<ul><li>Player text that must never be read out</li></ul>"},
    5:{"id":5,"topic_id":7,"post_number":1,"username":"Kaivax","staff":True,"created_at":"2026-11-25T19:00:00Z","cooked":"<ul><li>An old hotfix from last month</li></ul>"},
}
CAT={"1":["Test Potion"],"2":["Black Lotus"]}
PRICES={"1":[0,42998,50],"2":[0,1730000,5]}
def row(pid,tid=7,title=TITLE,at="2026-12-18T19:00:00Z",cat=352):
    return {"id":pid,"topic_id":tid,"topic_title":title,"created_at":at,"category_id":cat}
def tracker(*rows): return {"posts":list(rows)}
def make(tr=None, loader=POSTS.get, now=NOW, key="2026-12-18"):
    tr=tr or tracker(row(3),row(4,at="2026-12-18T18:30:00Z"),row(5,at="2026-11-25T19:00:00Z"))
    return news.news_episode(tr,loader,CAT,PRICES,key,now,base_episode,gold,speech_gold)
class NewsTests(unittest.TestCase):
    def test_staff_only_and_today_only(self):
        e=make()
        voices=" ".join(s["voice"] for s in e["scenes"])
        self.assertNotIn("Player text",voices); self.assertNotIn("old hotfix",voices)
        self.assertEqual(e["post_ids"],[3])
        self.assertEqual(e["source"],"https://us.forums.blizzard.com/en/wow/t/7/6")
    def test_market_items_first_with_our_price(self):
        e=make()
        self.assertEqual(e["scenes"][0]["label"],"HOTFIXES"); self.assertEqual(e["scenes"][0]["metric"],"3")
        self.assertEqual(e["scenes"][1]["metric"],"4.30g"); self.assertEqual(e["scenes"][2]["metric"],"173g")
        self.assertIn("173 gold",e["scenes"][2]["voice"]); self.assertEqual(e["scenes"][3]["metric"],"FIXED")
        self.assertEqual(len(e["scenes"]),4)
        self.assertEqual(e["scenes"][1]["label"],"ITEMS"); self.assertEqual(e["scenes"][3]["label"],"SHAMAN")
    def test_nothing_from_other_games_or_yesterday(self):
        self.assertIsNone(make(tr=tracker(row(3,title="Retail hotfixes",cat=5))))
        self.assertIsNone(make(tr=tracker(row(3,at="2026-12-17T19:00:00Z"))))
        self.assertIsNone(make(now=dt.datetime(2026,12,19,12,tzinfo=UTC),key="2026-12-19"))
        self.assertIsNone(make(tr=tracker(row(4,at="2026-12-18T18:30:00Z"))))  # tracker row, but not a staff post
    def test_newest_forever_topic_and_refused_posts(self):
        rows=[row(1,tid=1,title="Retail notes",at="2026-12-18T19:20:00Z",cat=5),row(9,tid=9,title="WoW Forever realm restarts",at="2026-12-18T19:10:00Z",cat=99),row(3)]
        self.assertEqual([r["id"] for r in news.forever_posts(tracker(*rows),dt.datetime(2026,12,18,tzinfo=UTC),NOW)],[9,3])
        # The newest Forever post can't be read: the next Forever topic is used.
        self.assertEqual(make(tr=tracker(*rows))["post_ids"],[3])
        self.assertIsNone(news.load_post(3,lambda p:(_ for _ in ()).throw(OSError("HTTP Error 422"))))
        self.assertIs(news.load_post(3,lambda p:POSTS[3]),POSTS[3])
    def test_staff_detection(self):
        self.assertTrue(news.is_staff({"username":"x","primary_group_name":"Blizzard_Tracker"}))
        self.assertTrue(news.is_staff({"username":"x","user_title":"Community Manager"}))
        self.assertTrue(news.is_staff({"username":"Linxy"}))
        self.assertTrue(news.is_staff({"username":"Kaivax-1234567"}))
        self.assertFalse(news.is_staff({"username":"Grix","user_title":"Goblin"}))
    def test_metadata_and_short_lines(self):
        e=make(); md=metadata(e)
        self.assertTrue(md["youtube"]["title"].startswith("Blizzard News | Blizzard posts 3 WoW Forever changes"))
        self.assertIn(e["source"],md["youtube"]["description"])
        self.assertEqual(md["proposed_publish_at"][:16],"2026-12-18T17:00")
        long="<ul><li>"+" ".join(["word"]*80)+"</li></ul>"
        self.assertLessEqual(len(news.spoken(news.lines(long)[0][1]).split()),22)
        self.assertEqual(news.spoken("Herbs now drop more. Another sentence here."),"Herbs now drop more.")
        self.assertTrue(news.spoken("Herbs ("+", ".join(["Icecap"]*30)+") drop more.").endswith("Icecap)."))
        self.assertEqual(news.pick_changes([{"cooked":"<ul><li>Developers’ notes: Test Potion is now easier to get for everyone.</li></ul>"}],{"1":"Test Potion"})[0],[])
    def test_letter_gets_a_one_line_summary(self):
        # A letter with no list of changes: greeting, a quoted player and a link preview are skipped (Kevin, Dec 19).
        cooked=("<p>Hi everyone,</p><aside class=\"quote\"><div class=\"title\">Player:</div><blockquote><p>When is phase two coming out for real?</p></blockquote></aside>"
                "<p>December 18, 2026</p><aside class=\"onebox\"><p>Some linked page with a long title here today</p></aside>"
                "<p>We want to share our plans for Phase 2, which opens on January 13 with new raids, world bosses and profession recipes. "
                "More details will follow next week.</p><p>Thank you for playing!</p>")
        posts={8:{"id":8,"topic_id":12,"post_number":1,"username":"Kaivax","staff":True,"created_at":"2026-12-18T19:00:00Z","cooked":cooked}}
        e=make(tr=tracker(row(8,tid=12,title="A Letter From the WoW Forever Team")),loader=posts.get)
        v=e["scenes"][0]["voice"]
        self.assertEqual(len(e["scenes"]),1)
        self.assertIn("In their words: We want to share our plans for Phase 2, which opens on January 13",v)
        self.assertNotIn("phase two coming",v.lower()); self.assertNotIn("linked page",v); self.assertNotIn("Hi everyone",v)
        self.assertTrue(v.endswith("The full post is on the Blizzard forums."))
        g=news.summary([posts[8]]); self.assertLessEqual(len(g.split()),30); self.assertTrue(g.endswith("."))
        # Dec 19's real letter: the warm-up sentence is too long and says nothing new; the line with the news wins,
        # without its "We want to take a moment to let you know that", and never cut mid-sentence.
        real=("<p>Greetings!</p><p>As you’ve no doubt noticed, WoW Forever has seen a variety of sizable changes over the past few days and weeks "
              "as players took on new content for the first time and we received a lot of new data. We want to take a moment to let you know that "
              "it’s our intention that the magnitude and frequency of changes over the past month will not be the norm going forward. It has been "
              "important that we fix issues and make adjustments decisively in these early days.</p><p>We appreciate everyone who have joined us "
              "on this journey, and we look forward to talking more with you in the new year.</p>")
        self.assertEqual(news.summary([{"cooked":real}]),"It’s our intention that the magnitude and frequency of changes over the past month will not be the norm going forward.")
        # Nothing worth reading: the old line stays.
        bare={9:{"id":9,"topic_id":13,"post_number":1,"username":"Kaivax","staff":True,"created_at":"2026-12-18T19:00:00Z","cooked":"<p>Hi all!</p><p>Thanks!</p>"}}
        e=make(tr=tracker(row(9,tid=13,title="Forever update")),loader=bare.get)
        self.assertTrue(e["scenes"][0]["voice"].endswith("Check the full post on the Blizzard forums for the details."))
    def test_class_tuning_reads_every_figure(self):
        # Kevin, Dec 22 (item 50): a list of percent changes under one class is one line with every figure, Blizzard's own
        # numbers; other lines are read whole; a lone percent change is read as posted.
        import test_wowhead as TW
        posts={31414124:TW.MAGE_POST}
        tr=tracker(dict(TW.MAGE_TRACKER["posts"][0]))
        e=news.news_episode(tr,posts.get,{},{},"2026-12-21",dt.datetime(2026,12,21,23,59,tzinfo=UTC),base_episode,gold,speech_gold)
        self.assertEqual(e["scenes"][0]["label"],"CLASS TUNING"); self.assertEqual(e["scenes"][0]["metric"],"7")
        self.assertIn("7 changes are listed. Here they all are.",e["scenes"][0]["voice"])
        self.assertEqual(len(e["scenes"]),2); self.assertIn("Arcane Wrath 19 percent.",e["scenes"][1]["voice"])
        for n in ("11","9","13","12","14","19"): self.assertIn(n,e["scenes"][1]["voice"])
        # the card shows each change as a row, green for a buff, and every figure the voice says lights its own row
        rows=e["scenes"][1]["rows"]; self.assertEqual([r["label"] for r in rows],["+11%","+9%","+13%","+12%","+13%","+14%","+19%"])
        self.assertEqual({r["tone"] for r in rows},{"up"}); self.assertEqual(e["scenes"][1]["tone"],"up")
        import broadcast_v2 as v2
        ws=e["scenes"][1]["voice"].split(); words=[(i*.3,i*.3+.25,w) for i,w in enumerate(ws)]
        self.assertEqual([p for _,p in v2.card_cues(e["scenes"][1],words) if p.startswith("row")],[f"row{i}" for i in range(7)])
        card,geo=v2.card_static(e,e["scenes"][1]); v2.draw_card_dynamic(card,geo,e["scenes"][1],6.0,False)
        card,geo=v2.card_static(e,e["scenes"][1],(520,700)); v2.draw_card_dynamic(card,geo,e["scenes"][1],6.0,False)   # narrow card
        nerf=news.step_rows([news.step("Shadow Bolt base damage reduced by 6%.")])
        self.assertEqual((nerf[0]["label"],nerf[0]["tone"]),("−6%","down"))
        self.assertEqual(news.step("Scorch base damage increased by 12%"),("Scorch","damage",True,"12"))
        self.assertEqual(news.step("Pyroblast (non-periodic) base impact damage increased by 11%."),("Pyroblast impact","damage",True,"11"))
        self.assertEqual(news.step("Fireball (Rank 1) healing reduced by 5%."),("Fireball Rank 1","healing",False,"5"))
        self.assertIsNone(news.step("Fixed an issue where Shamans could not cast Earth Shock while moving."))
        one=news.entries([{"cooked":"<ul><li><strong>Mage</strong><ul><li>Fire Blast base damage increased by 9%.</li></ul></li></ul>"}],{})[0]
        self.assertEqual(one,[("Mage","Fire Blast base damage increased by 9%.",None)])
    def test_price_line_says_it_when_the_change_named_the_item(self):
        # script research idea 2 (Dec 23): "Major Mana Potion now has ... Major Mana Potion trades near" says "It" the second time
        sg=lambda c:f"{c//10000} gold, {c%10000//100} silver"
        sc=dict(voice="Major Mana Potion now has a 2 minute cooldown, up from 1 minute.")
        news.add_price(sc,(13444,"Major Mana Potion"),{13444:[0,11500,0,0,0,20000]},sg)
        self.assertEqual(sc["voice"],"Major Mana Potion now has a 2 minute cooldown, up from 1 minute. It trades near 1 gold, 15 silver, 43 percent below its seven day average.")
        other=dict(voice="Drop rates increased in Burning Steppes.")
        news.add_price(other,(13468,"Black Lotus"),{13468:[0,85700,0,0,0,85700]},sg)
        self.assertTrue(other["voice"].endswith("Black Lotus trades near 8 gold, 57 silver on the auction house right now."))
if __name__=="__main__":unittest.main()
