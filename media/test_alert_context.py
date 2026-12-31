"""A price alert's past jumps and same-recipe moves (media/alert_context.py, ROADMAP A2 and A3): counted facts only."""
import datetime as dt
import os
import pathlib
import re
import sys
import unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "studio3d")]
import alert_context as A   # noqa: E402
import produce as P   # noqa: E402

NOW = dt.datetime(2026, 12, 25, 22, 10, tzinfo=dt.timezone.utc)
HOUR = int(NOW.timestamp()) // 3600
TODAY = HOUR // 24
CAT = {str(i): [n] for i, n in ((1, "Elemental Earth"), (2, "Sharpening Stone"), (3, "Nature Potion"), (4, "Empty Vial"), (5, "Rare Ore"), (6, "Old Bar"))}
RECIPES = {"vendor": {"4": 25}, "recipes": [[10, 164, 2, 1, 1, [[1, 2]]], [11, 171, 3, 1, 1, [[1, 1], [4, 1]]], [12, 186, 1, 1, 1, [[5, 1], [4, 2], [6, 1]]]]}


def daily(closes): return [[TODAY - len(closes) + 1 + i, c, c, c, c, 50, c] for i, c in enumerate(closes)]
def hours(now, ago, n=200, sold=100): return [[h, 1, now if h > HOUR - 24 else ago, 50, 5, sold] for h in range(HOUR - n, HOUR + 1)]
def latest(**moves):
    """item 1 at +63%; the others by (price now, price a day ago, sold in 24 h)."""
    rows = {k[1:]: [1, v[0], 50, 5, v[1], v[1], v[2]] for k, v in moves.items()}
    return {"t": HOUR * 3600, "items": rows}


class PastJumps(unittest.TestCase):
    def test_counts_each_jump_and_how_long_half_of_it_lasted(self):
        flat = [100] * 8
        p = A.past_jumps(daily(flat + [180, 120] + [100] * 7 + [170, 160, 110] + [100] * 7 + [165]), HOUR, 50)
        self.assertEqual([(round(pc), n) for _, pc, n in p["jumps"]], [(80, 1), (70, 2)])   # today's own jump isn't a past one
        self.assertEqual(p["days"], 28)

    def test_drops_are_counted_for_a_drop_only(self):
        d = daily([100] * 8 + [40, 90] + [100] * 7 + [180, 100] + [100] * 3)
        self.assertEqual([round(pc) for _, pc, _ in A.past_jumps(d, HOUR, -50)["jumps"]], [-60])
        self.assertEqual([round(pc) for _, pc, _ in A.past_jumps(d, HOUR, 50)["jumps"]], [80])

    def test_too_little_history_or_holes_says_nothing(self):
        self.assertIsNone(A.past_jumps(daily([100] * 13), HOUR, 50))
        holed = [r for i, r in enumerate(daily([100] * 30)) if i % 3]
        self.assertIsNone(A.past_jumps(holed, HOUR, 50)); self.assertIsNone(A.past_jumps([], HOUR, 50))
        self.assertIsNone(A.jumps_scene("X", A.past_jumps(daily([100] * 30), HOUR, 50), 50, 63))   # never jumped: no card

    def test_the_line_in_plain_words(self):
        say = lambda *gone: A.jumps_scene("X", dict(days=38, jumps=[(TODAY - 20 + i, 80, g) for i, g in enumerate(gone)]), 50, 63)["voice"]
        self.assertEqual(say(1), "It jumped like this once before in 38 days. Half the jump was gone by the next day.")
        self.assertEqual(say(1, 1), "It jumped like this twice before in 38 days. Half the jump was gone by the next day both times.")
        self.assertEqual(say(2, 2, 2), "It jumped like this 3 times before in 38 days. Half the jump was gone in 2 days every time.")
        # Dec 26 on air: 19 days, then 1 day, said as "within 19 days both times". Each time is said for what it was.
        self.assertEqual(say(19, 1), "It jumped like this twice before in 38 days. Half the jump was gone in 19 days the first time, by the next day the second.")
        self.assertEqual(say(1, 2, 1), "It jumped like this 3 times before in 38 days. Last time, half the jump was gone by the next day.")
        s = A.jumps_scene("X", dict(days=38, jumps=[(TODAY - 9, 80, 1)] * 5), 50, 63)
        self.assertEqual(len(s["rows"]), 4); self.assertEqual(s["rows"][-1], dict(key="NOW", label="+63%", value=63, best=True))


