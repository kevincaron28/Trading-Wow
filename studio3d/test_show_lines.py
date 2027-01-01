"""Checks for the extra show lines and their gate (run: python3 studio3d/test_show_lines.py)."""
import itertools, json, os, pathlib, sys, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import show_lines as L  # noqa: E402
import show_script as S  # noqa: E402

SAMPLES = HERE.parent / "media" / "ci" / "voice-samples"
KINDS = ["daily", "weekly", "alert", "raid", "news", "gap"]


def load(kinds):
    return {k: json.loads((SAMPLES / f"{k}.json").read_text()) for k in kinds}


def combos():
    for n in range(1, 4):
        for c in itertools.combinations(KINDS, n):
            if not ("daily" in c and "weekly" in c): yield list(c)


class Banks(unittest.TestCase):
    def test_every_bank_line_passes_the_gate(self):
        for slot, bank in L.all_banks():
            for text, emote in bank:
                ph = ("with",) if slot == "reset-open" else ()
                self.assertEqual(L.vet(text, ph), [], (slot, text))
                self.assertIn(emote, L.EMOTES, (slot, text))

    def test_banks_are_big_and_have_no_repeats(self):
        for slot, bank in L.all_banks():
            t = L.texts(bank)
            self.assertEqual(len(t), len(set(t)), slot)
            self.assertGreaterEqual(len(t), 12 if slot.startswith("aside-") or slot == "goblin" else 8, slot)

    def test_gate_refuses_what_a_model_might_invent(self):
        for bad in ("Prices will double by Friday.", "Buy it now, friend.", "Up 40 percent, wow.", "Gallywix would approve.",
                    "Time is money, friend!", "It fell because of the patch.", "Ask Thunderfury Smith about it.",
                    "Twenty gold well spent.", "Three cheers for the alchemists!", "Alchemists, this one's yours"):
            self.assertTrue(L.vet(bad), bad)
        self.assertEqual(L.vet("Alchemists, warm up the cauldrons."), [])
        self.assertTrue(L.vet("Hey {item}, nice.", ()))
        self.assertEqual(L.vet("{item} keeps turning up today.", ("item",)), [])

    def test_trade_comes_from_the_games_own_kind(self):
        self.assertEqual(L.trade({"about": "Flask • Increases spell damage", "item": 1, "title": "Flask of Supreme Power"}), "alchemy")
        self.assertEqual(L.trade({"about": "Herb • Crafting reagent", "item": 1, "title": "Black Lotus"}), "herb")
        self.assertEqual(L.trade({"label": "CHEAPER ON ALLIANCE", "title": "Dark Iron Bar"}), "mining")
        self.assertEqual(L.trade({"label": "TOP GAINER", "title": "Elixir of Sages"}), "alchemy")
        self.assertIsNone(L.trade({"label": "TOP GAINER", "title": "EZ-Thro Shell"}))      # no kind, no guess
        self.assertIsNone(L.trade({"label": "MARKET INDEX", "title": "Herb index"}))       # an index, not an item
        self.assertIsNone(L.trade({"label": "RAID PREP INDEX", "title": "Flasks, elixirs and potions"}))

    def test_tuesday_is_reset_day(self):
        self.assertTrue(L.is_tuesday("2026-12-22")); self.assertFalse(L.is_tuesday("2026-12-21")); self.assertFalse(L.is_tuesday("x"))


class Shows(unittest.TestCase):
    def test_every_show_passes_numbers_and_names_in_both_lengths(self):
        for mode in ("short", "long"):
            for kinds in combos():
                eps = load(kinds); show = S.build(eps, mode=mode); S.check(show, eps)
                self.assertLessEqual(show["estimate"], S.hard_max(mode, S.short_pick(eps)) if mode == "short" else S.hard_max(mode), (mode, kinds))
                for b in show["beats"]:
                    if "emote" in b: self.assertIn(b["emote"], L.EMOTES)

    def test_check_names_catches_an_invented_name(self):
        eps = load(["daily"]); show = S.build(eps, mode="short")
        show["beats"].insert(2, dict(speaker="grix", voice="Alchemists, ask Thunderfury Smith.", role="aside", shot="single"))
        with self.assertRaises(ValueError): S.check(show, eps)

    def test_aside_follows_the_item_it_is_about(self):
        os.environ["GOLDCANDLE_MORE_INFO"] = "off"   # Dec 23: the more-information Shorts drop the aside for the facts
        try:
            eps = load(["gap"]); show = S.build(eps, mode="short")
        finally:
            os.environ.pop("GOLDCANDLE_MORE_INFO", None)
        roles = [b["role"] for b in show["beats"]]
        self.assertIn("aside", roles)
        a = show["beats"][roles.index("aside")]
        import line_bank as LB
        self.assertIn(a["voice"], LB.merged(LB.asides("mining"), L.texts(L.ASIDE["mining"])))          # Dark Iron Bar
        self.assertEqual(a["speaker"], show["beats"][roles.index("aside") - 1]["speaker"])

    def test_extras_go_before_news(self):
        """The extra lines (aside, tag, quip, quick reply) never cost a story: at any length a show tells the same stories
        as it would with no extra lines at all."""
        stories = lambda s: [b["voice"] for b in s["beats"] if b["role"] == "story"]
        for kinds in (["raid"], ["gap"], ["alert"], ["daily", "alert"], ["weekly", "raid"]):
            eps = load(kinds)
            for mode, budgets in (("long", (30, 35, 40, 45, 60)), ("short", (25, 30, 32))):
                for budget in budgets:
                    self.assertEqual(stories(S.build(eps, mode=mode, budget=budget)),
                                     stories(S.build(eps, mode=mode, budget=budget, extras=False)), (kinds, mode, budget))

    def test_reset_day_hello(self):
        eps = load(["daily"]); eps["daily"] = dict(eps["daily"], key="2026-12-22", date="2026-12-22")
        import os, line_bank as LB   # (since Jan 1, P30b, only with the switch: the day is on the date line instead)
        self.addCleanup(os.environ.pop, "GOLDCANDLE_HELLO", None); os.environ["GOLDCANDLE_HELLO"] = "on"
        show = S.build(eps, mode="short"); hello = next(b for b in show["beats"] if b["role"] == "open")
        self.assertIn(hello["voice"], [t.format(**{"with": ""}) for t in LB.merged(LB.opens("reset"), L.RESET_OPEN)])


class AiLines(unittest.TestCase):
    def test_model_lines_are_gated_before_anyone_sees_them(self):
        import script_ai as A
        reply = """1. Alchemists, the cauldron is bubbling!
- Buy every flask you can find.
* Prices will rise by raid night.
"Alchemists, warm up the cauldrons."
Mix it twice for luck, alchemists.
Gallywix himself would drink this."""
        orig = A.ask; A.ask = lambda provider, text: reply
        try:
            res = A.review("aside-alchemy", A.lines_of(A.ask("fake", A.prompt("aside-alchemy"))))
        finally:
            A.ask = orig
        self.assertEqual(res["kept"], ["Alchemists, the cauldron is bubbling!"])
        self.assertEqual(len(res["refused"]), 5)   # buy, will, already in the bank, twice, a Blizzard name

    def test_prompt_lists_the_rules_and_the_lines_in_use(self):
        import script_ai as A
        t = A.prompt("tag-fenwick", 5)
        self.assertIn("Never include a number", t); self.assertIn("In my day, the ledger was stone.", t)


if __name__ == "__main__":
    unittest.main(verbosity=1)
