"""More Blizzard news (Kevin, Jan 1 2027: "More news"; media/more_news.py): one Short for every real post, nothing twice, no
filler, and the switch that goes back. Real posts of December 2026 from media/fixtures.
Run: python -m unittest discover -s media -p 'test_more_news.py' -v"""
import contextlib, datetime as dt, io, json, pathlib, sys, tempfile, unittest
from unittest import mock
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import more_news as m, news, produce, wowhead
from produce import base_episode, speech_gold, metadata

UTC = dt.timezone.utc
FIX = HERE / "fixtures"
REAL = {pid: json.loads((FIX / f"forum-post-{pid}.json").read_text()) for pid in (31357638, 31374554, 31387334, 31387426, 31414124)}
TITLES = {31357638: ("PTR Patch 1.60.2 Development Notes", 355), 31374554: ("WoW: Forever Hotfixes - December 17, 2026", 352),
          31387334: ("WoW: Forever Hotfixes - December 18, 2026", 352), 31387426: ("A Letter From the WoW Forever Team", 347),
          31414124: ("Mage Tuning Incoming - December 22", 347)}
CAMPFIRE = {"id": 31381937, "topic_id": 2454732, "post_number": 8, "username": "Kaivax", "user_title": "Community Manager", "created_at": "2026-12-18T18:30:23Z",
            "cooked": "<p>I have good news!</p><p>With a hotfix that is now live, Camping buffs are no longer lost when a player receives a similar buff. Now, the Camping "
                      "buff shifts to provide 0 value while the non-Camping buff is active.</p>"}
LOCKOUT = {"id": 31359721, "topic_id": 2452040, "post_number": 9, "username": "Kaivax", "user_title": "Community Manager", "created_at": "2026-12-16T23:49:15Z",
           "cooked": "<p>Confirming that we’ve been tracking a bug where some players are seeing lockout indicators in the Group Finder UI for raids they completed last week.</p>"}


def row(pid, title=None, cat=347, post=None):
    p = post or REAL[pid]; title, cat = (title, cat) if title else TITLES[pid]
    return {"id": pid, "topic_id": p["topic_id"], "post_number": p.get("post_number", 1), "topic_title": title, "category_id": cat, "created_at": p["created_at"],
            "username": p["username"]}


def report(title, text, at, n, cats=("Forever",)):
    return dict(title=title, link=f"https://www.wowhead.com/news={n}/x-{n}", text=f"{title}. {text}", cats=list(cats), at=at)


def at(day, h, mi=0): return dt.datetime(2026, 12, day, h, mi, tzinfo=UTC)


def run(rows, now, items=(), posts=None, articles=None, why=None):
    posts = {**REAL, 31381937: CAMPFIRE, 31359721: LOCKOUT, **(posts or {})}
    return m.due_stories({"posts": rows}, posts.get, list(items), lambda s: (articles or {}).get(wowhead.news_id(s)), now, {}, why)


def told(s): return m.episode(s, {}, {}, base_episode, speech_gold, {"posts": []}, REAL.get)


