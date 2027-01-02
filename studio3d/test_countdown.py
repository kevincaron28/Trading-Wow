"""The corner clock (studio3d/countdown.py, ROADMAP P30i): a date that stays true whenever the Short is watched, only on the days
and shows where it helps, right in winter and summer, and in its own place on screen. Run with python3 (no Blender, no voice)."""
import datetime as dt, json, os, pathlib, re, sys, tempfile, unittest
from unittest import mock

import numpy as np
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "media"))
import broadcast_v2 as v2, countdown as CD, french as FR, game_events as GE, show3d as S3, show_script as S  # noqa: E402
import test_show_card as TC  # noqa: E402

def said(*a, **k): return CD.corner(*a, **k)[0]


SRC = "https://worldofwarcraft.blizzard.com/news/1"
def et(*a): return dt.datetime(*a, tzinfo=CD.ET)
def event(start, end, **k): return dict(id="fete", name=dict(en="Test Fair", fr="Fête d'essai"), spans=[dict(start=start, end=end, source=SRC)], **k)


class Words(unittest.TestCase):
    def setUp(self):
        for k in ("GOLDCANDLE_COUNTDOWN", "GOLDCANDLE_EVENTS"): os.environ.pop(k, None)

    def test_the_reset_in_winter_and_summer(self):
        self.assertEqual(said("daily", et(2027, 1, 3, 17), events=[]), "US weekly reset: Tue, Jan 5, 10 AM ET")
        self.assertEqual(said("daily", et(2027, 7, 5, 17), events=[]), "US weekly reset: Tue, Jul 6, 11 AM ET")
        self.assertIn("11 AM", said("daily", et(2027, 3, 14, 17), events=[]))   # the clocks moved that morning
        self.assertIn("10 AM", said("daily", et(2026, 11, 1, 17), events=[]))
        self.assertEqual(said("daily", et(2027, 1, 4, 17), "fr", []), "Remise à zéro (É.-U.) : mar. 5 janv., 10 h HE")

    def test_only_when_it_helps(self):
        days = {d: bool(said("daily", et(2027, 1, d, 17), events=[])) for d in range(3, 10)}
        self.assertEqual([d for d, v in days.items() if v], [3, 4])                  # Sunday and Monday evening
        self.assertEqual(said("daily", et(2027, 1, 5, 6), events=[]), "")       # four hours before: over before most see it
        for kind in ("alert", "news", "weekly"): self.assertEqual(said(kind, et(2027, 1, 4, 17), events=[]), "")
        self.assertTrue(said("gap", et(2027, 1, 3, 15), events=[]))

    def test_events(self):
        e = [event("2027-02-01", "2027-02-13")]                                       # a Saturday
        self.assertEqual(said("daily", et(2027, 2, 11, 17), events=e), "Test Fair ends Sat, Feb 13")
        self.assertEqual(said("daily", et(2027, 2, 11, 17), "fr", e), "Fête d'essai : fin sam. 13 févr.")
        for day in (10, 13, 14): self.assertNotIn("Fair", said("daily", et(2027, 2, day, 17), events=e))
        self.assertTrue(said("weekly", et(2027, 2, 9, 10), events=e)); self.assertEqual(said("weekly", et(2027, 2, 2, 10), events=e), "")
        self.assertEqual(said("daily", et(2027, 1, 30, 17), events=[event("2027-02-01", "2027-02-01")]), "")   # not running yet
        # the nearer of the two; the same day, the reset, which has an hour
        self.assertIn("Mon, Feb 15", said("daily", et(2027, 2, 14, 17), events=[event("2027-02-01", "2027-02-15")]))
        self.assertIn("reset", said("daily", et(2027, 2, 14, 17), events=[event("2027-02-01", "2027-02-16")]))
        bad = event("2027-02-01", "2027-02-13"); bad["spans"][0]["source"] = "https://fansite.example/x"
        self.assertEqual(said("daily", et(2027, 2, 11, 17), events=[bad]), "")   # Blizzard's dates only
        with mock.patch.dict(os.environ, {"GOLDCANDLE_EVENTS": "off"}): self.assertEqual(said("daily", et(2027, 2, 11, 17), events=e), "")
        self.assertEqual(said("weekly", et(2027, 2, 9, 10), "fr", [dict(event("2027-02-01", "2027-02-13"), name=dict(en="Test Fair"))]), "")

    def test_nothing_that_goes_stale(self):
        """No hours or days left, no "today" or "tomorrow": a viewer next week reads the same true line."""
        for day in range(1, 29):
            for kind in S.DESK:
                for lang in ("en", "fr"):
                    self.assertIsNone(re.search(r"\b(left|today|tomorrow|tonight|hours?|days?|reste|demain|aujourd|ce soir|jours?)\b", said(kind, et(2026, 12, day, 17), lang), re.I))

    def test_plan_off_and_trouble(self):
        beats = [dict(role="hook", start=0, length=5), dict(role="story", start=5, length=20), dict(role="sign", start=25, length=3)]
        show = dict(host="daily"); at = lambda s: et(2027, 1, 4, 17)
        self.assertEqual(CD.plan(show, at, beats, 3.2), ([(3.2, 25)], "US weekly reset: Tue, Jan 5, 10 AM ET"))
        with mock.patch.dict(os.environ, {"GOLDCANDLE_COUNTDOWN": "off"}): self.assertIsNone(CD.plan(show, at, beats, 3.2))
        self.assertIsNone(CD.plan(show, lambda s: 1 / 0, beats, 3.2)); self.assertIsNone(CD.plan(dict(show, player_news=True), at, beats, 3.2))
        CD.draw(Image.new("RGB", (9, 9)), ([(0, 9)], None), 3)   # printed, never raised


    def test_it_steps_out_for_the_events_own_card(self):
        beats = [dict(role="story", start=0, length=10), dict(role="story", start=10, length=6, scene=dict(event="winter-veil")), dict(role="story", start=16, length=9), dict(role="sign", start=25, length=3)]
        self.assertEqual(CD.plan(dict(host="daily"), lambda s: et(2026, 12, 31, 17), beats, 3.2), ([(3.2, 10), (16, 25)], "Feast of Winter Veil ends Sat, Jan 2"))
        self.assertEqual(CD.plan(dict(host="daily"), lambda s: et(2027, 1, 4, 17), beats, 3.2)[0], [(3.2, 25)])   # the reset stays


