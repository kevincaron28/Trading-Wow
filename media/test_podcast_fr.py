"""Semaine en Or, the French podcast (media/podcast_fr.py): figures from the recap only, talk without figures, no English,
its own feed, off until its switch file is there; and media/podcast_start.py. Real recap of Dec 22, 2026."""
import datetime as dt, io, json, os, pathlib, re, tempfile, unittest, urllib.error
from unittest import mock
import podcast_fr as Q, podcast as PC, podcast_feed as F, podcast_publish as PP, podcast_start as ST, produce as P, french
import show_fr

UTC = dt.timezone.utc
HERE = pathlib.Path(__file__).resolve().parent
FIX = HERE / "fixtures" / "french-weekly"
KEY = "2026-12-22"; NOW = dt.datetime(2026, 12, 23, 10, tzinfo=UTC)
TIPS = {250337: {"en": [["Use: Drink. (3 Sec Cooldown)", "g"]],
                 "fr": [["Utiliser : Augmente l'Intelligence de 25 pendant 1 h. (Recharge 3 s)", "g"], ["Niveau 55 requis"], ["\"Hou hou.\"", "y"]], "s": 125}}


def load():
    return json.loads((FIX / f"recap/113/weekly-{KEY}.json").read_text()), json.loads((FIX / "items.json").read_text())


def make(**kw):
    r, c = load(); return Q.build(r, c, KEY, NOW, True, **kw)


def lines(segs): return [l for s in segs for l in s["lines"]]


