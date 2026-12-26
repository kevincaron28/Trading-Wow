"""Player News rules (media/player_news.py; Kevin, Dec 26). python -m unittest media/test_player_news.py"""
import datetime as dt, json, os, pathlib, sys, tempfile, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "studio3d")]
import player_news as P, produce, publish, ready_post, playlists, thumbnail, wowhead  # noqa: E402

NOW = dt.datetime(2026, 12, 10, 14, 0, tzinfo=P.UTC)   # 9 AM Toronto, a Thursday
WH, WT = "World First Hyjal Summit Cleared by Vexillum in WoW: Forever", "Vexillum Claims World First Hyjal Summit in WoW Forever"
RECAP = {"end": dt.datetime(2026, 12, 10, 12, tzinfo=P.UTC).timestamp(), "raid": {"soldPerDay": 298550, "prevSoldPerDay": 233596, "change": 27.806126817240017}}


def rep(site, title, hours=6, text=""):
    return dict(site=site, title=title, text=title + ". " + text, link=f"https://{site.lower().replace(' ', '')}.com/a", at=NOW - dt.timedelta(hours=hours), forever=True)


def rss(rows, cat=""):
    items = "".join(f"<item><title>{t}</title><link>{l}</link><pubDate>{d:%a, %d %b %Y %H:%M:%S} +0000</pubDate>{cat}<description>{x}</description></item>" for t, l, d, x in rows)
    return f"<rss><channel>{items}</channel></rss>".encode()