class Place(unittest.TestCase):
    def test_it_keeps_to_its_row(self):
        longest = ["Feast of Winter Veil ends Wed, Dec 30", CD.reset_words(CD.next_reset(et(2026, 9, 28, 1)), "fr")]
        for kit in ("on", "off"):
            with mock.patch.dict(os.environ, {"GOLDCANDLE_GRAPHICS_KIT": kit}):
                for words in longest:
                    CD.tag.cache_clear(); im = Image.new("RGB", (v2.W, v2.H)); CD.draw(im, ([(0, 9)], words), 4); x0, y0, x1, y1 = im.getbbox()
                    self.assertGreaterEqual(x0, v2.SAFE_L); self.assertLessEqual(x1, v2.SAFE_R)
                    self.assertGreater(y0, S3.STRIP[1] + 4); self.assertLess(y1, v2.CAPTION_BANDS["upper"][0]); self.assertLess(y1, v2.CARD[1])
        CD.tag.cache_clear()

    @unittest.skipUnless(TC.HAS_FFMPEG, "ffmpeg")
    def test_in_the_real_show(self):
        """A composed daily on a Monday: on against off differ in the clock's own row only, after the date tag has gone."""
        with tempfile.TemporaryDirectory() as t, mock.patch.object(S3.e3, "loud_filter", lambda p: "anull"):
            t = pathlib.Path(t); meta = TC.plan("daily", t); st = t / "stills"; st.mkdir(); f = t / "show" / "timeline.json"
            meta = json.loads(f.read_text()); meta["show"]["snapshot"] = et(2027, 1, 4, 17).timestamp(); f.write_text(json.dumps(meta))
            for a in meta["anchors"]: Image.new("RGB", (270, 480), (60, 80, 60)).save(st / f"{a}.png")
            def gap(now):
                got = []
                for value in ("on", "off"):
                    out = t / f"{value}{now:.2f}.mp4"
                    with mock.patch.dict(os.environ, {"GOLDCANDLE_COUNTDOWN": value}): S3.compose(t / "show", out, stills=st, start=now, end=now + .07)
                    got.append(TC.frame_at(out, 0))
                return np.abs(got[0] - got[1]).max(axis=2)
            ys, xs = np.nonzero(gap(12.0) > 40)
            self.assertGreater(len(ys), 500); self.assertGreaterEqual(ys.min(), CD.TOP - 4); self.assertLessEqual(ys.max(), CD.TOP + CD.HIGH + 4); self.assertLessEqual(xs.max(), v2.SAFE_R + 4)
            for quiet in (1.0, meta["timeline"][-1]["start"] + 1): self.assertLess(gap(quiet).max(), 3)


if __name__ == "__main__":
    unittest.main()