class Script(unittest.TestCase):
    def test_two_hosts_and_their_own_running_order(self):
        segs = make(tips=lambda i: TIPS.get(int(i)), news=["Lundi, Blizzard a publié des correctifs."], gap=["Un écart."])
        self.assertEqual([s["name"] for s in segs], ["cold open", "hello", "market", "risers", "fallers", "record highs", "item of the week",
                                                     "workbench", "raid", "newsroom", "faction gap", "sign-off"])
        self.assertEqual({l["who"] for l in lines(segs)}, set(Q.WHO))
        self.assertIn("saphir bleu", segs[0]["lines"][0]["text"])

    def test_every_figure_is_from_the_recap(self):
        r, c = load(); ok = {"100", "81"}
        def add(t): ok.update(re.findall(r"\d+", str(t).replace("\u00a0", "")))
        for k in ("risers", "fallers"):
            for x in r[k]: add(Q.dit(x[1])); add(Q.dit(x[2])); add(Q.pct(x[3])); add(Q.par_jour(x[4]))
        for x in r["indexes"]: add(Q.pct(x[3]))
        for x in r["highs"]: add(Q.dit(x[1])); add(Q.dit(x[3]))
        for x in r["raid"]["rows"]: add(Q.dit(x[2])); add(Q.pct(x[3]))
        for x in r["crafts"]["rows"]: add(Q.dit(x[4])) if x[4] > 0 else None
        for x in r["flips"]["rows"]: add(Q.dit(x[4]))
        add(r["flips"]["found"]); add(r["flips"]["reached"]); add(french.speech_amount(r["volume"]["perDay"] / 10000)); add(Q.pct(r["volume"]["change"])); add(Q.pct(r["raid"]["change"]))
        names = " ".join(str(v[1]) for v in c.values())
        for l in lines(make()):
            for n in re.findall(r"\d+", l["text"].replace("\u00a0", "")): self.assertTrue(n in ok or n in names, l["text"])

    def test_talk_has_no_figure_cause_advice_or_prediction(self):
        for bank in Q.BANKS:
            for t in bank:
                self.assertEqual(show_fr.vet(re.sub(r"\bça va\b", "ça roule", t, flags=re.I).replace("Comment ça roule", "Comment")), [], t)
        for l in lines(make()):
            if not l["fact"] and l["text"] != Q.CTA: self.assertNotRegex(l["text"], r"\d")

    def test_no_english_and_items_without_a_french_name_are_left_out(self):
        r, c = load(); text = Q.text_of(make())
        self.assertNotIn("Glory", text); self.assertIsNone(Q.nom(c, 273947))
        plain = re.sub(r"WoW Forever|GoldCandle|Google Play|Blizzard", "", text)
        self.assertNotRegex(plain, r"(?i)\b(the|and|week|gold|with|fell|rose|this)\b")

    def test_no_line_twice_and_the_same_week_reads_the_same(self):
        t = [l["text"] for l in lines(make())]
        self.assertEqual(len(t), len(set(t))); self.assertEqual(t, [l["text"] for l in lines(make())])

    def test_the_biggest_fall_is_only_claimed_when_it_is(self):
        r, c = load(); c[str(r["fallers"][0][0])][1] = c[str(r["fallers"][0][0])][0]      # the biggest one has no French name
        t = Q.text_of(Q.build(r, c, KEY, NOW, True))
        self.assertNotIn("la plus grosse claque", t)

    def test_articles(self):
        _, c = load()
        self.assertEqual([Q.nomme(c, i) for i in (12361, 250332, 15407, 14342)],
                         ["le saphir bleu", "l'élixir des clercs", "la peau robuste traitée", "l'étoffe lunaire"])
        self.assertEqual(Q.nomme({"1": ["Gloves", "Gants de feu"]}, 1), "Gants de feu")    # plural or unknown: the bare name
        self.assertFalse(Q.MASC & Q.FEM)

    def test_tooltip_in_french_only(self):
        said = Q.infobulle(TIPS[250337], "Élixir de la chouette")
        self.assertEqual(said, ["Son infobulle dit : Augmente l'Intelligence de 25 pendant 1 heure.", "Il faut être niveau 55 pour s'en servir.",
                                "Et le petit mot en bas : Hou hou."])
        self.assertEqual(Q.infobulle({"en": [["Use: Heals you."]], "fr": [["Use: Heals you."]]}, "X"), [])
        self.assertEqual(Q.infobulle({"en": [], "fr": [["Utiliser : Vous téléporte à Shattrath."]]}, "X"), [])
        self.assertEqual(Q.infobulle({"en": [], "fr": [["Utiliser : Increases your Armor."]]}, "X"), [])

    def test_blizzard_posts_say_only_their_kind_and_day(self):
        d = dt.date(2026, 12, 18)
        rows = [(d, dict(label="BLUE POST", title="A letter", metric="NEW")), (d + dt.timedelta(1), dict(label="BLUE POST", title="Another", metric="NEW")),
                (d + dt.timedelta(3), dict(label="CLASS TUNING", title="Mage Tuning Incoming", metric="7"))]
        out = Q.dire_nouvelles(rows)
        self.assertEqual(out[0], "Vendredi, Blizzard a publié un message à la communauté.")
        self.assertEqual(out[1], "Samedi, un autre message.")
        self.assertTrue(out[2].startswith("Lundi, c'était des ajustements pour les mages, avec 7 changements dans la liste."))
        self.assertNotIn("letter", " ".join(out))

    def test_event_highlights_are_still_blizzards_words(self):
        import game_events as GE
        known = {h["text"] for e in GE.calendar() for h in e.get("highlights") or []}
        for t in Q.FAITS: self.assertIn(t, known, "Blizzard's highlight changed: check the French line")

    def test_event_segment(self):
        import game_events as GE
        _, c = load(); c["17194"] = ["Holiday Spices", "Épices de fête"]; c["34085"] = ["Winter Clothes", "V\u00eatements d\u2019hiver"]
        mv = [(1.2, "17194", 100, 220, 1.2), (0.26, "34085", 26000, 19200, -0.26)]
        with mock.patch.object(GE, "movers", lambda *a: mv):
            seg = Q.evenement(lambda f: {}, c, KEY, NOW)(lambda slot, bank: bank[0])
        t = [l["text"] for l in seg["lines"]]
        self.assertIn("ça finit le 2 janvier", t[1]); self.assertIn("Le 25 décembre", t[2])
        self.assertEqual(t[3:], ["Dans les objets de la fête, Épices de fête : le prix a plus que doublé en 7 jours. C'est rendu à 2 pièces d'argent.",
                                 "Et de l'autre bord, Vêtements d'hiver : 26 pour cent de moins en 7 jours. C'est rendu à 1 pièce d'or et 92 d'argent."])
        with mock.patch.object(GE, "movers", lambda *a: []):      # a dated highlight never airs after its day
            late = Q.evenement(lambda f: {}, c, KEY, NOW + dt.timedelta(days=4))(lambda slot, bank: bank[0])
        self.assertNotIn("25 décembre", " ".join(l["text"] for l in late["lines"]))

    def test_faction_gap_from_the_verified_scenes(self):
        _, c = load()
        ep = dict(scenes=[dict(label="CHEAPER ON HORDE", icon_item=12361, before=60000, after=100000),
                          dict(label="THROUGH BLACKWATER", icon_item=13468, before=70000, after=82000, before_key="ALLIANCE PRICE"),
                          dict(label="WHO'S CHEAPER", before=45, after=25)])
        out = Q.ecart(ep, c)
        self.assertEqual(out[0], "Le saphir bleu : 6 pièces d'or côté Horde, 10 pièces d'or côté Alliance. C'est 40 pour cent de moins côté Horde.")
        self.assertIn("laisse 1 pièce d'or et 20 d'argent de profit", out[1]); self.assertIn("70 objets", out[2])


