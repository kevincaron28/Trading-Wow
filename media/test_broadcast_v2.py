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
            # The chart's change bracket repeats the headline (Dec 21); nothing else bare may be drawn.
            self.assertEqual(sorted(set(x for x in figures if bare(x) and x not in labels)), [s["metric"]] if bare(s["metric"]) else [], (figures, lead, t))

    def test_headline_is_the_spoken_figure_on_every_frame(self):
        for s in (STORY, EP["scenes"][1], dict(STORY, metric="1,840"), dict(STORY, metric="+3g 20s")):
            card, geo = b.card_static(EP, s)
            for lead in (True, False): self.assert_only_published(card, geo, s, lead)

    def test_price_line_card_headline_is_the_spoken_figure(self):
        import market_chart as mc
        H = 500_000; prices = [39097] * 20 + [60000, 39000, 80000, 70000] + [77777] * 16
        rows = [[H - len(prices) + 1 + i, p - 5, p, 100 + i, 9, 3, p + 20] for i, p in enumerate(prices)]
        s = dict(label="TOP GAINER", title="Truesilver Transformer", metric="+99%", tone="up", before=39097, after=77777,
                 before_label="3g 90s 97c", after_label="7g 77s 77c", note="Estimated sales/day: 167", voice="x", before_key=None, after_key=None)
        self.assertTrue(mc.attach(s, "daily", rows, H * 3600))
        card, geo = b.card_static({}, s)
        self.assert_only_published(card, geo, s, False)

def sample_cards():
    """Every card of the CI sample episodes, plus a price-line card, an alert price-line card and an index line card."""
    import json, market_chart as mc, index_chart as ic
    here = pathlib.Path(__file__).parent / "ci" / "voice-samples"
    for f in sorted(here.glob("*.json")):
        ep = json.loads(f.read_text())
        for s in ep["scenes"]: yield ep, s
    H = 500_000; prices = [39097] * 20 + [60000, 39000, 80000, 70000] + [77777] * 16
    rows = [[H - len(prices) + 1 + i, p - 5, p, 100 + i, 9, 3, p + 20] for i, p in enumerate(prices)]
    s = dict(label="TOP GAINER", title="Truesilver Transformer", metric="+99%", tone="up", before=39097, after=77777, about="Devices",
             before_label="3g 90s 97c", after_label="7g 77s 77c", note="Estimated sales/day: 167", voice="x")
    assert mc.attach(s, "daily", rows, H * 3600); yield {"kind": "daily"}, s
    a = dict(s, label="PRICE WATCH", metric="+379%", before=52220, after=249999, before_label="5g 22s 20c", after_label="24g 99s 99c")
    assert mc.attach(a, "alert", [[H - 199 + i, 52000, 52220 if i < 199 else 249999, 30, 9, 3, 53000] for i in range(200)], H * 3600); yield {"kind": "alert"}, a
    end = 1797598800; h0, h1 = (end - 86400) // 3600, end // 3600
    series = [[h, round(27.6 - (h - h0) * .1, 2)] for h in range(h0, h1 + 1)]
    i = dict(label="MARKET INDEX", title="GoldCandle 100", metric="−9.3%", tone="down", before=series[0][1], after=series[-1][1],
             before_label=f"{series[0][1]:.2f} pts", after_label=f"{series[-1][1]:.2f} pts", note="100 most-traded items • Herbs −39%", voice="x")
    assert ic.attach(i, "daily", series, end - 86400, end); yield {"kind": "daily"}, i   # labelled as produce.py writes them
    old = dict(i, before_label=f"{series[0][1]:.2f}", after_label=f"{series[-1][1]:.2f}"); yield {"kind": "daily"}, old   # older plans