class PlayerNews(unittest.TestCase):
    def one(self, *reports, now=NOW, items=None): return P.stories(list(reports), now, items)

    def test_two_sites_and_the_same_names(self):
        s, = self.one(rep("Wowhead", WH, 8), rep("Warcraft Tavern", WT, 5))
        self.assertEqual(s["hook"], "World first! Vexillum cleared Hyjal Summit."); self.assertEqual(s["voice"], "All 13 bosses are down, and the Wild King fell last.")
        self.assertRegex(s["key"], P.KEY.pattern); self.assertEqual([r["site"] for r in s["reports"]], ["Wowhead", "Warcraft Tavern"])
        self.assertEqual(self.one(rep("Wowhead", WH)), [])                                        # one site
        self.assertEqual(self.one(rep("Wowhead", WH), rep("Wowhead", WT)), [])                    # one site twice
        self.assertEqual(self.one(rep("Wowhead", WH), rep("Icy Veins", WT.replace("Vexillum", "Numen"))), [])   # two sites, two guilds
        self.assertEqual(self.one(rep("Wowhead", WH, 30), rep("Icy Veins", WT, 5)), [])           # one of them older than a day

    def test_drama_money_parts_and_guesses_are_left_out(self):
        for bad in ("They were later banned.", "Accused of an exploit.", "The run was sold for $500.", "Rumors say more."):
            self.assertEqual(self.one(rep("Wowhead", WH), rep("Icy Veins", WT, 5, bad)), [], bad)
        # a third site's sour report about the same guild also stops it
        self.assertEqual(self.one(rep("Wowhead", WH), rep("Icy Veins", WT), rep("PC Gamer", "WoW Forever guild Vexillum disqualified")), [])
        for t in ("World First Eighth Boss of Barrow Deeps Down in Forever", "The race for world first Barrow Deeps in WoW Forever",
                  "Who will get World First Hyjal Summit in WoW Forever?", "Ten Things We Love About WoW Forever Guilds"):
            self.assertIsNone(P.tell(rep("Wowhead", t)), t)

    def test_other_stories_we_can_tell(self):
        ev = self.one(rep("Wowhead", "The Gates of Ahn'Qiraj Have Opened in WoW: Forever"), rep("Icy Veins", "AQ Gates Opened on WoW Forever"))
        self.assertEqual(ev[0]["label"], "SERVER EVENT")
        items = {"1": "Pendulum of Doom"}
        a, b = rep("Wowhead", "Pendulum of Doom Sells for 45k Gold in WoW: Forever"), rep("Icy Veins", "Pendulum of Doom sold for 45,000 gold on WoW Forever")
        self.assertEqual(self.one(a, b, items=items)[0]["hook"], "One Pendulum of Doom just sold for 45,000 gold.")
        self.assertEqual(self.one(a, rep("Icy Veins", "Pendulum of Doom sold for 40,000 gold on WoW Forever"), items=items), [])   # the figures differ

    def test_only_on_quiet_days_and_never_in_a_shows_hours(self):
        post = {"id": 1, "topic_id": 2, "category_id": 346, "topic_title": "Hotfixes", "created_at": (NOW - dt.timedelta(hours=3)).isoformat()}
        old = dict(post, created_at=(NOW - dt.timedelta(hours=30)).isoformat())
        calm = wowhead.parse(rss([(WH, "https://www.wowhead.com/news=384174/x", NOW, "")], "<category>Forever</category>"))
        busy = wowhead.parse(rss([("Eighth Boss of Barrow Deeps Nerfed in WoW: Forever", "https://www.wowhead.com/news=384175/x", NOW - dt.timedelta(hours=2), "")], "<category>Forever</category>"))
        self.assertTrue(P.quiet(NOW, {"posts": [old]}, calm)); self.assertFalse(P.quiet(NOW, {"posts": [post]}, calm))
        self.assertFalse(P.quiet(NOW, {"posts": [old]}, busy)); self.assertFalse(P.quiet(NOW, None, calm)); self.assertFalse(P.quiet(NOW, {"posts": [old]}, []))
        for h, want in ((14, True), (17, False), (23, False), (1, False), (3, True)): self.assertEqual(P.open_now(NOW.replace(hour=h)), want, h)
        tuesday = dt.datetime(2026, 12, 29, 14, tzinfo=P.UTC); self.assertFalse(P.open_now(tuesday)); self.assertTrue(P.open_now(tuesday.replace(hour=7)))

    def test_ends_on_our_own_number_or_not_at_all(self):
        self.assertEqual(P.money(RECAP, "", NOW)["voice"], "And raid supplies on our auction house? Sales rose 28 percent in a day.")
        for bad in (None, {}, dict(RECAP, raid={}), dict(RECAP, raid={"change": 0.4}), dict(RECAP, end=RECAP["end"] - 3 * 86400)): self.assertIsNone(P.money(bad, "", NOW))

    def test_the_whole_video_and_its_ok(self):
        import show_script as S, show3d, title_frame, shows
        story, = self.one(rep("Wowhead", WH, 8), rep("Warcraft Tavern", WT, 5))
        ep = P.episode(story, RECAP, NOW, produce.base_episode, produce.raid_bars); ep["ticker"] = []; produce.sign_off(ep)
        show = S.build({"news": ep}, mode="short"); S.check(show, {"news": ep})
        said = [(b["speaker"], b["voice"]) for b in show["beats"]]
        self.assertEqual(said[0], ("grix", "World first! Vexillum cleared Hyjal Summit.")); self.assertIn("Fenwick", said[1][1])
        self.assertEqual(said[2:4], [("fenwick", "All 13 bosses are down, and the Wild King fell last."), ("grix", "And raid supplies on our auction house? Sales rose 28 percent in a day.")])
        words = json.dumps([show["beats"], show3d.show_name(show), title_frame.facts(show, "DEC 10, 2026")])
        self.assertEqual(title_frame.facts(show, "x")["realm"], [])                              # "Horde" on the cover would read as the guild's side
        self.assertNotIn("BLIZZARD", words.upper()); self.assertEqual(show3d.show_name(show), "PLAYER NEWS")
        self.assertEqual(shows.name("news"), "Blizzard News")                                     # Blizzard's own news keeps its name
        md = produce.metadata(ep); y = md["youtube"]
        self.assertTrue(y["title"].startswith("Player News | World first! Vexillum cleared Hyjal Summit"), y["title"])
        self.assertIn("Reported by Wowhead: https://wowhead.com/a and Warcraft Tavern: https://warcrafttavern.com/a", y["description"]); self.assertNotIn("Blizzard", y["description"])
        self.assertIsNone(playlists.show_of(md)); self.assertTrue(md["player_news"])
        with tempfile.TemporaryDirectory() as d:
            sw = pathlib.Path(d) / "on"; self.assertTrue(P.held(md, sw)); sw.write_text(""); self.assertFalse(P.held(md, sw)); self.assertFalse(P.held({}, sw))
            md["sha256"] = "a" * 64; (pathlib.Path(d) / "publication.json").write_text(json.dumps(md))
            note = ready_post.notice(d, "goldcandle-live-" + "-".join(md["episode_id"].split("-")[2:]), "x")
            self.assertEqual(note["title"], "Ready to post: GoldCandle Player News 2026-12-10"); self.assertIsNotNone(ready_post.parse(note["body"]))
        old = {k: os.environ.pop(k, None) for k in ("GOLDCANDLE_AUTOPUBLISH", "GOLDCANDLE_APPROVED_SHA")}
        try:
            os.environ["GOLDCANDLE_AUTOPUBLISH"] = "on"
            if not P.SWITCH.exists():
                with self.assertRaises(publish.Refused): publish.check_approval("a" * 64, md)      # the standing yes for shows isn't one for these
                os.environ["GOLDCANDLE_APPROVED_SHA"] = "a" * 64; publish.check_approval("a" * 64, md)
            self.assertEqual(publish.check_approval("b" * 64, {}), "standing approval")
        finally:
            for k, v in old.items(): os.environ.pop(k, None); v is not None and os.environ.update({k: v})

    def test_unreadable_feeds_are_left_out(self):
        def fetch(url):
            if "wowhead" in url: return rss([(WH, "https://www.wowhead.com/news=384174/x", NOW, "")], "<category>Forever</category>")
            if "tavern" in url: return (b'<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://www.warcrafttavern.com/forever/news/'
                                       b'vexillum-claims-world-first-hyjal-summit-in-wow-forever/</loc><lastmod>2026-12-10T03:45:56+00:00</lastmod></url></urlset>')
            if "massively" in url: return b"<html>not a feed"
            raise OSError("no")
        s, = self.one(*P.read(fetch)); self.assertEqual(s["title"], "Vexillum clears Hyjal Summit")
        # rule 4 on the whole reports: a sour word, a missing guild or an unreadable page means no story
        page = lambda x: lambda url: ("<p>" + "Vexillum beat all of Hyjal Summit first. " * 9 + x + "</p>").encode()
        self.assertTrue(P.clean(s, page(""))); self.assertFalse(P.clean(s, page("The guild was banned."))); self.assertFalse(P.clean(s, lambda url: b"<p>hello</p>"))
        def down(url): raise OSError("no")
        self.assertFalse(P.clean(s, down))


if __name__ == "__main__": unittest.main()