class Numbers(unittest.TestCase):
    def test_words(self):
        for n, w in {0: "zéro", 21: "vingt et un", 71: "soixante et onze", 80: "quatre-vingts", 81: "quatre-vingt-un", 95: "quatre-vingt-quinze",
                     200: "deux cents", 201: "deux cent un", 1400: "mille quatre cents", 80000: "quatre-vingt mille", 1_000_000: "un million"}.items():
            self.assertEqual(Q.en_mots(n), w)
        self.assertEqual(Q.pour_la_voix("1 pièce d'or, 21 pièces d'or, 1\u00a0400 par jour, le 1er mai, 74A, 4,5 pour cent"),
                         "une pièce d'or, vingt et une pièces d'or, mille quatre cents par jour, le premier mai, soixante-quatorze A, quatre virgule cinq pour cent")
        for l in lines(make()): self.assertNotRegex(Q.pour_la_voix(l["text"]), r"\d")

    def test_prices_said(self):
        self.assertEqual([Q.dit(c) for c in (7398, 14599, 62399, 68474, 74985, 123981)],
                         ["74 pièces d'argent", "1 pièce d'or et 46 d'argent", "un peu plus de 6 pièces d'or", "presque 7 pièces d'or",
                          "7 pièces d'or et demie", "12 pièces d'or"])
        self.assertEqual(Q.passage(160819, 74985), "de 16 à 7 pièces d'or et demie")
        # Kevin, Dec 25: two prices that rounding would make the same are said to the silver
        self.assertEqual(Q.passage(143500, 137400), "de 14 pièces d'or et 35 d'argent à 13 pièces d'or et 74 d'argent")
        self.assertEqual(Q.dits(22700, 23300), ["2 pièces d'or et 27 d'argent", "2 pièces d'or et 33 d'argent"])
        self.assertEqual(Q.dits(484900, 124000), [Q.dit(484900), Q.dit(124000)])

    def test_word_check_ignores_how_a_number_is_written(self):
        self.assertEqual(Q.erreur("81 pour cent de plus, 1 pièce d'or", "81% de plus, une pièce d'or"), 0)
        self.assertGreater(Q.erreur("le saphir bleu", "sa firme bleue"), 0.5)


