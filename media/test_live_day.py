import datetime as dt, json, pathlib, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import live_day as L, produce, release

UTC = dt.timezone.utc
FRI, SAT, SUN, TUE = "2026-12-25", "2026-12-26", "2026-12-27", "2026-12-29"


def tor(day, h, m=0):
    return dt.datetime.combine(dt.date.fromisoformat(day), dt.time(h, m), L.TORONTO).astimezone(UTC)


def recap(key, end, **over):
    return {"v": 1, "house": 113, "kind": "daily", "key": key, "start": end - 86400, "end": end, "live": True, **over}


class LiveDayTest(unittest.TestCase):
    def test_which_shows_and_when(self):
        self.assertEqual([k for k in L.START if L.live(k, FRI)], ["raid", "daily"])
        self.assertEqual([k for k in L.START if L.live(k, SUN)], ["gap", "daily"])
        self.assertEqual([k for k in L.START if L.live(k, SAT)], ["daily"])
        for kind, key in (("daily", "2026-12-24"), ("raid", "2026-12-22"), ("weekly", TUE), ("alert", FRI), ("news", FRI), ("daily", "x"), ("daily", "")):
            self.assertFalse(L.live(kind, key), (kind, key))
        self.assertEqual((L.start("raid", FRI), L.start("daily", FRI)), (tor(FRI, 14, 35), tor(FRI, 17, 35)))
        self.assertEqual(L.start("daily", "2027-06-01"), dt.datetime(2027, 6, 1, 21, 35, tzinfo=UTC))   # 5:35 PM in summer too

    def test_open_from_the_start_to_the_end_of_the_toronto_day(self):
        self.assertFalse(L.is_open("daily", tor(FRI, 17, 34))); self.assertTrue(L.is_open("daily", tor(FRI, 17, 35)))
        self.assertTrue(L.is_open("daily", tor(FRI, 23, 59)))      # already Saturday in UTC
        self.assertFalse(L.is_open("daily", tor(SAT, 0, 1)))
        self.assertTrue(L.is_open("raid", tor(FRI, 20, 59))); self.assertFalse(L.is_open("raid", tor(FRI, 21, 0)))

    def test_never_held_once_finished(self):
        for kind, key in (("daily", FRI), ("raid", TUE), ("gap", SUN)):
            for made in (tor(key, 19), tor(key, 23, 30), tor(key, 0) + dt.timedelta(hours=25, minutes=30)):   # the last: 1:30 AM
                self.assertIsNone(release.release_at(kind, made, {}, key), (kind, made))
                self.assertIsNone(release.waiting({"episode_id": f"goldcandle-113-{kind}-{key}"}, made, made_at=made, env={}))
        night = tor("2026-12-24", 2)   # a show from before is still held in the night
        self.assertEqual(release.release_at("daily", night, {}, "2026-12-23"), tor("2026-12-24", 7))

    def test_schedule_for_the_dashboard(self):
        s = {x["kind"]: x for x in release.schedule(tor(SAT, 23, 30), {"daily": 90, "gap": 90, "raid": 90})}
        self.assertEqual((s["daily"]["start"], s["daily"]["release"]), ("2026-12-27T22:35:00Z", "2026-12-28T00:05:00Z"))
        self.assertEqual(s["gap"]["start"], "2026-12-27T20:35:00Z"); self.assertEqual(s["raid"]["start"], "2026-12-29T19:35:00Z")

    def test_only_this_days_fresh_file_is_taken(self):
        now = tor(FRI, 17, 46); end = int(tor(FRI, 17).timestamp())
        self.assertTrue(L.valid(recap(FRI, end), FRI, now))
        self.assertFalse(L.valid(recap(FRI, end), SAT, now))
        self.assertFalse(L.valid(recap(FRI, end - 4 * 3600), FRI, now))             # four hours old
        self.assertFalse(L.valid(recap(FRI, end + 3600), FRI, now))                 # not here yet
        self.assertFalse(L.valid(recap(FRI, end, start=end - 7 * 86400), FRI, now))
        self.assertFalse(L.valid(recap(FRI, end, live=False), FRI, now))
        produce.check_recap(recap(FRI, end), "daily", FRI, now)
        with self.assertRaises(ValueError): produce.check_recap(recap(FRI, end - 5 * 3600), "daily", FRI, now)
        with self.assertRaises(ValueError): produce.check_recap(recap(FRI, end), "weekly", FRI, now)

    def test_built_once_and_a_failure_leaves_nothing(self):
        made = []
        def ok(key, out, now): made.append(key); pathlib.Path(out).write_text("{}"); return ""
        with tempfile.TemporaryDirectory() as t:
            for _ in range(2): self.assertEqual(L.recap_file(FRI, t, None, ok), (pathlib.Path(t) / f"live-{FRI}.json", ""))
            self.assertEqual(made, [FRI])
            self.assertEqual(L.recap_file(SAT, t, None, lambda *a: "too old"), (None, "too old"))

    def test_a_late_show_keeps_its_toronto_date(self):
        end = int(tor(FRI, 20).timestamp())   # 1 AM UTC on Saturday
        self.assertEqual(produce.base_episode("daily", FRI, end)["date"], "DEC 25, 2026")
        self.assertEqual(produce.base_episode("daily", "2026-12-23", int(dt.datetime(2026, 12, 23, 12, tzinfo=UTC).timestamp()))["date"], "DEC 23, 2026")
        self.assertEqual(produce.key_for("gap", tor(SUN, 20)), SUN)

    def test_same_age_limit_in_the_collector_script(self):
        ts = (pathlib.Path(__file__).resolve().parent.parent / "collector" / "live-day.ts").read_text()
        self.assertIn(f"export const MAX_AGE_H = {L.MAX_AGE_H};", ts)


if __name__ == "__main__":
    unittest.main()