class WeekJumps(unittest.TestCase):
    """Dec 27 on air: "It jumped like this once before in 40 days", right after a line with five spikes in the last week."""
    # Essence of Fire, US PvP Horde: hours of the week above 1g64s (50% over its 1g 9s average), as the collector had them
    REAL = {151: 18000, 118: 26900, 71: 19900, 56: 24700, 55: 20900, 54: 18800, 53: 17200, 25: 33500, 24: 20100, 23: 18600, 3: 39500, 2: 20300, 1: 18900, 0: 18044}
    def line(self, spikes): return [[HOUR - k, 1, spikes.get(k, 10900), 50, 5, 40] for k in range(200, -1, -1)]

    def test_the_weeks_own_spikes_are_what_is_said(self):
        j = A.week_jumps(self.line(self.REAL), HOUR, 50, 10935)
        self.assertEqual([(HOUR - h, round(pc), n) for h, pc, n in j], [(151, 65, 1), (118, 146, 1), (71, 82, 1), (56, 126, 4), (25, 206, 3)])   # not the one going on now
        s = A.week_scene("Essence of Fire", j, 50, 65)
        self.assertEqual(s["voice"], "It already jumped like this 5 times this week. Each jump was over within 4 hours.")
        self.assertEqual((s["label"], s["metric"], [r["label"] for r in s["rows"]]), ("PAST JUMPS", "5x this week", ["+82%", "+126%", "+206%", "+65%"]))

    def test_one_a_drop_and_a_quiet_week(self):
        one = A.week_scene("X", A.week_jumps(self.line({30: 18000, 0: 18000}), HOUR, 50, 10900), 50, 65)
        self.assertEqual(one["voice"], "It already jumped like this once this week. That jump was over in 1 hour.")
        two = A.week_jumps(self.line({30: 18000, 29: 10900, 28: 18000, 0: 18000}), HOUR, 50, 10900)
        self.assertEqual([n for _, _, n in two], [3])      # one ordinary hour in the middle: still one jump
        drop = A.week_scene("X", A.week_jumps(self.line({40: 4000, 39: 4100, 0: 4000}), HOUR, -50, 10900), -50, -63)
        self.assertEqual(drop["voice"], "It already dropped like this once this week. That drop was over in 2 hours."); self.assertEqual(drop["label"], "PAST DROPS")
        self.assertEqual(A.week_jumps(self.line({1: 18000, 0: 18000}), HOUR, 50, 10900), []); self.assertEqual(A.week_jumps([], HOUR, 50, None), [])
        self.assertIsNone(A.week_scene("X", [], 50, 65))   # then the daily closes speak, as before

    def test_the_alert_says_the_week_not_the_closes(self):
        d = daily([10000] * 12 + [18000, 10000] + [10000] * 12 + [17000])
        go = lambda h: A.scenes("1", "Elemental Earth", 60, 50, latest(i1=(17000, 10600, 900)), HOUR, d, lambda i: h, None, None, recipes={}, average=10600)[0]["metric"]
        self.assertEqual(go(self.line({60: 21000, 0: 17000})), "1x this week"); self.assertEqual(go(self.line({0: 17000})), "1x before")


