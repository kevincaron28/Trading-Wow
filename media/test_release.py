import datetime as dt, os, pathlib, sys, unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import release as r

UTC = dt.timezone.utc


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {"GOLDCANDLE_RELEASE_TIMES": "on"}); self.env.start()

    def tearDown(self):
        self.env.stop()

    def test_regular_shows_go_public_when_finished(self):
        # Kevin, Dec 22: "the weekly recap should go out a lot sooner, data will be stale..."
        made = dt.datetime(2026, 12, 22, 13, 45, tzinfo=UTC)                      # 8:45 AM Toronto
        for kind in ("daily", "raid", "weekly", "gap", "alert", "news"):
            self.assertIsNone(r.release_at(kind, made), kind)

    def test_a_show_finished_in_the_night_waits_for_7_am(self):
        night = dt.datetime(2026, 12, 23, 7, 10, tzinfo=UTC)                      # 2:10 AM Toronto, Dec 23
        self.assertEqual(r.release_at("weekly", night), dt.datetime(2026, 12, 23, 12, 0, tzinfo=UTC))   # 7 AM
        self.assertIsNone(r.release_at("news", night)); self.assertIsNone(r.release_at("alert", night))
        md = {"episode_id": "goldcandle-113-weekly-2026-12-22"}
        self.assertEqual(r.waiting(md, night, made_at=night), dt.datetime(2026, 12, 23, 12, 0, tzinfo=UTC))
        self.assertIsNone(r.waiting(md, dt.datetime(2026, 12, 23, 12, 1, tzinfo=UTC), made_at=night))
        self.assertIsNone(r.release_at("daily", dt.datetime(2026, 12, 23, 4, 59, tzinfo=UTC)))   # 11:59 PM: at once

    def test_switch_off_posts_at_once(self):
        with mock.patch.dict(os.environ, {"GOLDCANDLE_RELEASE_TIMES": "off"}):
            self.assertIsNone(r.release_at("daily", dt.datetime(2026, 12, 22, 13, 45, tzinfo=UTC)))

    def test_schedule_staggers_the_starts(self):
        s = r.schedule(dt.datetime(2026, 12, 22, 3, 0, tzinfo=UTC), {"daily": 120})   # Monday night, Toronto
        self.assertEqual([(x["kind"], x["start"][11:16], x["release"][11:16]) for x in s],
                         [("daily", "12:30", "14:30"), ("raid", "14:30", "17:00"), ("weekly", "15:30", "18:30"), ("gap", "21:30", "00:00")])
        self.assertEqual(len({x["start"] for x in s[:3]}), 3)

    def test_no_regular_show_waits_after_it_is_finished_in_the_day(self):
        for h in range(12, 29):   # 7 AM to 11 PM Toronto
            t = dt.datetime(2026, 12, 22, tzinfo=UTC) + dt.timedelta(hours=h)
            for kind in r.REGULAR:
                self.assertIsNone(r.release_at(kind, t), (kind, h))


if __name__ == "__main__":
    unittest.main()
