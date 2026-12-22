"""Audio side of the lively delivery (ROADMAP item 19): media/voices.perform() with a stand-in voice.

The neural voices are not installed in CI, so a stand-in writes tone bursts for words; the anchor effects (ffmpeg) run
for real. Checked: the pause before the figure is really there and reported where it is, the goblin sound sits before
the words, timings match the audio, and a missing engine or a failing sound never loses the line."""
import pathlib, shutil, subprocess as sp, sys, tempfile, unittest
from unittest import mock

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import voices  # noqa: E402

SR = 24000


def _burst_wav(path, pieces):
    """pieces: list of (seconds, loud) -> a mono 24 kHz wav, a 180 Hz tone where loud."""
    x = []
    for sec, loud in pieces:
        t = np.arange(int(sec * SR)) / SR
        x.append((0.5 * np.sin(2 * np.pi * 180 * t)).astype(np.float32) if loud else np.zeros(len(t), np.float32))
    import wave
    pcm = (np.concatenate(x) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


def _len(wav):
    return float(sp.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(wav)]))


@unittest.skipIf(shutil.which("ffmpeg") is None, "needs ffmpeg")
class LivelyVoice(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(); self.tmp = pathlib.Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.said = said = []

        def fake(text, dry, anchor, speed):
            said.append((text, speed))
            if len(text.split()) <= 2:       # a goblin sound: one short burst
                _burst_wav(dry, [(0.1, False), (0.25, True), (0.1, False)])
            else:                            # a line: words, a short natural gap where the dash is, more words
                _burst_wav(dry, [(0.15, False), (1.0, True), (0.08, False), (0.9, True), (0.2, False)])
            return "kokoro"
        p = mock.patch.object(voices, "_dry", fake); p.start(); self.addCleanup(p.stop)

    def test_pause_before_the_figure(self):
        text = "It jumped 84 percent, to 3 gold."
        info = voices.perform(text, self.tmp / "a.wav", "grix", {"pause_at": 2})
        assert info and info["pause_at"] == 2 and info["said"] == text
        p0, p1 = info["pause"]
        assert p1 - p0 >= voices.PAUSE - 0.02
        assert "jumped —" in self.said[0][0]                       # the voice is asked to breathe there
        x = voices._read(self.tmp / "a.wav")
        mid = x[int((p0 + 0.03) * voices.OUT_SR): int((p1 - 0.03) * voices.OUT_SR)]
        assert np.abs(mid).max() < 0.02                            # the reported pause is silent
        w0, w1 = info["words"]; a, e = voices.span(x)
        assert abs(w0 - a) < 0.03 and abs(w1 - e) < 0.03           # reported words = audible speech

    def test_quiet_breath_becomes_true_silence(self):
        """A natural gap already longer than PAUSE is kept as it is, but its quiet breath becomes digital silence, so
        Rhubarb reads a pause and closes the mouth."""
        def fake(text, dry, anchor, speed):
            _burst_wav(dry, [(0.15, False), (0.7, True), (0.6, False), (1.2, True), (0.2, False)])
            import wave
            with wave.open(str(dry), "rb") as w: pcm = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32)
            t = np.arange(len(pcm)); breath = (0.012 * 32767 * np.sin(2 * np.pi * 900 * t / SR)).astype(np.float32)
            lo, hi = int(0.85 * SR), int(1.45 * SR); pcm[lo:hi] += breath[lo:hi]
            with wave.open(str(dry), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.astype("<i2").tobytes())
            return "kokoro"
        with mock.patch.object(voices, "_dry", fake):
            info = voices.perform("It jumped 84 percent, to 3 gold.", self.tmp / "g.wav", "grix", {"pause_at": 2})
        p0, p1 = info["pause"]; assert p1 - p0 >= voices.PAUSE - 0.02
        x = voices._read(self.tmp / "g.wav")
        inner = x[int((p0 + voices.EDGE + 0.01) * voices.OUT_SR): int((p1 - voices.EDGE - 0.01) * voices.OUT_SR)]
        assert len(inner) and np.abs(inner).max() == 0.0

    def test_sound_opens_the_line(self):
        text = "Here's the play. Sellers, list now."
        info = voices.perform(text, self.tmp / "b.wav", "zip", {"sound": "Ooh!"})
        assert info["said"] == "Ooh! " + text
        s0, s1 = info["sound"]; w0, _ = info["words"]
        assert s0 < s1 < w0 and w0 - s1 >= voices.SOUND_GAP - 0.03
        x = voices._read(self.tmp / "b.wav"); a, _ = voices.span(x)
        assert abs(a - s0) < 0.05                                  # the clip's speech starts with the sound

    def test_mood_changes_speed_not_words(self):
        voices.perform("Up 84 percent in a day.", self.tmp / "c.wav", "grix", {"mood": "up"})
        voices.perform("Down 46 percent in a day.", self.tmp / "d.wav", "mags", {"mood": "down"})
        assert [s for _, s in self.said] == [voices.MOODS["up"]["speed"], voices.MOODS["down"]["speed"]]
        up = voices.effect_chain("grix", 24000, "up")[0]; plain = voices.effect_chain("grix", 24000)[0]
        assert voices.MOODS["up"]["fx"] in up and voices.MOODS["up"]["fx"] not in plain
        assert up.index(voices.MOODS["up"]["fx"]) < up.index("alimiter")   # the limiter still holds the peaks

    def test_no_engine_returns_none(self):
        with mock.patch.object(voices, "_dry", lambda *a: None):
            assert voices.perform("It jumped 84 percent.", self.tmp / "e.wav", "grix", {"pause_at": 2}) is None
        assert not (self.tmp / "e.wav").exists()

    def test_failing_sound_keeps_the_line(self):
        real = voices._dry

        def flaky(text, dry, anchor, speed):
            if len(text.split()) <= 2: raise sp.SubprocessError("boom")
            return real(text, dry, anchor, speed)
        with mock.patch.object(voices, "_dry", flaky):
            info = voices.perform("Here's the play. List now.", self.tmp / "f.wav", "grix", {"sound": "Heh."})
        assert info and info["sound"] is None and info["said"] == "Here's the play. List now."
        assert _len(self.tmp / "f.wav") > 1.5


if __name__ == "__main__":
    unittest.main()
