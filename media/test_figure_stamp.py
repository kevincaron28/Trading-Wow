"""The figure lands (media/figure_stamp.py, ROADMAP V5). Run: python -m unittest discover -s media -p test_figure_stamp.py

The digits drawn are the published figure on every frame (ROADMAP item 33): the stamp only scales, lights and throws
coins. The punch is timed to the word that says the figure, on the hook strap (studio3d/show3d.py) and on the chart card
(broadcast_v2.draw_card_dynamic)."""
import os, pathlib, re, sys, unittest
from unittest.mock import patch

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "studio3d")]
import numpy as np  # noqa: E402
from PIL import ImageDraw  # noqa: E402
import broadcast_v2 as v2, figure_stamp as FS, goblin_audio as GA  # noqa: E402
import show3d as S3  # noqa: E402

SCENE = {"label": "TOP GAINER", "title": "EZ-Thro Shell", "metric": "+84%", "tone": "up", "before": 19089, "after": 35085,
         "before_label": "1g 90s 89c", "after_label": "3g 50s 85c", "note": "Estimated sales/day: 149",
         "voice": "Biggest gainer in 24 hours: EZ-Thro Shell. It jumped 84 percent, to 3 gold, 51 silver.",
         "spark": [19089] * 12 + [45089] * 6 + [39822, 36752, 35918, 35085]}
EP = {"kind": "daily", "key": "2026-12-18", "type": "DAILY MARKET", "date": "DEC 18, 2026", "period": "24H • ENDS 13:00 UTC",
      "house": "US • PVP HORDE", "scenes": [SCENE]}
WORDS = v2.word_times(SCENE["voice"], 0.0, 4.2)
SAID = next(a for a, _, w in WORDS if w.startswith("84"))
HOOK = dict(role="hook", kind="daily", speaker="grix", shot="single", scene=SCENE, words=[list(w) for w in WORDS], start=0.0, length=4.6, tone="up")
FRAMES = [i / 30 for i in range(0, 150)]


class switch:
    def __init__(self, value): self.value = value
    def __enter__(self):
        self.old = os.environ.get("GOLDCANDLE_FIGURE_STAMP"); os.environ["GOLDCANDLE_FIGURE_STAMP"] = self.value
    def __exit__(self, *a):
        if self.old is None: os.environ.pop("GOLDCANDLE_FIGURE_STAMP", None)
        else: os.environ["GOLDCANDLE_FIGURE_STAMP"] = self.old


def texts(fn):
    """(result, every text the call draws, in order)."""
    seen = []; real = ImageDraw.ImageDraw.text
    def spy(d, xy, text, *a, **k):
        seen.append(str(text)); return real(d, xy, text, *a, **k)
    with patch.object(ImageDraw.ImageDraw, "text", spy): out = fn()
    return out, seen


def stamps(fn):
    """(result, [(text, st, scale)] for every figure_stamp.draw call)."""
    calls = []; real = FS.draw
    def spy(im, xy, text, font, fill, st=None, *a, **k):
        s = real(im, xy, text, font, fill, st, *a, **k); calls.append((text, st, s)); return s
    with patch.object(FS, "draw", spy): out = fn()
    return out, calls


NUMBER = re.compile(r"[+−-]?[\d,.]+(?:%|g|s|c)?")


class CurveTests(unittest.TestCase):
    def test_punch_peaks_on_the_word_and_settles(self):
        self.assertEqual(FS.scale(None), 1.0); self.assertEqual(FS.scale(-0.5), 1.0); self.assertEqual(FS.scale(FS.SETTLE), 1.0)
        self.assertAlmostEqual(FS.scale(0.0), FS.PEAK)
        self.assertLess(min(FS.scale(i / 300) for i in range(300)), 1.0)            # a small overshoot under full size
        self.assertGreater(min(FS.scale(i / 300) for i in range(300)), 0.95)
        self.assertLess(FS.scale(FS.DOWN), 1.0)
        for i in range(-60, 200):   # no jumps bigger than a frame's worth of a quick punch
            a, b = FS.scale(i / 300), FS.scale((i + 1) / 300)
            self.assertLess(abs(a - b), 0.05, i)

    def test_switch(self):
        with switch("on"): self.assertTrue(FS.on())
        with switch("off"): self.assertFalse(FS.on()); self.assertFalse(FS.active(0.0))
        os.environ.pop("GOLDCANDLE_FIGURE_STAMP", None); self.assertTrue(FS.on())


