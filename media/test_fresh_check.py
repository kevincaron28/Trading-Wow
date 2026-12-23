"""Tests for media/fresh_check.py: a show is held while one of Grix's calls no longer matches today's prices."""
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


class FreshCheckTests(unittest.TestCase):
    def test_a_riser_that_fell_back_holds_its_sell_call(self):
        held, lines = F.check(show(beat("sell")), latest(4 * G), NOW)   # 3g -> 6g aired, 4g now: two thirds gone
        self.assertTrue(held); self.assertIn("aired at 6g 00s, now 4g 00s", lines[0])

    def test_a_riser_that_held_its_gain_posts(self):
        self.assertFalse(F.check(show(beat("sell")), latest(5.5 * G), NOW)[0])
        self.assertFalse(F.check(show(beat("sell")), latest(7 * G), NOW)[0])    # still rising: selling still fits

    def test_small_moves_never_hold(self):
        # half the move back but only 8% from the aired price: a quiet item, not a broken call
        self.assertFalse(F.check(show(beat("sell", before=100 * G, after=110 * G)), latest(101 * G), NOW)[0])

    def test_a_faller_that_bounced_holds_its_buy_call(self):
        b = beat("buy", label="TOP FALLER", before=10 * G, after=5 * G)
        self.assertTrue(F.check(show(b), latest(8 * G), NOW)[0])
        self.assertFalse(F.check(show(b), latest(5.2 * G), NOW)[0])

    def test_alert_calls_use_the_seven_day_average(self):
        b = beat("sell", label="PRICE WATCH", before=5 * G, after=25 * G)   # 7-day average -> alert price
        self.assertTrue(F.check(show(b), latest(12 * G), NOW)[0])
        self.assertFalse(F.check(show(b), latest(22 * G), NOW)[0])

    def test_raid_item_with_no_before_price(self):
        sc = dict(label="SHOPPING LIST", title="Flask of Supreme Power", icon_item=13512, price=19 * G)
        b = dict(role="verdict", verdict="buy", scene=sc)
        self.assertTrue(F.check(show(b), latest(23 * G, item=13512), NOW)[0])    # 21% dearer than "buy now"
        self.assertFalse(F.check(show(b), latest(20 * G, item=13512), NOW)[0])

    def test_wait_skip_craft_and_faction_gap_are_not_checked(self):
        for b in (beat("wait"), beat("skip"), beat("craft"), beat("buy", label="CHEAPER ON ALLIANCE", before=9 * G, after=5 * G)):
            self.assertEqual(F.calls(show(b)), [])

    def test_unreadable_or_old_prices_never_hold(self):
        self.assertFalse(F.check(show(beat("sell")), None, NOW)[0])
        self.assertFalse(F.check(show(beat("sell")), latest(1 * G, age_h=5), NOW)[0])

    def test_an_item_missing_from_the_snapshot_never_holds(self):
        self.assertFalse(F.check(show(beat("sell")), latest(1 * G, item=7), NOW)[0])

    def test_folder_switch_and_missing_timeline(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertFalse(F.check_folder(t, NOW, latest(1 * G))[0])                  # no timeline.json
            pathlib.Path(t, "timeline.json").write_text(json.dumps(show(beat("sell"))))
            self.assertTrue(F.check_folder(t, NOW, latest(4 * G))[0])
            self.assertFalse(F.check_folder(t, NOW, latest(4 * G), env={"GOLDCANDLE_FRESH_CHECK": "off"})[0])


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
