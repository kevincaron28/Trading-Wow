"""Dec 23: the Dec 22 weekly recap waited behind news Shorts until after midnight UTC, and produce.py then said "No episode
scheduled today" every hour (Wednesday is not reset day), so it was never made. The day that counts is the show's own key."""
import io, sys, unittest
from contextlib import redirect_stdout
from unittest import mock
import produce


class Stop(Exception):
    pass


def run(*argv):
    out = io.StringIO()
    with mock.patch.object(sys, "argv", ["produce.py", *argv]), mock.patch.object(produce, "fetch", side_effect=Stop), redirect_stdout(out):
        try:
            produce.main()
        except Stop:
            return "read its data", out.getvalue()
    return "stopped", out.getvalue()


class LateWeeklyTests(unittest.TestCase):
    def test_tuesdays_weekly_is_still_made_on_wednesday(self):
        got, out = run("--kind", "weekly", "--key", "2026-12-22", "--now", "2026-12-23T10:46:00+00:00", "--plan-only")
        self.assertEqual(got, "read its data", out); self.assertNotIn("No episode scheduled today", out)

    def test_a_weekly_never_starts_on_a_day_that_is_not_reset_day(self):
        got, out = run("--kind", "weekly", "--key", "2026-12-23", "--now", "2026-12-23T16:00:00+00:00", "--plan-only")
        self.assertEqual(got, "stopped"); self.assertIn("No episode scheduled today", out)

    def test_raid_prep_of_tuesday_is_still_made_after_midnight(self):
        got, out = run("--kind", "raid", "--key", "2026-12-22", "--now", "2026-12-23T03:00:00+00:00", "--plan-only")
        self.assertEqual(got, "read its data", out)


if __name__ == "__main__":
    unittest.main()
