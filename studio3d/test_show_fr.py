"""The French weekly Short (studio3d/show_fr.py) and its place in the queue (show_pick.french_ready): every bank line passes
the French gate, the show says only its scenes' numbers, it fits a Short, and it never takes an English show's turn."""
import datetime as dt, json, os, pathlib, sys, unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "media"))
import french as F, produce as P  # noqa: E402
import show_fr as SF, show_pick as SP, title_frame as TF  # noqa: E402

FIX = HERE.parent / "media" / "fixtures" / "french-weekly"
UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 23, 3, 0, tzinfo=UTC)


def episode():
    r = json.loads((FIX / "recap/113/weekly-2026-12-22.json").read_text()); cat = json.loads((FIX / "items.json").read_text())
    return F.weekly_episode(r, cat, "2026-12-22", NOW)


class Gate(unittest.TestCase):
    def test_every_bank_line_passes(self):
        for slot, moods in (("open", ("up", "down", "gold")), ("sign", ("gold",)), ("quip", ("gold",))):
            for m in moods:
                lines = SF.bank(slot, m)
                self.assertGreaterEqual(len(lines), 8, (slot, m))
                for l in lines: self.assertEqual(SF.vet(l), [], l)

    def test_every_part_passes_alone(self):
        for part in SF.QUIP + SF.CLOSE_PRE + SF.IDENT + SF.CLOSE_CTA + sum(SF.GREET.values(), []):
            self.assertEqual(SF.vet(part), [], part)

    def test_refuses(self):
        bad = {"Hausse de 81 pour cent.": "digit", "Le prix va monter demain.": "prediction", "Achetez vos flacons maintenant.": "advice",
               "Ça monte parce que les raids arrivent.": "cause", "Deux gobelins comptent l'or.": "number word",
               "Bienvenue à Shattrath, les gobelins.": "later expansion", "Thrall passe au comptoir.": "character",
               "Gagnez du vrai argent avec nous.": "real money", "Bonjour, Kezan.": "place", "Le marché montera.": "future",
               "Vendez tout ce soir.": "sell", "Bonjour à Nouvelle-Ville.": "unknown name", "Sans point final": "punctuation",
               "Le temps, c'est de l'argent.": "quote"}
        for line, why in bad.items(): self.assertTrue(SF.vet(line), (line, why))
        self.assertEqual(SF.vet("Ça bouge à l'hôtel des ventes."), [])

    def test_weekly_walk_repeats_no_line_for_a_season(self):
        bank = SF.bank("sign")
        seen = [SF.pick((dt.date(2026, 12, 22) + dt.timedelta(weeks=w)).isoformat(), "sign", bank) for w in range(len(bank))]
        self.assertEqual(len(set(seen)), len(bank))


