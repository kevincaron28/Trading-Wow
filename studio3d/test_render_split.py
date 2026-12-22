"""Tests for how a live show's frames are shared out (render_split.py).
Run: python -m unittest discover -s studio3d -p 'test_render_split.py' -v"""
import contextlib, io, pathlib, sys, tempfile, unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import render_budget as rb, render_split as rs


def frames_of(jobs, n):
    return [f for j in jobs for f in rs.select(range(n), j["share"], j["piece"], j["shard"], j["shards"])]


class SplitTests(unittest.TestCase):
    def test_every_frame_exactly_once(self):
        for n in (1, 31, 120, 294, 616, 1171):
            self.assertEqual(sorted(frames_of(rs.github_jobs(n, 32, False), n)), list(range(n)))
            pc = [f for s in range(rs.SLICES) for f in rs.select(range(n), "pc", s)]
            self.assertEqual(sorted(frames_of(rs.github_jobs(n, 32, True), n) + pc), list(range(n)))

    def test_handed_back_pieces_are_exactly_the_missing_frames(self):
        n = 616
        want = sorted(f for s in (2, 5) for f in rs.select(range(n), "pc", s))
        back = rs.back_jobs(n, [2, 5])
        self.assertEqual(sorted(frames_of(back, n)), want)
        self.assertTrue(all(len(frames_of([j], n)) <= rs.BACK_PER_PART for j in back))
        self.assertEqual(rs.back_jobs(n, []), [])

    def test_parts_take_about_the_same_time(self):
        # the first 200 frames are close-ups that cost twice as much (Dec 18: parts ran 45 to 108 minutes)
        n = 616
        cost = [2 if f < 200 else 1 for f in range(n)]
        t = [sum(cost[f] for f in frames_of([j], n)) for j in rs.github_jobs(n, 32, True)]
        self.assertLess(max(t) / min(t), 1.15)

    def test_pc_takes_about_a_third_in_whole_stretches(self):
        for n in (294, 616, 1171):
            pc = rs.select(range(n), "pc")
            self.assertTrue(.28 < len(pc) / n < .38, len(pc) / n)
            self.assertLessEqual(sum(b - a > 1 for a, b in zip(pc, pc[1:])), n / (rs.BLOCK * rs.EVERY))

    def test_parts_stay_inside_the_limit(self):
        self.assertLessEqual(len(rs.github_jobs(616, 32, True)), 15)   # one wave
        per = rb.frames_per_job(32)   # cut down so a part fits the target at the Dec 22 pace
        self.assertLessEqual(rb.part_minutes(per, "github"), rb.PART_LIMIT_MIN)
        self.assertLessEqual(rb.part_minutes(8, "github"), 45)

    def test_short_parts(self):
        for n in (604, 660, 1171, 2600):   # a 40 s daily, a 44 s one, the 78 s cap, and far past it
            jobs = rs.github_jobs(n, 8, True)
            self.assertLessEqual(len(jobs), rs.MAX_PARTS)
            self.assertEqual(sorted(frames_of(jobs, n) + rs.select(range(n), "pc")), list(range(n)))
        # a little over 15 big parts took a second full round; short parts don't
        self.assertLess(rs.estimate(720, 8), 0.8 * rs.estimate(720, 32))
        # the PC's third never makes the show wait: GitHub takes back what the PC hasn't started
        self.assertLess(rs.estimate(616, 8), rb.part_minutes(len(rs.select(range(616), "pc")), "pc"))

    def test_half_written_frames_do_not_count(self):
        good = b"\x89PNG\r\n\x1a\n" + b"0" * 80 + b"\0\0\0\0IEND\xaeB`\x82"
        with tempfile.TemporaryDirectory() as t:
            f = pathlib.Path(t) / "frame-00001.png"
            self.assertFalse(rs.whole_png(f))
            f.write_bytes(good); self.assertTrue(rs.whole_png(f))
            f.write_bytes(good[:-20]); self.assertFalse(rs.whole_png(f))
            f.write_bytes(b""); self.assertFalse(rs.whole_png(f))

    def test_bad_input_is_refused(self):
        with self.assertRaises(ValueError):
            rs.select(range(9), "pcs")
        with self.assertRaises(ValueError):
            rs.select(range(9), "all", -1, 3, 3)


