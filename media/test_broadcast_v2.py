import pathlib, re, shutil, subprocess as sp, tempfile, unittest
from unittest.mock import patch
import numpy as np
from PIL import Image
import broadcast_v2 as b

STORY = {"title": "Major Rejuvenation Potion", "label": "TOP GAINER", "metric": "+116%", "tone": "up", "voice": "Potion rose 116 percent to four gold.",
         "note": "Estimated sales/day: 185", "before": 19899, "after": 42998, "before_label": "1g 98s 99c", "after_label": "4g 29s 98c", "spark": [19899, 21000, None, 50000, 42998]}
EP = {"kind": "daily", "key": "2026-12-16", "type": "DAILY MARKET", "date": "DEC 16, 2026", "period": "24H • ENDS 13:00 UTC", "house": "US • PVP HORDE",
      "scenes": [STORY, dict(STORY, title="GoldCandle 100", label="MARKET INDEX", metric="−3.4%", tone="down", spark=None, before=1000, after=966, before_label="1000.00", after_label="966.00")],
      "ticker": [("BLACK LOTUS −12%", "down")]}

class MetricTests(unittest.TestCase):
    def drawn(self, card, geo, s, t, lead):
        """Every text with a digit that the animated card draws at scene time t."""
        from PIL import ImageDraw
        seen = []; real = ImageDraw.ImageDraw.text
        def spy(d, xy, text, *a, **k):
            seen.append(str(text)); return real(d, xy, text, *a, **k)
        with patch.object(ImageDraw.ImageDraw, "text", spy): b.draw_card_dynamic(card, geo, s, t, lead)
        return [x for x in seen if any(c.isdigit() for c in x)]

    def assert_only_published(self, card, geo, s, lead):
        # Dec 20 daily: the card counted up through +94% (voice: 99 percent) and -28% (voice: 29 percent)
        bare = lambda x: re.fullmatch(r"[+−-]?[\d,.]+%?", x)   # a count-up only ever drew plain numbers and percents
        for t in (0, 0.05, 0.2, 0.35, 0.45, 0.6, 0.7, 1.0, 3.0):
            figures = self.drawn(card, geo, s, t, lead)
            self.assertEqual(figures[0], s["metric"], (s["metric"], lead, t))   # the headline, drawn first
            labels = (s.get("before_label"), s.get("after_label"))
            self.assertEqual([x for x in figures if bare(x) and x not in labels], [s["metric"]] if bare(s["metric"]) else [], (figures, lead, t))

    def test_headline_is_the_spoken_figure_on_every_frame(self):
        for s in (STORY, EP["scenes"][1], dict(STORY, metric="1,840"), dict(STORY, metric="+3g 20s")):
            card, geo = b.card_static(EP, s)
            for lead in (True, False): self.assert_only_published(card, geo, s, lead)

    def test_candle_card_headline_is_the_spoken_figure(self):
        import market_chart as mc
        H = 500_000; prices = [39097] * 20 + [60000, 39000, 80000, 70000] + [77777] * 16
        rows = [[H - len(prices) + 1 + i, p - 5, p, 100 + i, 9, 3, p + 20] for i, p in enumerate(prices)]
        s = dict(label="TOP GAINER", title="Truesilver Transformer", metric="+99%", tone="up", before=39097, after=77777,
                 before_label="3g 90s 97c", after_label="7g 77s 77c", note="Estimated sales/day: 167", voice="x", before_key=None, after_key=None)
        self.assertTrue(mc.attach(s, "daily", rows, H * 3600))
        card, geo = b.card_static({}, s)
        self.assert_only_published(card, geo, s, False)

class RangeTests(unittest.TestCase):
    def test_range_in_gold_and_silver_contains_the_prices_shown(self):
        # Dec 18 raid prep: the shopping card's 19g 75s market price sat under a "20.40g - 38.74g" range
        lo, hi = b.range_bounds([387401, 365073, 204047], 197484)
        self.assertEqual((b.range_gold(lo, False), b.range_gold(hi, True)), ("19g 74s", "38g 75s"))
        self.assertEqual(b.range_gold(19089, False), "1g 90s")   # never above a 1g 90s 89c start
        self.assertEqual(b.range_gold(45089, True), "4g 51s")
        self.assertEqual(b.range_gold(2_684_000, True), "269g")
        self.assertEqual(b.range_gold(4_480, False), "44s")
        self.assertEqual(b.range_bounds([100, None, 300], None), (100, 300))