class Show(unittest.TestCase):
    def setUp(self):
        self.ep = episode(); self.eps = {"weekly": self.ep}

    def test_event_line(self):
        """The week's in-game event is said after the market, before the goblin line; a tight show keeps its dates and drops
        the thing to do, then the goblin line; a week with no event is as before."""
        s = SF.build(self.eps); SF.check(s, self.eps)
        ev = next(b for b in s["beats"] if (b["scene"] or {}).get("key_label") == "IN-GAME EVENT")
        self.assertIn("cadeaux", ev["voice"]); self.assertEqual((ev["speaker"], ev["strap"]), ("grix", "CALENDRIER DU JEU"))
        roles = [b["role"] for b in s["beats"]]
        self.assertNotIn("aside", roles); self.assertLessEqual(s["estimate"], 40)
        tight = SF.build(self.eps, budget=s["estimate"] - 2); SF.check(tight, self.eps)
        said = [b["voice"] for b in tight["beats"] if (b["scene"] or {}).get("key_label") == "IN-GAME EVENT"]
        self.assertEqual(said, ["Dans le jeu, la Fête du Voile d'hiver dure toute la semaine, jusqu'au 2 janvier, d'après Blizzard."])
        none = {"weekly": dict(self.ep, scenes=self.ep["scenes"][:-1])}
        self.assertFalse([b for b in SF.build(none)["beats"] if "Dans le jeu" in b["voice"]])

    def test_shape_and_check(self):
        s = SF.build(self.eps); SF.check(s, self.eps)
        roles = [b["role"] for b in s["beats"]]
        self.assertEqual(roles[:2], ["hook", "story"]); self.assertNotIn("open", roles); self.assertEqual(roles[-1], "sign")   # no hello (P30b)
        self.assertEqual(s["lang"], "fr"); self.assertEqual(s["host"], "weekly"); self.assertEqual(s["key"], "2026-12-22-fr")
        self.assertTrue(all(b["speaker"] == "grix" and b["desk"] == "CHEF D'ANTENNE" for b in s["beats"]))
        self.assertEqual(s["beats"][0]["voice"], "Hausse de 81 pour cent cette semaine : Saphir bleu.")
        self.assertEqual(s["beats"][1]["voice"], "La plus forte hausse de la semaine, maintenant à 12 pièces d'or et 40 d'argent.")
        import os
        self.addCleanup(os.environ.pop, "GOLDCANDLE_HELLO", None); os.environ["GOLDCANDLE_HELLO"] = "on"   # the switch brings the hello back
        old = SF.build(self.eps); SF.check(old, self.eps)
        self.assertEqual([b["role"] for b in old["beats"]][:3], ["hook", "open", "story"])

    def test_grix_makes_the_english_shows_call_in_french(self):
        # ROADMAP P30-5: no call, and a goblin line in its place, until Jan 1
        import verdicts_fr as VF, show_verdicts as V
        s = SF.build(self.eps); SF.check(s, self.eps); roles = [b["role"] for b in s["beats"]]
        v = s["beats"][roles.index("verdict")]; lead = self.ep["scenes"][0]
        self.assertEqual(s["beats"][roles.index("verdict") - 1]["scene"]["title"], lead["title"]); self.assertEqual(v["verdict"], "sell"); self.assertNotIn("aside", roles)
        self.assertTrue(set(VF.PHRASES) <= set(V.ACTION))
        for action, words in (("sell", r"vend|allez-y"), ("buy", r"achet|achat|prenez"), ("wait", r"gardez")):
            for rule, lines in VF.PHRASES.items():
                self.assertGreaterEqual(len(lines), 2)
                for l in lines:
                    self.assertLessEqual(len(l.split()), VF.MAX_WORDS + 1, l); self.assertNotRegex(l.replace("{sold}", ""), r"\d", l); self.assertRegex(l, r"[.]$")
                    if V.ACTION[rule] == action: self.assertRegex(l.lower(), words, (rule, l))
        made = lambda key, metric, spark, sold: dict(key_label=key, title="Objet", metric=metric, after=spark[-1], spark=spark, voice="", note=f"Ventes estimées par jour : {F.group(sold)}")
        for sc, want in ((made("TOP GAINER", "+81" + F.NBSP + "%", [1, 2, 3, 4], 40), "sell_high_thin"), (made("TOP GAINER", "+4,5" + F.NBSP + "%", [1, 5, 3, 4], 1234), "sell_up"),
                         (made("TOP FALLER", "−40" + F.NBSP + "%", [4, 3, 2, 1], 1234), "buy_low"), (made("TOP FALLER", "−40" + F.NBSP + "%", [4, 1, 2, 2], 1234), "wait_down")):
            for k in (0, 1):
                c = VF.call(sc, lambda o: o[k % len(o)]); self.assertEqual((c.rule, c.action), (want, V.ACTION[want])); self.assertTrue(VF.known(c.line, sc))
        self.assertIsNone(VF.call(dict(key_label="MARKET INDEX", metric="+1 %", note=""), lambda o: o[0]))

    def test_a_week_without_a_call_keeps_the_goblin_line(self):
        with mock.patch.object(SF.VF, "call", lambda *a: None):   # since P30j only when every fact fits first
            self.assertIn("aside", [b["role"] for b in SF.build(self.eps, budget=60.0)["beats"]])
            self.assertNotIn("aside", [b["role"] for b in SF.build(self.eps)["beats"]])

    def test_check_catches_a_call_the_rule_does_not_make(self):
        s = SF.build(self.eps); v = next(b for b in s["beats"] if b["role"] == "verdict"); v["voice"] = "C'est son creux de la semaine : acheteurs, allez-y."
        with self.assertRaises(ValueError): SF.check(s, self.eps)

    def test_after_hook_is_cut_from_the_scene(self):
        line = SF.after_hook(self.ep["scenes"][0])
        self.assertIn("12 pièces d'or et 40 d'argent", self.ep["scenes"][0]["voice"]); self.assertIn("12 pièces d'or et 40 d'argent", line)
        self.assertIsNone(SF.after_hook(self.ep["scenes"][1]))

    def test_fits_a_short_and_keeps_news_before_the_goblin_line(self):
        s = SF.build(self.eps)
        self.assertLessEqual(s["estimate"], 40.0)   # the weekly's own aim (show_script.MORE_LENGTH), with the event line
        tight = SF.build(self.eps, budget=18.0)   # too tight for the event too
        self.assertNotIn("aside", [b["role"] for b in tight["beats"]])
        self.assertLessEqual(tight["estimate"], 18.0)

    def test_check_catches_a_number_from_nowhere(self):
        s = SF.build(self.eps); s["beats"][1]["voice"] += " Bonjour, les 9999 gobelins."
        with self.assertRaises(ValueError): SF.check(s, self.eps)

    def test_check_catches_a_banter_line_the_gate_refuses(self):
        s = SF.build(self.eps); s["beats"][-1]["voice"] = "Achetez maintenant, abonnez-vous."
        with self.assertRaises(ValueError): SF.check(s, self.eps)

    def test_english_episode_is_refused(self):
        en = dict(self.ep); en.pop("lang")
        with self.assertRaises(ValueError): SF.build({"weekly": en})

    def test_title_frame_in_french(self):
        s = SF.build(self.eps)
        f = TF.facts(s, "22 DÉC. 2026")
        self.assertEqual(f["show"], "SEMAINE EN OR"); self.assertEqual(f["span"], "CETTE SEMAINE"); self.assertEqual(f["story"], "Saphir bleu")
        self.assertEqual([l for l, _ in f["realm"]], ["JcJ", "Horde"])

    def test_screen_text_helpers(self):
        import show3d
        s = SF.build(self.eps)
        self.assertEqual(show3d.show_name(s), "SEMAINE EN OR"); self.assertEqual(show3d.header_date(s), "22 DÉC. 2026")
        self.assertEqual(show3d.data_clock(s), "10 h 00 HE"); self.assertEqual(show3d.house_line(s), F.HOUSE)
        en = dict(s, lang=None)
        self.assertEqual(show3d.show_name(en), "WEEK IN GOLD"); self.assertEqual(show3d.house_line(en), "US • PVP HORDE")


