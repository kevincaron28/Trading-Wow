"""The French host's own voice (media/voices.py, Kevin Dec 23: "change the voices and names"): a picked French clip makes
Qwen speak his French lines; without one, or with GOLDCANDLE_FRENCH_VOICE=kokoro, the Kokoro French blend; the option line
and the clone's reference words are the same."""
import os, pathlib, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import voices as V, voice_options_fr as O  # noqa: E402


class FrenchVoice(unittest.TestCase):
    def test_reference_words_match_the_options_line(self):
        self.assertEqual(O.LINE, V.FR_REF_LINE)

    def test_picked_clip_decides(self):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            with mock.patch.object(V, "VOICE_DIR", d), mock.patch.dict(os.environ, {"GOLDCANDLE_FRENCH_VOICE": ""}):
                self.assertFalse(V.french_qwen("grix"))            # no French clip yet: Kokoro's French blend
                (d / "fr").mkdir(); (d / "fr" / "grix.mp3").write_bytes(b"x")
                self.assertTrue(V.french_qwen("grix"))             # Kevin's pick saved: his French voice
                self.assertFalse(V.french_qwen("mags"))            # only the anchor whose clip it is
                with mock.patch.dict(os.environ, {"GOLDCANDLE_FRENCH_VOICE": "kokoro"}):
                    self.assertFalse(V.french_qwen("grix"))        # forced back to Kokoro
            with mock.patch.object(V, "VOICE_DIR", d), mock.patch.dict(os.environ, {"GOLDCANDLE_FRENCH_VOICE": "qwen"}):
                self.assertTrue(V.french_qwen("mags"))             # the older English-clone try, on request only

    def test_option_ids_and_files(self):
        ids = [o["id"] for o in O.OPTIONS]; self.assertEqual(ids, sorted(set(ids)))
        self.assertTrue(all(o["engine"] in ("kokoro", "qwen", "clone") for o in O.OPTIONS))
        self.assertEqual(O.word_error("à 12 pièces d'or", "A 12 pieces d'or."), 0)


class QuebecRefs(unittest.TestCase):
    def test_lists_and_bands(self):
        import quebec_refs as Q
        self.assertEqual(Q.rows_of("audio_file|text\nwavs/a.wav|Bonjour\n"), [("wavs/a.wav", "Bonjour")])
        self.assertEqual(Q.rows_of("path\tsentence\nb.mp3\tSalut, toi\n"), [("b.mp3", "Salut, toi")])
        self.assertEqual(Q.find_list(["README.md", "data/metadata.csv", "wavs/a.wav"]), ["data/metadata.csv"])
        bands = [b for _, b, _ in Q.SLOTS]
        self.assertTrue(all(a[1] <= b[0] for a, b in zip(bands, bands[1:])))   # no two goblins share a pitch band
        self.assertEqual({s for s, _, _ in Q.SLOTS}, {o["id"] for o in O.OPTIONS})


if __name__ == "__main__":
    unittest.main()