class CaptionTests(unittest.TestCase):
    def test_word_times_cover_speech_in_order(self):
        t = b.word_times("Black Lotus dropped 35 percent, to 71 gold.", 0.2, 3.2)
        self.assertAlmostEqual(t[0][0], 0.2); self.assertAlmostEqual(t[-1][1], 3.2)
        self.assertTrue(all(a < c for (a, _, _), (c, _, _) in zip(t, t[1:])))
    def test_display_and_chunks(self):
        t = b.display_words(b.word_times("The GoldCandle one hundred index rose 3.4 percent.", 0, 3))
        self.assertEqual([w for _, _, w in t], ["The", "GoldCandle", "100", "index", "rose", "3.4%."])
        groups = b.chunks(t)
        self.assertTrue(all(len(g) <= 4 for g in groups))
        self.assertEqual(" ".join(w for g in groups for _, _, w in g), "The GoldCandle 100 index rose 3.4%.")
    def test_caption_stays_in_safe_zone(self):
        im = Image.new("RGB", (b.W, b.H))
        g = b.chunks(b.display_words(b.word_times("Greater Fire Protection Potion jumped", 0, 2)))[0]
        b.caption(im, g, 0.1, False)
        box = im.getbbox()
        self.assertGreaterEqual(box[0], b.SAFE_L - 8); self.assertLessEqual(box[2], b.SAFE_R + 8)
        self.assertLess(box[3], b.TICKER[1])

class FrameTests(unittest.TestCase):
    def test_cards_for_every_kind_and_safe_zone(self):
        for kind in ("daily", "weekly", "alert", "raid"):
            ep = dict(EP, kind=kind); bg = b.background(); b.header(bg, ep)
            for s in ep["scenes"]:
                card, geo = b.card_static(ep, s)
                for t in (0, 0.3, 1.0, 3.0):
                    im = b.draw_card_dynamic(card, geo, s, t, lead=True)
                    self.assertEqual(im.size, (b.CARD[2] - b.CARD[0], b.CARD[3] - b.CARD[1]))
        self.assertLessEqual(b.CARD[2], b.SAFE_R); self.assertLess(b.CARD[3], b.CAPTION_Y)
    def test_first_frame_shows_the_payoff(self):
        card, geo = b.card_static(EP, STORY)
        first = b.draw_card_dynamic(card, geo, STORY, 0, lead=True)
        empty = b.draw_card_dynamic(card, geo, dict(STORY, metric=""), 0, lead=True)
        self.assertNotEqual(first.tobytes(), empty.tobytes())
    def test_ticker_scrolls(self):
        self.assertNotEqual(b.ticker_strip(EP["ticker"], 0).tobytes(), b.ticker_strip(EP["ticker"], 1).tobytes())

class AudioTests(unittest.TestCase):
    def test_music_and_sfx_are_bounded(self):
        m = b.synth_music(3.0, 7)
        self.assertEqual(len(m), 3 * b.SR); self.assertTrue(np.isfinite(m).all()); self.assertLess(np.abs(m).max(), 1.5)
        self.assertLess(np.abs(b.whoosh()).max(), 1); self.assertLess(np.abs(b.hit()).max(), 1)

@unittest.skipUnless(shutil.which("ffmpeg") and "flite" in sp.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout if shutil.which("ffmpeg") else False, "FFmpeg with Flite not installed")
class RenderTests(unittest.TestCase):
    def test_full_render_is_valid_short(self):
        import render
        with tempfile.TemporaryDirectory() as td, patch.dict("os.environ", {"GOLDCANDLE_TEMPLATE": "broadcast-v2"}):
            os_env = {}
            out = pathlib.Path(td) / "ep.mp4"
            info = render.render(EP, out)
            self.assertEqual(info["template"], "broadcast-v2"); self.assertFalse(info["synthetic_presenter"])
            self.assertTrue(out.with_suffix(".srt").read_text().startswith("1\n00:00:00"))
            loud = sp.run(["ffmpeg", "-hide_banner", "-i", str(out), "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
            integrated = float(loud.rsplit("I:", 1)[1].split("LUFS")[0])
            self.assertAlmostEqual(integrated, -14, delta=2)

if __name__ == "__main__": unittest.main()