class ForumTests(unittest.TestCase):
    def test_every_post_of_a_day_gets_its_own_short(self):
        # Dec 19, 01:17 and 01:26 UTC: the hotfix list and the letter. Only the letter got a Short then.
        got = run([row(31387334), row(31387426)], at(19, 2))
        self.assertEqual([s["key"] for s in got], ["2026-12-19-w831387334", "2026-12-19-w831387426"])
        hot, letter = (told(s) for s in got)
        self.assertIn("10 changes are listed", hot["scenes"][0]["voice"])
        self.assertIn("will not be the norm going forward", letter["scenes"][0]["voice"])
        self.assertEqual((hot.get("urgent"), letter.get("urgent")), (True, None))
        self.assertEqual(metadata(hot)["youtube"]["title"].split(" | ")[0], "Blizzard News")
        self.assertIn("Full official post from Blizzard: https://us.forums.blizzard.com/en/wow/t/2403040/", metadata(hot)["youtube"]["description"])

    def test_a_day_to_make_it_then_gone(self):
        self.assertEqual(len(run([row(31414124)], at(22, 18))), 1)
        self.assertEqual(run([row(31414124)], at(22, 19)), [])

    def test_keys_fit_the_shows_names(self):
        import ready_post
        k = m.key_of(31414124, at(21, 18))
        self.assertTrue(m.KEY.match(k)); self.assertLessEqual(len(k), 22)
        self.assertTrue(wowhead.KEY.match(k)); self.assertTrue(ready_post.ARTIFACT_RE.match(f"goldcandle-live-news-{k}"))
        import player_news
        self.assertFalse(player_news.KEY.match(k))

    def test_nothing_new_in_it_no_short(self):
        why = {}
        self.assertEqual(run([row(31359721, "Weekly Raid lockout hasn't reset yet", 352, LOCKOUT)], at(17, 1), why=why), [])
        self.assertIn("nothing in it changes", list(why.values())[0])
        player = dict(REAL[31387334], username="Someone", user_title="", staff=False, moderator=False, admin=False)
        self.assertEqual(run([row(31387334)], at(19, 2), posts={31387334: player}), [])
        self.assertEqual(run([row(31387334)], at(19, 2), posts={31387334: None}), [])

    def test_an_answer_to_players_never_reads_the_players_title(self):
        got = run([row(31381937, "Please change campfire buffs to not get wiped out by blessing of kings", 347, CAMPFIRE)], at(18, 20))
        ep = told(got[0]); s = ep["scenes"][0]
        self.assertEqual(s["title"], "Camping buffs are no longer lost")
        self.assertNotIn("Please change", s["voice"]); self.assertNotIn("Please change", json.dumps(metadata(ep)))
        self.assertIn("With a hotfix that is now live, Camping buffs are no longer lost when a player receives a similar buff.", s["voice"])

    def test_a_change_is_said_once(self):
        # the answer above, then the same change in that evening's list: the list's Short reads the others
        got = run([row(31381937, "Please change campfire buffs", 347, CAMPFIRE), row(31387334)], at(19, 2))
        self.assertEqual(len(got), 2)
        said = " ".join(s["voice"] for s in told(got[1])["scenes"])
        self.assertNotIn("Camping buffs", said); self.assertIn("Iron Will", said)
        # the same answer pasted in two topics
        twin = dict(CAMPFIRE, id=31381938, topic_id=5, created_at="2026-12-18T18:35:00Z")
        got = run([row(31381937, "A", 347, CAMPFIRE), row(31381938, "B", 347, twin)], at(18, 20), posts={31381938: twin})
        self.assertEqual([s["key"] for s in got], ["2026-12-18-w831381937"])

    def test_the_test_realm_is_never_told_as_the_live_game(self):
        ep = told(run([row(31357638)], at(16, 22))[0])
        self.assertEqual(ep["scenes"][0]["label"], "TEST REALM"); self.assertIn("test realm", ep["scenes"][0]["voice"])

    def test_two_posts_with_one_title_are_told_apart(self):
        # Dec 12, 05:55 and 05:56 UTC: both "WoW Forever Class Tuning Incoming - December 15" (show_pick.py drops a second Short of one title)
        def post(pid, mi, *lists):
            return {"id": pid, "topic_id": 77, "post_number": pid - 800, "username": "Kaivax", "created_at": f"2026-12-12T05:{mi}:00Z",
                    "cooked": "<ul>" + "".join(f"<li><strong>{c}</strong><ul><li>{t}</li></ul></li>" for c, t in lists) + "</ul>"}
        posts = {801: post(801, 55, ("Paladin", "Light’s Vigil (all ranks) mana cost reduced by 20%."), ("Priest", "Soul Warding mana discount raised to 30%.")),
                 802: post(802, 56, ("Warrior", "Mortal Strike now deals 150% Weapon damage (Was 100%)."))}
        got = run([row(k, "WoW Forever Class Tuning Incoming - December 15", 347, p) for k, p in posts.items()], at(12, 7), posts=posts)
        self.assertEqual([told(s)["scenes"][0]["title"] for s in got], ["Class Tuning Incoming - December 15: Paladin and Priest", "Class Tuning Incoming - December 15: Warrior"])

    def test_follow_up_and_answer_titles(self):
        live = {"id": 820, "topic_id": 78, "post_number": 40, "username": "Kaivax", "created_at": "2026-12-14T21:12:00Z",
                "cooked": "<p>This change is now live, and all raid drops that we intended to update have now been updated.</p>"}
        first = {"id": 810, "topic_id": 78, "post_number": 1, "username": "Kaivax", "created_at": "2026-12-10T01:35:00Z", "cooked": ""}
        name = "WoW Forever Raid Items Update Incoming"
        ours = run([row(820, name, 347, live), row(810, name, 347, first)], at(14, 22), posts={820: live, 810: first})
        self.assertEqual(told(ours[0])["scenes"][0]["title"], "Follow-up: Raid Items Update Incoming")
        theirs = run([row(820, "when will raid items be fixed", 347, live)], at(14, 22), posts={820: live})
        self.assertEqual(told(theirs[0])["scenes"][0]["title"], "Blizzard answers players")

    def test_the_sentence_with_the_news(self):
        # the shape of Dec 16's "Additional Raid Adjustments": five paragraphs of background before the change
        p = {"cooked": "<p>We plan to share more on our process and our plans for future content. We do plan to discuss this on the next podcast.</p>"
                       "<p>We’ve sent a number of hotfixes since last week to ease the raids.</p>"
                       "<p>Starting tomorrow, we will roll out further reductions to the health and damage of almost every encounter.</p>"}
        self.assertEqual(m.gist(p), "Starting tomorrow, we will roll out further reductions to the health and damage of almost every encounter.")
        for pid, said in ((31357638, "We’ve now enabled the Hardcore ruleset"), (31387426, "will not be the norm going forward")):
            self.assertIn(said, m.gist(REAL[pid]))

    def test_a_spell_named_like_an_item_gets_no_price(self):
        lines = [("Boss", "Ruinous Blight initial damage reduced by 10%."), ("Items", "Savory Turtle Stew now sells for 5 silver.")]
        self.assertEqual(m.spells(lines, {"1": "Ruinous Blight", "2": "Savory Turtle Stew"}), {"1"})

    def test_at_most_six_a_day(self):
        posts = {900 + i: {"id": 900 + i, "topic_id": i, "username": "Kaivax", "created_at": f"2026-12-20T{i:02d}:00:00Z",
                           "cooked": f"<ul><li>Spell number {word} now deals more damage to beasts.</li></ul>"}
                 for i, word in enumerate("alpha bravo charlie delta echo foxtrot golf hotel".split(), 1)}
        why = {}
        got = run([row(k, f"Tuning {k}", 347, p) for k, p in posts.items()], at(20, 12), posts=posts, why=why)
        self.assertEqual(len(got), 6); self.assertEqual(got[0]["row"]["id"], 901)
        self.assertEqual(sum("a day" in w for w in why.values()), 2)