class WatchTests(unittest.TestCase):
    def test_verdicts(self):
        v, six = rs.verdict, list(range(rs.SLICES))
        self.assertEqual(v("in_progress", six, 70, 1, 35), "done")
        self.assertEqual(v("completed", six, 70, 1, 35), "done")
        self.assertEqual(v("queued", [], 5, 5, 35), "wait")
        self.assertIn("did not start", v("queued", [], 16, 16, 35))
        self.assertEqual(v("in_progress", [0, 1], 40, 12, 35), "wait")
        self.assertIn("quiet", v("in_progress", [0, 1], 70, 36, 35))
        self.assertIn("ended early", v("completed", [0, 1], 40, 1, 35))
        self.assertIn("too long", v("in_progress", [0, 1], 171, 1, 35))
        # GitHub done first: the piece the PC is on is waited for, then the rest goes back (Dec 22)
        self.assertEqual(v("in_progress", [0, 1], 40, 5, 35, True, 2), "wait")
        self.assertIn("GitHub finished", v("in_progress", [0, 1, 2], 45, 1, 35, True, 2))
        self.assertIn("GitHub finished", v("in_progress", [0, 1], 45, 1, 35, True, None))
        self.assertEqual(v("in_progress", [0, 1], 45, 1, 35, False, None), "wait")
    def run_watch(self, status, have, good=None, done_gh=False, on=None):
        clock, cancelled = [0.0], []

        def sleep(s):
            clock[0] += s

        with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()), \
                mock.patch.object(rs.time, "time", lambda: clock[0]), \
                mock.patch.object(rs, "find_run", return_value={"id": 5, "status": status}), \
                mock.patch.object(rs, "job_status", return_value=status), \
                mock.patch.object(rs, "pieces", return_value=have), \
                mock.patch.object(rs, "cancel", lambda *a: cancelled.append(a)), \
                mock.patch.object(rs, "github_done", return_value=done_gh), \
                mock.patch.object(rs, "current_piece", return_value=on), \
                mock.patch.object(rs, "fetch", lambda repo, run, s, idx, out: s in (have if good is None else good)):
            missing, _ = rs.watch("o/r", "9", list(range(616)), pathlib.Path(t) / "f", 1080, "final", sleep)
        return missing, len(cancelled), clock[0] / 60

    def test_all_delivered(self):
        self.assertEqual(self.run_watch("completed", list(range(rs.SLICES)))[:2], ([], 0))

    def test_pc_never_starts(self):
        missing, cancels, minutes = self.run_watch("queued", [])
        self.assertEqual((missing, cancels), (list(range(rs.SLICES)), 1))
        self.assertLess(minutes, 20)

    def test_pc_goes_off_midway_gives_back_only_the_rest(self):
        missing, cancels, minutes = self.run_watch("in_progress", [0, 1, 2])
        self.assertEqual((missing, cancels), (list(range(3, rs.SLICES)), 1))
        self.assertLess(minutes, rs.stall_minutes(616) + 3)

    def test_github_done_first_takes_back_the_unstarted_pieces(self):
        missing, cancels, minutes = self.run_watch("in_progress", [0, 1, 2, 3], done_gh=True, on=None)
        self.assertEqual((missing, cancels), (list(range(4, rs.SLICES)), 1))
        self.assertLess(minutes, 2)

    def test_a_broken_piece_is_rendered_again(self):
        good = [s for s in range(rs.SLICES) if s != 3]
        self.assertEqual(self.run_watch("completed", list(range(rs.SLICES)), good=good)[0], [3])


if __name__ == "__main__":
    unittest.main()
