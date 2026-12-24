"""The weeklies made for the Tuesday maintenance (Kevin, Dec 24): the early week's file, the checks that accept it, and that
older weeks and the published reset-to-reset recap work as before."""
import contextlib, datetime as dt, io, json, pathlib, sys, tempfile, unittest
from unittest import mock

import french, produce, release, weekly_early as W

UTC = dt.timezone.utc
KEY = "2026-12-29"
END = dt.datetime(2026, 12, 29, 11, tzinfo=UTC).timestamp()
CAT = {"1": ["Test Potion", "Potion test"], "2": ["Test Herb", "Herbe test"]}
AT = lambda h, m=0, day=29: dt.datetime(2026, 12, day, h, m, tzinfo=UTC)


def week(end=END, key=KEY, early=True):
    r = dict(v=1, house=113, kind="weekly", key=key, start=end - 7 * 86400, end=end, indexes=[["gl100", 100, 95, -5]],
             risers=[[1, 20000, 40000, 100, 200]], fallers=[[2, 40000, 20000, -50, 350]], sparks={}, salesKnown=False)
    return dict(r, early=True) if early else r


class RecapFile(unittest.TestCase):
    def ask(self, now, keep=None, why=""):
        made = []
        def make(key, out, at):
            made.append(key)
            if not why: pathlib.Path(out).write_text(json.dumps(week()))
            return why
        with tempfile.TemporaryDirectory() as t:
            path, reason = W.recap_file(KEY, t, now, keep=lambda k: keep, make=make)
            new = (pathlib.Path(t) / "new" / f"weekly-{KEY}.json").exists()
            return bool(path), reason, made, new

    def test_built_once_the_week_is_over_and_kept(self):
        self.assertEqual(self.ask(AT(11, 46)), (True, "", [KEY], True))

    def test_the_kept_one_is_used_again_so_both_languages_match(self):
        self.assertEqual(self.ask(AT(13, 46), keep=week()), (True, "", [], False))
        self.assertEqual(self.ask(AT(3, 0, 30), keep=week()), (True, "", [], False))      # the French one, the next night

    def test_not_before_the_week_is_over_nor_once_the_published_recap_is_out(self):
        self.assertEqual(self.ask(AT(10, 59))[0], False); self.assertEqual(self.ask(AT(10, 59))[2], [])
        self.assertEqual(self.ask(AT(15, 30)), (False, "the published recap is out", [], False))

    def test_a_failed_build_says_why(self):
        self.assertEqual(self.ask(AT(11, 46), why="the newest prices are 1 h before the week's end")[:2],
                         (False, "the newest prices are 1 h before the week's end"))

    def test_an_older_week_never_gets_one(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertIsNone(W.recap_file("2026-12-22", t, AT(11, 46, 22), keep=lambda k: week())[0])

    def test_only_the_whole_early_week_is_valid(self):
        self.assertTrue(W.valid(week(), KEY))
        for bad in (week(early=False), week(end=END + 3600), dict(week(), start=END - 6 * 86400), dict(week(), key="2026-12-22"), dict(week(), house=110), None):
            self.assertFalse(W.valid(bad, KEY))

    def test_same_hour_in_the_collector_code(self):
        text = (W.ROOT / "collector" / "weekly-early.ts").read_text()
        self.assertIn(f"EARLY_HOUR = {release.WEEKLY_END_HOUR};", text); self.assertIn(f"HOUSE = {W.HOUSE};", text)


class Checks(unittest.TestCase):
    def test_the_early_week_validates_and_says_when_it_ends(self):
        e = produce.recap_episode(week(), CAT, "weekly", KEY, AT(11, 46))
        self.assertEqual((e["period"], e["date"], e["snapshot"]), ("7D • ENDS 11:00 UTC", "DEC 29, 2026", END))
        md = produce.metadata(e)
        self.assertEqual(md["proposed_publish_at"], "2026-12-29T09:50:00-05:00")
        self.assertNotIn("RESET TO RESET", md["youtube"]["description"]); self.assertNotIn("weekly reset to the next", md["youtube"]["description"])

    def test_the_published_week_of_the_same_day_still_validates(self):
        reset = AT(15).timestamp()
        e = produce.recap_episode(week(reset, early=False), CAT, "weekly", KEY, AT(17))      # podcast, long weekly, the fallback
        self.assertEqual(e["period"], "7D • RESET TO RESET 15:00 UTC")

    def test_a_mislabelled_week_is_refused(self):
        old = dt.datetime(2026, 12, 22, 11, tzinfo=UTC).timestamp()
        for r, key in ((week(early=False), KEY), (week(AT(15).timestamp()), KEY), (week(old, "2026-12-22"), "2026-12-22")):
            with self.assertRaises(ValueError): produce.check_recap(r, "weekly", key, AT(17))

    def test_the_french_weekly_tells_the_same_week(self):
        en = produce.recap_episode(week(), CAT, "weekly", KEY, AT(11, 46)); fr = french.weekly_episode(week(), CAT, KEY, AT(13, 46))
        self.assertEqual(french.figures(fr), french.figures(en)); self.assertEqual(fr["snapshot"], END)
        self.assertEqual(fr["period"], "7 J • JUSQU'À 11 H UTC")
        self.assertEqual(french.metadata(fr)["proposed_publish_at"], "2026-12-29T12:00:00-05:00")

    def test_produce_reads_the_file_it_is_given(self):
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t); (t / "items.json").write_text(json.dumps(CAT)); (t / "w.json").write_text(json.dumps(week()))
            def run(*more):
                argv = ["produce.py", "--kind", "weekly", "--key", KEY, "--now", "2026-12-29T11:46:00+00:00", "--plan-only", "--fixtures", str(t), "--out", str(t / "out"), *more]
                out = io.StringIO()
                with mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(out): produce.main()
                return out.getvalue()
            self.assertIn("Event outside current period", run())
            self.assertIn("goldcandle-113-weekly-2026-12-29", run("--recap", str(t / "w.json")))
            (t / "p.json").write_text(json.dumps(week(AT(15).timestamp(), early=False)))
            with self.assertRaises(ValueError): run("--recap", str(t / "p.json"))


if __name__ == "__main__":
    unittest.main()