class Reading(unittest.TestCase):
    def test_a_blurred_line_is_read_again_and_the_clearest_kept(self):
        import voices
        heard = iter(["le sa firme bleue", "le saphir bleu"]); takes = []
        def fake(text, wav, who, lang="en", take=0): takes.append((lang, take)); pathlib.Path(wav).write_bytes(b"%d" % take)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(voices, "qwen_say", fake), mock.patch.object(voices, "qwen_available", lambda *a: True), \
                mock.patch.object(voices, "french_ref", lambda a: True), \
                mock.patch.object(voices, "apply_effects", lambda a, b, *c, **k: pathlib.Path(b).write_bytes(pathlib.Path(a).read_bytes())):
            r = Q.Reader(); r.asr = lambda w: next(heard); w = pathlib.Path(d) / "a.wav"
            r("Le saphir bleu", w, "grix")
            self.assertEqual(w.read_bytes(), b"1"); self.assertEqual(takes, [("fr", 0), ("fr", 1)]); self.assertEqual(list(pathlib.Path(d).iterdir()), [w])
            self.assertEqual(r.report()["word_error"], 0)

    def test_three_machines_read_and_one_mixes(self):
        """script.json, each share's lines, then the mix from the clips; a line nobody read stops it."""
        import test_podcast as T
        segs = [dict(name="cold open", titre="Ouverture", sting=None, lines=[PC.line("grix", "Le saphir bleu monte!", True)]),
                dict(name="market", titre="Le marché", sting="turn", lines=[PC.line("mags", "Pas pire."), PC.line("grix", "Bon, voilà.")]),
                dict(name="sign-off", titre="Au revoir", sting="closing", lines=[PC.line("mags", "Bye tout le monde.")])]
        class Fake(Q.Reader):
            def __init__(s, listen=True): s.log = []; s.asr = True
            def __call__(s, text, wav, who, *a): T.fake_voice(text, wav, who, None, None); s.log.append(dict(who=who, text=text, heard=text, error=0.0, take=1, tries=1))
        with tempfile.TemporaryDirectory() as d, mock.patch.object(Q, "Reader", Fake):
            out = pathlib.Path(d); (out / "script.json").write_text(json.dumps(segs)); (out / "key.txt").write_text(KEY)
            Q.read(out, 1, 2)
            with self.assertRaises(RuntimeError): Q.mix(out)
            Q.read(out, 2, 2); Q.mix(out)
            meta = json.loads((out / "episode.json").read_text()); heard = json.loads((out / "heard.json").read_text())
            self.assertTrue((out / meta["file"]).is_file()); self.assertEqual(meta["key"], KEY)
            self.assertEqual([x["text"] for x in heard["all"]], [l["text"] for s in segs for l in s["lines"]]); self.assertTrue(heard["checked"])

    def test_no_french_voice_stops_the_run(self):
        import voices
        with mock.patch.object(voices, "french_ref", lambda a: None), self.assertRaises(RuntimeError): Q.Reader()("Allo", pathlib.Path("x.wav"), "mags")


class Publishing(unittest.TestCase):
    def test_off_without_its_own_switch_file(self):
        """Kevin's yes is the file; the English show's switch never turns the French one on."""
        with tempfile.TemporaryDirectory() as d, mock.patch.object(PP, "SWITCH", pathlib.Path(d) / "GOLDCANDLE_PODCAST_AUTOPOST"):
            PP.SWITCH.write_text(""); env = {k: "x" for k in PP.R2_KEYS}
            self.assertTrue(PP.ready(env)[0])
            ok, why = PP.ready(env, "fr"); self.assertFalse(ok); self.assertIn("GOLDCANDLE_PODCAST_FR_AUTOPOST", why)
            PP.switch("fr").write_text(""); self.assertTrue(PP.ready(env, "fr")[0])

    def test_its_own_feed(self):
        ep = dict(key=KEY, title=PP.title(KEY, "fr"), notes="n", file="e.mp3", bytes=1, seconds=300, published=1)
        fr = F.feed([ep], "https://data.kcaron.top/podcast-fr/", "https://data.kcaron.top/podcast-fr/cover.jpg", "a@b.c", lang="fr")
        en = F.feed([dict(ep, title=PP.title(KEY))], PP.PUBLIC, PP.PUBLIC + "cover.jpg", "a@b.c")
        self.assertEqual(PP.check_feed(fr), []); self.assertEqual(PP.check_feed(en), [])
        for t in ("<title>Semaine en Or</title>", "<language>fr-ca</language>", "podcast-fr/feed.xml", "goldcandle-semaine-en-or-2026-12-22", "La semaine du 22 décembre 2026"):
            self.assertIn(t, fr); self.assertNotIn(t, en)
        self.assertIn(">goldcandle-weekly-2026-12-22<", en); self.assertIn("<title>GoldCandle Weekly</title>", en)

    def test_each_show_uploads_to_its_own_folder(self):
        env = {k: "x" for k in PP.R2_KEYS}
        for lang, folder in (("en", "podcast/"), ("fr", "podcast-fr/")):
            sent = []; read = []
            with tempfile.TemporaryDirectory() as d, mock.patch.object(PP, "ready", lambda e, l="en": (True, "")), \
                    mock.patch.object(PP, "listed", lambda e, get=None, folder="podcast/": read.append(folder) or []), \
                    mock.patch.object(PP, "check_audio", lambda m: ([], {})), mock.patch.object(PP, "check_cover", lambda m: ([], {})), \
                    mock.patch.object(PP, "served", lambda u: []), \
                    mock.patch.object(PP, "put", lambda k, data, t, e, cache="", folder="podcast/": sent.append(folder + k)):
                out = pathlib.Path(d); (out / "e.mp3").write_bytes(b"abc"); (out / "notes.txt").write_text("n")
                (out / f"{F.SHOWS[lang]['stem']}-cover.jpg").write_bytes(b"x")
                (out / "episode.json").write_text(json.dumps(dict(key=KEY, file="e.mp3", bytes=3, seconds=300)))
                self.assertTrue(PP.main(out, env, lang))
            self.assertEqual(read, [folder]); self.assertEqual(len(sent), 4); self.assertTrue(all(s.startswith(folder) for s in sent), sent)
            self.assertEqual(sent[-1], folder + "feed.xml")


