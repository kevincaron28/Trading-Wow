"""The daily's big money story (media/ROADMAP.md P30d)."""
import copy, datetime as dt, os, pathlib, sys, unittest
sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parent.parent / "studio3d")]
import produce as P
import show_script as S
import show_verdicts as V

CAT = {"items": {str(i): [n] for i, n in {1: "EZ-Thro Shell", 2: "Malleable Essence of Nature", 3: "Mooncloth", 4: "Essence of Fire", 5: "Arcanite Bar"}.items()}}


def name(catalog, item): return CAT["items"][str(item)][0] if str(item) in CAT["items"] else None


def recap(**over):
    return dict(risers=[[1, 20000, 37800, 89.0, 150]], fallers=[[4, 20000, 15000, -25.0, 400]],
                traded=[[3, 300_000_000, 900, 330000, -2.0], [2, 281_430_000, 473, 595000, -10.2], [5, 200_000_000, 900, 220000, 12.0]], **over)


class BigMoney(unittest.TestCase):
    def setUp(self):
        self.old = P.name; P.name = name
        os.environ.pop("GOLDCANDLE_BIG_MONEY", None)

    def tearDown(self):
        P.name = self.old; os.environ.pop("GOLDCANDLE_BIG_MONEY", None)

    def test_the_busiest_item_that_really_moved(self):
        b = P.big_money(recap(), CAT, recap()["risers"])
        self.assertEqual(b[0], 2)   # Mooncloth traded more and moved 2 percent: no story
        self.assertTrue(P.consistent(b[1], b[2], b[3]))

    def test_none_without_a_real_move_or_known_sales(self):
        r = recap(); r["traded"] = r["traded"][:1]
        self.assertIsNone(P.big_money(r, CAT, r["risers"]))
        self.assertIsNone(P.big_money(recap(salesKnown=False), CAT, []))
        r = recap(); r["traded"][1][4] = None; r["traded"] = r["traded"][:2]
        self.assertIsNone(P.big_money(r, CAT, []))
        os.environ["GOLDCANDLE_BIG_MONEY"] = "off"
        self.assertIsNone(P.big_money(recap(), CAT, []))

    def test_never_the_biggest_mover_again_nor_a_smaller_trade(self):
        r = recap(); self.assertEqual(P.big_money(r, CAT, [[2, 1, 1, 50, 1]])[0], 5)
        self.assertIsNone(P.big_money(r, CAT, [[1, 1, 10_000_000, 50, 100]]))

    def test_the_gold_is_said_after_the_hook_and_grix_has_a_call(self):
        s = dict(label="BIG MONEY", title="Malleable Essence of Nature", metric="−10%", tone="down", note="28,100 gold traded • 473 sold/day",
                 voice="Malleable Essence of Nature fell 10 percent in 24 hours, to 59 gold, 50 silver. About 28 thousand gold of it traded in a day.")
        self.assertEqual(S.after_hook("daily", s), "About 28 thousand gold of it traded in a day. Now 59 gold, 50 silver.")
        self.assertEqual(V.sold_a_day(s), ("473", 473))
        self.assertIsNotNone(V.rule("daily", s))


if __name__ == "__main__":
    unittest.main()
