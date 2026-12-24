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


class SpokenSpelling(unittest.TestCase):
    def test_only_the_voice_reads_the_respelling(self):
        self.assertEqual(V.fr_say("Hausse de 81 pour cent cette semaine : Saphir bleu, en hausse."),
                         "Ôsse de 81 pour cent cette semaine : Saphire bleu, en ôsse.")
        self.assertEqual(V.fr_say("Les rehausses et les saphirs."), "Les rehausses et les saphirs.")   # whole words only


class QuebecRefs(unittest.TestCase):
    def test_lists_and_bands(self):
        import quebec_refs as Q
        bands = [b for _, b, _ in Q.SLOTS]
        self.assertTrue(all(a[1] <= b[0] for a, b in zip(bands, bands[1:])))   # no two goblins share a pitch band
        self.assertEqual({s for s, _, _ in Q.SLOTS}, {o["id"] for o in O.OPTIONS})
        for a in ("Français du Québec", "québécois", "Canadien", "Français canadien"): self.assertTrue(Q.is_quebec(a), a)
        for a in ("Français de France", "", None, "Belgique"): self.assertFalse(Q.is_quebec(a), a)
        self.assertEqual(Q.french_parts(["fr/train/0000.parquet", "de/validation/0000.parquet", "fr/validation/0001.parquet", "README.md"]),
                         ["fr/validation/0001.parquet", "fr/train/0000.parquet"])
        self.assertTrue(Q.is_male("male_masculine")); self.assertFalse(Q.is_male("female_feminine"))


if __name__ == "__main__":
    unittest.main()