class ShowTests(unittest.TestCase):
    def test_a_long_list_makes_a_show(self):
        # Jan 1, 2027: a list with more changes than the show kept was refused by the show's own check, so no long hotfix post
        # could get a Short. Every Short made here passes that check, with room for the real voices.
        with mock.patch.object(sys, "path", [str(HERE.parent / "studio3d")] + sys.path), mock.patch.dict("os.environ", {"GOLDCANDLE_LENGTH": "short"}):
            import show_script
            for pid, now in ((31374554, at(18, 2)), (31387334, at(19, 2)), (31387426, at(19, 2)), (31414124, at(21, 20)), (31357638, at(16, 22))):
                ep = produce.sign_off(told(run([row(pid)], now)[0]))
                show = show_script.build({"news": ep}); show_script.check(show, {"news": ep})
                self.assertLessEqual(show["estimate"], 45, pid)
            lead = show_script.build({"news": produce.sign_off(told(run([row(31374554)], at(18, 2))[0]))})["beats"]
            self.assertIn("herbs harvested per node", next(b["voice"] for b in lead if b["role"] == "story"))   # what touches gold first


class TidyTests(unittest.TestCase):
    def test_counts_changes_only(self):
        # Blizzard's Dec 18 list has 10 changes; its developers' note and the four trainers under one change aren't changes
        self.assertEqual(len(news.lines(REAL[31387334]["cooked"])), 13)
        lines = [t for _, t in news.lines(m.tidy(REAL[31387334]["cooked"]))]
        self.assertEqual(len(lines), 10)
        self.assertIn("Camping buffs are no longer lost when a player receives a similar buff.", lines)
        self.assertTrue(any(t.endswith("given the training for free.") for t in lines)); self.assertFalse(any("Danitha" in t for t in lines))

    def test_a_list_of_names_joins_its_line_and_a_list_of_changes_stays(self):
        names = "<ul><li>The following recipes are no longer Bind-on-Pickup:<ul><li>Savory Turtle Stew</li><li>Bear Bruscitti</li></ul></li></ul>"
        self.assertEqual([t for _, t in news.lines(m.tidy(names))], ["The following recipes are no longer Bind-on-Pickup: Savory Turtle Stew and Bear Bruscitti."])
        changes = "<ul><li>We have made the following changes to Mage:<ul><li>Scorch damage increased by 12%.</li><li>Fireball damage increased by 13%.</li></ul></li></ul>"
        self.assertEqual(len(news.lines(m.tidy(changes))), 2)


