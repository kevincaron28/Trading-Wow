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


if __name__ == "__main__":
    unittest.main()
