"""Checks for the big line bank and its generator (run: python3 studio3d/test_line_bank.py)."""
import datetime as dt, pathlib, re, sys, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import line_bank as B  # noqa: E402
import show_lines as L  # noqa: E402
import show_script as S  # noqa: E402

DAY0 = dt.date(2026, 12, 22)


def slots():
    """(name, lines) for every generated slot, merged with the hand-written lines as show_script uses them."""
    out = [(f"open-{m}", B.opens(m)) for m in B.GREET] + [(f"holiday-{k}", B.holiday("2026-" + k)) for k in B.HOLIDAY]
    out += [("close", S.CLOSE)] + [(f"toss-{k}", S.TOSS[k]) for k in B.TOSS_LEAD]
    out += [(f"reply-{k}", S.REPLY[k]) for k in B.REPLY_A] + [(f"react-{k}", S.REACT[k]) for k in B.REACT_A]
    out += [(f"aside-{t}", B.merged(B.asides(t), L.texts(L.ASIDE[t]))) for t in B.ASIDE_WHO]
    out += [(f"tag-{g}", B.merged(B.tags(g), L.texts(L.TAG[g]))) for g in B.TAG_A]
    return out


# Slots a default short show says, and how many days each must go without repeating for one show kind.
SHORT = ("open-", "close", "toss-", "react-", "aside-")


class Bank(unittest.TestCase):
    def test_thousands_of_lines(self):
        n = sum(B.count_lines().values())
        self.assertGreaterEqual(n, 4000, n)

    def test_every_line_passes_the_gate_and_the_old_bank_rules(self):
        made = set()
        for m in B.GREET: made |= set(B.opens(m))
        for k in B.HOLIDAY: made |= set(B.holiday("2026-" + k))
        made |= set(B.closes())
        for d in B.TOSS_LEAD: made |= set(B.tosses(d))
        for r in B.REPLY_A: made |= set(B.replies(r))
        for r in B.REACT_A: made |= set(B.reacts(r))
        for t in B.ASIDE_WHO: made |= set(B.asides(t))
        for g in B.TAG_A: made |= set(B.tags(g))
        for name, lines in slots():
            self.assertEqual(len(lines), len(set(lines)), name)
            for t in lines:
                ph = ("with",) if name.startswith(("open", "holiday")) else ()
                self.assertFalse(re.search(r"\d", t), (name, t))
                self.assertFalse(B.ADVICE.search(t), (name, t))
                self.assertLessEqual(len(t.split()), 12, (name, t))
                if t in made:   # generated lines pass the full gate; the older hand-written banks keep their own tests
                    self.assertEqual(L.vet(t, ph), [], (name, t))
                    self.assertFalse(B._echo(t.replace("{with}", "")), (name, t))
                if name.startswith(("open", "holiday")):
                    self.assertTrue("Grix{with}" in t or "Grix here{with}" in t, (name, t))

    def test_echo_filter(self):
        self.assertTrue(B._echo("Noted. Shoppers, take note."))
        self.assertTrue(B._echo("Zip's waving again. Zip, you're up."))
        self.assertFalse(B._echo("Miners, dust off your picks."))
        self.assertFalse(B._echo("Oof. That's a big drop."))

    def test_neighbours_share_no_part(self):
        w = B.walk("toss", B.TOSS_LEAD["alert"], B.TOSS_ASK["alert"])
        lead = lambda t: max((p for p in B.TOSS_LEAD["alert"] if t.startswith(p + " ")), key=len)
        ask = lambda t: t[len(lead(t)) + 1:]
        for x, y in zip(w, w[1:]):
            self.assertNotEqual(lead(x), lead(y)); self.assertNotEqual(ask(x), ask(y))

    def test_no_repeat_within_sixty_days_for_a_show_kind(self):
        for name, lines in slots():
            if not name.startswith(SHORT): continue
            for kind in S.KIND_ORDER:
                if getattr(lines, "per", 1) == 7:   # the reset-day hello: every Tuesday for 20 weeks, every show kind
                    days = range(0, 140, 7)
                elif getattr(lines, "per", 1) > 7: continue   # holidays come once a year
                else:
                    days = range(0, 60, 7) if kind in S.WEEKLY_KINDS else range(60)   # every show of that kind in 60 days
                said = [S.Picker((DAY0 + dt.timedelta(days=i)).isoformat(), kind)(name, lines) for i in days]
                self.assertEqual(len(set(said)), len(said), (name, kind, len(set(said))))

    def test_hello_and_close_never_repeat_across_shows_within_sixty_days(self):
        for name, lines in (("open-gold", S.COLD_OPEN), ("close", S.CLOSE), ("open-up", B.opens("up")), ("open-down", B.opens("down"))):
            said = []
            for i in range(60):
                day = (DAY0 + dt.timedelta(days=i)).isoformat()
                said += [S.Picker(day, k)(name, lines) for k in S.KIND_ORDER if k not in S.WEEKLY_KINDS or i % 7 == 0]
            self.assertEqual(len(said), len(set(said)), name)

    def test_holiday_and_reset_hellos(self):
        # Jan 1 (P30b): no Short says them any more; the banks stay for GOLDCANDLE_HELLO=on and the long show
        self.addCleanup(__import__("os").environ.pop, "GOLDCANDLE_HELLO", None); __import__("os").environ["GOLDCANDLE_HELLO"] = "on"
        eps = {"daily": dict(__import__("json").loads((HERE.parent / "media/ci/voice-samples/daily.json").read_text()), key="2026-12-25")}
        hello = next(b for b in S.build(eps, mode="short")["beats"] if b["role"] == "open")["voice"]
        self.assertIn(hello, [t.format(**{"with": ""}) for t in B.holiday("2026-12-25")])

    def test_two_shows_of_one_kind_on_one_day_differ(self):
        a = S.Picker("2026-12-22-w384317", "news"); b = S.Picker("2026-12-22-w384318", "news"); c = S.Picker("2026-12-22", "news")
        said = {p("close", S.CLOSE) for p in (a, b, c)}
        self.assertEqual(len(said), 3)

    def test_forever_lore_only(self):
        for bad in ("Fresh from Kezan, goblins.", "Shipped in from Outland.", "Bilgewater sends its regards.",
                    "Undermine is watching."):
            self.assertTrue(L.vet(bad), bad)
        for good in ("Lanterns lit from Booty Bay to Everlook.", "Gadgetzan is buzzing.", "Steamwheedle smiles today."):
            self.assertEqual(L.vet(good), [], good)