class SameRecipes(unittest.TestCase):
    def go(self, rows, old=(), up=True):
        hist = lambda i: hours(rows["items"][i][1], rows["items"][i][4]) if i not in old else hours(rows["items"][i][1], rows["items"][i][4])[:-1]
        return A.moved_with("1", up, rows, RECIPES, HOUR, hist)

    def test_what_it_makes_and_what_it_is_made_of(self):
        self.assertEqual(A.neighbours("1", RECIPES), (["5", "6"], ["2", "3"]))   # the vial comes from a vendor
        m = self.go(latest(i1=(17000, 13000, 900), i2=(13000, 10000, 500), i3=(12000, 10000, 300), i5=(9000, 10000, 900)))
        self.assertEqual([(i, how, round(c)) for i, how, c, _ in m], [("2", "makes", 30), ("3", "makes", 20)])   # the ore went the other way
        s = A.recipes_scene("Elemental Earth", m, True, lambda i: CAT[i][0], lambda x: P.speech_pct(abs(x)))
        self.assertEqual(s["voice"], "What it goes into moved too: Sharpening Stone is up 30 percent in the same day, and Nature Potion 20 percent.")
        self.assertEqual((s["title"], s["metric"]), ("Sharpening Stone", "+30%"))   # the big figure is its own item's

    def test_thin_cheap_or_old_prices_are_left_out(self):
        self.assertEqual(self.go(latest(i2=(13000, 10000, 20))), [])      # hardly sells
        self.assertEqual(self.go(latest(i2=(130, 100, 900))), [])         # copper
        self.assertEqual(self.go(latest(i2=(13000, 10000, 900)), old=("2",)), [])   # not in this snapshot
        self.assertEqual(self.go(latest(i2=(10900, 10000, 900))), [])     # 9 percent


class InTheAlert(unittest.TestCase):
    def episode(self, history=None):
        rows = latest(i1=(17000, 10000, 900), i2=(13000, 10000, 500))
        rows["items"]["1"][5] = 10600
        d = daily([10000] * 12 + [18000, 10000] + [10000] * 12 + [17000])
        h = {"1": {"h": hours(17000, 10000, 300), "d": d}, "2": {"h": hours(13000, 10000, 300), "d": []}}
        with mock.patch.object(A, "RECIPES", mock.Mock(read_text=lambda **k: __import__("json").dumps(RECIPES))):
            return P.alert_episode(rows, CAT, "2026-12-25", NOW, history or (lambda shard: {"items": {i: v for i, v in h.items() if int(i) % 64 == shard}}))

    def test_both_cards_follow_and_every_number_is_the_scenes_own(self):
        import show_script as S
        ep = self.episode(); labels = [s["label"] for s in ep["scenes"]]
        self.assertEqual(labels, ["PRICE WATCH", "PRICE TRAIL", "MARKET ACTIVITY", "PAST JUMPS", "SAME RECIPES"])
        show = S.build({"alert": ep}, mode="short"); S.check(show, {"alert": ep})
        aired = [b["scene"]["label"] for b in show["beats"] if b["role"] == "story"]
        self.assertEqual(aired[0], "PRICE WATCH"); self.assertEqual(aired[-1], "MARKET ACTIVITY"); self.assertIn("PAST JUMPS", aired)
        self.assertLessEqual(show["estimate"], S.MORE_LENGTH["alert"][0])   # better facts, not a longer show
        self.assertFalse(re.search(r"\b(because|will|expect|due to|thanks to)\b", " ".join(s["voice"] for s in ep["scenes"])))

    def test_off_and_trouble_leave_the_alert_as_it_was(self):
        plain = ["PRICE WATCH", "PRICE TRAIL", "MARKET ACTIVITY"]
        with mock.patch.dict(os.environ, {"GOLDCANDLE_ALERT_CONTEXT": "off"}):
            self.assertEqual([s["label"] for s in self.episode()["scenes"]], plain)
        with mock.patch.object(A, "neighbours", side_effect=ValueError("broken file")), mock.patch("builtins.print"):
            self.assertEqual([s["label"] for s in self.episode()["scenes"]], plain + ["PAST JUMPS"])


if __name__ == "__main__":
    unittest.main()