class SameTests(unittest.TestCase):
    def test_same_change(self):
        self.assertTrue(m.same("Pyroblast (non-periodic) base impact damage increased by 11%.", "Pyroblast (non-periodic) impact damage increased by 11%."))
        self.assertFalse(m.same("Scorch base damage increased by 12%", "Scorch base damage increased by 13%"))
        self.assertFalse(m.same("Arcane Missiles damage increased by 13%.", "Arcane Blast damage increased by 13%."))


class WowheadTests(unittest.TestCase):
    MAGE = report("Mage Buffs Coming Tomorrow with Weekly Reset in WoW: Forever", "Blizzard has announced that mages are getting buffs with the weekly maintenance tomorrow!", at(21, 18, 59), 384317)

    def test_blizzards_own_post_wins_and_isnt_told_twice(self):
        why = {}
        self.assertEqual([s["key"] for s in run([row(31414124)], at(21, 20), [self.MAGE], why=why)], ["2026-12-21-w831414124"])
        self.assertIn("already has a Short", why["2026-12-21-w384317"])
        # Blizzard's post can't be read: Wowhead's report goes, with the changes its article lists
        art = {"384317": ("[quote][ul][li][spell=133] damage increased by 13%[/li][/ul][/quote]", {("spell", "133"): "Fireball"})}
        got = run([row(31414124)], at(21, 20), [self.MAGE], posts={31414124: None}, articles=art)
        self.assertEqual([s["key"] for s in got], ["2026-12-21-w384317"]); self.assertIn("13", told(got[0])["scenes"][1]["voice"])

    def test_hotfix_reports_on_a_day_blizzard_posted(self):
        # before: dropped because Blizzard posted something else that day
        farm = report("Another Solo Farm Bites the Dust - Rogue DMT Hotfixed", "A farm is gone in WoW: Forever.", at(21, 21), 384327)
        art = {"384327": ("[quote][npc=14324] is now immune to Sap[/quote]", {("npc", "14324"): "Cho'Rush the Observer"})}
        self.assertEqual(wowhead.day_stories([farm], dt.date(2026, 12, 21), True), [])
        self.assertEqual(len(run([row(31414124)], at(21, 22), [farm], articles=art)), 2)

    def test_no_list_no_short(self):
        why = {}; farm = report("Shaper's Terrace Hotfixed in WoW: Forever", "The farm has now been hotfixed.", at(22, 3), 384321)
        self.assertEqual(run([], at(22, 4), [farm], why=why), []); self.assertIn("no list", why["2026-12-22-w384321"])

    def test_a_date_blizzard_set(self):
        hc = report("World of Warcraft: Forever Hardcore Ruleset Goes Live February 4th", "The Hardcore Ruleset will have a global launch on February 4th!", at(16, 18), 384264)
        s = told(run([], at(16, 19), [hc])[0])["scenes"][0]
        self.assertEqual((s["title"], s["metric"]), ("Hardcore Ruleset: Feb 4", "FEB 4")); self.assertIn("Hardcore Ruleset: February 4.", s["voice"])
        for title, text in (("Hardcore Ruleset Goes Live February 4th", "Players can't wait."),                 # the report doesn't confirm the date
                            ("Hardcore Ruleset Goes Live December 4th", "It went live on December 4th.")):     # not ahead
            self.assertIsNone(m.topic(report(title, text, at(16, 18), 1)), title)

    def test_what_was_buffed_is_named_cleanly(self):
        d = m.topic(report("Arcanum of Rapidity Enchant Buffed for Casters in WoW: Forever Hotfix", "A hotfix.", at(22, 19), 1))
        self.assertTrue(d["voice"].startswith("In a Forever hotfix, Blizzard buffed Arcanum of Rapidity Enchant for casters."), d["voice"])

    def test_no_change_told_as_one(self):
        for title, text in (("Elder Minderel in Hyjal Summit Didn't Get Nerfed in WoW: Forever", "Blizzard posted massive nerfs for Hyjal Summit."),
                            ("Additional Changes to Last Two Bosses of Hyjal Summit", "Two changes that don't match the announced nerfs."),
                            ("Blizzard Releases New Video Highlighting Professions in WoW: Forever", "Blizzard has released a new video highlighting professions."),
                            ("Almost Every Encounter Will Be Nerfed Soon", "Blizzard says almost every raid encounter will be nerfed.")):
            tp = m.topic(report(title, text, at(17, 1), 1)); self.assertTrue(tp is None or not tp.get("what", "").startswith("Almost"), (title, tp))
        tp = m.topic(report("Blizzard Once Again Confirms No Plans for WoW Token or Boost in Forever", "They do not plan to add the token.", at(17, 1), 1))
        self.assertEqual(tp["kind"], "policy")


