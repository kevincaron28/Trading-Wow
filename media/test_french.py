"""The French weekly (media/french.py): switch, numbers, the episode's figures equal the English weekly's, metadata,
publishing to YouTube only with the French playlist, and the catch-up list. Real recap of Dec 22, 2026 (data branch)."""
import datetime as dt, json, os, pathlib, sys, tempfile, unittest, hashlib
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import french as F, produce as P, publish, captions, catch_up, broadcast_v2 as v2  # noqa: E402

FIX = HERE / "fixtures" / "french-weekly"
UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 23, 3, 0, tzinfo=UTC)


def load():
    return json.loads((FIX / "recap/113/weekly-2026-12-22.json").read_text()), json.loads((FIX / "items.json").read_text())


class Switch(unittest.TestCase):
    def test_off_by_default_and_env_wins(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(F.on({}, d))
            (pathlib.Path(d) / F.SWITCH).write_text("")
            self.assertTrue(F.on({}, d))
            self.assertFalse(F.on({F.SWITCH: "off"}, d))
        with tempfile.TemporaryDirectory() as d:
            self.assertTrue(F.on({F.SWITCH: "on"}, d))

    def test_the_switch_file_decides(self):
        # Kevin turned it on on Dec 24 ("Yes", PR 419); deleting the file turns it off again. Either way the tests pass.
        self.assertEqual(F.on({}), (F.ROOT / F.SWITCH).is_file())

    def test_playlist_id_from_env_or_file(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(F.playlist_id({}, d), "")
            self.assertEqual(F.playlist_id({F.PLAYLIST: "PLabcdefghij123"}, d), "PLabcdefghij123")
            self.assertEqual(F.playlist_id({F.PLAYLIST: "bad id!"}, d), "")
            (pathlib.Path(d) / F.PLAYLIST).write_text("PLfromfile_12345\n")
            self.assertEqual(F.playlist_id({}, d), "PLfromfile_12345")

    def test_window(self):
        self.assertTrue(F.in_window(NOW))
        self.assertFalse(F.in_window(NOW.replace(hour=12, minute=30)))
        self.assertFalse(F.in_window(NOW.replace(hour=8, minute=30)))
        self.assertTrue(F.in_window(NOW.replace(hour=2, minute=0)))

    def test_window_on_a_maintenance_tuesday(self):
        at = lambda h, m=0, day=29: NOW.replace(day=day, hour=h, minute=m); fr = "2026-12-29-fr"
        self.assertFalse(F.in_window(at(13, 34), fr)); self.assertTrue(F.in_window(at(13, 46), fr))     # 8:35 AM Toronto
        self.assertTrue(F.in_window(at(17, 59), fr)); self.assertFalse(F.in_window(at(18, 0), fr))      # raid prep and the daily have the evening
        self.assertFalse(F.in_window(at(0, 59, 30), fr)); self.assertTrue(F.in_window(at(1, 0, 30), fr))   # from 8 PM again
        self.assertTrue(F.in_window(at(12, 0, 30), fr))        # and the next morning
        self.assertFalse(F.in_window(at(9, 0, 25), "2026-12-22-fr")); self.assertTrue(F.in_window(at(2, 29, 25), "2026-12-22-fr"))   # the first one, as before


class Numbers(unittest.TestCase):
    def test_percent(self):
        self.assertEqual(F.pct(81.2), "+81\u00a0%"); self.assertEqual(F.pct(-4.46), "−4,5\u00a0%")
        self.assertEqual(F.speech_pct(-13.4), "13 pour cent"); self.assertEqual(F.speech_pct(5.0), "5 pour cent")
        self.assertEqual(F.speech_pct(4.5), "4,5 pour cent")

    def test_gold(self):
        self.assertEqual(F.gold(123981), "12g 39s 81c"); self.assertEqual(F.gold(12345678), "1\u00a0234g 56s 78c")
        self.assertEqual(F.speech_gold(123981), "12 pièces d'or et 40 d'argent")
        self.assertEqual(F.speech_gold(17000), "1 pièce d'or et 70 d'argent")
        self.assertEqual(F.speech_gold(2680000), "268 pièces d'or")
        self.assertEqual(F.speech_gold(5703), "57 pièces d'argent et 3 de cuivre")
        self.assertEqual(F.speech_gold(100), "1 pièce d'argent")
        self.assertEqual(F.short_gold(45700), "4g 57s")

    def test_same_rounding_as_english(self):
        for c in (5703, 17000, 123981, 999999, 1000000, 2680049):
            en = P.speech_gold(c); fr = F.speech_gold(c)
            self.assertEqual([int(x) for x in __import__("re").findall(r"\d+", en.replace(",", ""))],
                             [int(x) for x in __import__("re").findall(r"\d+", fr)], (en, fr))

    def test_amounts_and_dates(self):
        self.assertEqual(F.speech_amount(735400), "environ 735 mille")
        self.assertEqual(F.speech_amount(1050000), "environ 1,05 million")
        self.assertEqual(F.speech_amount(2500000), "environ 2,5 millions")
        self.assertEqual(F.short_amount(735400), "735\u00a0000")
        self.assertEqual(F.date(dt.date(2026, 12, 22)), "22 déc. 2026")
        self.assertEqual(F.clock(dt.datetime(2026, 12, 22, 10, 0)), "10 h 00 HE")
        self.assertEqual(F.parse_pct("−4,5\u00a0%"), -4.5)

    def test_tr_only_while_active(self):
        self.assertEqual(F.tr("SUBSCRIBE"), "SUBSCRIBE")
        F.ACTIVE = True
        try: self.assertEqual(F.tr("SUBSCRIBE"), "ABONNEZ-VOUS"); self.assertEqual(F.tr("unknown"), "unknown")
        finally: F.ACTIVE = False


class Episode(unittest.TestCase):
    def setUp(self):
        self.r, self.cat = load()
        self.fr = F.weekly_episode(self.r, self.cat, "2026-12-22", NOW)
        self.en = P.recap_episode(self.r, self.cat, "weekly", "2026-12-22", NOW, manual=True)

    def test_same_figures_as_english(self):
        self.assertEqual(F.figures(self.fr), F.figures(self.en))
        self.assertEqual([s["key_label"] for s in self.fr["scenes"] if s["key_label"] != "IN-GAME EVENT"], [s["label"] for s in self.en["scenes"]])
        self.assertEqual(self.fr["english"]["filename"], self.en["filename"])

    def test_identity(self):
        self.assertEqual(self.fr["key"], "2026-12-22-fr"); self.assertEqual(self.fr["filename"], "goldcandle-113-weekly-2026-12-22-fr")
        self.assertEqual(self.fr["kind"], "weekly"); self.assertEqual(self.fr["lang"], "fr")
        self.assertEqual(self.fr["house"], "US • PVP HORDE")   # the planner's source check (episode3d.check_episode)

    def test_french_item_names_from_the_catalog(self):
        lead = self.fr["scenes"][0]
        self.assertEqual(lead["title"], self.cat[str(lead["item"])][1])
        self.assertEqual(lead["title"], "Saphir bleu")
        self.assertIn("Saphir bleu", lead["voice"]); self.assertIn("pour cent", lead["voice"])

    def test_every_number_said_is_one_the_english_show_says(self):
        """Same figures, same rounding: each number in a French line is in the English line of the same card (decimal comma
        read as a point), apart from the index's name (GoldCandle 100, said "one hundred" in English)."""
        import re
        en = {s["label"]: s.get("copy") or s["voice"] for s in self.en["scenes"]}   # copy: the index board's full line (P29g)
        for s in self.fr["scenes"]:
            if s["key_label"] == "IN-GAME EVENT": continue   # Blizzard's dates: test_event_scene
            said = {n.replace(",", ".") for n in re.findall(r"\d+(?:,\d+)?", s["voice"])} - {"100"}
            english = {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", en[s["key_label"]])}
            self.assertLessEqual(said, english, (s["voice"], en[s["key_label"]]))

    def test_no_english_words_in_the_lines(self):
        for s in self.fr["scenes"]:
            for w in ("percent", " gold", "silver", "this week", "Biggest", "traded"):
                self.assertNotIn(w, s["voice"])

    def test_event_scene(self):
        """The week's in-game event (ROADMAP N6), last, with the English card's event and Blizzard's own dates, in French."""
        import game_events as GE
        D = dt.date
        self.assertEqual(self.fr["scenes"][-1]["key_label"], "IN-GAME EVENT")
        self.assertEqual(self.fr["scenes"][-1]["voice"], "Dans le jeu, la Fête du Voile d'hiver dure toute la semaine, jusqu'au 2 janvier, "
                         "d'après Blizzard. Le 25 décembre, le Grandpère Hiver laisse des cadeaux sous l'arbre.")
        e = F.event_scene(D(2026, 12, 29)); en = GE.weekly_scene(D(2026, 12, 29))
        self.assertEqual((e["event"], e["title"], e["metric"]), (en["event"], "Fête du Voile d'hiver", "FINIT SAMEDI"))
        self.assertTrue(e["voice"].startswith("Dans le jeu, la Fête du Voile d'hiver finit samedi 2 janvier, d'après Blizzard. "))
        self.assertNotIn("cadeaux", e["voice"])                       # Dec 25 is past by then
        self.assertEqual(e["note"], "Dates de Blizzard : 15 déc. au 2 janv.")
        self.assertIsNone(F.event_scene(D(2027, 1, 5)))               # over
        ev = json.loads(json.dumps(next(x for x in GE.calendar() if x["id"] == "winter-veil")))
        starts = F.event_scene(D(2026, 12, 8), [dict(ev, spans=[dict(ev["spans"][0], start="2026-12-11")])])
        self.assertIn("commence vendredi 11 décembre", starts["voice"]); self.assertEqual(starts["metric"], "DÈS VENDREDI")
        self.assertIsNone(F.event_scene(D(2026, 12, 22), [dict(ev, name={"en": "Feast of Winter Veil"})]))   # no French name: nothing
        self.assertIsNone(F.event_scene(D(2026, 12, 22), [dict(ev, spans=[dict(ev["spans"][0], source="https://example.com")])]))
        with mock.patch.dict(os.environ, {"GOLDCANDLE_EVENTS": "off"}): self.assertIsNone(F.event_scene(D(2026, 12, 22)))

    def test_every_do_and_date_highlight_is_in_french(self):
        """A highlight added to or reworded in events.json without its French here would go silent in the French shows."""
        import game_events as GE
        for ev in GE.calendar():
            for h in GE.highlights(ev, None, ("do", "date")): self.assertIn(h["text"], F.FAITS)

    def test_stale_after_three_days(self):
        with self.assertRaises(ValueError):
            F.weekly_episode(self.r, self.cat, "2026-12-22", dt.datetime(2026, 12, 25, 16, tzinfo=UTC))
        self.assertIsNotNone(F.weekly_episode(self.r, self.cat, "2026-12-22", dt.datetime(2026, 12, 25, 14, tzinfo=UTC)))

    def test_metadata(self):
        md = F.metadata(self.fr)
        self.assertEqual(md["episode_id"], "goldcandle-113-weekly-2026-12-22-fr"); self.assertEqual(md["youtube"]["language"], "fr")
        self.assertTrue(md["youtube"]["title"].startswith("Semaine en Or | Saphir bleu bondit de 81"))
        self.assertLessEqual(len(md["youtube"]["title"]), 100)
        self.assertIn("générés par IA", md["youtube"]["description"])
        self.assertIn("Semaine en Or en balado, sur Spotify : https://open.spotify.com/show/1Eq1JEzRGodhXVpNFBb3Wf", md["youtube"]["description"])
        self.assertNotIn("pour cent", md["youtube"]["description"])
        self.assertEqual(md["platforms"], ["youtube"]); self.assertTrue(F.is_french(md))
        self.assertEqual(publish.kind_of(md), "weekly")

    def test_produce_plans_it_only_when_on(self):
        with tempfile.TemporaryDirectory() as d:
            args = ["produce.py", "--kind", "weekly", "--key", "2026-12-22", "--lang", "fr", "--fixtures", str(FIX), "--out", d,
                    "--plan-only", "--now", NOW.isoformat()]
            with mock.patch.object(sys, "argv", args), mock.patch.dict(os.environ, {F.SWITCH: "off"}):
                P.main()
            self.assertFalse((pathlib.Path(d) / "episode.json").exists())
            with mock.patch.object(sys, "argv", args), mock.patch.dict(os.environ, {F.SWITCH: "on"}):
                P.main()
            ep = json.loads((pathlib.Path(d) / "episode.json").read_text())
            self.assertEqual(ep["lang"], "fr")
            self.assertEqual(json.loads((pathlib.Path(d) / "publication.json").read_text())["youtube"]["language"], "fr")


class Screen(unittest.TestCase):
    def test_captions_and_cues(self):
        words = [(0, .3, "Hausse"), (.3, .5, "de"), (.5, .8, "81"), (.8, 1, "pour"), (1, 1.2, "cent"), (1.2, 1.4, ":"), (1.4, 1.8, "Saphir")]
        self.assertEqual([w for _, _, w in captions._display(words)], ["Hausse", "de", "81\u00a0%\u00a0:", "Saphir"])
        self.assertEqual([w for _, _, w in v2.display_words(words)], ["Hausse", "de", "81\u00a0%\u00a0:", "Saphir"])
        F.ACTIVE = True
        try:
            s = {"title": "Saphir bleu", "metric": "+81\u00a0%", "before_label": "6g 84s 74c", "after_label": "12g 39s 81c"}
            ws = [(0, .2, "à"), (.2, .4, "12"), (.4, .6, "pièces"), (.6, .8, "d'or"), (.8, .9, "et"), (.9, 1, "40"), (1, 1.2, "d'argent."),
                  (1.3, 1.5, "81"), (1.5, 1.6, "pour"), (1.6, 1.8, "cent")]
            self.assertEqual([p for _, p in v2.card_cues(s, ws)], ["after", "metric"])
        finally: F.ACTIVE = False


class Posting(unittest.TestCase):
    def folder(self, d):
        r, cat = load(); md = F.metadata(F.weekly_episode(r, cat, "2026-12-22", NOW))
        video = pathlib.Path(d) / (md["episode_id"] + ".mp4"); video.write_bytes(b"fake mp4")
        md["sha256"] = hashlib.sha256(b"fake mp4").hexdigest(); (pathlib.Path(d) / "publication.json").write_text(json.dumps(md))
        return md

    def test_refused_while_off(self):
        with tempfile.TemporaryDirectory() as d:
            self.folder(d)
            with mock.patch.dict(os.environ, {"GOLDCANDLE_PUBLISH": "dry-run", F.SWITCH: "off"}):
                with self.assertRaises(publish.Refused): publish.run(d, ("youtube", "tiktok"))

    def test_youtube_only_with_playlist(self):
        with tempfile.TemporaryDirectory() as d:
            self.folder(d)
            env = {"GOLDCANDLE_PUBLISH": "dry-run", F.SWITCH: "on", F.PLAYLIST: "PLfrenchweekly01", "GOLDCANDLE_YT_CAPTIONS": "off"}
            with mock.patch.dict(os.environ, env):
                r = publish.run(d, ("youtube", "tiktok", "instagram", "facebook"))
            self.assertEqual(list(r["plan"]["platforms"]), ["youtube"])
            yt = r["plan"]["platforms"]["youtube"]
            self.assertEqual(yt["playlist"], {"url": publish.YT_PLAYLIST_ITEMS, "playlist_id": "PLfrenchweekly01"})
            self.assertEqual(yt["body"]["snippet"]["defaultLanguage"], "fr")

    def test_live_post_adds_to_playlist_and_skips_the_rest(self):
        calls = []
        def send(method, url, headers=None, body=None):
            calls.append((method, url, body))
            if url == publish.YT_TOKEN: return 200, {}, json.dumps({"access_token": "t", "scope": "https://www.googleapis.com/auth/youtube"}).encode()
            if url.startswith(publish.YT_UPLOAD): return 200, {"Location": "https://upload.example/s"}, b""
            if url == "https://upload.example/s": return 200, {}, json.dumps({"id": "vid123"}).encode()
            if url == publish.YT_PLAYLIST_ITEMS: return 200, {}, b"{}"
            raise AssertionError(url)
        with tempfile.TemporaryDirectory() as d:
            self.folder(d)
            env = {"GOLDCANDLE_PUBLISH": "live", F.SWITCH: "on", F.PLAYLIST: "PLfrenchweekly01", "GOLDCANDLE_AUTOPUBLISH": "on",
                   "YOUTUBE_CLIENT_ID": "i", "YOUTUBE_CLIENT_SECRET": "s", "YOUTUBE_REFRESH_TOKEN": "r", "GOLDCANDLE_YT_CAPTIONS": "off",
                   "GITHUB_REPOSITORY": "", "GH_TOKEN": ""}
            with mock.patch.dict(os.environ, env):
                r = publish.run(d, ("youtube", "tiktok", "instagram"), send=send)
        self.assertEqual(r["posted"]["youtube"]["playlist"], "added")
        self.assertEqual(set(r["skipped"]), {"tiktok", "instagram"})
        body = json.loads(next(b for m, u, b in calls if u == publish.YT_PLAYLIST_ITEMS))
        self.assertEqual(body["snippet"], {"playlistId": "PLfrenchweekly01", "resourceId": {"kind": "youtube#video", "videoId": "vid123"}})

    def test_no_playlist_id_or_permission_still_posts(self):
        auth = {"Authorization": "Bearer t"}
        self.assertTrue(publish.youtube_playlist({"skip": "no id"}, "v", auth, None, None).startswith("skipped"))
        self.assertIn("permission", publish.youtube_playlist({"url": "u", "playlist_id": "PLx"}, "v", auth,
                                                             "https://www.googleapis.com/auth/youtube.upload", None))
        with tempfile.TemporaryDirectory() as d:
            md = self.folder(d)
            with mock.patch.dict(os.environ, {F.PLAYLIST: ""}), mock.patch.object(F, "ROOT", pathlib.Path(d)):
                self.assertIn("skip", publish.playlist_request(md))

    def test_english_episode_untouched(self):
        md = {"episode_id": "goldcandle-113-weekly-2026-12-22", "youtube": {"language": "en"}}
        self.assertFalse(F.is_french(md))
        with mock.patch.dict(os.environ, {"GOLDCANDLE_YT_PLAYLISTS": '{"weekly": "PLweekly00001", "french": "PLfrench00001"}'}):
            self.assertEqual(publish.playlist_request(md)["playlist_id"], "PLweekly00001")

    def test_catch_up_lists_it_only_when_on(self):
        now = dt.datetime(2026, 12, 23, 12, tzinfo=UTC)
        with mock.patch.dict(os.environ, {F.SWITCH: "off"}):
            self.assertNotIn("goldcandle-113-weekly-2026-12-22-fr", [e for _, e in catch_up.wanted(now)])
        with mock.patch.dict(os.environ, {F.SWITCH: "on"}):
            self.assertIn(("goldcandle-live-weekly-2026-12-22-fr", "goldcandle-113-weekly-2026-12-22-fr"), catch_up.wanted(now))


class FrenchDescription(unittest.TestCase):
    def test_no_repeat_sector_percents_and_french_realm(self):
        ep = {"scenes": [dict(key_label="MARKET INDEX", voice="Le GoldCandle 100 a baissé de 13 pour cent cette semaine."),
                         dict(key_label="INDEX BOARD", voice="Le GoldCandle 100 a baissé de 13 pour cent cette semaine. Secteurs : herbes en baisse de 44 pour cent, cuir en baisse de 19.",
                              rows=[dict(key="GoldCandle 100", label="−13\u00a0%"), dict(key="Herbes", label="−44\u00a0%"), dict(key="Cuir", label="−19\u00a0%")])]}
        d = F.description_detail(ep)
        self.assertEqual(d.count("GoldCandle 100"), 1)
        self.assertIn("Secteurs : herbes −44\u00a0%, cuir −19\u00a0%.", d)
        self.assertNotIn("US JcJ", F.ABOUT)


class FrenchPriceStamp(unittest.TestCase):
    def test_card_and_description_say_when_in_french(self):
        import fresh_check as FC, broadcast_v2 as B
        md = {"episode_id": "goldcandle-113-weekly-2026-12-22-fr", "data_timestamp_utc": "2026-12-22T15:00:00+00:00",
              "youtube": {"description": "Titre\nSuite", "language": "fr"}, "tiktok": {}}
        self.assertEqual(FC.as_of(md), "Prix à 10 h 00 HE, 22 déc.")
        FC.annotate(md, []); FC.annotate(md, [])   # once only, and no double full stop
        self.assertEqual(md["youtube"]["description"], "Titre\nPrix à 10 h 00 HE, 22 déc.\nSuite")
        was = F.ACTIVE; F.ACTIVE = True
        try: self.assertEqual(B.prices_as_of({"snapshot": 1766415600, "kind": "weekly"}, {"price": 1}), "Prix à 10 h 00 HE")
        finally: F.ACTIVE = was
        self.assertTrue(B.prices_as_of({"snapshot": 1766415600, "kind": "weekly"}, {"price": 1}).startswith("Prices as of"))


if __name__ == "__main__":
    unittest.main()