class GrowAndKnow(unittest.TestCase):
    def test_parts_added_later_all_pass_their_gate(self):
        import json
        data = json.loads(B.EXTRA_FILE.read_text(encoding="utf-8"))
        table = B.parts()
        for name, items in data.items():
            self.assertIn(name, table, name)
            for t in items:
                self.assertIn(t, table[name][0], (name, t))          # loaded into the bank
                self.assertFalse(re.search(r"\d", t) or B.ADVICE.search(t), (name, t))

    def test_paste_flow_keeps_only_what_passes(self):
        import json, tempfile, script_ai as A
        reply = "1. Somebody tell the whole of Gadgetzan.\n- Prices will double.\n* Buy it all, friend.\nThat's a jump."
        with tempfile.TemporaryDirectory() as d:
            old = B.EXTRA_FILE; B.EXTRA_FILE = pathlib.Path(d) / "extra.json"
            try:
                res = A.review_parts("react_b.up_big", A.lines_of(reply))
                A.save_parts("react_b.up_big", res["kept"])
                saved = json.loads(B.EXTRA_FILE.read_text())["react_b.up_big"]
            finally:
                B.EXTRA_FILE = old
        self.assertEqual(res["kept"], ["Somebody tell the whole of Gadgetzan."])
        self.assertEqual(saved, res["kept"])
        self.assertEqual(len(res["refused"]), 3)            # will, buy, already in the bank
        self.assertIn("Never include a number", A.part_prompt("aside_do.mining", 10))

    def test_index_and_card_trades(self):
        self.assertEqual(L.trade({"label": "MARKET INDEX", "title": "GoldCandle 100",
                                  "voice": "The GoldCandle one hundred index fell 9.3 percent in 24 hours. Herbs moved most: down 39 percent."}), "herb")
        self.assertIsNone(L.trade({"label": "MARKET INDEX", "title": "GoldCandle 100",
                                   "voice": "The GoldCandle one hundred index rose. Consumables moved most: up 4 percent."}))
        self.assertEqual(L.trade({"label": "ALCHEMY MATS", "title": "Herb index"}), "herb")
        self.assertEqual(L.trade({"label": "PRICE WATCH", "title": "Five of Portals"}), "cards")

    def test_desks_speak_in_a_short_show_when_it_fits(self):
        import json
        for kind, who in (("alert", "zip"), ("gap", "zip"), ("raid", "mags")):
            spoke = 0
            for i in range(14):   # the reply fits on the days whose other lines leave room
                day = (DAY0 + dt.timedelta(days=i)).isoformat()
                ep = dict(json.loads((HERE.parent / f"media/ci/voice-samples/{kind}.json").read_text()), key=day, date=day)
                show = S.build({kind: ep}, mode="short")
                # the tight show (default since Dec 22): the desk reads its own story right after the hello, so it always
                # speaks; the looser show (GOLDCANDLE_TIGHT=0) gives it a quick reply when it fits
                spoke += any(b["role"] == ("story" if S.tight() else "reply") and b["speaker"] == who for b in show["beats"])
                self.assertLessEqual(show["estimate"], S.target({kind: ep}, "short"))   # each show's own aim (Dec 23: alert, raid)
            self.assertGreater(spoke, 0, kind)


