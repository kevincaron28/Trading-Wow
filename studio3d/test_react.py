"""Listeners react to what is said in GoldCandle Live (show_react.py, media/ROADMAP.md item 9). No Blender needed:
python -m unittest discover -s studio3d -p "test_react.py" """
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import show_react as R


def words(text, start, end):
    ws = text.split(); w = [len(x) + 2 for x in ws]; tot = sum(w); at = start; out = []
    for x, k in zip(ws, w):
        d = (end - start) * k / tot; out.append([at, at + d, x]); at += d
    return out


def beat(speaker, voice, shot, role, start, length, partner=None, kind="daily", scene=None, **extra):
    vs = start + 0.12
    return dict(speaker=speaker, voice=voice, shot=shot, role=role, partner=partner, start=start, length=length,
                vstart=vs, kind=kind, scene=scene, tone=(scene or {}).get("tone", "gold"),
                words=words(voice, vs, start + length - 0.3), **extra)


DROP = dict(tone="down", metric="-41%", title="Linen Cloth")
RISE = dict(tone="up", metric="+12%", title="Pristine Scale")


def show():
    out, t = [], 0.0
    for spk, voice, shot, role, length, partner, kind, scene, extra in [
            ("grix", "I'm Grix, with Zip, Fenwick and Mags. This is GoldCandle, live.", "quad", "open", 4.0, None, "daily", None, {}),
            ("grix", "Breaking news first. Zip, what's moving?", "two", "toss", 2.6, "zip", "alert", None, {}),
            ("zip", "On it, Grix!", "two", "reply", 1.6, "grix", "alert", DROP, {}),
            ("zip", "Linen Cloth fell 41 percent in six hours on the Horde side, the biggest drop on the wall today.",
             "single", "story", 6.5, None, "alert", DROP, {}),
            ("grix", "At its daily low, plenty sell a day: buy now.", "single", "verdict", 3.0, None, "alert", DROP,
             dict(verdict="buy_low")),
            ("grix", "Ouch. Thanks, Zip.", "two", "react", 2.2, "zip", "alert", DROP, {}),
            ("grix", "Pristine Scale is up 12 percent today at its daily high.", "single", "story", 4.2, None, "daily", RISE, {}),
            ("grix", "At its daily high, only about 40 sell a day: list now.", "single", "verdict", 3.2, None, "daily", RISE,
             dict(verdict="sell_high_thin")),
            ("grix", "That's the floor for today. Thanks, Zip, Fenwick and Mags.", "quad", "sign", 3.5, None, "daily", None, {})]:
        out.append(beat(spk, voice, shot, role, t, length, partner, kind, scene, **extra)); t += length
    return out, t


ANCHORS = ["grix", "zip", "fenwick", "mags"]


def at(events, t):
    return [k for s, e, k in events if s <= t <= e]