class Start(unittest.TestCase):
    TUE = dt.datetime(2026, 12, 29, 17, 5, tzinfo=UTC)

    def go(self, lang, now, on=True, recap=True, eps=(), runs=()):
        def fetch(path):
            if path.startswith("recap/"):
                if not recap: raise urllib.error.HTTPError(path, 404, "", {}, io.BytesIO())
                self.assertEqual(path, "recap/113/weekly-2026-12-29.json"); return {}
            if eps is None: raise urllib.error.HTTPError(path, 404, "", {}, io.BytesIO())
            if eps == "down": raise OSError("down")
            return [dict(key=k) for k in eps]
        return ST.decide(lang, now, on, fetch, lambda w, since: list(runs))[:2]

    def test_starts_once_from_this_weeks_recap(self):
        self.assertEqual(self.go("en", self.TUE), (True, "2026-12-29"))
        self.assertEqual(self.go("en", self.TUE, eps=None), (True, "2026-12-29"))                # the first episode: no list yet
        self.assertFalse(self.go("en", self.TUE.replace(hour=16))[0])                             # not its hour
        self.assertFalse(self.go("en", self.TUE, recap=False)[0])
        self.assertFalse(self.go("en", self.TUE, eps=("2026-12-29",))[0])
        self.assertFalse(self.go("en", self.TUE, eps="down")[0])
        self.assertFalse(self.go("en", self.TUE, on=False)[0])
        self.assertTrue(self.go("en", self.TUE + dt.timedelta(days=3))[0])                       # late, still made
        self.assertIsNone(ST.due("en", self.TUE + dt.timedelta(days=6, hours=1)))                 # the next week is a day away
        self.assertFalse(self.go("en", self.TUE, runs=[dict(status="in_progress")])[0])
        done = dict(status="completed", conclusion="failure")
        self.assertTrue(self.go("en", self.TUE, runs=[done])[0]); self.assertFalse(self.go("en", self.TUE, runs=[done, done])[0])

    def test_no_public_episode_before_december_29(self):
        for d in range(7): self.assertIsNone(ST.due("en", self.TUE - dt.timedelta(days=7) + dt.timedelta(days=d)))
        self.assertEqual(ST.due("en", self.TUE + dt.timedelta(days=7))[0], "2027-01-05")

    def test_the_french_show_is_wednesday(self):
        self.assertIsNone(ST.due("fr", dt.datetime(2026, 12, 25, 12, tzinfo=UTC)))      # switched on early, it waits for Dec 30
        self.assertFalse(self.go("fr", self.TUE)[0])
        self.assertEqual(self.go("fr", dt.datetime(2026, 12, 30, 10, 1, tzinfo=UTC)), (True, "2026-12-29"))

    def test_its_workflows_exist_and_take_a_week(self):
        wf = HERE.parent / ".github" / "workflows"
        for s in ST.SHOWS.values():
            t = (wf / s["workflow"]).read_text(); self.assertIn("workflow_dispatch", t); self.assertIn("key:", t); self.assertNotIn("schedule:\n", t)
        self.assertIn("collector-check", (wf / "goldcandle-podcast-start.yml").read_text())


if __name__ == "__main__":
    unittest.main()