class StrapTests(unittest.TestCase):
    def test_the_stamp_is_timed_to_the_spoken_figure(self):
        self.assertEqual(S3.figure_stamps([HOOK]), [SAID])
        self.assertEqual(SAID, next(t for t, p in v2.card_cues(SCENE, WORDS) if p == "metric"))
        # a beat that never says the figure has no stamp, and a second single on the same strap has none either
        quiet = dict(HOOK, words=[list(w) for w in v2.word_times("Biggest gainer today.", 0, 1.2)])
        self.assertEqual(S3.figure_stamps([quiet]), [None])
        again = dict(HOOK, role="story", start=4.6)
        self.assertEqual(S3.figure_stamps([dict(HOOK, role="story"), again]), [SAID, None])
        self.assertEqual(S3.figure_stamps([dict(HOOK, shot="two")]), [None])

    def test_digits_are_the_published_figure_on_every_frame(self):
        with switch("on"):
            peaks = []
            for t in FRAMES + [4.6, 4.9, 5.2]:   # through the fold to the slim bar
                (_, calls), drawn = texts(lambda: stamps(lambda: S3.strap(HOOK, t, False, t - SAID)))
                figures = [x for x in drawn if NUMBER.fullmatch(x)]
                self.assertEqual(figures, [SCENE["metric"]], t)                  # only the published figure, exactly
                self.assertEqual([c[0] for c in calls], [SCENE["metric"]], t)
                self.assertAlmostEqual(calls[0][1], t - SAID, 6)
                peaks.append((calls[0][2], t))
            big = [t for s, t in peaks if s > 1.15]
            self.assertTrue(big, "no punch")
            self.assertTrue(all(SAID - FS.PRE - 1e-6 <= t <= SAID + 0.12 for t in big), (SAID, big))
            self.assertEqual(max(peaks)[1], min(FRAMES, key=lambda f: abs(f - SAID)))   # biggest on the frame of the word

    def test_off_is_todays_strap(self):
        with switch("off"):
            a = S3.strap(HOOK, SAID, False, 0.0); b = S3.strap(HOOK, SAID, False)
        self.assertEqual(a.tobytes(), b.tobytes())
        with switch("on"): c = S3.strap(HOOK, SAID, False, 0.0)
        self.assertNotEqual(a.tobytes(), c.tobytes())
        with switch("on"): d = S3.strap(HOOK, SAID + 1, False, 1.0)   # settled: back to the plain look
        with switch("off"): e = S3.strap(HOOK, SAID + 1, False, 1.0)
        self.assertEqual(e.tobytes(), d.tobytes())

    def test_coins_stay_inside_the_strap_and_off_the_digits(self):
        with switch("on"):
            for st in [i / 30 for i in range(0, 20)]:
                im = S3.strap(HOOK, SAID + st, False, st)
                ys = np.nonzero(np.asarray(im.getchannel("A"))[:60].max(axis=1) > 0)[0]
                self.assertTrue(len(ys) == 0 or ys.min() >= 0)   # nothing reaches up out of the strap toward the mouth
                d = ImageDraw.Draw(im); f = v2.fit(d, SCENE["metric"], 80, v2.SAFE_R - v2.SAFE_L - 60)
                x0, y0, x1, y1 = d.textbbox((v2.SAFE_L + 28, 80), SCENE["metric"], font=f)
                for x, y, r, _, _ in FS.sparks(SCENE["metric"], st, (x0, (y0 + y1) / 2 - (y1 - y0) * FS.PEAK / 2,
                                                                  x0 + (x1 - x0) * FS.PEAK, (y0 + y1) / 2 + (y1 - y0) * FS.PEAK / 2), f.size):
                    self.assertGreaterEqual(y - r, 0, st)
                    inside = x0 + r < x < x0 + (x1 - x0) * FS.PEAK - r and y0 + r < y < y1 - r
                    self.assertFalse(inside, (st, x, y))


