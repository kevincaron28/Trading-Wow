"""A signature habit each, at most one per show (show_habits.py, media/ROADMAP.md item 12). No Blender needed:
python -m unittest discover -s studio3d -p "test_habits.py" """
import os, pathlib, sys, types, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import show_habits as H


def words(text, start, end):
    ws = text.split(); w = [len(x) + 2 for x in ws]; tot = sum(w); at = start; out = []
    for x, k in zip(ws, w):
        d = (end - start) * k / tot; out.append([at, at + d, x]); at += d
    return out


def beat(speaker, voice, shot, role, start, length, kind="daily", scene=None, partner=None):
    vs = start + 0.12
    return dict(speaker=speaker, voice=voice, shot=shot, role=role, partner=partner, start=start, length=length, vstart=vs,
                kind=kind, scene=scene, words=words(voice, vs, start + length - 0.3))


def show(key="2026-12-21", lines=None):
    out, t = [], 0.0
    for spk, voice, shot, role, length, kind, scene in lines or [
            ("grix", "Pristine Scale is up 49 percent today.", "single", "hook", 3.0, "daily", dict(metric="+49%")),
            ("grix", "I'm Grix, with Zip, Fenwick and Mags.", "quad", "open", 3.2, "daily", None),
            ("grix", "Breaking news first. Zip, what's moving?", "two", "toss", 2.6, "alert", None),
            ("zip", "On it, Grix!", "two", "reply", 1.6, "alert", None),
            ("zip", "Linen Cloth fell 41 percent in six hours on the Horde side, the biggest drop on the wall today.",
             "single", "story", 6.5, "alert", dict(metric="-41%")),
            ("grix", "Mags, the raid table?", "two", "toss", 2.0, "raid", None),
            ("mags", "Bring gold, Grix!", "two", "reply", 1.6, "raid", None),
            ("mags", "Flask of Power is 18 percent cheaper tonight, and Phial of Truth is down 6 percent.", "single", "story", 5.6, "raid", dict(metric="-18%")),
            ("grix", "Fenwick, news from Blizzard?", "two", "toss", 2.0, "news", None),
            ("fenwick", "Blizzard posted two hotfixes overnight, both for the auction house.", "single", "story", 4.8, "news", None),
            ("grix", "That's the floor for today. Thanks, Zip, Fenwick and Mags.", "quad", "sign", 4.2, "daily", None)]:
        out.append(beat(spk, voice, shot, role, t, length, kind, scene)); t += length
    return dict(timeline=out, total=t, anchors=["grix", "zip", "fenwick", "mags"], seed=5, show=dict(key=key, host="daily"))


class Moments(unittest.TestCase):
    def setUp(self):
        self.meta = show(); self.beats = self.meta["timeline"]

    def test_each_goblin_has_a_moment_where_the_body_is_on_screen(self):
        vis = H.on_screen(self.beats)
        for a in H.ORDER:
            m = H.moment(self.beats, a)
            self.assertIsNotNone(m, a)
            s, e, k, why = m
            t0, t1 = vis[k]
            self.assertEqual(self.beats[k]["speaker"], a)
            self.assertGreaterEqual(s, t0 - 0.2 - 1e-6, (a, m, vis[k]))
            self.assertLessEqual(e, t1 + 0.4 + 1e-6, (a, m, vis[k]))

    def test_grix_flips_after_the_cut_to_him_alone(self):
        s, e, k, why = H.moment(self.beats, "grix")
        sign = self.beats[k]
        self.assertEqual(sign["role"], "sign")
        self.assertAlmostEqual(s, sign["start"] + H.sign_split(sign), places=3)

    def test_zip_bounces_as_his_reply_starts(self):
        s, e, k, why = H.moment(self.beats, "zip")
        self.assertEqual(self.beats[k]["role"], "reply")
        self.assertAlmostEqual(e - s, H.BOUNCE, places=3)

    def test_mags_thumps_where_her_fist_shows(self):
        s, e, k, why = H.moment(self.beats, "mags")
        self.assertEqual((self.beats[k]["role"], self.beats[k]["shot"]), ("reply", "two"))   # not her close-up story
        lines = [("grix", "Mags, the raid table?", "two", "toss", 2.0, "raid", None),
                 ("mags", "Cheaper by 18 percent, Grix!", "two", "reply", 2.4, "raid", None)]
        b = show(lines=lines)["timeline"]
        s, e, k, why = H.moment(b, "mags")
        w0 = next(w[0] for w in b[1]["words"] if w[2] == "18")
        self.assertEqual(why, "figure 18")
        self.assertAlmostEqual(s + H.THUMP_UP, w0 - H.LEAD, places=3)    # the fist lands on "18"
        only_close = [("mags", "Flask of Power is 18 percent cheaper tonight.", "single", "story", 4.0, "raid", None)]
        self.assertIsNone(H.moment(show(lines=only_close)["timeline"], "mags"))
        # no line of her own in a two-shot: as Grix hands her the floor
        toss = [("grix", "Over to the workbench. Mags?", "two", "toss", 2.4, "raid", None)] + only_close
        b = show(lines=toss)["timeline"]; b[0]["partner"] = "mags"
        s, e, k, why = H.moment(b, "mags")
        self.assertEqual((k, why), (0, "toss"))
        self.assertLessEqual(e, b[0]["start"] + b[0]["length"] + 0.4 + 1e-6)

    def test_no_moment_while_a_lead_story_shows_its_chart(self):
        # Zip's only line is a lead story; it cuts to the chart after min(2.6, 0.4 x length)
        lines = [("grix", "Breaking news first.", "single", "hook", 2.5, "alert", None),
                 ("zip", "Linen Cloth fell 41 percent in six hours on the Horde side today.", "single", "story", 6.0, "alert", None),
                 ("zip", "Linen Cloth chart.", "chart", "story", 4.0, "alert", None)]
        b = show(lines=lines)["timeline"]
        s, e, k, why = H.moment(b, "zip")
        self.assertLessEqual(e, b[1]["start"] + 2.4 - 0.1 + 1e-6)
        self.assertIsNone(H.moment(b, "mags"))
        self.assertIsNone(H.moment(b, "grix"))      # no sign-off: no flip


