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

    def test_regular_shows_wait_for_their_set_time(self):
        made = dt.datetime(2026, 12, 22, 13, 45, tzinfo=UTC)                      # 8:45 AM Toronto
        self.assertEqual(r.release_at("daily", made), dt.datetime(2026, 12, 22, 16, 0, tzinfo=UTC))   # 11 AM
        self.assertEqual(r.release_at("raid", made.replace(hour=15, minute=50)), dt.datetime(2026, 12, 22, 17, 0, tzinfo=UTC))  # noon
        self.assertEqual(r.release_at("weekly", made), dt.datetime(2026, 12, 23, 1, 0, tzinfo=UTC))   # Tuesday 8 PM
        self.assertIsNone(r.release_at("alert", made)); self.assertIsNone(r.release_at("news", made))

    def test_a_late_show_posts_at_once(self):
        md = {"episode_id": "goldcandle-113-daily-2026-12-22"}
        late = dt.datetime(2026, 12, 22, 17, 30, tzinfo=UTC)                      # 12:30 PM, after 11 AM
        self.assertIsNone(r.waiting(md, late, made_at=late))
        early = dt.datetime(2026, 12, 22, 14, 0, tzinfo=UTC)
        self.assertEqual(r.waiting(md, early, made_at=early), dt.datetime(2026, 12, 22, 16, 0, tzinfo=UTC))
        self.assertIsNone(r.waiting(md, dt.datetime(2026, 12, 22, 16, 11, tzinfo=UTC), made_at=early))

    def test_switch_off_posts_at_once(self):
        with mock.patch.dict(os.environ, {"GOLDCANDLE_RELEASE_TIMES": "off"}):
            self.assertIsNone(r.release_at("daily", dt.datetime(2026, 12, 22, 13, 45, tzinfo=UTC)))

    def test_schedule_staggers_the_starts(self):
        s = r.schedule(dt.datetime(2026, 12, 22, 3, 0, tzinfo=UTC))   # Monday night, Toronto
        self.assertEqual([(x["kind"], x["start"][11:16], x["release"][11:16]) for x in s],
                         [("daily", "12:30", "16:00"), ("raid", "14:30", "17:00"), ("weekly", "15:30", "01:00"), ("gap", "21:30", "00:00")])
        starts = [x["start"] for x in s[:3]]
        self.assertEqual(len(set(starts)), 3)

    def test_no_regular_show_airs_more_than_5_hours_after_its_data(self):
        # Kevin, Dec 22: information shouldn't be out of date by release time. Data ends: the daily recap at 12:00 UTC
        # (daily and raid prep), the faction show's prices when it starts. The weekly is a whole week and keeps 8 PM.
        for kind, data_end in [("daily", 12), ("raid", 12), ("gap", 21.5)]:
            start = dt.datetime(2026, 12, 27 if kind == "gap" else 22, 12, 30, tzinfo=UTC)
            hours = (r.release_at(kind, start) - start.replace(hour=int(data_end), minute=int(data_end % 1 * 60))).total_seconds() / 3600
            self.assertLessEqual(hours, 5, kind)


if __name__ == "__main__":
    unittest.main()
