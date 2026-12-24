import datetime as dt, json, pathlib, sys, tempfile, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import show_status as ss

NOW = dt.datetime(2026, 12, 22, 2, 0, tzinfo=dt.timezone.utc)
LABELS = [
    {"name": "posted youtube goldcandle-113-daily-2026-12-21", "description": "posted FAVGdfoif5k 2026-12-21 18:35Z"},
    {"name": "posted tiktok goldcandle-113-daily-2026-12-21", "description": "posted 6b2924ce01be4a856c9b7e37 2026-12-21 18:36Z"},
    {"name": "posted instagram goldcandle-113-daily-2026-12-21", "description": "uploading since 2026-12-21 18:36Z"},
    {"name": "posted facebook goldcandle-113-daily-2026-12-21", "description": "upload may have gone through; not retried"},
    {"name": "posted youtube goldcandle-113-raid-2026-12-18", "description": "posted 33kD1W_GP-o (recorded 2026-12-19 from the run log)"},
    {"name": "posted youtube goldcandle-113-news-2026-11-01", "description": "posted old 2026-11-01 10:00Z"},
    {"name": "goldcandle-alert", "description": "A GoldCandle render is slow, stuck or failed"},
]


class StatusTest(unittest.TestCase):
    def test_states(self):
        self.assertEqual(ss.state_of("posted FAVGdfoif5k 2026-12-21 18:35Z"), {"state": "posted", "id": "FAVGdfoif5k", "at": "2026-12-21 18:35Z"})
        self.assertEqual(ss.state_of("uploading since 2026-12-21 18:36Z")["state"], "uploading")
        self.assertEqual(ss.state_of("upload may have gone through; not retried")["state"], "unclear")
        self.assertEqual(ss.state_of("posted  2026-12-21 18:36Z"), {"state": "posted", "id": "", "at": "2026-12-21 18:36Z"})  # Buffer
        self.assertEqual(ss.state_of("posted 33kD1W_GP-o (recorded 2026-12-19 from the run log)")["id"], "33kD1W_GP-o")

    def test_long_episode_ids_are_read_from_their_hashed_records(self):
        # Dec 22: a Wowhead news Short's id is over 50 characters, so publish.py keeps its record under a hash.
        import hashlib
        ep = "goldcandle-113-news-2026-12-21-w384316"; h = hashlib.sha256(ep.encode()).hexdigest()[:16]
        labels = [{"name": f"posted youtube {h}", "description": "posted a9ZOQeAUAeg 2026-12-22 06:24Z"},
                  {"name": "posted youtube 0123456789abcdef", "description": "posted zzz 2026-12-22 06:24Z"}]
        eps = ss.episodes(labels, NOW, known=[ep])
        self.assertEqual([(e["episode"], e["kind"], e["key"], e["platforms"]["youtube"]["id"]) for e in eps],
                         [(ep, "news", "2026-12-21-w384316", "a9ZOQeAUAeg")])
        self.assertEqual(ss.episodes(labels, NOW), [])   # without the id the record can't be named

    def test_episodes_newest_first_with_every_platform(self):
        eps = ss.episodes(LABELS, NOW)
        self.assertEqual([e["episode"] for e in eps], ["goldcandle-113-daily-2026-12-21", "goldcandle-113-raid-2026-12-18"])
        p = eps[0]["platforms"]
        self.assertEqual(sorted(p), ["facebook", "instagram", "tiktok", "youtube"])
        self.assertEqual((p["youtube"]["id"], p["instagram"]["state"], p["facebook"]["state"]), ("FAVGdfoif5k", "uploading", "unclear"))
        self.assertEqual((eps[0]["kind"], eps[0]["key"]), ("daily", "2026-12-21"))

    def test_routes_follow_the_switch_files(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(ss.routes(d), {"tiktok": "inbox", "instagram": "direct", "facebook": "off"})
            (pathlib.Path(d) / "GOLDCANDLE_TIKTOK_BUFFER").write_text("on")
            (pathlib.Path(d) / "GOLDCANDLE_SOCIAL_BUFFER").write_text("on")
            self.assertEqual(ss.routes(d), {"tiktok": "buffer", "instagram": "buffer", "facebook": "buffer"})

    def test_build_keeps_issues_only(self):
        alerts = [{"number": 271, "title": "GoldCandle render needs attention", "html_url": "https://github.com/x/y/issues/271", "created_at": "2026-12-22T01:21:56Z"},
                  {"number": 5, "title": "a PR", "pull_request": {}}]
        with tempfile.TemporaryDirectory() as d:
            out = json.loads(json.dumps(ss.build(LABELS, alerts, d, NOW)))
        self.assertEqual([a["number"] for a in out["alerts"]], [271])
        self.assertEqual(out["v"], 1); self.assertEqual(len(out["episodes"]), 2)
        self.assertIsNone(out["ready"], "not read is not the same as nothing waiting")

    def test_ready_notices_are_the_bots_own_open_issues(self):
        bot = {"login": "github-actions[bot]"}
        issue = lambda n, **x: {"number": n, "title": "Ready to post", "html_url": f"https://github.com/x/y/issues/{n}", "created_at": "2026-12-24T01:00:00Z", "body": "b", "user": bot, **x}
        got = ss.ready_notices([issue(1), issue(2, user={"login": "mallory"}), issue(3, pull_request={}), issue(4, body=None)])
        self.assertEqual([(r["number"], r["body"]) for r in got], [(1, "b"), (4, "")]); self.assertEqual(ss.ready_notices([]), [])


class QueueAndTimesTest(unittest.TestCase):
    def test_alert_run_and_typical_minutes(self):
        self.assertEqual(ss.alert_run({"body": "x\n<!-- goldcandle-render-alert run=50933073543 -->"}), 50933073543)
        self.assertEqual(ss.alert_run({"body": "<!-- goldcandle-render-alert missed=daily-2026-12-21 -->"}), 0)
        self.assertEqual(ss.typical_minutes([("daily", 81), ("daily", 100), ("daily", 60), ("alert", 56)]), {"alert": 56, "daily": 81})

    def test_build_carries_queue_and_schedule(self):
        q = {"at": "2026-12-22T01:42:00+00:00", "run": 5, "queue": [{"kind": "news", "key": "2026-12-22", "story": "2026-12-22-w1", "title": "Barrow Deeps", "make_by": ""}]}
        with tempfile.TemporaryDirectory() as d:
            out = ss.build([], [], d, NOW, queue=q, durations=[("daily", 81)])
        self.assertEqual(out["queue"]["queue"][0]["title"], "Barrow Deeps")
        self.assertEqual(out["render_minutes"], {"daily": 81})
        self.assertEqual([x["kind"] for x in out["schedule"]][:2], ["weekly", "daily"])   # Dec 24: the weekly starts in the night


class PipelineHealthTest(unittest.TestCase):
    """Kevin, Dec 23: "make sure nothing gets bug/frozen stopped". Each automatic pipeline shows ok, late or stuck."""
    NOW = __import__("datetime").datetime(2026, 12, 23, 12, 0, tzinfo=__import__("datetime").timezone.utc)

    def mk(self, status="completed", conclusion="success", at="2026-12-23T11:30:00Z", event="schedule", branch="main"):
        return {"status": status, "conclusion": conclusion, "updated_at": at, "run_started_at": at, "created_at": at,
                "event": event, "head_branch": branch}

    def test_states(self):
        h = {r["file"]: r for r in ss.pipeline_health({
            "goldcandle-studio3d-show.yml": [self.mk(status="in_progress", conclusion=None, at="2026-12-23T04:00:00Z"),
                                             self.mk(at="2026-12-23T11:00:00Z")],
            "goldcandle-media.yml": [self.mk(at="2026-12-23T08:00:00Z"), self.mk(conclusion="failure")],
            "goldcandle-shows-feed.yml": [self.mk(event="workflow_dispatch"), self.mk(branch="claude/x")],
            "goldcandle-render-watch.yml": [self.mk(at="2026-12-23T11:50:00Z")],
            "goldcandle-catch-up.yml": None}, self.NOW)}
        self.assertEqual(h["goldcandle-studio3d-show.yml"]["state"], "stuck")      # 8 hours, over its 6
        self.assertEqual(h["goldcandle-media.yml"]["state"], "late")               # last success 4 hours ago, failures since
        self.assertEqual(h["goldcandle-shows-feed.yml"]["state"], "late")          # only manual and branch runs
        self.assertEqual(h["goldcandle-render-watch.yml"]["state"], "ok")
        self.assertEqual(h["goldcandle-catch-up.yml"]["state"], "unknown")
        self.assertEqual(h["goldcandle-studio3d-episode.yml"]["state"], "unknown")
        self.assertEqual(h["goldcandle-render-watch.yml"]["last_ok"], "2026-12-23T11:50:00Z")

    def test_build_carries_pipelines(self):
        rows = ss.pipeline_health({}, self.NOW)
        self.assertEqual(ss.build([], [], pipelines=rows)["pipelines"], rows)


    def test_a_run_going_within_its_limit_is_not_late(self):
        # Dec 23, 15:38 UTC: the weekly was rendering, the last successful show run was at 12:35
        h = ss.pipeline_health({"goldcandle-studio3d-show.yml": [
            self.mk(status="in_progress", conclusion=None, at="2026-12-23T11:02:00Z"),
            self.mk(conclusion="failure", at="2026-12-23T10:20:00Z"), self.mk(at="2026-12-23T07:35:00Z")]}, self.NOW)
        self.assertEqual(h[0]["state"], "ok")


if __name__ == "__main__":
    unittest.main()