class WowFlavor(unittest.TestCase):
    """Kevin, Dec 22, "Build the top four" (ROADMAP W1 to W4)."""
    def test_winter_veil_span_and_greetings(self):
        self.assertEqual(B.event("2026-12-15"), "winter-veil"); self.assertEqual(B.event("2027-01-02"), "winter-veil")
        self.assertIsNone(B.event("2026-12-14")); self.assertIsNone(B.event("2027-01-03")); self.assertIsNone(B.event("nope"))
        self.assertIsNone(B.event_opens("2026-11-20")); self.assertIsNone(B.event_closes("2026-11-20"))
        opens, closes = B.event_opens("2026-12-22"), B.event_closes("2026-12-22")
        for p in B.EVENT_GREET["winter-veil"]: self.assertTrue(any(l.startswith(p) for l in opens), p)
        for p in B.EVENT_CLOSE["winter-veil"]: self.assertTrue(any(l.startswith(p) for l in closes), p)
        for l in closes: self.assertTrue(5 <= len(l.split()) <= 7 and "WoW Forever deals" in l, l)
        # the game's holiday, not the real-world one
        self.assertFalse([l for k in ("12-24", "12-25") for l in B.HOLIDAY[k] if "Christmas" in l])

    def test_show_order_holiday_then_reset_then_event(self):
        import json
        ep = json.loads((HERE.parent / "media/ci/voice-samples/daily.json").read_text())
        hello = lambda day: next(b["voice"] for b in S.build({"daily": dict(ep, key=day, date=day)})["beats"] if b["role"] == "open")
        sign = lambda day: S.build({"daily": dict(ep, key=day, date=day)})["beats"][-1]["voice"]
        # Dec 28 (P29h) and Jan 1 (P30b): a Short skips the hello on every day; the event stays in the goodbye and, on its edges, the date line
        self.assertFalse(any(hello("2026-12-23").startswith(p) for p in B.EVENT_GREET["winter-veil"]))
        self.assertNotIn(hello("2027-01-02"), [t.format(**{"with": ""}) for t in B.event_opens("2027-01-02")])
        self.assertTrue(sign("2027-01-02").startswith("So long, Winter Veil.") or S.ask("daily", "2027-01-02", []))
        self.addCleanup(__import__("os").environ.pop, "GOLDCANDLE_HELLO", None); __import__("os").environ["GOLDCANDLE_HELLO"] = "on"
        self.assertIn(hello("2027-01-02"), [t.format(**{"with": ""}) for t in B.event_opens("2027-01-02")])
        self.assertTrue(any(hello("2026-12-23").startswith(p) for p in B.EVENT_GREET["winter-veil"]))   # a Wednesday in the span
        self.assertTrue(any(sign("2026-12-23").startswith(p) for p in B.EVENT_CLOSE["winter-veil"]))
        self.assertTrue(any(hello("2026-12-29").startswith(p) for p in B.GREET["reset"] + list(L.RESET_OPEN)))   # Tuesday: reset
        self.assertFalse(any(hello("2027-01-06").startswith(p) for p in B.EVENT_GREET["winter-veil"]))     # after the span
        self.assertFalse(any(sign("2027-01-06").startswith(p) for p in B.EVENT_CLOSE["winter-veil"]))

    def test_days_of_their_own_have_a_tag_and_a_goodbye(self):
        # Jan 1 (ROADMAP P30b): what the hello said on these days is on the date line and in the goodbye
        days = [("2026-" + k, False) for k in B.HOLIDAY] + [("2026-12-15", False), ("2027-01-02", False), ("2027-01-05", True)]
        for day, tuesday in days:
            tag, closes = B.day_tag(day, tuesday), B.day_closes(day, tuesday)
            self.assertTrue(tag and tag == tag.upper() and len(tag) <= 20, day); self.assertGreaterEqual(len(closes), 5, day)
            for l in closes: self.assertTrue(len(l.split()) <= 9 and "WoW Forever deals" in l and "ubscribe" in l, l); self.assertFalse(L.vet(l), l)
        self.assertEqual(B.day_tag("2027-01-06"), ""); self.assertIsNone(B.day_closes("2027-01-06"))
        self.assertEqual(set(B.DAY_TAG), set(B.HOLIDAY)); self.assertEqual(set(B.DAY_CLOSE), set(B.HOLIDAY))

    def test_hardcore_week_once_only(self):
        """ROADMAP W10: Hardcore's launch week (doors open Feb 4, 2027, after that day's shows)."""
        self.assertIsNone(B.event("2027-02-04")); self.assertEqual(B.event("2027-02-05"), "hardcore")
        self.assertEqual(B.event("2027-02-11"), "hardcore"); self.assertIsNone(B.event("2027-02-12"))
        self.assertIsNone(B.event("2028-02-07"))   # one time: not every February
        for line in B.EVENT_GREET["hardcore"] + B.EVENT_CLOSE["hardcore"]:
            self.assertEqual(L.vet(line), [], line)
            self.assertFalse(any(ch.isdigit() for ch in line), line)
        self.assertTrue(all(len(x.split()) <= 2 for x in B.EVENT_CLOSE["hardcore"]))
        opens, closes = B.event_opens("2027-02-07"), B.event_closes("2027-02-07")
        for p in B.EVENT_GREET["hardcore"]: self.assertTrue(any(l.startswith(p) for l in opens), p)
        for l in closes: self.assertTrue(5 <= len(l.split()) <= 7 and "WoW Forever deals" in l, l)
        for l in opens: self.assertEqual(L.vet(l, ("with",)), [], l)

    def test_darkmoon_faire_hook_waits_for_blizzard_dates(self):
        """ROADMAP W11: the Faire's lines air only on spans the shared calendar (src/data/events.json) gives it with a
        Blizzard source. None is posted for Forever yet (Dec 23, 2026), so no day is a Faire day."""
        import json, tempfile
        self.assertFalse([e for e in B.EVENTS if e[0] == "darkmoon-faire"])
        for day in ("2026-12-23", "2027-01-08", "2027-02-07"): self.assertNotEqual(B.event(day), "darkmoon-faire")
        for line in B.EVENT_GREET["darkmoon-faire"] + B.EVENT_CLOSE["darkmoon-faire"]:
            self.assertEqual(L.vet(line), [], line)
            self.assertFalse(any(ch.isdigit() for ch in line), line)
        self.assertTrue(all(len(x.split()) <= 2 for x in B.EVENT_CLOSE["darkmoon-faire"]))
        self.assertEqual(len(B.EVENT_GREET["darkmoon-faire"]), 15)
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d) / "events.json"
            span = {"start": "2027-01-04", "end": "2027-01-10", "source": "https://worldofwarcraft.blizzard.com/news/1"}
            path.write_text(json.dumps({"events": [{"id": "darkmoon-faire", "spans": [span, dict(span, start="2027-02-01", end="2027-02-07", source="")]}]}))
            spans = B._calendar_spans("darkmoon-faire", path)
            self.assertEqual(spans, [("darkmoon-faire", "2027-01-04", "2027-01-10")])   # no source, no span
            old = list(B.EVENTS)
            try:
                B.EVENTS += spans
                self.assertEqual(B.event("2027-01-06"), "darkmoon-faire")
                self.assertIsNone(B.event("2027-02-03"))
                opens, closes = B.event_opens("2027-01-06"), B.event_closes("2027-01-06")
                for l in opens: self.assertEqual(L.vet(l, ("with",)), [], l)
                for l in closes: self.assertTrue(5 <= len(l.split()) <= 7 and "WoW Forever deals" in l, l)
            finally:
                B.EVENTS[:] = old
        self.assertEqual(B._calendar_spans("darkmoon-faire", pathlib.Path("/nonexistent/events.json")), [])

    def test_an_events_goodbyes_take_turns(self):
        # ROADMAP P30-6: "Gifts wrapped." closed 5 of the 14 shows of Dec 22 to 31
        for event, first, days in (("winter-veil", "2026-12-15", 18), ("hardcore", "2027-02-05", 7)):
            import datetime as dt
            dates = [(dt.date.fromisoformat(first) + dt.timedelta(days=i)).isoformat() for i in range(days)]
            said = [S.Picker(d, k)("sign", B.event_closes(d)).split(". ")[0] for d in dates for k in S.KIND_ORDER]
            for i, line in enumerate(said): self.assertNotIn(line, said[i + 1:i + 11], (event, i, line))   # not in the next ten shows
            for p in B.EVENT_CLOSE[event]: self.assertTrue(any(l.startswith(p) for l in B.event_closes(first)), p)

    def test_raid_names_pass_but_the_dragon_alone_does_not(self):
        self.assertEqual(L.vet("Onyxia's Lair raiders, listen up."), [])
        self.assertEqual(L.vet("Barrow Deeps first, then Hyjal Summit."), [])
        self.assertEqual(L.vet("Drakefire Amulet ready?"), [])
        self.assertTrue(L.vet("Onyxia is waiting for you."))
        self.assertTrue(L.vet("Watch out, Onyxia's breath burns."))

    def test_new_parts_all_make_lines(self):
        made = lambda lines, p: any(p.rstrip("!.") in l for l in lines)
        tosses = [l for d in B.TOSS_LEAD for l in B.tosses(d)]
        for p in ("Over to the Gadgetzan Wire.", "Time for Guild Bank Hour.", "Onyxia's Lair raiders, listen up.", "Across the counter now."):
            self.assertTrue(made(tosses, p), p)
        for p in ("Horde coin, Alliance coin, same shine.", "Steamwheedle doesn't pick sides.", "Goblins trade with both sides."):
            self.assertTrue(made(B.reacts("gap"), p), p)
        for p in ("See you in Barrow Deeps.", "Fire resistance for the Lair.", "Drakefire Amulet ready?"):
            self.assertTrue(made(B.tags("mags"), p), p)
        self.assertEqual((S.STRAP["raid"], S.STRAP["gap"], S.DESK_LABEL["zip"]), ("GUILD BANK HOUR", "ACROSS THE COUNTER", "GADGETZAN WIRE"))


class TimeWords(unittest.TestCase):
    def test_hellos_and_fenwick_never_name_a_time_of_day(self):
        # Audit P12 (Dec 22): Blizzard news posts the moment it is ready, at any hour, and every show opens with a hello;
        # the other shows go public 4:30 to 8 PM, so "morning" never fits a line any show can say.
        import re
        T = re.compile(r"\b(?:tonight|evening|morning)\b", re.I)
        for mood, lines in B.GREET.items():
            self.assertEqual([l for l in lines if T.search(l)], [], mood)
        self.assertEqual([l for g in (B.TAG_A, B.TAG_B) for ls in g.values() for l in ls if re.search(r"\bmorning\b", l, re.I)], [])


if __name__ == "__main__":
    unittest.main(verbosity=1)