class More(unittest.TestCase):
    """ROADMAP P30j: the English show's faller, sectors and money tip, in French."""
    def setUp(self):
        self.ep = episode(); self.eps = {"weekly": self.ep}; self.quiet = {"weekly": dict(self.ep, scenes=self.ep["scenes"][:-1])}   # no event
        self.addCleanup(os.environ.pop, "GOLDCANDLE_FR_MORE", None)

    def stories(self, show): return [b["scene"]["key_label"] for b in show["beats"] if b["role"] == "story"]
    def line(self, show, key): return next(b["voice"] for b in show["beats"] if b["role"] == "story" and b["scene"]["key_label"] == key)

    def test_says_what_the_english_show_says_in_its_order(self):
        s = SF.build(self.quiet); SF.check(s, self.quiet)
        self.assertEqual(self.stories(s), ["TOP GAINER", "TOP FALLER", "INDEX BOARD", "FLIP SCORECARD"]); self.assertLessEqual(s["estimate"], 40)
        self.assertEqual(self.line(s, "INDEX BOARD"), "Le marché a baissé de 13 pour cent. Les herbes ont perdu 44 pour cent, et les consommables, 41.")
        self.assertRegex(self.line(s, "TOP FALLER"), r"Sel de Fonderoc raffiné.* 56 pour cent.* 11 pièces d'or et 38 d'argent")
        self.assertNotIn("moitié", self.line(s, "TOP FALLER"))   # the same fall said twice
        for b in s["beats"]:   # each story on its own card, in French
            if b["role"] == "story": self.assertEqual(b["scene"]["label"], F.LABELS[b["scene"]["key_label"]])

    def test_the_event_week(self):
        s = SF.build(self.eps); self.assertEqual(self.stories(s), ["TOP GAINER", "TOP FALLER", "INDEX BOARD", "IN-GAME EVENT"])

    def test_least_important_first(self):
        """Every budget fits what it can; nothing comes back once it went, and the event keeps its dates longer than the faller."""
        rank = ["TOP GAINER", "INDEX", "IN-GAME EVENT", "TOP FALLER", "FLIP SCORECARD"]; last = None; seen = set()
        for budget in (70, 44, 40, 38, 36, 34, 30, 26, 22, 18, 12):
            s = SF.build(self.eps, budget=float(budget)); SF.check(s, self.eps)
            got = {"INDEX" if "INDEX" in k else k for k in self.stories(s)}
            self.assertEqual(got, set(rank[:len(got)])); self.assertTrue(last is None or got <= last, (budget, got, last)); last = got; seen.add(len(got))
        self.assertEqual(seen, {1, 2, 3, 4, 5})

    def test_off_is_the_show_of_before(self):
        want = ["Hausse de 81 pour cent cette semaine : Saphir bleu.", "La plus forte hausse de la semaine, maintenant à 12 pièces d'or et 40 d'argent.",
                "Bonne semaine pour vendre. Acheteurs, attendez un peu.", "Sur l'ensemble du marché, le GoldCandle 100 a baissé de 13 pour cent cette semaine.",
                "Dans le jeu, la Fête du Voile d'hiver dure toute la semaine, jusqu'au 2 janvier, d'après Blizzard. Le 25 décembre, le Grandpère Hiver laisse des cadeaux sous l'arbre.",
                "Pièces comptées. Pour la prochaine Semaine en Or, abonnez-vous."]
        os.environ["GOLDCANDLE_FR_MORE"] = "off"; self.assertEqual([b["voice"] for b in SF.build(self.eps)["beats"]], want)
        del os.environ["GOLDCANDLE_FR_MORE"]
        with mock.patch.dict(os.environ, {"GOLDCANDLE_MORE_INFO": "off"}): self.assertNotIn("TOP FALLER", self.stories(SF.build(self.eps)))

    def test_other_move_lines(self):
        made = lambda metric, voice: dict(title="Torbernite", metric=metric, after=24000, voice=voice)
        for k in range(3):
            pick = lambda o: o[k]
            down = SF.other_line(made("−4,5" + F.NBSP + "%", "x. C'est son plus bas de la semaine."), pick)
            self.assertRegex(down, r"Torbernite.* 4,5 pour cent.*à 2 pièces d'or et 40 d'argent, son plus bas de la semaine\.$"); self.assertRegex(down, "baisse|perd")
            up = SF.other_line(made("+123" + F.NBSP + "%", "x."), pick); self.assertRegex(up, r"hausse|gagne"); self.assertRegex(up, r"123 pour cent.*d'argent\.$")
            self.assertNotIn("son plus", SF.other_line(made("−20 %", "x. C'est son plus bas de la semaine."), pick, extreme=False))

    def test_sector_lines(self):
        def board(*rows, market="a monté de 2 pour cent"):
            return dict(voice=f"Le GoldCandle 100 {market} cette semaine. Secteurs : ...", rows=[dict(key="GoldCandle 100")] +
                        [dict(key=F.SECTORS[i], value=abs(c), tone="up" if c > 0 else "down") for i, c in rows])
        self.assertEqual(SF.board_line(board(("leather", -18.2), ("herbs", -11), ("consumables", 9.94))),
                         "Le marché a monté de 2 pour cent. Le cuir a perdu 18 pour cent, et les consommables ont gagné 9,9.")
        self.assertEqual(SF.board_line(board(("elemental", 5.0), ("ores", 4), market="est resté stable")),
                         "Le marché est resté stable. Les matériaux élémentaires ont gagné 5 pour cent, et le minerai, 4.")
        self.assertEqual(SF.board_line(board(("cloth", 5), ("ores", 4)), sectors=False), "Le marché a monté de 2 pour cent.")
        self.assertEqual(set(F.SECTORS_SAID), set(F.SECTORS))

    def test_the_weeks_high_is_said_once(self):
        """When his call opens on the week's high or low, the line before doesn't say it too."""
        for rule in SF.VF.SAYS_EXTREME:
            for l in SF.VF.PHRASES[rule]: self.assertIn("de la semaine", l)
        lead = dict(self.ep["scenes"][0], after=4, spark=[1, 2, 3, 4]); lead["voice"] += " C'est son plus haut de la semaine."
        eps = {"weekly": dict(self.ep, scenes=[lead] + self.ep["scenes"][1:])}; s = SF.build(eps); SF.check(s, eps)
        self.assertNotIn("plus haut", s["beats"][1]["voice"]); self.assertRegex(s["beats"][2]["voice"], "plus haut|sommet")

    def test_no_money_tip_in_english(self):
        """"Grovekeeper Spaulders" has no French name in Blizzard's own French client."""
        self.assertTrue(F.untranslated({"1": ["Grovekeeper Spaulders", "Grovekeeper Spaulders"]}, 1)); self.assertFalse(F.untranslated({"1": ["Torbernite", "Torbernite"]}, 1))
        self.assertFalse(F.untranslated({"1": ["Blue Sapphire", "Saphir bleu"]}, 1))
        craft = dict(key_label="TOP CRAFT", title="Ceinture de l'archimage", voice="Meilleur artisanat en ce moment : Ceinture de l'archimage, environ 191 pièces d'or de profit chacun.")
        self.assertEqual(SF.tip_line(craft), "Ce qui rapporte le plus à fabriquer : Ceinture de l'archimage, environ 191 pièces d'or de profit.")
        self.assertIsNone(SF.tip(dict(scenes=[{}, dict(craft, untranslated=True)])))
        flip = next(s for s in self.ep["scenes"] if s["key_label"] == "FLIP SCORECARD")
        self.assertIn("La meilleure", SF.tip_line(flip)); self.assertNotIn("La meilleure", SF.tip_line(dict(flip, untranslated=True)))