class SwitchTests(unittest.TestCase):
    def test_switch(self):
        self.assertTrue(m.on({})); self.assertFalse(m.on({"GOLDCANDLE_MORE_NEWS": "OFF"}))

    def test_the_hourly_check_survives_a_broken_feed(self):
        import runpy
        out, err = io.StringIO(), io.StringIO()
        def read(req, timeout=0):
            url = req.full_url
            if "wowhead.com" in url: raise OSError("HTTP Error 503")
            body = {"posts": [row(31387334)]} if "blizzard-tracker" in url else REAL[31387334]
            return contextlib.closing(io.BytesIO(json.dumps(body).encode()))
        class Now(dt.datetime):
            @classmethod
            def now(cls, tz=None): return at(19, 2)
        with mock.patch("urllib.request.urlopen", read), mock.patch("time.sleep"), mock.patch.object(dt, "datetime", Now), \
                mock.patch.object(m, "_kept", lambda name, get: get()), mock.patch.object(produce, "fetch", lambda f: {}), \
                mock.patch.dict("os.environ", {"GOLDCANDLE_MORE_NEWS": "on"}), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            runpy.run_path(str(HERE / "wowhead.py"), run_name="__main__")
        self.assertEqual(json.loads(out.getvalue().splitlines()[-1]), ["2026-12-19-w831387334"])
        self.assertIn("SOURCE DOWN: wowhead HTTP Error 503", err.getvalue())

    def test_quiet_day_reads_nothing(self):
        def never(*a): raise AssertionError("read for nothing")
        self.assertEqual(m.due_stories({"posts": [row(31387334)]}, never, [], never, at(25, 12), never), [])

    def test_produce_makes_the_post_and_the_old_day_key_still_works_when_off(self):
        with tempfile.TemporaryDirectory() as t:
            fx = pathlib.Path(t) / "fx"; (fx / "latest").mkdir(parents=True)
            (fx / "forum-groups_blizzard-tracker_posts.json").write_text(json.dumps({"posts": [row(31387334), row(31387426)]}))
            for pid in (31387334, 31387426): (fx / f"forum-posts_{pid}.json").write_text(json.dumps(REAL[pid]))
            (fx / "wowhead-forever.xml").write_text("<rss><channel></channel></rss>")
            (fx / "items.json").write_text("{}"); (fx / f"latest/{produce.HOUSE}.json").write_text('{"items": {}}')
            def make(key, env):
                out = pathlib.Path(t) / f"{key}-{env}"
                with mock.patch.dict("os.environ", {"GOLDCANDLE_MORE_NEWS": env}), contextlib.redirect_stdout(io.StringIO()), \
                        mock.patch.object(sys, "argv", ["produce.py", "--kind", "news", "--key", key, "--now", "2026-12-19T02:00:00+00:00", "--fixtures", str(fx), "--plan-only", "--out", str(out)]):
                    produce.main()
                return json.loads((out / "episode.json").read_text()) if (out / "episode.json").exists() else None
            self.assertEqual(make("2026-12-19-w831387334", "on")["post_ids"], [31387334])
            self.assertEqual(make("2026-12-19-w831387426", "on")["post_ids"], [31387426])
            self.assertIsNone(make("2026-12-19", "on"))
            (fx / "wowhead-forever.xml").write_text("<html>down")   # Wowhead's feed is broken: Blizzard's own posts still get theirs
            self.assertEqual(make("2026-12-19-w831387334", "on")["post_ids"], [31387334])
            self.assertEqual(make("2026-12-19", "off")["post_ids"], [31387426])   # the newest topic, one a day


if __name__ == "__main__":
    unittest.main()
