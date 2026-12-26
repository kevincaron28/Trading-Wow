"""Resume a failed live show from its finished parts (Kevin, Dec 21). python -m unittest studio3d/test_render_resume.py"""
import datetime as dt, json, pathlib, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import render_resume as rr, render_split as rs, render_watch as rw

NOW = dt.datetime(2026, 12, 21, 17, 0, tzinfo=dt.timezone.utc)
EP = "goldcandle-113-daily-2026-12-21"


def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def run(i, conclusion="failure", hours_ago=1, event="repository_dispatch", branch="main", status="completed"):
    return {"id": i, "status": status, "conclusion": conclusion, "event": event, "head_branch": branch,
            "created_at": iso(NOW - dt.timedelta(hours=hours_ago)), "run_attempt": 1, "run_number": i,
            "html_url": f"https://github.com/x/y/actions/runs/{i}", "updated_at": iso(NOW)}


def arts(*names, expired=False):
    return [{"id": n, "name": n, "expired": expired} for n in names]


class FindTests(unittest.TestCase):
    def setUp(self):
        self.plans = {}   # run id -> files in its show-plan

    def read(self, run_id, _artifact):
        return {k: json.dumps(v).encode() for k, v in self.plans[run_id].items()}

    def test_newest_failed_run_of_the_same_episode_is_resumed(self):
        runs = [run(30), run(20), run(10, "success")]
        self.plans = {30: {"publication.json": {"episode_id": EP}}, 20: {"publication.json": {"episode_id": EP}}}
        a = {30: arts("show-plan", "show-anchor-stage", "show-frames-stage-1"), 20: arts("show-plan", "show-anchor-stage")}
        self.assertEqual(rr.find(EP, 40, runs, a.get, self.read, NOW), {"root": 30, "frames_from": [30]})

    def test_other_episodes_old_runs_and_hand_runs_start_fresh(self):
        self.plans = {30: {"publication.json": {"episode_id": "goldcandle-113-raid-2026-12-21"}}}
        a = {30: arts("show-plan", "show-anchor-stage")}
        self.assertIsNone(rr.find(EP, 40, [run(30)], a.get, self.read, NOW))
        self.assertEqual(rr.candidates([run(30, hours_ago=25), run(31, event="workflow_dispatch"), run(32, branch="dev"),
                                        run(33, status="in_progress", conclusion=None), run(34, "success"), run(50)], 40, NOW), [])

    def test_an_evening_show_with_old_prices_starts_over(self):
        # Kevin, Dec 24: old prices are useless. From Dec 25 a stopped show is picked up within two hours of its first start only.
        ep, now = "goldcandle-113-daily-2026-12-25", dt.datetime(2026, 12, 26, 1, 0, tzinfo=dt.timezone.utc)   # 8 PM Toronto
        def at(i, h): return {**run(i), "created_at": iso(now - dt.timedelta(hours=h))}
        self.plans = {30: {"publication.json": {"episode_id": ep}}, 31: {"publication.json": {"episode_id": ep}, "resume.json": {"root": 30, "frames_from": [30]}}}
        a = {30: arts("show-plan", "show-anchor-stage"), 31: arts("show-plan")}
        self.assertEqual(rr.find(ep, 40, [at(30, 1.5)], a.get, self.read, now)["root"], 30)
        self.assertIsNone(rr.find(ep, 40, [at(30, 2.5)], a.get, self.read, now))
        self.assertIsNone(rr.find(ep, 40, [at(31, 0.5), at(30, 2.5)], a.get, self.read, now))      # its prices are run 30's
        self.assertEqual(rr.unfinished([at(30, 1.5)], a.get, self.read, lambda e: False, now)["episode"], ep)
        self.assertIsNone(rr.unfinished([at(31, 0.5), at(30, 2.5)], a.get, self.read, lambda e: False, now))

    def test_a_run_that_never_staged_its_scene_has_nothing_to_lend(self):
        self.plans = {30: {"publication.json": {"episode_id": EP}}}
        self.assertIsNone(rr.find(EP, 40, [run(30)], {30: arts("show-plan")}.get, self.read, NOW))

    def test_a_chain_goes_back_to_the_scene_and_stops_after_three_runs(self):
        self.plans = {32: {"publication.json": {"episode_id": EP}, "resume.json": {"root": 30, "frames_from": [30, 31]}}}
        a = {32: arts("show-plan", "show-frames-stage-3")}
        self.assertEqual(rr.find(EP, 40, [run(32)], a.get, self.read, NOW), {"root": 30, "frames_from": [30, 31, 32]})
        self.plans[32]["resume.json"] = {"root": 30, "frames_from": [29, 30, 31]}
        self.assertIsNone(rr.find(EP, 40, [run(32)], a.get, self.read, NOW))