class Queue(unittest.TestCase):
    KEY = "2026-12-22-fr"
    MADE = {("weekly", "2026-12-22")}

    def test_key(self):
        self.assertEqual(SP.french_key(NOW), ("weekly", self.KEY))

    def test_goes_only_when_nothing_else_can(self):
        self.assertEqual(SP.french_ready(NOW, self.KEY, self.MADE, [], on=True), "")
        self.assertIn("off", SP.french_ready(NOW, self.KEY, self.MADE, [], on=False))
        self.assertIn("English show", SP.french_ready(NOW, self.KEY, self.MADE, [("news",)], on=True))
        self.assertIn("isn't made", SP.french_ready(NOW, self.KEY, set(), [], on=True))
        self.assertIn("window", SP.french_ready(NOW.replace(hour=13), self.KEY, self.MADE, [], on=True))
        self.assertIn("too old", SP.french_ready(dt.datetime(2026, 12, 26, 3, tzinfo=UTC), self.KEY, self.MADE, [], on=True))
        self.assertEqual(SP.french_ready(NOW, self.KEY, lambda x: x in self.MADE, [], on=True), "")

    def test_window_ends_before_the_daily_with_room_for_a_slow_render(self):
        end = dt.datetime.combine(NOW.date(), dt.time(*F.WINDOW[1]), UTC)
        daily = dt.datetime.combine(NOW.date(), dt.time(*SP.NORMAL_START["daily"]), UTC)
        self.assertGreaterEqual((daily - end).total_seconds() / 60, 180)   # media/release.py MINUTES["weekly"]
        start = dt.datetime.combine(NOW.date(), dt.time(*F.WINDOW[0]), UTC).astimezone(SP.ET)
        self.assertGreaterEqual(start.hour, SP.ALERT_HOURS[1])   # after the evening's price alerts


if __name__ == "__main__":
    unittest.main()
