"""The coin bite, the tap at the wall and the shrug at a flat market (more_gestures.py, media/ROADMAP.md item 49). No Blender needed:
python -m unittest discover -s studio3d -p "test_more_gestures.py" """
import os, pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import more_gestures as M, show_emotes as E, show_habits as H
from test_habits import beat

CALL = "A good day to sell: about 218 go a day. Buyers, wait."


def meta(key="2026-12-28", metric="+0.4%", react=None, drop=False):
    """A price alert read by Zip, Grix's call on it and the day's index card."""
    rows = [("grix", "Linen Cloth is up 41 percent today.", "single", "hook", 3.4, dict(metric="+41%")),
            ("zip", "Linen Cloth %s 41 percent in six hours on the Horde side." % ("fell" if drop else "jumped"), "single", "story", 6.0, dict(metric="+41%")),
            ("grix", CALL, "single", "verdict", 4.6, None),
            ("grix", "The market rose 0.4 percent: herbs down 4, ore up 2.", "chart", "story", 5.0, dict(label="INDEX BOARD", metric=metric)),
            ("grix", "Want deals? Subscribe.", "quad", "sign", 2.4, None)]
    out, t = [], 0.0
    for spk, voice, shot, role, length, scene in rows:
        out.append(beat(spk, voice, shot, role, t, length, scene=scene)); t += length
    out[2]["verdict"] = "sell"
    if react: out[3]["react"] = [out[3]["start"] + x for x in react]
    return dict(timeline=out, total=t, anchors=["grix", "zip"], seed=5, show=dict(key=key, host="daily"))


def plan(m, **kw):
    return E.keep_standing(E.plan(m, None, E.SEATED + E.STANDING, **kw))


def moves(m, **kw): return {e["index"]: e["emote"] for e in plan(m, **kw)}


DAYS = ["2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31"]


