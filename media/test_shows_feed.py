import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shows_feed as sf

FEED = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns:media="http://search.yahoo.com/mrss/" xmlns="http://www.w3.org/2005/Atom">
 <title>GoldCandle</title>
 <entry><id>yt:video:33kD1W_GP-o</id><yt:videoId>33kD1W_GP-o</yt:videoId>
  <title>Raid Prep | Flasks climb before raid night | WoW Forever, Dec 18</title>
  <published>2026-12-19T01:05:00+00:00</published></entry>
 <entry><id>yt:video:lmo9LBPLGkQ</id><yt:videoId>lmo9LBPLGkQ</yt:videoId>
  <title>Gold News |  Death Lotus plunges 41% in a day | WoW Forever, Dec 20</title>
  <published>2026-12-21T13:00:00+00:00</published></entry>
 <entry><yt:videoId>abcdefghijk</yt:videoId><title>Behind the scenes with Grix</title>
  <published>2026-12-20T13:00:00+00:00</published></entry>
 <entry><yt:videoId>bad id!</yt:videoId><title>Gold News | broken</title><published>2026-12-20T13:00:00+00:00</published></entry>
 <entry><yt:videoId>zzzzzzzzzzz</yt:videoId><title>Gold News | no date</title></entry>
</feed>"""


class ShowsFeed(unittest.TestCase):
    def test_parse_newest_first_with_kinds(self):
        eps = sf.parse_feed(FEED)
        self.assertEqual([e["id"] for e in eps], ["lmo9LBPLGkQ", "abcdefghijk", "33kD1W_GP-o"])
        self.assertEqual(eps[0]["kind"], "daily"); self.assertEqual(eps[0]["show"], "Gold News")
        self.assertEqual(eps[0]["title"], "Gold News | Death Lotus plunges 41% in a day | WoW Forever, Dec 20")
        self.assertEqual(eps[1]["kind"], "other"); self.assertEqual(eps[1]["show"], "")
        self.assertEqual(eps[2]["kind"], "raid")
        self.assertEqual(eps[0]["published"], 1797858000)

    def test_every_show_name_maps_back(self):
        for kind, s in sf.shows.SHOWS.items():
            self.assertEqual(sf.kind_of(f"{s['name']} | something"), kind)
        self.assertEqual(sf.kind_of("gold news|lower case"), "daily")
        self.assertEqual(sf.kind_of("Gold Newsletter | x"), "other")
        # Titles before Dec 21 named the show at the end.
        self.assertEqual(sf.kind_of("Truesilver Transformer jumps 99% in a day | WoW Forever Gold News, Dec 20"), "daily")
        self.assertEqual(sf.kind_of("Flasks before raid night | WoW Forever Raid Prep"), "raid")
        self.assertEqual(sf.kind_of("WoW Forever: Death Lotus -41% | GoldCandle Daily 2026-12-19"), "daily")
        self.assertEqual(sf.kind_of("WoW Forever Blue Post: A Letter | GoldCandle News 2026-12-19"), "news")

    def test_empty_feed(self):
        doc = sf.build(sf.parse_feed('<feed xmlns="http://www.w3.org/2005/Atom"><title>x</title></feed>'), now=5)
        self.assertEqual(doc, {"v": 1, "updated": 5, "channel": "https://www.youtube.com/@GrixGoldCandle", "episodes": []})
        json.dumps(doc)

    def test_channel_id_from_page(self):
        cid = "UC" + "a" * 22
        self.assertEqual(sf.channel_id_from_page(f'<link rel="canonical" href="https://www.youtube.com/channel/{cid}">'), cid)
        self.assertEqual(sf.channel_id_from_page(f'..."externalId":"{cid}",...'), cid)
        self.assertIsNone(sf.channel_id_from_page("<html>nothing</html>"))

    def test_channel_id_variable_is_checked(self):
        os.environ["GOLDCANDLE_YT_CHANNEL_ID"] = "not-an-id"
        try:
            with self.assertRaises(SystemExit): sf.resolve_channel_id()
            os.environ["GOLDCANDLE_YT_CHANNEL_ID"] = "UC" + "b" * 22
            self.assertEqual(sf.resolve_channel_id(), "UC" + "b" * 22)
        finally:
            del os.environ["GOLDCANDLE_YT_CHANNEL_ID"]


if __name__ == "__main__":
    unittest.main()
