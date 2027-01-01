"""The French weekly Short (studio3d/show_fr.py) and its place in the queue (show_pick.french_ready): every bank line passes
the French gate, the show says only its scenes' numbers, it fits a Short, and it never takes an English show's turn."""
import datetime as dt, json, pathlib, sys, unittest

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
        from unittest import mock
        with mock.patch.object(SF.VF, "call", lambda *a: None): self.assertIn("aside", [b["role"] for b in SF.build(self.eps)["beats"]])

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