class React(unittest.TestCase):
    def setUp(self):
        self.beats, self.total = show()
        self.ev = R.plan(self.beats, ANCHORS, seed=11)

    def test_a_big_drop_gets_a_wince_after_the_figure(self):
        story = self.beats[3]
        w0 = next(w[0] for w in story["words"] if w[2] == "41")
        for a in ("grix", "fenwick", "mags"):
            hit = [(s, k) for s, e, k in self.ev[a] if story["start"] <= s < story["start"] + story["length"]]
            self.assertTrue(hit and hit[0][1] == "wince", (a, hit))
            self.assertGreaterEqual(hit[0][0], w0 + R.DELAY[0] - 1e-6)    # they hear it first
            self.assertLessEqual(hit[0][0], w0 + R.DELAY[1] + 1e-6)

    def test_list_now_gets_a_grin(self):
        v = self.beats[7]
        for a, want in (("zip", "grin"), ("mags", "grin"), ("fenwick", "smile")):   # Fenwick is dry: a smile
            kinds = [k for s, e, k in self.ev[a] if v["start"] <= s < v["start"] + v["length"]]
            self.assertEqual(kinds[:1], [want], a)

    def test_a_buy_call_gets_a_raised_brow_and_raid_flips_good_and_bad(self):
        self.assertEqual(R.triggers(self.beats[4], ANCHORS)[0][2], "brow")
        raid = beat("mags", "Flask of Power is 18 percent cheaper tonight.", "single", "story", 0, 3, kind="raid",
                    scene=dict(tone="down", metric="-28%"))
        self.assertEqual({k for _, _, k in R.triggers(raid, ANCHORS)}, {"grin"})   # raiders buy: cheaper is good news
        raid["scene"] = dict(tone="up", metric="+28%")
        self.assertEqual({k for _, _, k in R.triggers(raid, ANCHORS)}, {"wince"})
        skip = beat("grix", "Under fifty a day there: skip it.", "single", "verdict", 0, 2.5, scene=RISE, verdict="bw_skip")
        self.assertEqual({k for _, _, k in R.triggers(skip, ANCHORS)}, {"shake"})

    def test_verdict_words_work_without_the_stored_action(self):
        b = dict(self.beats[7]); b.pop("verdict")
        self.assertEqual(R.verdict_action(b), "sell")

    def test_named_listeners_nod_and_the_toss_hands_zip_a_nod(self):
        op = self.beats[0]
        for a in ("zip", "fenwick", "mags"):
            w0 = next(w[0] for w in op["words"] if R._bare(w[2]) == a)
            self.assertIn("nod", at(self.ev[a], w0 + 0.35), a)
        toss = self.beats[1]
        w0 = next(w[0] for w in toss["words"] if w[2] == "Zip,")
        self.assertIn("nod", at(self.ev["zip"], w0 + 0.35))
        react = self.beats[5]
        self.assertEqual([k for s, e, k in self.ev["zip"] if react["start"] <= s < react["start"] + react["length"]][:1], ["wince"])

    def test_team_shot_reactions_peak_before_the_cut(self):
        for k, b in enumerate(self.beats):
            if b["shot"] not in ("two", "quad"): continue
            for a in ANCHORS:
                for s, e, kind in self.ev[a]:
                    if b["start"] <= s < b["start"] + b["length"]:
                        self.assertLessEqual(s + R.ATTACK, b["start"] + b["length"] - 0.15 + 1e-6, (b["voice"], a, kind))

    def test_never_while_talking_and_gone_before_the_next_line(self):
        for a in ANCHORS:
            for s, e, k in self.ev[a]:
                for b in self.beats:
                    if b["speaker"] != a: continue
                    vs, end = b["vstart"], b["start"] + b["length"]
                    self.assertFalse(vs - R.CLEAR < e and s < end, (a, s, e, k, b["voice"]))
            for (s0, e0, _), (s1, e1, _) in zip(self.ev[a], self.ev[a][1:]):
                self.assertGreaterEqual(s1, e0 + R.GAP - 1e-6, a)

    def test_listeners_are_out_of_step_and_the_plan_repeats(self):
        story = self.beats[3]
        starts = {a: next(s for s, e, k in self.ev[a] if s >= story["start"]) for a in ("grix", "fenwick", "mags")}
        self.assertGreater(len({round(v, 2) for v in starts.values()}), 1)
        self.assertEqual(self.ev, R.plan(self.beats, ANCHORS, seed=11))

    def test_curves_rise_and_fall_back_to_zero(self):
        c = R.curves(self.ev["fenwick"], self.total)
        n = 1 + round(self.total * R.FPS)
        self.assertEqual(len(c["pitch"]), n)
        self.assertEqual(c["pitch"][0], 0.0); self.assertEqual(c["pitch"][-1], 0.0)
        for k, arr in c["face"].items():
            self.assertEqual(len(arr), n); self.assertEqual(arr[-1], 0.0, k)
        s, e, k = next(x for x in self.ev["fenwick"] if x[2] == "wince")
        mid = round((s + R.ATTACK + 0.2) * R.FPS)
        self.assertGreater(c["face"]["eyeSquintRight"][mid], 0.7)   # strong enough to read on a phone
        self.assertGreater(c["pitch"][mid], 1.0)                 # the head pulls back on a wince
        self.assertLessEqual(max(abs(v) for v in c["pitch"]), 6.0)
        self.assertLessEqual(max(abs(v) for v in c["yaw"]), 4.0)

    def test_a_reaction_cut_short_still_finishes(self):
        beats = [beat("zip", "Fell 41 percent today.", "single", "story", 0, 2.0, scene=DROP),
                 beat("grix", "Ouch.", "two", "react", 2.0, 1.0, partner="zip", scene=DROP)]
        ev = R.plan(beats, ["grix", "zip"], seed=3)
        for s, e, k in ev["grix"]:
            self.assertLessEqual(e, beats[1]["vstart"] - R.CLEAR + 1e-6)
            self.assertEqual(R.head_at(s, e, k, e - 1e-3), R.head_at(s, e, k, e - 1e-3))
            self.assertAlmostEqual(R.envelope(s, e, k, e - 1e-4), 0.0, places=2)


if __name__ == "__main__":
    unittest.main()
