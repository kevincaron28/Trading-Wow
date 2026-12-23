"""Tests for media/fresh_check.py: shows post on time with "Prices as of" and moved-price notes; only bad price data holds."""
import datetime as dt, json, pathlib, sys, tempfile, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import fresh_check as F

NOW = dt.datetime(2026, 12, 22, 23, 0, tzinfo=dt.timezone.utc)
G = 10000


def beat(action, label="TOP GAINER", item=42, before=3 * G, after=6 * G, **extra):
    sc = dict(label=label, title="Masterwork Target Dummy", item=item, before=before, after=after, **extra)
    return dict(role="verdict", verdict=action, speaker="grix", scene=sc)


def show(*beats):
    return {"timeline": [dict(role="story", scene={})] + list(beats)}


def latest(price, item=42, age_h=0.5):
    return {"t": NOW.timestamp() - age_h * 3600, "items": {str(item): [0, price, 10, 0, 0, price, 100]}}


def moved(*a):
    """True when the check found a call whose price moved (it never holds for that: Kevin, Dec 23)."""
    held, _, m = F.check(*a)
    assert not held
    return bool(m)


class FreshCheckTests(unittest.TestCase):
    def test_a_riser_that_fell_back_posts_with_a_price_note(self):
        held, lines, m = F.check(show(beat("sell")), latest(4 * G), NOW)   # 3g -> 6g aired, 4g now: two thirds gone
        self.assertFalse(held); self.assertIn("aired at 6g 00s, now 4g 00s", lines[0])
        self.assertEqual(m, [("Masterwork Target Dummy", "sell", 6 * G, 4 * G)])

    def test_a_riser_that_held_its_gain_has_no_note(self):
        self.assertFalse(moved(show(beat("sell")), latest(5.5 * G), NOW))
        self.assertFalse(moved(show(beat("sell")), latest(7 * G), NOW))    # still rising: selling still fits

    def test_small_moves_get_no_note(self):
        # half the move back but only 8% from the aired price: a quiet item, not a broken call
        self.assertFalse(moved(show(beat("sell", before=100 * G, after=110 * G)), latest(101 * G), NOW))

    def test_a_faller_that_bounced_gets_a_note_on_its_buy_call(self):
        b = beat("buy", label="TOP FALLER", before=10 * G, after=5 * G)
        self.assertTrue(moved(show(b), latest(8 * G), NOW))
        self.assertFalse(moved(show(b), latest(5.2 * G), NOW))

    def test_alert_calls_use_the_seven_day_average(self):
        b = beat("sell", label="PRICE WATCH", before=5 * G, after=25 * G)   # 7-day average -> alert price
        self.assertTrue(moved(show(b), latest(12 * G), NOW))
        self.assertFalse(moved(show(b), latest(22 * G), NOW))

    def test_raid_item_with_no_before_price(self):
        sc = dict(label="SHOPPING LIST", title="Flask of Supreme Power", icon_item=13512, price=19 * G)
        b = dict(role="verdict", verdict="buy", scene=sc)
        self.assertTrue(moved(show(b), latest(23 * G, item=13512), NOW))    # 21% dearer than "buy now"
        self.assertFalse(moved(show(b), latest(20 * G, item=13512), NOW))

    def test_wait_skip_craft_and_faction_gap_are_not_checked(self):
        for b in (beat("wait"), beat("skip"), beat("craft"), beat("buy", label="CHEAPER ON ALLIANCE", before=9 * G, after=5 * G)):
            self.assertEqual(F.calls(show(b)), [])

    def test_only_bad_price_data_holds(self):
        self.assertTrue(F.check(show(beat("sell")), None, NOW)[0])                          # unreadable
        self.assertTrue(F.check(show(beat("sell")), latest(1 * G, age_h=7), NOW)[0])        # over 6 hours old
        self.assertFalse(F.check(show(beat("sell")), latest(1 * G, age_h=5), NOW)[0])       # 5 hours: posts, with a note
        self.assertFalse(F.check(show(beat("wait")), None, NOW)[0])                         # nothing to check: never waits

    def test_an_item_missing_from_the_snapshot_gets_no_note(self):
        self.assertFalse(moved(show(beat("sell")), latest(1 * G, item=7), NOW))

    def test_folder_switch_and_missing_timeline(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertFalse(F.check_folder(t, NOW, latest(1 * G))[0])                  # no timeline.json
            pathlib.Path(t, "timeline.json").write_text(json.dumps(show(beat("sell"))))
            self.assertFalse(F.check_folder(t, NOW, latest(4 * G))[0])                  # moved: posts
            self.assertTrue(F.check_folder(t, NOW, latest(4 * G, age_h=8))[0])          # stale data: waits
            self.assertFalse(F.check_folder(t, NOW, None, env={"GOLDCANDLE_FRESH_CHECK": "off"})[0])

    def test_the_posting_copy_says_when_prices_are_from_and_what_moved(self):
        md = {"episode_id": "goldcandle-live-daily-2026-12-23", "data_timestamp_utc": "2026-12-23T12:00:00+00:00",
              "youtube": {"title": "T", "description": "GoldCandle Daily | Big move.\nAbout the show.\n\n#WoWForever"},
              "tiktok": {"caption": "Daily • US PvP Horde. Dummy: +84%. #WoWForever #GoldCandle"}}
        with tempfile.TemporaryDirectory() as t:
            pathlib.Path(t, "timeline.json").write_text(json.dumps(show(beat("sell"))))
            pathlib.Path(t, "publication.json").write_text(json.dumps(md))
            F.check_folder(t, NOW, latest(4 * G)); F.check_folder(t, NOW, latest(4 * G))   # a retry adds nothing twice
            out = json.loads(pathlib.Path(t, "publication.json").read_text())
        y, cap = out["youtube"]["description"], out["tiktok"]["caption"]
        self.assertEqual(y.splitlines()[:3], ["GoldCandle Daily | Big move.",
            "Price has moved since this show: Masterwork Target Dummy is now 4g 00s (the show had 6g 00s).",
            "Prices as of 7:00 AM ET, Dec 23."])
        self.assertEqual(y.count("Prices as of"), 1)
        self.assertTrue(cap.endswith("Prices as of 7:00 AM ET, Dec 23. #WoWForever #GoldCandle"), cap)
        self.assertIn("is now 4g 00s", out["youtube"]["comment"])

    def test_a_call_that_holds_gets_the_time_and_no_comment(self):
        md = {"episode_id": "goldcandle-live-daily-2026-12-23", "data_timestamp_utc": "2026-12-23T12:00:00+00:00",
              "youtube": {"description": "Hook.\nRest"}, "tiktok": {"caption": "Cap #x"}}
        F.annotate(md, [])
        self.assertEqual(md["youtube"]["description"], "Hook.\nPrices as of 7:00 AM ET, Dec 23.\nRest")
        self.assertNotIn("comment", md["youtube"])

    def test_news_has_no_price_time(self):
        self.assertEqual(F.as_of({"episode_id": "goldcandle-live-news-2026-12-23", "data_timestamp_utc": "2026-12-23T12:00:00+00:00"}), "")

    def test_prices_read_without_pillow(self):
        # Dec 23: the publish job has no Pillow; reading prices through produce (which imports render) failed there.
        import subprocess, textwrap
        code = textwrap.dedent("""
            import io, json, sys, urllib.request
            sys.modules["PIL"] = None                      # as on the publish runner: importing Pillow fails
            sys.path.insert(0, "media")
            import fresh_check as f
            class R(io.BytesIO):
                def __enter__(self): return self
                def __exit__(self, *a): return False
            urllib.request.urlopen = lambda req, timeout=0: R(json.dumps({"items": {"1": [1, 2]}}).encode())
            print(json.dumps(f.latest_prices()))
        """)
        out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=str(pathlib.Path(__file__).resolve().parent.parent))
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout.strip().splitlines()[-1]), {"items": {"1": [1, 2]}}, out.stdout)

if __name__ == "__main__":
    unittest.main()
