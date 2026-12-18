import unittest, datetime as dt, json, pathlib, tempfile
import news
from produce import base_episode, gold, speech_gold, metadata
UTC=dt.timezone.utc
NOW=dt.datetime(2026,12,18,19,30,tzinfo=UTC)
def latest(rows):
    return {"posts":rows}
def topic_row(tid,title,at,cat=352):
    return {"id":tid*10,"topic_id":tid,"topic_title":title,"created_at":at,"category_id":cat}
# Shaped like Blizzard's real hotfix posts: bold paragraphs as sections, a date line, nested class lists.
COOKED=("<h2><a class=\"anchor\" href=\"#x\"></a><strong>Hotfixes</strong></h2><hr><p><strong>December 18, 2026</strong></p>"
        "<p><strong>Classes</strong></p><ul><li><strong>Shaman</strong><ul><li><strong>Elemental</strong><ul>"
        "<li>Fixed an issue where Shamans could not cast Earth Shock while moving.</li></ul></li></ul></li></ul>"
        "<p><strong>Items</strong></p><ul><li>Test Potion now has a 2 minute cooldown, up from 1 minute.</li>"
        "<li>Black Lotus drop rate increased in Burning Steppes.</li></ul>")
TOPIC={"id":7,"title":"WoW: Forever Hotfixes - December 18, 2026","post_stream":{"posts":[
    {"id":1,"post_number":1,"username":"Kaivax","staff":True,"created_at":"2026-11-25T19:00:00Z","cooked":"<ul><li>An old hotfix from last month</li></ul>"},
    {"id":2,"post_number":5,"username":"PlayerOne","created_at":"2026-12-18T18:30:00Z","cooked":"<ul><li>Player text that must never be read out</li></ul>"},
    {"id":3,"post_number":6,"username":"Kaivax","staff":True,"user_title":"Community Manager","created_at":"2026-12-18T19:00:00Z","cooked":COOKED}]}}
CAT={"1":["Test Potion"],"2":["Black Lotus"]}
PRICES={"1":[0,42998,50],"2":[0,1730000,5]}
def make(lat=None, topic=TOPIC, now=NOW, key="2026-12-18"):
    lat=lat or latest([topic_row(7,TOPIC["title"],"2026-12-18T19:00:00Z")])
    return news.news_episode(lat,lambda tid:topic,CAT,PRICES,key,now,base_episode,gold,speech_gold)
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
    def test_nothing_from_players_or_yesterday(self):
        self.assertIsNone(make(lat=latest([topic_row(7,"Retail hotfixes","2026-12-18T19:00:00Z",cat=5)])))
        self.assertIsNone(make(lat=latest([topic_row(7,"Old","2026-12-17T19:00:00Z")])))
        self.assertIsNone(make(now=dt.datetime(2026,12,19,12,tzinfo=UTC),key="2026-12-19"))
    def test_staff_detection(self):
        self.assertTrue(news.is_staff({"username":"x","primary_group_name":"Blizzard_Tracker"}))
        self.assertTrue(news.is_staff({"username":"x","user_title":"Community Manager"}))
        self.assertTrue(news.is_staff({"username":"Linxy"}))
        self.assertTrue(news.is_staff({"username":"Kaivax-1234567"}))
        self.assertFalse(news.is_staff({"username":"Grix","user_title":"Goblin"}))
    def test_tracker_keeps_forever_only_newest_first(self):
        rows=[topic_row(1,"Retail notes","2026-12-18T18:00:00Z",cat=5),topic_row(2,"WoW: Forever Hotfixes","2026-12-18T17:00:00Z",cat=99),
              topic_row(3,"Bug thread","2026-12-18T19:00:00Z"),topic_row(3,"Bug thread","2026-12-18T18:30:00Z"),topic_row(4,"Old","2026-12-17T10:00:00Z")]
        start=dt.datetime(2026,12,18,tzinfo=UTC)
        self.assertEqual(news.forever_topics(latest(rows),start,NOW),[3,2])
    def test_refused_topic_is_skipped(self):
        def get(path):
            if "print" in path: raise OSError("HTTP Error 422")
            return TOPIC
        self.assertIs(news.load_topic(7,get),TOPIC)
        self.assertIsNone(news.load_topic(7,lambda p:(_ for _ in ()).throw(OSError("no"))))
        lat=latest([topic_row(9,"WoW Forever gone","2026-12-18T19:10:00Z"),topic_row(7,TOPIC["title"],"2026-12-18T19:00:00Z")])
        e=news.news_episode(lat,lambda tid:TOPIC if tid==7 else None,CAT,PRICES,"2026-12-18",NOW,base_episode,gold,speech_gold)
        self.assertEqual(e["post_ids"],[3])
    def test_metadata_and_short_lines(self):
        e=make(); md=metadata(e)
        self.assertTrue(md["youtube"]["title"].startswith("WoW Forever Hotfixes - December 18, 2026"))
        self.assertIn(e["source"],md["youtube"]["description"])
        self.assertEqual(md["proposed_publish_at"][:16],"2026-12-18T17:00")
        long="<ul><li>"+" ".join(["word"]*80)+"</li></ul>"
        self.assertLessEqual(len(news.spoken(news.lines(long)[0][1]).split()),22)
        self.assertEqual(news.spoken("Herbs now drop more. Another sentence here."),"Herbs now drop more.")
        self.assertEqual(news.lines("<ul><li>Developers’ notes: we changed a lot of things today.</li></ul>")[0][1][:10],"Developers")
        self.assertEqual(news.pick_changes([{"cooked":"<ul><li>Developers’ notes: Test Potion is now easier to get for everyone.</li></ul>"}],{"1":"Test Potion"})[0],[])
if __name__=="__main__":unittest.main()
