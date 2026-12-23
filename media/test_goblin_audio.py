"""The goblin sound kit (goblin_audio.py): bounded, the right length, repeatable, and never louder than the voice."""
import pathlib, sys, unittest
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import goblin_audio as ga


def rms(x): return float(np.sqrt(np.mean(np.square(x)) + 1e-12))


class GoblinAudio(unittest.TestCase):
    def test_every_effect_is_finite_bounded_and_short(self):
        for name, fn in ga.FXS.items():
            for seed in (0, 3):
                x = np.asarray(fn(seed))
                self.assertTrue(np.isfinite(x).all(), name); self.assertGreater(np.abs(x).max(), 0.05, name)
                self.assertLessEqual(np.abs(x).max(), 1.2, name); self.assertLess(len(x) / ga.SR, 4.0, name)

    def test_the_bed_changes_from_show_to_show(self):
        a, b = ga.bed(6.0, 0), ga.bed(6.0, 1); n = min(len(a), len(b))
        self.assertFalse(np.allclose(a[:n], b[:n]))

    def mixed(self, voice):
        return np.asarray(ga.mix(voice.copy(), [("turn", 0.0), ("down", 3.0), ("up", 5.0)], len(voice) / ga.SR, 7))

    def test_mix_keeps_length_and_never_clips(self):
        t = np.arange(8 * ga.SR) / ga.SR; voice = .5 * np.sin(2 * np.pi * 180 * t) * (np.sin(2 * np.pi * 1.5 * t) > 0)
        m = self.mixed(voice)
        self.assertLess(abs(len(m) - len(voice)), ga.SR * .1); self.assertLessEqual(np.abs(m).max(), 1.0)
        np.testing.assert_allclose(m, self.mixed(voice))

    def test_speech_stays_well_above_the_music(self):
        t = np.arange(8 * ga.SR) / ga.SR; voice = .5 * np.sin(2 * np.pi * 180 * t)
        bare = np.asarray(ga.mix(voice.copy(), [], 8.0, 7)); g = float(np.dot(bare[:len(voice)], voice[:len(bare)]) / np.dot(voice, voice))
        rest = bare[ga.SR:7 * ga.SR] - g * voice[ga.SR:7 * ga.SR]
        self.assertGreater(20 * np.log10(rms(g * voice) / rms(rest)), 10)

    def test_soft_set_is_the_default_and_counting_house_opens(self):
        self.assertEqual(ga.style(), "soft"); self.assertEqual(ga.intro_name(), "counting_house")
        self.assertEqual(ga.intro_name("no_such_intro"), "counting_house"); self.assertEqual(ga.style("classic"), "classic")

    def test_soft_sounds_keep_out_of_the_biting_band(self):
        """Kevin, Dec 22: the intro was aggressive. Every soft cue keeps most of its energy under 2 kHz and little over 3 kHz."""
        def share(x, lo, hi=24000):
            X = np.abs(np.fft.rfft(x)) ** 2; f = np.fft.rfftfreq(len(x), 1 / ga.SR); return float(X[(f > lo) & (f < hi)].sum() / X.sum())
        clips = {n: f(50, 0) for n, f in ga.OPENINGS.items()}
        clips.update(closing=ga.closing_soft(50, 0), alarm=ga.alarm_soft(0), turn=ga.turn_soft(0))
        for n, x in clips.items():
            self.assertLess(share(x, 3000), 0.05, n)
        self.assertLess(share(ga.opening_counting_house(50, 0), 2000, 5000), share(ga.opening(50, 0), 2000, 5000), "softer than Dec 19")

    def test_every_soft_effect_is_finite_bounded_and_short(self):
        for name, fn in ga.FXS_SOFT.items():
            x = np.asarray(fn(3)); self.assertTrue(np.isfinite(x).all(), name)
            self.assertGreater(np.abs(x).max(), 0.05, name); self.assertLessEqual(np.abs(x).max(), 1.2, name); self.assertLess(len(x) / ga.SR, 4.0, name)

    def test_the_opening_is_much_quieter_than_dec_19(self):
        """The title second (opening alone) at about half the Dec 19 level: measured after the -14 LUFS master step, the
        old opening played 3.6 LU over the voice and the counting house plays about 2.5 LU under it."""
        t = np.arange(9 * ga.SR) / ga.SR; voice = .5 * np.sin(2 * np.pi * 180 * t) * (t > 1.0) * (np.sin(2 * np.pi * 1.5 * t) > -.3)
        lvl = {s: rms(np.asarray(ga.mix(voice.copy(), [], 9.0, 0, sound=s))[: int(.9 * ga.SR)]) for s in ("soft", "classic")}
        self.assertLess(lvl["soft"], 0.65 * lvl["classic"])

    def test_desk_tags_are_short_and_mixed_in(self):
        """ROADMAP W8: one original sound per desk strap, under 1 s, quieter than the alarm."""
        self.assertEqual(set(ga.DESK_TAGS.values()), {"whistle", "zephorn", "till"})
        for name in ga.DESK_TAGS.values():
            x = np.asarray(ga.FXS[name](1)); self.assertLess(len(x) / ga.SR, 1.0, name); self.assertTrue(np.isfinite(x).all(), name)
            self.assertIs(ga.FXS[name], ga.FXS_SOFT[name]); self.assertLess(ga.TAG_GAIN[name], 0.9, name)
        t = np.arange(4 * ga.SR) / ga.SR; voice = .3 * np.sin(2 * np.pi * 180 * t) * (t > 2.5)
        plain = np.asarray(ga.mix(voice.copy(), [], 4.0, 0)); tagged = np.asarray(ga.mix(voice.copy(), [("zephorn", 1.5)], 4.0, 0))
        w = slice(int(1.5 * ga.SR), int(2.4 * ga.SR)); self.assertGreater(rms(tagged[w] - plain[w]), 0.001)

    def test_beats_get_their_desk_tag_once(self):
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "studio3d"))
        import show3d
        b = lambda strap, role="story", kind="gap", start=10.0, shot="single": dict(strap=strap, role=role, kind=kind, start=start, shot=shot, tone="gold", speaker="zip")
        names = lambda beat, prev: [n for n, _ in show3d.beat_sounds(beat, prev, None)]
        self.assertIn("zephorn", names(b("ACROSS THE COUNTER"), b(None, role="toss", kind="daily")))
        self.assertNotIn("zephorn", names(b("ACROSS THE COUNTER"), b("ACROSS THE COUNTER")))       # same strap: once
        self.assertNotIn("zephorn", names(b("ACROSS THE COUNTER", role="hook"), None))              # not on Grix's hook
        self.assertIn("till", names(b("DOCKSIDE FLIP", kind="daily"), b("TOP STORY", kind="daily")))
        sounds = show3d.beat_sounds(b("BREAKING", kind="alert"), b(None, role="toss", kind="daily"), None)
        self.assertLess(dict(sounds)["whistle"] + 0.62, dict(sounds)["alarm"] + 0.2)                 # whistle done before the alarm
        import os
        os.environ["GOLDCANDLE_DESK_TAGS"] = "off"
        try: self.assertNotIn("zephorn", names(b("ACROSS THE COUNTER"), None))
        finally: del os.environ["GOLDCANDLE_DESK_TAGS"]

    def test_opening_is_down_before_the_first_word(self):
        # Kevin, Dec 22: Grix's first words were lost under the opening.
        n = int(4 * ga.SR); g = ga.open_under(n, 1.12)
        self.assertAlmostEqual(float(g[0]), 1.0, places=3)                              # full over the title
        self.assertLessEqual(float(g[int((1.12 - ga.OPEN_CLEAR) * ga.SR)]), ga.OPEN_UNDER + 1e-3)   # down before the word
        self.assertTrue(np.all(np.diff(g) <= 1e-6))                                      # it only fades

    def test_title_whoosh_is_over_before_the_first_word(self):
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "studio3d"))
        import show3d
        start = 1.0 - show3d.TITLE_TURN; w = ga.turn_soft(0); end = start + len(w) / ga.SR
        loud = start + np.argmax(np.abs(w)) / ga.SR
        self.assertLess(loud, 1.0)                     # its peak lands on or before the cut
        self.assertLess(end, 1.0 + 0.2)                # gone by Grix's first word (0.1 to 0.2 s after the cut)

    def test_harbour_sounds_for_the_podcast(self):
        """ROADMAP W5: waves, gulls and a creaking dock for the podcast's cold open, and two padded ship's bells. Finite,
        bounded, repeatable; the bed fades in and out; the sign-off bell is lower and longer than the segment bell."""
        for name, x in dict(harbour=ga.harbour(8.0, 3), waves=ga.waves(5.0, 1), gull=ga.gull(2), creak=ga.creak(4),
                            bell=ga.ship_bell(0), low=ga.ship_bell(0, low=True)).items():
            x = np.asarray(x); self.assertTrue(np.isfinite(x).all(), name)
            self.assertGreater(np.abs(x).max(), 0.05, name); self.assertLessEqual(np.abs(x).max(), 1.0, name)
        h = ga.harbour(8.0, 3); self.assertEqual(len(h), 8 * ga.SR); np.testing.assert_array_equal(h, ga.harbour(8.0, 3))
        self.assertFalse(np.allclose(h, ga.harbour(8.0, 4)))
        self.assertLess(abs(h[0]), 1e-3); self.assertLess(abs(h[-1]), 1e-3)
        self.assertLess(len(ga.gull(2)) / ga.SR, 1.6); self.assertLess(len(ga.creak(4)) / ga.SR, 1.1)
        bell, low = ga.ship_bell(0), ga.ship_bell(0, low=True)
        self.assertLess(ga.SHIP_BELL_LOW, ga.SHIP_BELL); self.assertGreater(len(low), len(bell))
        def centroid(x):
            X = np.abs(np.fft.rfft(x)); f = np.fft.rfftfreq(len(x), 1 / ga.SR); return float((X * f).sum() / X.sum())
        self.assertLess(centroid(low), centroid(bell))
        share = lambda x: (lambda X, f: float(X[f > 3000].sum() / X.sum()))(np.abs(np.fft.rfft(x)) ** 2, np.fft.rfftfreq(len(x), 1 / ga.SR))
        self.assertLess(share(bell), 0.05); self.assertLess(share(h), 0.05)       # soft like the rest of the set

if __name__ == "__main__":
    unittest.main()