class Pick(unittest.TestCase):
    def test_one_habit_per_show_and_it_goes_round_by_date(self):
        seen = []
        for d in range(1, 9):
            c = H.pick(show(key="2026-12-%02d" % d))
            self.assertIn(c["anchor"], H.ORDER); self.assertEqual(c["habit"], H.HABIT[c["anchor"]])
            seen.append(c["anchor"])
        self.assertEqual(set(seen), set(H.ORDER))                  # everyone gets a turn
        self.assertTrue(all(a != b for a, b in zip(seen, seen[1:])))   # never the same habit two days running
        self.assertEqual(H.pick(show(key="2026-12-03")), H.pick(show(key="2026-12-03")))

    def test_a_short_show_takes_turns_between_grix_and_its_guest(self):
        lines = [("grix", "Linen Cloth is down 41 percent.", "single", "hook", 3.0, "alert", None),
                 ("grix", "Zip, what's moving?", "two", "toss", 2.2, "alert", None),
                 ("zip", "On it, Grix!", "two", "reply", 1.6, "alert", None),
                 ("zip", "Linen Cloth fell 41 percent in six hours.", "single", "story", 4.0, "alert", None),
                 ("grix", "That's the floor. GoldCandle is free on Google Play.", "quad", "sign", 4.0, "alert", None)]
        got = {H.pick(dict(show(key="2026-12-%02d" % d, lines=lines), anchors=["grix", "zip"]))["anchor"] for d in (20, 21)}
        self.assertEqual(got, {"grix", "zip"})

    def test_switch_off(self):
        os.environ["GOLDCANDLE_HABITS"] = "0"
        try: self.assertIsNone(H.pick(show()))
        finally: os.environ.pop("GOLDCANDLE_HABITS")

    def test_bounce_starts_and_ends_on_the_floor(self):
        self.assertEqual(H.bounce_curve(0), 0.0); self.assertEqual(H.bounce_curve(H.BOUNCE), 0.0)
        self.assertGreater(H.bounce_curve(.12), .95); self.assertGreater(H.bounce_curve(.40), .7)
        self.assertLess(H.bounce_curve(.27), .1)


class Perform(unittest.TestCase):
    """perform() swaps Grix's flip for open palms when the habit is someone else's."""
    def run_perform(self, key, tmp):
        import json
        show_dir = tmp / "show"; (show_dir / "anchors" / "grix").mkdir(parents=True, exist_ok=True)
        (show_dir / "timeline.json").write_text(json.dumps(show(key=key)))
        gm = types.SimpleNamespace(_plan=lambda *a, **k: [(1.0, "open", .8), (30.0, "flip", 1.25)])
        choice = H.perform(gm, show_dir / "anchors" / "grix", {})
        return choice, [g for _, g, _ in gm._plan()]

    def test_flip_only_on_grix_days(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d); seen = set()
            for day in range(1, 9):
                choice, gestures = self.run_perform("2026-12-%02d" % day, d)
                self.assertEqual("flip" in gestures, choice["anchor"] == "grix", (choice, gestures))
                seen.add(choice["anchor"])
            self.assertIn("grix", seen); self.assertGreater(len(seen), 1)
            gm = types.SimpleNamespace(_plan=lambda: [(30.0, "flip", 1.25)])
            self.assertIsNone(H.perform(gm, d / "lone" / "episode", {}))    # a lone episode keeps its flip
            self.assertEqual([g for _, g, _ in gm._plan()], ["flip"])


if __name__ == "__main__":
    unittest.main()