class CardTests(unittest.TestCase):
    def setUp(self):
        self.card, self.geo = v2.card_static(EP, SCENE); self.cues = v2.card_cues(SCENE, WORDS)

    def test_digits_are_the_published_figure_on_every_frame(self):
        with switch("on"):
            peaks = []
            for t in FRAMES:
                (_, calls), drawn = texts(lambda: stamps(lambda: v2.draw_card_dynamic(self.card, self.geo, SCENE, t, False, self.cues)))
                figures = [x for x in drawn if any(c.isdigit() for c in x)]
                self.assertEqual(figures[0], SCENE["metric"], t)                  # the headline is the published figure
                for x in figures:
                    if re.fullmatch(r"[+−-]?[\d,.]+%?", x): self.assertEqual(x, SCENE["metric"], t)   # nothing counts up
                self.assertEqual(len(calls), 1); self.assertEqual(calls[0][0], SCENE["metric"])
                self.assertAlmostEqual(calls[0][1], t - SAID, 6)                  # timed to the spoken figure
                peaks.append((calls[0][2], t))
            big = [t for s, t in peaks if s > 1.1]
            self.assertTrue(big and all(SAID - FS.PRE - 1e-6 <= t <= SAID + 0.12 for t in big), (SAID, big))

    def test_unspoken_figure_stamps_when_the_card_lands(self):
        with switch("on"):
            _, calls = stamps(lambda: v2.draw_card_dynamic(self.card, self.geo, SCENE, 0.7, False, []))
        self.assertAlmostEqual(calls[0][1], 0.0, 6)

    def test_off_is_todays_card(self):
        with switch("off"):
            _, calls = stamps(lambda: v2.draw_card_dynamic(self.card, self.geo, SCENE, SAID, False, self.cues))
        self.assertEqual(calls, [])
        _, calls = stamps(lambda: v2.draw_card_dynamic(self.card, self.geo, SCENE, SAID, True, self.cues))
        self.assertEqual(calls, [])   # the lead card (2D template's first frame) keeps its own pop


class DingTests(unittest.TestCase):
    def test_ding_on_the_figure_unless_another_coin_is_there(self):
        with switch("on"):
            self.assertEqual(S3.figure_dings([HOOK], []), [("ding", SAID)])
            self.assertEqual(S3.figure_dings([HOOK], [("up", SAID + 0.1)]), [])
            self.assertEqual(S3.figure_dings([HOOK], [("turn", SAID + 0.1)]), [("ding", SAID)])
        with switch("off"): self.assertEqual(S3.figure_dings([HOOK], []), [])

    def test_ding_sits_well_under_the_voice(self):
        n = GA.SR * 3; t = np.arange(n) / GA.SR
        voice = (0.5 * np.sin(2 * np.pi * 180 * t) * (np.sin(2 * np.pi * 3 * t) > -0.2)).astype(np.float32)
        base = GA.mix(voice, [], 3.0, 7); with_ding = GA.mix(voice, [("ding", 1.0)], 3.0, 7)
        diff = with_ding - base
        self.assertGreater(np.abs(diff).max(), 0)
        ratio = np.abs(diff).max() / np.abs(base).max()
        self.assertLess(20 * np.log10(ratio), -12)   # the coin peaks at least 12 dB under the mix's voice peak
        for style in ("soft", "classic"):
            fx = (GA.FXS_SOFT if style == "soft" else GA.FXS)["ding"](3)
            self.assertLess(len(fx) / GA.SR, 0.5)


if __name__ == "__main__":
    unittest.main()