class UnfinishedTests(unittest.TestCase):
    def test_a_started_show_is_finished_first_even_past_its_window(self):
        # Dec 21: the alert started at 7:14 PM failed after 8 PM, when alerts no longer start.
        alert = "goldcandle-113-alert-2026-12-21"
        plans = {30: {"publication.json": json.dumps({"episode_id": alert}).encode()},
                 20: {"publication.json": json.dumps({"episode_id": EP}).encode()}}
        a = {30: arts("show-plan", "show-anchor-stage"), 20: arts("show-plan", "show-anchor-stage")}
        read = lambda rid, _a: plans[rid]
        got = rr.unfinished([run(30), run(20)], a.get, read, lambda ep: False, NOW)
        self.assertEqual(json.loads(got["files"]["publication.json"])["episode_id"], alert)
        got = rr.unfinished([run(30), run(20)], a.get, read, lambda ep: ep == alert, NOW)   # posted already: next one
        self.assertEqual(json.loads(got["files"]["publication.json"])["episode_id"], EP)
        got = rr.unfinished([run(30), run(20)], a.get, read, lambda ep: False, NOW, mine=lambda ep: "-daily-" in ep)   # the scheduled line leaves the alert to the news line
        self.assertEqual(json.loads(got["files"]["publication.json"])["episode_id"], EP)
        self.assertIsNone(rr.unfinished([run(30, "success")], a.get, read, lambda ep: False, NOW))
        self.assertIsNone(rr.unfinished([run(30)], {30: arts("show-plan")}.get, read, lambda ep: False, NOW))   # no scene yet


class PickTests(unittest.TestCase):
    def test_show_pick_hands_the_unfinished_show_to_the_plan(self):
        import os, show_pick
        files = {"publication.json": json.dumps({"episode_id": "goldcandle-113-alert-2026-12-21"}).encode()}
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"GITHUB_REPOSITORY": "x/y"}), \
                mock.patch.object(rr, "api", lambda path: {"workflow_runs": []}), \
                mock.patch.object(rr, "unfinished", lambda *a, **k: {"episode": "goldcandle-113-alert-2026-12-21", "files": files}):
            self.assertEqual(show_pick.finish_first(NOW, pathlib.Path(d)), ("alert", "2026-12-21"))
            self.assertTrue((pathlib.Path(d) / "alert" / "publication.json").exists())
            with mock.patch.object(rr, "unfinished", lambda *a, **k: None):
                self.assertIsNone(show_pick.finish_first(NOW, pathlib.Path(d)))


class MissingTests(unittest.TestCase):
    def test_only_missing_frames_are_rendered_in_short_spread_parts(self):
        idx = list(range(100))
        have = {f"frame-{i + 1:05d}.png" for i in idx if i not in (5, 6, 7, 40, 41, 99)}
        left = rr.missing(idx, have)
        self.assertEqual(left, [5, 6, 7, 40, 41, 99])
        parts = rr.jobs(left, per=4)
        self.assertEqual(len(parts), 2)
        self.assertTrue(all(p["ranges"] == "missing" and p["share"] == "all" for p in parts))
        got = sorted(f for p in parts for f in rs.select(left, p["share"], p["piece"], p["shard"], p["shards"]))
        self.assertEqual(got, left)   # every missing frame in exactly one part
        self.assertEqual(rr.jobs([], per=8), [])

    def test_half_written_frames_are_not_kept(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "frame-00001.png"; p.write_bytes(b"\x89PNG" + b"0" * 100)
            self.assertFalse(rs.whole_png(p))


class WatchTests(unittest.TestCase):
    def test_failed_show_is_started_again_once_not_rerun(self):
        failed = run(30); calls = []
        jobs = {"jobs": [{"name": "render (stage, 6, 45, github, -1)", "status": "completed", "conclusion": "failure",
                          "labels": ["ubuntu-24.04"], "started_at": iso(NOW), "created_at": iso(NOW)}]}
        told = iter(["opened", "already told"])

        def gh(*args, body=None):
            calls.append(args)
            path = args[-1] if not args[0].startswith("-") else args[2]
            if path.endswith("/runs?branch=main&per_page=100"):
                return {"workflow_runs": [failed] if rw.SHOW in path else []}
            if "/jobs" in path:
                return jobs
            return {}
        with mock.patch.object(rw, "gh", gh), mock.patch.object(rw, "alert", lambda *a: next(told)):
            rw.scan("x/y", "kevin", now=NOW)
            rw.scan("x/y", "kevin", now=NOW)
        sent = [c for c in calls if "repos/x/y/dispatches" in c]
        self.assertEqual(len(sent), 1)
        self.assertFalse([c for c in calls if any("rerun-failed-jobs" in str(x) for x in c)])

    def test_a_show_that_keeps_failing_is_left_for_kevin(self):
        self.assertTrue(rw.too_many_tries([run(i) for i in range(4)], NOW))
        self.assertFalse(rw.too_many_tries([run(i) for i in range(3)] + [run(9, hours_ago=8)], NOW))


if __name__ == "__main__":
    unittest.main()
