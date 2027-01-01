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

    def test_schedule_has_a_line_for_the_french_weekly(self):
        for now, start, out in ((dt.datetime(2027, 1, 1, 13, 0, tzinfo=UTC), "2027-01-05T13:35:00Z", "2027-01-05T17:00:00Z"),     # winter: 8:35 AM and noon in Toronto
                                (dt.datetime(2027, 6, 1, 3, 0, tzinfo=UTC), "2027-06-01T12:35:00Z", "2027-06-01T16:00:00Z")):   # summer
            s = r.schedule(now, {"weekly": 120})
            self.assertEqual([x for x in s if x["kind"] == "weekly-fr"], [{"kind": "weekly-fr", "start": start, "release": out}])
            self.assertEqual(s, sorted(s, key=lambda x: x["start"]))
        before = r.schedule(dt.datetime(2026, 12, 20, 3, 0, tzinfo=UTC))
        self.assertNotIn("weekly-fr", [x["kind"] for x in before if x["start"] < "2026-12-29"])

    def test_schedule_staggers_the_starts(self):
        s = r.schedule(dt.datetime(2026, 12, 22, 3, 0, tzinfo=UTC), {"daily": 120})   # Monday night, Toronto
        self.assertEqual([(x["kind"], x["start"][11:16], x["release"][11:16]) for x in s if not x["kind"].startswith("weekly")],
                         [("daily", "12:30", "14:30"), ("raid", "14:30", "17:00"), ("gap", "20:35", "23:05")])   # the Sunday after Dec 25: media/live_day.py
        self.assertEqual(len({x["start"] for x in s[:3]}), 3)
        # Kevin, Dec 24: the weekly starts at 6:35 AM Toronto and is up at 9:50, ten minutes before the servers go down
        w = next(x for x in r.schedule(dt.datetime(2026, 12, 28, 3, 0, tzinfo=UTC)) if x["kind"] == "weekly")
        self.assertEqual((w["start"], w["release"]), ("2026-12-29T11:35:00Z", "2026-12-29T14:50:00Z"))
        w = next(x for x in r.schedule(dt.datetime(2027, 6, 1, 3, 0, tzinfo=UTC)) if x["kind"] == "weekly")   # the same Toronto times in summer
        self.assertEqual((w["start"], w["release"]), ("2027-06-01T10:35:00Z", "2027-06-01T13:50:00Z"))

    def test_the_weeklies_start_late_but_leave_room_for_a_slow_or_a_second_render(self):
        # Kevin, Dec 24: "Start weeklies later"; a finished show must not sit for hours. Renders: 1 h 20 usual, 2 h 50 the slowest.
        for key in ("2026-12-29", "2026-12-29-fr", "2027-06-01", "2027-06-01-fr"):
            first = r.weekly_start(key) + dt.timedelta(minutes=12)          # the collector's signal, around :46
            room = r.weekly_public(key) - first
            self.assertGreaterEqual(room, dt.timedelta(minutes=170)); self.assertGreaterEqual(room, 2 * dt.timedelta(minutes=80))
            self.assertLessEqual(room - dt.timedelta(minutes=80), dt.timedelta(hours=2))     # the usual wait
        self.assertEqual(r.weekly_early_end("2026-12-29"), dt.datetime(2026, 12, 29, 11, tzinfo=UTC))
        self.assertEqual(r.weekly_early_end("2027-06-01"), dt.datetime(2027, 6, 1, 10, tzinfo=UTC))

    def test_a_show_finished_minutes_early_waits_in_its_own_job(self):
        at = r.weekly_public("2026-12-29"); m = lambda n: dt.timedelta(minutes=n)
        self.assertEqual(r.soon(at, at - m(5)), 300); self.assertEqual(r.soon(at, at - m(9)), 0)
        self.assertEqual(r.soon(at, at), 0); self.assertEqual(r.soon(None, at), 0)

    def test_the_weeklies_go_public_as_the_servers_go_down(self):
        # English 9:50 AM Toronto; Semaine en Or noon (Kevin, Dec 24: "tuesday noonish")
        for ep, public in (("goldcandle-113-weekly-2026-12-29", dt.datetime(2026, 12, 29, 14, 50, tzinfo=UTC)),
                           ("goldcandle-113-weekly-2026-12-29-fr", dt.datetime(2026, 12, 29, 17, 0, tzinfo=UTC))):
            for h in (7, 9, 13):   # finished 2 AM, 4 AM and 8 AM Toronto
                made = dt.datetime(2026, 12, 29, h, 30, tzinfo=UTC)
                self.assertEqual(r.waiting({"episode_id": ep}, made, made_at=made), public)
            late = public + dt.timedelta(minutes=20)
            self.assertIsNone(r.waiting({"episode_id": ep}, public, made_at=made))
            self.assertIsNone(r.waiting({"episode_id": ep}, late, made_at=late))         # a slow machine: at once
        night = dt.datetime(2026, 12, 30, 6, 0, tzinfo=UTC)                                 # the French one, a night later
        self.assertEqual(r.waiting({"episode_id": "goldcandle-113-weekly-2026-12-29-fr"}, night, made_at=night), dt.datetime(2026, 12, 30, 12, 0, tzinfo=UTC))
        self.assertEqual(r.weekly_public("2027-06-01"), dt.datetime(2027, 6, 1, 13, 50, tzinfo=UTC))   # 9:50 AM in summer too
        self.assertEqual(r.weekly_public("2027-06-01-fr"), dt.datetime(2027, 6, 1, 16, 0, tzinfo=UTC))
        self.assertIsNone(r.release_at("daily", dt.datetime(2026, 12, 29, 13, 0, tzinfo=UTC), key="2026-12-29"))

    def test_tonights_first_french_episode_is_still_held_for_7_am(self):
        for key in ("2026-12-22", "2026-12-22-fr", "2026-12-30", "x"): self.assertFalse(r.early_weekly(key))
        night = dt.datetime(2026, 12, 25, 5, 0, tzinfo=UTC)
        self.assertEqual(r.waiting({"episode_id": "goldcandle-113-weekly-2026-12-22-fr"}, night, made_at=night), dt.datetime(2026, 12, 25, 12, 0, tzinfo=UTC))

    def test_no_regular_show_waits_after_it_is_finished_in_the_day(self):
        for h in range(12, 29):   # 7 AM to 11 PM Toronto
            t = dt.datetime(2026, 12, 22, tzinfo=UTC) + dt.timedelta(hours=h)
            for kind in r.REGULAR:
                self.assertIsNone(r.release_at(kind, t), (kind, h))


if __name__ == "__main__":
    unittest.main()
