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
        self.assertTrue(all(o["engine"] in ("kokoro", "qwen") for o in O.OPTIONS))
        self.assertEqual(O.word_error("à 12 pièces d'or", "A 12 pieces d'or."), 0)


if __name__ == "__main__":
    unittest.main()