class PhoneTests(unittest.TestCase):
    """Roadmap item 34 (Dec 21): a card is read on a phone, about a third of its 1080 px size, at a glance."""
    def texts(self, ep, s):
        from PIL import ImageDraw
        seen = []; real = ImageDraw.ImageDraw.text
        def spy(d, xy, text, *a, **k):
            f = k.get("font") or (a[1] if len(a) > 1 else None)
            box = d.textbbox(xy, text, font=f, anchor=k.get("anchor"))
            seen.append((str(text), f.size, box)); return real(d, xy, text, *a, **k)
        with patch.object(ImageDraw.ImageDraw, "text", spy):
            card, geo = b.card_static(ep, s); b.draw_card_dynamic(card, geo, s, 6.0, False)
        return seen, card.size

    def test_no_card_text_is_too_small_to_read_on_a_phone(self):
        for ep, s in sample_cards():
            seen, (w, h) = self.texts(ep, s)
            for text, size, box in seen:
                if text.strip(): self.assertGreaterEqual(size, b.MIN_TEXT, (s["label"], text))

    def test_card_text_stays_on_the_card(self):
        for ep, s in sample_cards():
            seen, (w, h) = self.texts(ep, s)
            for text, size, (x0, y0, x1, y1) in seen:
                self.assertTrue(x0 >= 16 and x1 <= w - 16 and y0 >= 16 and y1 <= h - 6, (s["label"], text, (x0, y0, x1, y1)))

    def test_charts_draw_no_average_line_volume_bars_or_key(self):
        for ep, s in sample_cards():
            texts = [t for t, _, _ in self.texts(ep, s)[0]]
            for gone in ("HOW MANY FOR SALE", "Average price", "Price went up", "1 bar = 1 hour", "PERIOD RANGE"):
                self.assertFalse(any(gone in t for t in texts), (s["label"], gone))

    def test_chart_cards_say_what_the_number_covers(self):
        for ep, s in sample_cards():
            if not (s.get("price_line") or s.get("index_chart")): continue
            texts = [t for t, _, _ in self.texts(ep, s)[0]]
            kind = (s.get("price_line") or s.get("index_chart"))["kind"]
            self.assertIn(b.period_words(kind), texts)
            if s.get("index_chart"):   # an index is in points, not gold, said once
                self.assertIn(b.with_unit(s["after_label"], " pts"), texts)
                self.assertFalse(any("pts pts" in t for t in texts), texts)

    def test_every_lit_part_has_its_place_on_the_card(self):
        for ep, s in sample_cards():
            card, geo = b.card_static(ep, s)
            for part in ("title", "metric", "before", "after", "note") + tuple(f"row{i}" for i in range(len(s.get("rows") or []))):
                if part in ("before", "after") and "before" not in s: continue
                if part == "metric": continue
                self.assertIn(part, geo["boxes"], (s["label"], part))

    def test_small_print_wraps_or_drops_whole_parts_never_shrinks(self):
        from PIL import ImageDraw
        d = ImageDraw.Draw(Image.new("RGB", (10, 10)))
        long = "Sells at 1g 99s 48c • about 110 a day • deposit not included"
        lines = b.lines_for(d, long, 30, 736, "Medium", 2)
        self.assertEqual([t for t, _ in lines], ["Sells at 1g 99s 48c • about 110 a day", "deposit not included"])
        self.assertTrue(all(f.size >= b.MIN_TEXT for _, f in lines))
        one = b.lines_for(d, long, 30, 420, "Medium", 1)
        self.assertEqual([t for t, _ in one], ["Sells at 1g 99s 48c"])
        for mw in (520, 560, 600):   # a price never breaks across lines
            got = [t for t, _ in b.lines_for(d, "Best: Flask of Natural Aggression +4g 57s each", 30, mw, "Medium", 2)]
            self.assertTrue(any("+4g 57s" in t for t in got), got)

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
    def test_twenty_four_hours_is_never_cut_in_two(self):
        # Dec 27: "in the last twenty | four hours." put "four hours." alone on the screen.
        for said in ("1,448 listed now, after about 961 sold in the last twenty four hours.", "About 783 sold in the last twenty four hours; 515 listed now."):
            t = b.display_words(b.word_times(said, 0, 5))
            for groups in (b.chunks(t), [[x[:3] for x in g] for g in b.chunks_styled(t)]):
                lines = [" ".join(w for _, _, w in g) for g in groups]
                self.assertTrue(any("24 hours" in l for l in lines), lines)
                self.assertNotIn("four", " ".join(lines))
            self.assertAlmostEqual(t[-1][1], 5)   # the merged word keeps the time of both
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

class PriceStampTests(unittest.TestCase):
    """Kevin, Dec 23: every price card says when its prices are from ("Prices as of 7:00 AM ET")."""
    def test_price_cards_say_when_and_news_does_not(self):
        ep = dict(EP, snapshot=1798027200)   # Dec 23 2026, 12:00 UTC
        self.assertEqual(b.prices_as_of(ep, STORY), "Prices as of 7:00 AM ET")
        self.assertEqual(b.prices_as_of(dict(ep, kind="news"), STORY), "")
        self.assertEqual(b.prices_as_of(ep, {"title": "Patch notes", "note": "x"}), "")
        self.assertEqual(b.prices_as_of(EP if "snapshot" not in EP else dict(EP, snapshot=None), STORY), "")
        with patch.dict("os.environ", {"GOLDCANDLE_PRICE_STAMP": "off"}):
            self.assertEqual(b.prices_as_of(ep, STORY), "")

    def test_stamped_cards_keep_every_part_inside(self):
        ep = dict(EP, snapshot=1798027200)
        for size in (None, (520, b.CARD[3] - b.CARD[1])):
            plain, _ = b.card_static(dict(EP, snapshot=None), dict(STORY), size)
            card, geo = b.card_static(ep, dict(STORY), size)
            w, h = card.size
            for name, box in geo["boxes"].items():
                self.assertTrue(0 <= box[0] and box[2] <= w and box[3] <= h, (size, name, box))
            self.assertNotEqual(np.asarray(card).tobytes(), np.asarray(plain).tobytes())   # the stamp line is drawn


class RoundedPriceTests(unittest.TestCase):
    def test_a_rounded_price_still_lights_its_card(self):
        # script research idea 3 (Dec 23): "3 and a half gold" and "almost 9 gold" light the exact price on the card
        import broadcast_v2 as v
        w = lambda t: [(i * 0.4, i * 0.4 + 0.3, x) for i, x in enumerate(t.split())]
        self.assertEqual(v.spoken_figures(w("now 3 and a half gold.")), [(0.4, "money", 35000.0)])
        self.assertIn((0.4, "after"), v.card_cues(dict(title="EZ-Thro Shell", after_label="3g 50s 85c"), w("now 3 and a half gold.")))
        self.assertIn("after", [p for _, p in v.card_cues(dict(title="Black Lotus", after_label="8g 82s 5c"), w("Black Lotus fell to almost 9 gold."))])
        self.assertNotIn("after", [p for _, p in v.card_cues(dict(title="Black Lotus", after_label="8g 82s 5c"), w("Black Lotus fell to 7 gold."))])


if __name__ == "__main__": unittest.main()
