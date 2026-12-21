"""Item icons and one-line descriptions on the cards (media/item_info.py)."""
import os, pathlib, tempfile, unittest
from PIL import Image
import item_info as I, broadcast_v2 as v2

CAT = {"13444": ["Major Mana Potion", "", 1, 0, 1, "134856"], "13512": ["Flask of Supreme Power", "", 1, 0, 3, "134821"],
       "13468": ["Black Lotus", "", 2, 7, 9, "134202"], "999": ["Odd Thing", "", 1, 15, 0, "../x"]}
TIPS = {"items": {"13444": {"en": [["Requires Level 49"], ["Use: Restores 1,350 to 2,250 mana. (2 Min Cooldown)", "g"]]},
                  "13512": {"en": [["Use: Increases damage done by magical spells and effects by up to 150 for 2 hrs. You can only have one.", "g"]]},
                  "13468": {"en": [["Crafting Reagent", "b"]]}}}


class ItemInfo(unittest.TestCase):
    def test_lines_are_the_games_own_words(self):
        self.assertEqual(I.about(CAT["13444"], TIPS["items"]["13444"]), "Potion • Restores 1,350 to 2,250 mana")
        self.assertEqual(I.about(CAT["13512"], TIPS["items"]["13512"]), "Flask")          # too long for one line
        self.assertEqual(I.about(CAT["13468"], TIPS["items"]["13468"]), "Herb • Crafting reagent")
        self.assertIsNone(I.about(CAT["999"], None))

    def test_attach_marks_item_cards_only(self):
        ep = {"scenes": [dict(title="Black Lotus", item=13468), dict(title="Flask", icon_item="13512"), dict(title="GoldCandle 100"),
                         dict(title="Odd", ruleset_item="999")]}
        I.attach(ep, CAT, lambda shard: TIPS)
        a, b, c, d = ep["scenes"]
        self.assertEqual((a["icon"], a["about"]), ("134202", "Herb • Crafting reagent"))
        self.assertEqual((b["icon"], b["about"]), ("134821", "Flask"))
        self.assertNotIn("icon", c); self.assertNotIn("icon", d)   # a file id that isn't a number is never fetched

    def test_missing_tooltips_keep_the_kind(self):
        ep = {"scenes": [dict(title="Black Lotus", item=13468)]}
        def broken(shard): raise OSError("offline")
        I.attach(ep, CAT, broken); self.assertEqual(ep["scenes"][0]["about"], "Herb")

    def test_card_draws_the_icon_and_still_draws_without_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["GOLDCANDLE_ICON_CACHE"] = tmp; I._icons.clear()
            Image.new("RGB", (56, 56), (200, 30, 160)).save(pathlib.Path(tmp) / "134202.jpg")
            s = dict(label="TOP FALLER", title="Black Lotus", metric="−46%", tone="down", before=163000, after=88200, before_label="16g 30s",
                     after_label="8g 82s", note="Estimated sales/day: 120", icon="134202", about="Herb • Crafting reagent")
            with_icon, _ = v2.card_static(dict(kind="daily"), s)
            px = with_icon.getpixel((32 + 30, 114 + 30))
            self.assertGreater(px[0], 150); self.assertLess(px[1], 80)         # the icon's colour, where the icon goes
            s2 = dict(s, icon="777")                                          # not cached and not reachable in tests
            os.environ["GOLDCANDLE_ICON_CACHE"] = tmp; I.ICON_BASE_SAVED = I.ICON_BASE; I.ICON_BASE = "http://127.0.0.1:9/"
            try: plain, _ = v2.card_static(dict(kind="daily"), s2)
            finally: I.ICON_BASE = I.ICON_BASE_SAVED
            self.assertNotEqual(plain.getpixel((32 + 30, 114 + 30))[:3], px[:3])
            del os.environ["GOLDCANDLE_ICON_CACHE"]; I._icons.clear()


if __name__ == "__main__":
    unittest.main()