class Gestures(unittest.TestCase):
    def setUp(self): os.environ["GOLDCANDLE_ZIP_TAP"] = "1"

    def tearDown(self):
        for k in ("GOLDCANDLE_MORE_GESTURES", "GOLDCANDLE_GESTURE_FORCE", "GOLDCANDLE_ZIP_TAP"): os.environ.pop(k, None)

    def test_the_tap_is_off_unless_asked_for(self):
        os.environ.pop("GOLDCANDLE_ZIP_TAP")
        self.assertNotIn("tap", {moves(meta(d))[1] for d in DAYS})
        self.assertIn("bite", {moves(meta(d))[2] for d in DAYS})      # Grix's coin stays

    def test_every_other_show(self):
        self.assertEqual({(moves(meta(d))[1], moves(meta(d))[2]) for d in DAYS[:2]}, {("tap", "bite"), ("pump", "adjust")})
        for a, b in zip(DAYS, DAYS[1:]): self.assertNotEqual(moves(meta(a))[2], moves(meta(b))[2])
        self.assertEqual({moves(meta(d, drop=True))[1] for d in DAYS}, {"tap", "facepalm"})

    def test_tap_on_a_story_that_says_no_percent(self):      # most alerts: "trades at 2 and a half gold"
        got = set()
        for d in DAYS[:2]:
            m = meta(d); b = m["timeline"][1]; b.update(beat("zip", "Essence of Undeath trades at two gold, the wire says.", "single", "story", b["start"], b["length"]))
            got.add(moves(m).get(1))
        self.assertEqual(got, {"tap", None})

    def test_bite_only_on_a_call_to_sell_in_his_close_up(self):
        for change in (dict(verdict="buy"), dict(shot="two"), dict(verdict=None)):
            for d in DAYS[:2]:
                m = meta(d); m["timeline"][2].update(change); self.assertNotEqual(moves(m).get(2), "bite", change)

    def test_bite_lands_between_two_clauses(self):
        m = next(meta(d) for d in DAYS[:2] if moves(meta(d))[2] == "bite"); e = next(e for e in plan(m) if e["emote"] == "bite")
        ends = [w1 for _, w1, w in m["timeline"][2]["words"] if w[-1] in M.STOPS]
        self.assertTrue(any(abs(e["land"] - x) < .01 for x in ends)); self.assertLess(e["end"], m["timeline"][3]["start"] + .5)
        m["timeline"][2]["words"] = [[a, b, w.strip(M.STOPS)] for a, b, w in m["timeline"][2]["words"]]
        self.assertEqual(moves(m)[2], "adjust")                # nowhere to breathe: the glasses, as before

    def test_the_bite_waits_for_a_quiet_mouth(self):
        mouth = [1.0] * 90
        for i in range(41, 52): mouth[i] = 0.05
        at = M.quietest(mouth, 1.5)
        self.assertTrue(41 / 30 - .01 <= at <= 45 / 30, at)
        self.assertAlmostEqual(M.quietest([0.0] * 90, 1.5), 1.5, places=2)

    def test_shrug_on_a_flat_market_only(self):
        for metric, want in (("+0.4%", "shrug"), ("0%", "shrug"), ("\u22120.9%", "shrug"), ("\u22121.6%", None), ("+5%", None)):
            self.assertEqual(moves(meta(metric=metric, react=(2.0, 3.4))).get(3), want, metric)
            self.assertIsNone(moves(meta(metric=metric)).get(3))         # the card keeps the screen: nobody would see it
        m = meta(react=(2.0, 3.4)); m["timeline"][3]["scene"]["label"] = "TOP CRAFT"; self.assertIsNone(moves(m).get(3))
        m = meta(react=(2.0, 3.4)); e = next(e for e in plan(m) if e["index"] == 3)     # in the cut back to him
        t0 = m["timeline"][3]["start"]; self.assertTrue(t0 + 2.0 < e["land"] < t0 + 3.4 - .5)

    def test_off_is_the_show_as_before(self):
        os.environ["GOLDCANDLE_MORE_GESTURES"] = "0"
        for d in DAYS:
            self.assertEqual({k: moves(meta(d, react=(2.0, 3.4))).get(k) for k in (1, 2, 3)}, {1: "pump", 2: "adjust", 3: None})
        self.assertEqual(E.standing_moves(), E.STANDING_MOVES + E.STAND_BIG)

    def test_never_over_the_coin_flip_and_never_overlapping(self):
        for d in DAYS:
            m = meta(d); b = m["timeline"][2]
            self.assertNotIn(2, moves(m, avoid=[(b["start"], b["start"] + b["length"], "grix")]))
            for a in ("grix", "zip"):
                mine = [e for e in plan(m) if e["anchor"] == a]
                for x, y in zip(mine, mine[1:]): self.assertLess(x["end"], y["start"])

    def test_sequences_start_and_end_inside_their_span(self):
        for e, (before, after, arms) in M.SPAN.items():
            ts = [t for t, _ in M.SEQ[e]]; self.assertTrue(arms); self.assertEqual(ts, sorted(ts))
            self.assertGreater(ts[0], -before + .2); self.assertLess(ts[-1], after - .25); self.assertIn(0, ts)
        self.assertLess(M.COIN_OUT[1], M.SPAN["bite"][1])
        up = M.SEQ["bite"][0][0]; self.assertTrue(abs(M.COIN_IN[0] - up) < .05 and M.COIN_IN[1] < -.1)   # once the fingers have closed
        self.assertLess(M.COIN_OUT[1] - M.SEQ["bite"][-1][0], .1)         # gone before they open
        self.assertLessEqual(M.TEETH_AT[1], M.SEQ["bite"][2][0])          # his lip is back before the coin leaves

    def test_teeth_only_at_the_bite(self):
        arr = M.teeth_arrays([dict(anchor="grix", emote="bite", land=2.0), dict(anchor="zip", emote="tap", land=1.0)], 120)
        self.assertEqual({a for a, _ in arr}, {"grix"}); lip = arr[("grix", "mouthUpperUpRight")]
        self.assertAlmostEqual(lip[61], M.TEETH["mouthUpperUpRight"], places=3); self.assertEqual((lip[50], lip[72]), (0, 0))

    def test_the_bite_that_was_keyed_gets_the_close_up(self):
        self.assertEqual(M.bitten(dict(keyed=[dict(emote="bite", index=2, frames=(1, 2)), dict(emote="bite", index=4, skipped="x"),
                                              dict(emote="point", index=0, frames=(1, 2))])), {2})
        self.assertEqual((M.bitten(None), M.bitten(dict(off=True))), (set(), set()))

    def test_forced_preview(self):
        os.environ["GOLDCANDLE_GESTURE_FORCE"] = "bite,tap,shrug"
        for d in DAYS[:2]:
            ev = [e for e in plan(meta(d, metric="+9%")) if e["why"] == "forced"]
            self.assertEqual({e["emote"] for e in ev}, {"bite", "tap", "shrug"})


if __name__ == "__main__":
    unittest.main()
