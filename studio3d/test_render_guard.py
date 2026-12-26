"""Tests for the render safeguards added after the Dec 18 raid prep missed its slot (render_budget.py, render_watch.py,
show_pick.py's soonest-Post-by order). Run: python -m unittest discover -s studio3d -p 'test_render_guard.py' -v"""
import datetime as dt, json, os, pathlib, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "media"))
import render_budget as rb, render_watch as rw

# These tests pick English shows from stand-in lists. The French weekly's switch file (on main since Dec 24, PR 419) added a
# French pick they don't stand in for, three of them stopped, and with them the plan step of every show. Its own rules are
# tested in test_show_fr.py.
os.environ["GOLDCANDLE_FRENCH_WEEKLY"] = "off"

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 18, 23, 0, tzinfo=UTC)


def iso(t): return t.isoformat().replace("+00:00", "Z")


class BudgetTests(unittest.TestCase):
    def test_dec18_split_would_have_been_cut_down(self):
        # 8 parts of 77 frames: each GitHub part needed over 3 hours. The budget never allows that.
        self.assertGreater(rb.part_minutes(77, "github"), 180)
        per = rb.frames_per_job(80)
        self.assertLessEqual(rb.part_minutes(per, "github"), rb.PART_TARGET_MIN)
        self.assertEqual(per, 20)   # 32 at the Dec 18 pace; 20 at the Dec 22 one (render_budget.PACE)

    def test_wanted_is_kept_when_it_already_fits(self):
        self.assertEqual(rb.frames_per_job(16), 16)
        self.assertEqual(rb.frames_per_job(20, size=720, quality="preview"), 20)

    def test_plan_for_a_full_show(self):
        p = rb.plan(616, 32, pc_jobs=4, slots=20)
        self.assertEqual((p["jobs"], p["per_job"], p["pc_jobs"]), (31, 20, 4))   # Dec 22 pace (was 20 x 32)
        self.assertLessEqual(p["part_minutes"], rb.PART_LIMIT_MIN)
        self.assertLess(p["minutes"], 200)   # two waves of 16 GitHub parts at the Dec 22 pace

    def test_slots_held_by_pc_parts_slow_the_whole_render(self):
        # the Dec 18 restart: max-parallel 16 with 4 PC parts left 12 GitHub lanes for 17 parts -> two waves
        self.assertGreater(rb.plan(616, 30, pc_jobs=4, slots=16)["minutes"], rb.plan(616, 30, pc_jobs=4, slots=24)["minutes"])


def job(name, status, conclusion=None, started=None, created=None, labels=None):
    return {"name": name, "status": status, "conclusion": conclusion, "labels": labels or ["ubuntu-24.04"],
            "started_at": iso(started) if started else None, "created_at": iso(created or started or NOW)}


def run(status="in_progress", conclusion=None, attempt=1, updated=NOW, branch="main", event="repository_dispatch"):
    return {"id": 1, "run_number": 7, "status": status, "conclusion": conclusion, "run_attempt": attempt,
            "head_branch": branch, "event": event, "updated_at": iso(updated), "html_url": "https://github.com/x/y/actions/runs/1"}


class WatchTests(unittest.TestCase):
    def test_on_pace_run_has_no_problems(self):
        jobs = [job("render (stage, 1, 21, 1)", "in_progress", started=NOW - dt.timedelta(minutes=50))]
        self.assertEqual(rw.decide(run(), jobs, NOW), {"problems": [], "rerun": False})

    def test_slow_part_is_flagged(self):
        jobs = [job("render (stage, 1, 8, 1)", "in_progress", started=NOW - dt.timedelta(minutes=135))]
        codes = [c for c, _ in rw.problems(run(), jobs, NOW)]
        self.assertEqual(codes, ["slow:render (stage, 1, 8, 1)"])

    def test_waiting_for_the_pcs_frames_is_not_slow(self):
        jobs = [job("pc-watch", "in_progress", started=NOW - dt.timedelta(minutes=100))]
        self.assertEqual(rw.problems(run(), jobs, NOW), [])

    def test_part_waiting_for_the_pc_is_flagged_as_stuck(self):
        jobs = [job("render (stage, 0, 21, 0)", "queued", created=NOW - dt.timedelta(minutes=50),
                    labels=["self-hosted", "linux", "x64", "goldcandle-render"])]
        (code, text), = rw.problems(run(), jobs, NOW)
        self.assertTrue(code.startswith("stuck:")); self.assertIn("Kevin's PC", text)

    def test_parts_in_line_are_not_stuck_while_the_line_moves(self):
        waiting = job("render (stage, 40, 57, github, -1)", "queued", created=NOW - dt.timedelta(minutes=70))
        busy = job("render (stage, 12, 57, github, -1)", "in_progress", started=NOW - dt.timedelta(minutes=10))
        self.assertEqual(rw.problems(run(), [busy, waiting], NOW), [])
        self.assertEqual([c[:6] for c, _ in rw.problems(run(), [waiting], NOW)], ["stuck:"])

    def test_first_failure_is_retried_once(self):
        jobs = [job("render (stage, 3, 8, 3)", "completed", "failure", started=NOW), job("compose", "completed", "skipped")]
        d = rw.decide(run("completed", "failure", attempt=1), jobs, NOW)
        self.assertTrue(d["rerun"]); self.assertEqual(d["problems"][0][0], "failed:1")
        d3 = rw.decide(run("completed", "failure", attempt=3), jobs, NOW)
        self.assertFalse(d3["rerun"]); self.assertEqual(d3["problems"][0][0], "failed:3")
        self.assertIn("retry failed too", rw.issue_text(run("completed", "failure", 3), "goldcandle-studio3d-show.yml", d3, "kevincaron28"))

    def test_lost_render_machine_gets_a_second_retry(self):
        # Dec 21: part 9 of the daily lost its GitHub machine; only render parts failed, so a second retry is worth it.
        parts = [job("render (stage, 9, 45, github, -1)", "completed", "failure", started=NOW), job("compose", "completed", "skipped")]
        self.assertTrue(rw.decide(run("completed", "failure", attempt=2), parts, NOW)["rerun"])
        other = [job("compose", "completed", "failure", started=NOW)]
        self.assertTrue(rw.decide(run("completed", "failure", attempt=1), other, NOW)["rerun"])
        self.assertFalse(rw.decide(run("completed", "failure", attempt=2), other, NOW)["rerun"])

    def test_newer_runs_waiting_or_just_started_make_way_for_the_rerun(self):
        failed = run("completed", "failure"); failed["id"] = 10
        def r(i, status, started_min=None, branch="main"):
            x = run(status, branch=branch); x["id"] = i
            x["run_started_at"] = iso(NOW - dt.timedelta(minutes=started_min)) if started_min is not None else None
            return x
        runs = [r(9, "queued"), r(11, "pending"), r(12, "in_progress", 3), r(13, "in_progress", 40), r(14, "completed", 1), r(15, "pending", branch="dev")]
        self.assertEqual([x["id"] for x in rw.in_the_way(failed, runs, NOW)], [11, 12])

    def test_a_show_that_posted_is_left_alone(self):
        # Dec 22: a part's machine dropped out, render-again rendered it in the same run and the show posted; the run
        # still ends "failed" because of the lost machine, and must not be started again or reported.
        jobs = [job("render (stage, 1, 31, github, -1)", "completed", "failure", started=NOW),
                job("render-again (stage, 1, 31, github, -1)", "completed", "success", started=NOW),
                job("compose", "completed", "success", started=NOW), job("publish", "completed", "success", started=NOW)]
        self.assertEqual(rw.decide(run("completed", "failure", attempt=1), jobs, NOW), {"problems": [], "rerun": False})

    def test_alerts_close_once_the_show_posted_or_they_are_old(self):
        jobs = [job("plan", "completed", "success"), job("Show: alert 2026-12-21 | Price alert | Frost Lotus jumps 40%", "completed", "success")]
        self.assertEqual(rw.show_of(jobs), "goldcandle-113-alert-2026-12-21")
        self.assertIsNone(rw.show_of([job("plan", "completed", "success")]))
        fresh = {"created_at": iso(NOW - dt.timedelta(hours=2))}
        old = {"created_at": iso(NOW - dt.timedelta(days=4))}
        self.assertIn("posted after all", rw.close_reason(fresh, "goldcandle-113-alert-2026-12-21", lambda ep: True, NOW))
        self.assertIsNone(rw.close_reason(fresh, "goldcandle-113-alert-2026-12-21", lambda ep: False, NOW))
        self.assertIsNone(rw.close_reason(fresh, None, lambda ep: True, NOW))
        self.assertIn("more than 3 days old", rw.close_reason(old, None, lambda ep: False, NOW))

    def plan_run(self, number, conclusion="failure", attempt=1, event="repository_dispatch", branch="main"):
        return {**run("completed", conclusion, attempt, branch=branch, event=event), "id": 1000 + number, "run_number": number, "workflow_id": 9,
                "html_url": f"https://github.com/x/y/actions/runs/{1000 + number}"}

    STOPPED = [job("plan", "completed", "failure", started=NOW), job("Show: ", "completed", "skipped"), job("render", "completed", "skipped"),
               job("publish", "completed", "skipped")]

    def test_a_run_that_never_had_a_show_is_over_once_a_later_one_works(self):
        # Dec 25: alerts 436 and 438 (runs 484 and 495, a stalled download) had no show to wait for and stayed red.
        bad, over = self.plan_run(484), rw.no_show_over
        self.assertIn("run 485", over(bad, self.STOPPED, [self.plan_run(485, "success"), self.plan_run(486, "success"), bad]))
        self.assertEqual(over(bad, self.STOPPED, [self.plan_run(485), bad, self.plan_run(483, "success")]), "")             # still failing
        self.assertEqual(over(bad, self.STOPPED, [self.plan_run(485, "success", event="workflow_dispatch")]), "")           # a sample proves nothing
        self.assertEqual(over(bad, self.STOPPED, [self.plan_run(485, "success", branch="claude/x")]), "")
        made = [job("plan", "completed", "success"), job("render (stage, 1, 9)", "completed", "failure")]                    # its show is missing
        self.assertEqual(over(bad, made, [self.plan_run(485, "success")]), "")
        self.assertEqual(over(bad, [job("publish (alert)", "completed", "failure")], [self.plan_run(485, "success")]), "")   # a 3D episode's posting
        self.assertEqual(over(bad, [], [self.plan_run(485, "success")]), "")                                                # couldn't read its jobs
        fresh = {"created_at": iso(NOW - dt.timedelta(hours=2))}
        self.assertEqual(rw.close_reason(fresh, None, lambda ep: False, NOW, "over"), "over")
        self.assertIsNone(rw.close_reason(fresh, "goldcandle-113-daily-2026-12-25", lambda ep: False, NOW, "over"))         # a show not up stays red

    def watch(self, runs, jobs, issues=()):
        """Runs scan and tidy on stand-ins for GitHub. The writes they made, as (method or path, detail)."""
        calls, by_id = [], {r["id"]: r for r in runs}
        def gh(*args, body=None):
            path = next(a for a in args if a.startswith("repos/"))
            if body is not None or "-X" in args or "-f" in args:
                calls.append((path.split("x/y/")[1], " ".join(args) + (body or ""))); return None
            if "/workflows/" in path and "studio3d-episode" in path: return {"workflow_runs": []}
            if "/workflows/" in path: return {"workflow_runs": [r for r in runs if "status=success" not in path or r["conclusion"] == "success"]}
            if "/jobs" in path: return {"jobs": jobs(by_id[int(path.split("/runs/")[1].split("/")[0])])}
            if "/artifacts" in path: return {"artifacts": []}
            if "/actions/runs/" in path: return by_id[int(path.split("/runs/")[1])]
            if "/issues?" in path: return list(issues)
            raise RuntimeError("not found")
        with mock.patch.object(rw, "gh", gh), mock.patch("builtins.print"):
            rw.scan("x/y", "kevin", now=NOW); rw.tidy("x/y", now=NOW)
        return calls

    def jobs_of(self, r): return self.STOPPED if r["conclusion"] == "failure" else [job("plan", "completed", "success")]

    def test_one_stop_while_planning_restarts_without_an_alert(self):
        calls = self.watch([self.plan_run(484), self.plan_run(483, "success")], self.jobs_of)
        self.assertEqual([c[0] for c in calls], ["dispatches"])
        # the next check, with the restart on its way or done, does nothing more
        self.assertEqual(self.watch([self.plan_run(485, "success"), self.plan_run(484), self.plan_run(483, "success")], self.jobs_of), [])

    def test_a_second_stop_in_a_row_opens_the_alert(self):
        calls = self.watch([self.plan_run(485), self.plan_run(484), self.plan_run(483, "success")], self.jobs_of)
        opened = [c for c in calls if c[0] == "issues"]
        self.assertEqual(len(opened), 1); self.assertIn("live show run 485", opened[0][1])

    def test_a_stopped_render_still_alerts_at_once(self):
        lost = lambda r: [job("plan", "completed", "success"), job("render (stage, 1, 9)", "completed", "failure")]
        self.assertTrue([c for c in self.watch([self.plan_run(484), self.plan_run(483, "success")], lost) if c[0] == "issues"])

    def test_an_alert_that_is_over_closes_and_leaves_the_dashboard(self):
        issue = {"number": 436, "created_at": iso(NOW), "body": f"<!-- {rw.MARK} run=1484 -->"}
        old = {**self.plan_run(484), "updated_at": iso(NOW - dt.timedelta(hours=5))}
        calls = self.watch([self.plan_run(485, "success"), old], self.jobs_of, [issue])
        self.assertEqual([c[0] for c in calls], ["issues/436/comments", "issues/436", "actions/workflows/goldcandle-shows-feed.yml/dispatches"])
        self.assertEqual(self.watch([old], self.jobs_of, [issue]), [])   # nothing worked since: it stays

    def test_failed_publish_is_never_rerun(self):
        # Dec 19: YouTube posted, TikTok's sign-in failed, the re-run posted the Blizzard news episode on YouTube again.
        jobs = [job("compose", "completed", "success", started=NOW), job("publish", "completed", "failure", started=NOW)]
        d = rw.decide(run("completed", "failure", attempt=1), jobs, NOW)
        self.assertFalse(d["rerun"]); self.assertIn("publish-failed", [c for c, _ in d["problems"]])
        self.assertIn("nothing is uploaded a second time", rw.issue_text(run("completed", "failure", 1), "goldcandle-studio3d-show.yml", d, "kevincaron28"))

    def test_missed_show_is_started_again_once_then_reported(self):
        # Dec 21: Kevin asked that no show be missed.
        mon_noon = dt.datetime(2026, 12, 21, 17, 5, tzinfo=dt.timezone.utc)   # Monday, 12:05 PM Toronto
        self.assertEqual(rw.due_shows(mon_noon), [("daily", "2026-12-21"), ("daily", "2026-12-20")])
        self.assertEqual(rw.due_shows(mon_noon.replace(hour=14)), [("daily", "2026-12-20")])   # yesterday's is still watched
        tue = dt.datetime(2026, 12, 22, 21, 30, tzinfo=dt.timezone.utc)
        self.assertEqual(sorted(rw.due_shows(tue)), [("daily", "2026-12-21"), ("daily", "2026-12-22"), ("raid", "2026-12-22"),
                                                     ("weekly", "2026-12-22")])
        # Dec 23: the Dec 22 weekly slipped past midnight; it stays watched for two days
        wed = dt.datetime(2026, 12, 23, 6, 0, tzinfo=dt.timezone.utc)
        self.assertIn(("weekly", "2026-12-22"), rw.due_shows(wed)); self.assertIn(("raid", "2026-12-22"), rw.due_shows(wed))
        self.assertIn(("weekly", "2026-12-22"), rw.due_shows(wed + dt.timedelta(days=1)))
        self.assertNotIn(("weekly", "2026-12-22"), rw.due_shows(wed + dt.timedelta(days=2)))
        self.assertEqual(rw.missed_step(True, False, None, mon_noon), "ok")
        self.assertEqual(rw.missed_step(False, True, None, mon_noon), "wait")
        self.assertEqual(rw.missed_step(False, False, None, mon_noon), "nudge")
        self.assertEqual(rw.missed_step(False, False, mon_noon - dt.timedelta(minutes=20), mon_noon), "wait")
        self.assertEqual(rw.missed_step(False, False, mon_noon - dt.timedelta(minutes=70), mon_noon), "alert")

    def test_alerts_from_before_the_show_job_find_their_show_in_the_plan(self):
        # Dec 22: alerts 226, 232 and 233 came from runs with no "Show:" job, so they stayed open after the alert posted.
        import io, zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z: z.writestr("publication.json", json.dumps({"episode_id": "goldcandle-113-alert-2026-12-21"}))
        class R: returncode = 0; stdout = buf.getvalue()
        with mock.patch.object(rw, "gh", return_value={"artifacts": [{"name": "show-plan", "id": 9, "expired": False}]}), \
             mock.patch.object(rw.subprocess, "run", return_value=R()):
            self.assertEqual(rw.plan_episode("x/y", 1), "goldcandle-113-alert-2026-12-21")
        with mock.patch.object(rw, "gh", return_value={"artifacts": []}):
            self.assertIsNone(rw.plan_episode("x/y", 1))

    def test_a_show_made_ahead_of_its_release_is_not_missed(self):
        arts = {"artifacts": [{"name": "goldcandle-live-daily-2026-12-22", "expired": False, "workflow_run": {"head_branch": "main"}}]}
        with mock.patch.object(rw, "gh", return_value=arts):
            self.assertTrue(rw.made("x/y", "daily", "2026-12-22"))
        with mock.patch.object(rw, "gh", return_value={"artifacts": [{**arts["artifacts"][0], "workflow_run": {"head_branch": "dev"}}]}):
            self.assertFalse(rw.made("x/y", "daily", "2026-12-22"))

    def test_the_queue_lists_what_was_due_picked_first(self):
        import show_pick as sp
        with tempfile.TemporaryDirectory() as t:
            out = pathlib.Path(t) / "eps"
            sp.write_queue(out, NOW, [(("news", "2026-12-22-w123"), "Barrow Deeps", None),
                                      (("daily", "2026-12-21"), "Gold News", NOW)])
            q = json.loads((pathlib.Path(t) / "show-queue.json").read_text())
            self.assertFalse(out.exists())   # never inside the episodes folder
        self.assertEqual([(x["kind"], x["key"], x["title"]) for x in q["queue"]], [("news", "2026-12-22", "Barrow Deeps"), ("daily", "2026-12-21", "Gold News")])

    def test_cancelled_and_review_runs_are_left_alone(self):
        self.assertEqual(rw.problems(run("completed", "cancelled"), [job("render", "completed", "cancelled")], NOW), [])
        self.assertFalse(rw.watched(run(branch="claude/goldcandle-no-clipping"), NOW))
        self.assertFalse(rw.watched(run(event="workflow_dispatch"), NOW))
        self.assertFalse(rw.watched(run("completed", "failure", updated=NOW - dt.timedelta(hours=3)), NOW))
        self.assertTrue(rw.watched(run("completed", "failure", updated=NOW - dt.timedelta(hours=1)), NOW))

    def test_time_for_one_retry(self):
        deadline = dt.datetime(2026, 12, 19, 5, 0, tzinfo=UTC)   # raid prep: midnight Toronto
        self.assertTrue(rw.time_for_retry(deadline, dt.datetime(2026, 12, 18, 21, 0, tzinfo=UTC), 95))
        self.assertFalse(rw.time_for_retry(deadline, dt.datetime(2026, 12, 19, 2, 0, tzinfo=UTC), 95))  # 3 h left, needs 3 h 40


class PickOrderTests(unittest.TestCase):
    def test_soonest_post_by_renders_first(self):
        import show_pick
        made = {"raid": "2026-12-18T13:00:00+00:00", "daily": "2026-12-18T13:00:00+00:00", "news": "2026-12-18T12:00:00+00:00"}

        def fake_run(cmd, **kw):
            if "media/wowhead.py" in cmd:   # a Wowhead story due a Short (Dec 21); its Post by is a day after it
                return mock.Mock(stdout='["2026-12-18-w5"]', stderr="", returncode=0)
            kind, out = cmd[cmd.index("--kind") + 1], pathlib.Path(cmd[cmd.index("--out") + 1])
            if kind in made:
                out.mkdir(parents=True, exist_ok=True)
                (out / "episode.json").write_text("{}")
                (out / "publication.json").write_text(json.dumps({"episode_id": f"goldcandle-113-{kind}-2026-12-18", "data_timestamp_utc": made[kind]}))
            return mock.Mock(stdout="", stderr="", returncode=0)

        with tempfile.TemporaryDirectory() as t, mock.patch.object(show_pick, "already_made", return_value=False), \
                mock.patch.object(show_pick.subprocess, "run", side_effect=fake_run), \
                mock.patch.object(show_pick.d, "datetime", wraps=dt.datetime) as fake_dt, \
                mock.patch.dict("os.environ", {"GITHUB_OUTPUT": f"{t}/out", "GITHUB_ENV": f"{t}/env"}), \
                mock.patch.object(sys, "argv", ["show_pick.py", "--out", f"{t}/eps"]):
            fake_dt.now.return_value = dt.datetime(2026, 12, 18, 18, 0, tzinfo=UTC); fake_dt.combine = dt.datetime.combine
            show_pick.main()
            out = pathlib.Path(f"{t}/out").read_text()
        # raid prep can only be made until 00:00 UTC tonight; the daily until 13:00 UTC tomorrow
        self.assertIn("kind=raid", out)

    def test_nerfs_render_first_newest_first(self):
        import show_pick
        stories = {"2026-12-21-w1": ("18:18", False), "2026-12-21-w2": ("18:59", True), "2026-12-21-w3": ("22:40", True)}
        def fake_run(cmd, **kw):
            if "media/wowhead.py" in cmd: return mock.Mock(stdout=json.dumps(list(stories)), stderr="", returncode=0)
            key, out = cmd[cmd.index("--key") + 1], pathlib.Path(cmd[cmd.index("--out") + 1])
            if key in stories:
                at = dt.datetime.fromisoformat(f"2026-12-21T{stories[key][0]}:00+00:00")
                out.mkdir(parents=True, exist_ok=True)
                (out / "episode.json").write_text(json.dumps({"key": key, "snapshot": at.timestamp(), "urgent": stories[key][1]}))
                (out / "publication.json").write_text(json.dumps({"episode_id": f"goldcandle-113-news-{key}", "data_timestamp_utc": at.isoformat()}))
            return mock.Mock(stdout="", stderr="", returncode=0)
        with tempfile.TemporaryDirectory() as t, mock.patch.object(show_pick, "already_made", return_value=False), \
                mock.patch.object(show_pick.subprocess, "run", side_effect=fake_run), \
                mock.patch.object(show_pick, "candidates", return_value=[("news", "2026-12-22")]), \
                mock.patch.object(show_pick.d, "datetime", wraps=dt.datetime) as fake_dt, \
                mock.patch.dict("os.environ", {"GITHUB_OUTPUT": f"{t}/out", "GITHUB_ENV": f"{t}/env"}), \
                mock.patch.object(sys, "argv", ["show_pick.py", "--out", f"{t}/eps"]):
            # The stories' times are fixed, so the clock is too (Dec 22: with the real clock, the non-urgent story's
            # make-by time passed at 18:18 UTC and it sorted first).
            fake_dt.now.return_value = dt.datetime(2026, 12, 21, 23, 0, tzinfo=UTC); fake_dt.combine = dt.datetime.combine
            fake_dt.fromisoformat = dt.datetime.fromisoformat
            show_pick.main()
            self.assertIn("SHOW_KEY=2026-12-21-w3", pathlib.Path(f"{t}/env").read_text())

    def test_a_second_short_with_the_same_title_the_same_day_is_skipped(self):
        # Dec 22: Wowhead stories w384328 and w384329 both came out as "New Forever hotfixes" (one fixed line).
        import show_pick
        stories = {"2026-12-22-w384327": "Rogue nerfs", "2026-12-22-w384328": "New Forever hotfixes", "2026-12-22-w384329": "New Forever hotfixes"}
        def fake_run(cmd, **kw):
            if "media/wowhead.py" in cmd: return mock.Mock(stdout=json.dumps(list(stories)), stderr="", returncode=0)
            key, out = cmd[cmd.index("--key") + 1], pathlib.Path(cmd[cmd.index("--out") + 1])
            if key in stories:
                out.mkdir(parents=True, exist_ok=True)
                (out / "episode.json").write_text(json.dumps({"key": key, "snapshot": 1, "urgent": True}))
                (out / "publication.json").write_text(json.dumps({"episode_id": f"goldcandle-113-news-{key}", "youtube": {"title": f"Blizzard News | {stories[key]} | Dec 22"},
                                                                  "data_timestamp_utc": "2026-12-22T20:00:00+00:00"}))
            return mock.Mock(stdout="", stderr="", returncode=0)
        def run(made):
            with tempfile.TemporaryDirectory() as t, mock.patch.object(show_pick, "already_made", side_effect=lambda k, key: key in made), \
                    mock.patch.object(show_pick, "made_title", side_effect=lambda k, key: f"Blizzard News | {stories[key]} | Dec 22"), \
                    mock.patch.object(show_pick.subprocess, "run", side_effect=fake_run), \
                    mock.patch.object(show_pick, "candidates", return_value=[("news", "2026-12-22")]), \
                    mock.patch.dict("os.environ", {"GITHUB_OUTPUT": f"{t}/out", "GITHUB_ENV": f"{t}/env"}), \
                    mock.patch.object(sys, "argv", ["show_pick.py", "--out", f"{t}/eps"]):
                show_pick.main()
                q = json.loads(pathlib.Path(f"{t}/show-queue.json").read_text())["queue"]
                return [x["story"] for x in q]
        self.assertEqual(run({"2026-12-22-w384329"}), ["2026-12-22-w384327"])   # the hotfixes Short is out: no second one
        picked = run(set())
        self.assertEqual(len(picked), 2); self.assertIn("2026-12-22-w384327", picked)

    def test_made_title_comes_from_the_runs_show_job(self):
        import show_pick
        def fake_run(cmd, **kw):
            path = cmd[2]
            if "artifacts?name=" in path: return mock.Mock(stdout="77\n", returncode=0)
            if "runs/77/jobs" in path: return mock.Mock(stdout="plan\nShow: news 2026-12-22-w384329 | Blizzard News |  New Forever hotfixes | WoW Forever, Dec 22\ncompose\n", returncode=0)
            return mock.Mock(stdout="", returncode=1)
        with mock.patch.object(show_pick.subprocess, "run", side_effect=fake_run), mock.patch.dict("os.environ", {"GITHUB_REPOSITORY": "o/r"}):
            self.assertEqual(show_pick.made_title("news", "2026-12-22-w384329"), "Blizzard News | New Forever hotfixes | WoW Forever, Dec 22")
            self.assertEqual(show_pick.made_title("news", "2026-12-22-w1"), "")

    def test_a_late_weekly_waits_for_todays_daily(self):
        # Kevin, Dec 23: "Daily first". The Dec 22 weekly is made only once the Dec 23 daily is.
        import show_pick
        def fake_run(cmd, **kw):
            if "media/wowhead.py" in cmd: return mock.Mock(stdout="[]", stderr="", returncode=0)
            kind, key, out = cmd[cmd.index("--kind") + 1], cmd[cmd.index("--key") + 1], pathlib.Path(cmd[cmd.index("--out") + 1])
            out.mkdir(parents=True, exist_ok=True)
            (out / "episode.json").write_text(json.dumps({"key": key}))
            (out / "publication.json").write_text(json.dumps({"episode_id": f"goldcandle-113-{kind}-{key}", "data_timestamp_utc": "2026-12-22T15:00:00+00:00"}))
            return mock.Mock(stdout="", stderr="", returncode=0)
        def pick(made, now):
            with tempfile.TemporaryDirectory() as t, mock.patch.object(show_pick, "already_made", side_effect=lambda k, key: (k, key) in made), \
                    mock.patch.object(show_pick.subprocess, "run", side_effect=fake_run), \
                    mock.patch.object(show_pick, "candidates", return_value=[("weekly", "2026-12-22"), ("daily", now.date().isoformat() if now.hour >= 13 else "2026-12-22")]), \
                    mock.patch.object(show_pick.d, "datetime", wraps=dt.datetime) as fake_dt, \
                    mock.patch.dict("os.environ", {"GITHUB_OUTPUT": f"{t}/out", "GITHUB_ENV": f"{t}/env"}), \
                    mock.patch.object(sys, "argv", ["show_pick.py", "--out", f"{t}/eps"]):
                fake_dt.now.return_value = now; fake_dt.combine = dt.datetime.combine; fake_dt.fromisoformat = dt.datetime.fromisoformat
                show_pick.main()
                env = pathlib.Path(f"{t}/env")
                return env.read_text() if env.exists() else ""
        early = dt.datetime(2026, 12, 23, 11, 0, tzinfo=UTC)
        self.assertEqual(pick({("daily", "2026-12-22")}, early), "")                       # before the daily: nothing, not the weekly
        later = dt.datetime(2026, 12, 23, 13, 0, tzinfo=UTC)
        self.assertIn("SHOW_KEY=2026-12-23", pick({("daily", "2026-12-22")}, later))       # the daily goes first
        self.assertIn("SHOW_KEY=2026-12-22", pick({("daily", "2026-12-22"), ("daily", "2026-12-23")}, later))   # then the weekly

    def test_wowhead_story_short_is_planned_from_eps_news(self):
        import show_pick
        def fake_run(cmd, **kw):
            if "media/wowhead.py" in cmd: return mock.Mock(stdout='["2026-12-21-w384317"]', stderr="", returncode=0)
            key, out = cmd[cmd.index("--key") + 1], pathlib.Path(cmd[cmd.index("--out") + 1])
            if key.endswith("-w384317"):
                out.mkdir(parents=True, exist_ok=True); (out / "episode.json").write_text(json.dumps({"key": key}))
                (out / "publication.json").write_text(json.dumps({"episode_id": f"goldcandle-113-news-{key}", "data_timestamp_utc": "2026-12-21T18:59:00+00:00"}))
            return mock.Mock(stdout="", stderr="", returncode=0)
        with tempfile.TemporaryDirectory() as t, mock.patch.object(show_pick, "already_made", return_value=False), \
                mock.patch.object(show_pick.subprocess, "run", side_effect=fake_run), \
                mock.patch.object(show_pick, "candidates", return_value=[("news", "2026-12-21")]), \
                mock.patch.dict("os.environ", {"GITHUB_OUTPUT": f"{t}/out", "GITHUB_ENV": f"{t}/env"}), \
                mock.patch.object(sys, "argv", ["show_pick.py", "--out", f"{t}/eps"]):
            show_pick.main()
            self.assertIn("kind=news", pathlib.Path(f"{t}/out").read_text())
            self.assertIn("SHOW_KEY=2026-12-21-w384317", pathlib.Path(f"{t}/env").read_text())
            self.assertEqual(sorted(x.name for x in pathlib.Path(f"{t}/eps").iterdir()), ["news"])
            self.assertEqual(json.loads((pathlib.Path(f"{t}/eps") / "news" / "episode.json").read_text())["key"], "2026-12-21-w384317")

    def kinds(self, *when):
        import show_pick
        return dict(show_pick.candidates(dt.datetime(*when, tzinfo=UTC)))

    def test_daily_is_due_at_7_30_am_toronto_from_dec_22(self):
        # Kevin, Dec 21: the day now ends at 12:00 UTC (7 AM Toronto), so the daily starts an hour sooner.
        self.assertEqual(self.kinds(2026, 12, 22, 12, 29)["daily"], "2026-12-21")
        self.assertEqual(self.kinds(2026, 12, 22, 12, 30)["daily"], "2026-12-22")
        self.assertEqual(self.kinds(2026, 12, 21, 12, 30)["daily"], "2026-12-20")   # the old 13:00 day before the switch
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "media"))
        import produce
        self.assertEqual((produce.day_hour("2026-12-21"), produce.day_hour("2026-12-22")), (13, 12))
        self.assertEqual(produce.key_for("daily", dt.datetime(2026, 12, 22, 12, 40, tzinfo=UTC)), "2026-12-22")
        self.assertEqual(produce.key_for("daily", dt.datetime(2026, 12, 22, 12, 10, tzinfo=UTC)), "2026-12-21")

    def test_shows_come_due_at_their_own_times(self):
        # Kevin, Dec 19: space the releases out. Friday Dec 18: daily 13:30 UTC, raid prep from 14:30 UTC (Dec 22: after
        # the daily, from the same recap, so it airs at noon Toronto while its prices are fresh).
        self.assertNotIn("raid", self.kinds(2026, 12, 18, 13, 30))
        self.assertEqual(self.kinds(2026, 12, 18, 13, 30)["daily"], "2026-12-18")
        self.assertEqual(self.kinds(2026, 12, 18, 14, 30)["raid"], "2026-12-18")
        # Friday 02:00 UTC used to make Thursday's raid prep too, a second copy hours before the real one.
        self.assertNotIn("raid", self.kinds(2026, 12, 18, 2, 0))
        self.assertNotIn("gap", self.kinds(2026, 12, 20, 0, 15))
        # The faction show reads the latest prices when it starts: Sunday 21:30 UTC (4:30 PM Toronto), airs at 7 PM.
        self.assertNotIn("gap", self.kinds(2026, 12, 20, 17, 30))
        self.assertIn("gap", self.kinds(2026, 12, 20, 21, 30))

    def test_alerts_and_news_have_their_hours_and_their_own_line(self):
        for hour in (0, 21, 23):
            self.assertLessEqual({"alert", "news", "daily"}, set(self.kinds(2026, 12, 19, hour, 0)))
        # Kevin, Dec 20: one alert per Eastern day, started 4 PM to 8 PM Eastern (21:00 to 01:00 UTC in winter).
        for hour in (1, 5, 14, 20): self.assertNotIn("alert", self.kinds(2026, 12, 19, hour, 59))
        self.assertEqual(self.kinds(2026, 12, 22, 0, 30)["alert"], "2026-12-21")
        flow = (HERE.parent / ".github/workflows/goldcandle-studio3d-show.yml").read_text(encoding="utf-8")
        group = next(l for l in flow.splitlines() if l.strip().startswith("group: studio3d-show-"))
        # Two lines (ROADMAP F18): alerts and news in one, everything else in the other, one line with the switch off.
        self.assertIn("vars.GOLDCANDLE_TWO_LINES != 'off'", group); self.assertIn("&& 'auto-news' || 'auto')", group)

    def test_a_show_that_ends_today_goes_before_one_that_can_wait(self):
        import show_pick
        now = dt.datetime(2026, 12, 22, 18, 0, tzinfo=UTC); late = now + dt.timedelta(days=7)
        midnight = dt.datetime(2026, 12, 23, tzinfo=UTC); soon = now + dt.timedelta(hours=2)
        self.assertEqual(show_pick.make_by(now, "weekly", late), midnight)
        self.assertEqual(show_pick.make_by(now, "daily", late), late)
        self.assertEqual(show_pick.make_by(now, "alert", soon), soon)


class AlreadyMadeTests(unittest.TestCase):
    def made(self, events, fail=False):
        import show_pick
        def gh(cmd, **kw):
            path = cmd[2]
            out = " ".join(events) if "artifacts" in path else events[path.rsplit("/", 1)[1]]
            return mock.Mock(returncode=1 if fail else 0, stdout=out, stderr="")
        with mock.patch.object(show_pick.subprocess, "run", gh), mock.patch.dict("os.environ", {"GITHUB_REPOSITORY": "o/r"}):
            return show_pick.already_made("daily", "2026-12-19")

    def test_a_sample_on_main_does_not_block_the_real_show(self):
        self.assertFalse(self.made({}))
        self.assertFalse(self.made({"1": "workflow_dispatch"}))
        self.assertTrue(self.made({"1": "workflow_dispatch", "2": "repository_dispatch"}))
        self.assertTrue(self.made({"2": "schedule"}))
        self.assertTrue(self.made({"2": "schedule"}, fail=True))   # can't tell: no second copy


class NewsListTests(unittest.TestCase):
    """Kevin, Dec 23: a news Short that lists changes says every one, or the render stops (show_script.check) and he gets
    the render alert, instead of a Short with changes missing. Built from the Dragonbreath article saved in media/fixtures."""
    def episode(self):
        import news, wowhead
        from produce import base_episode, speech_gold
        key = "2026-12-22-w384329"; t = "Nerfs to Dragonbreath Chili and Oil Consumables in WoW: Forever"
        s = dict(title=t, text=t + ". There are some nerfs to Dragonbreath Chili and Oil consumables in WoW: Forever.",
                 link="https://www.wowhead.com/news=384329/x", cats=["Forever"], at=dt.datetime(2026, 12, 22, 20, 31, tzinfo=UTC))
        s.update(wowhead.topic(s))
        page = (HERE.parent / "media" / "fixtures" / f"wowhead-article-{key}.html").read_text()
        return news.wowhead_episode(s, {}, {}, key, base_episode, speech_gold, {"posts": []}, {}.get, article=wowhead.article_parts(page))

    def test_every_listed_change_is_said(self):
        import show_script as S
        eps = {"news": self.episode()}
        show = S.build(eps)
        S.check(show, eps)
        said = " ".join(b["voice"] for b in show["beats"])
        for name in ("Shadow Bolt", "Arcane Detonation", "Venomhide Poison", "Chain Lightning"):
            self.assertIn(name, said)
        # script research idea 2 (Dec 23): old coefficients ("was 0.269") stay on the card's rows, not in the voice
        self.assertNotIn("0.269", said)
        self.assertIn("was 0.269", [r["label"] for sc in eps["news"]["scenes"] for r in sc.get("rows", [])])

    def test_a_dropped_change_stops_the_render(self):
        import show_script as S
        eps = {"news": self.episode()}
        show = S.build(eps)
        show["beats"] = [b for b in show["beats"] if "Eight more effects" not in b["voice"]]
        with self.assertRaisesRegex(ValueError, "drops listed changes"):
            S.check(show, eps)


class SkippedShowTests(unittest.TestCase):
    """Kevin, Dec 23: "make sure nothing gets bug/frozen stopped". The Dec 22 weekly was refused as "not reset day" every
    hour from midnight on and nobody heard; now a scheduled show still skipped two hours past its normal start alerts."""
    def setUp(self):
        import show_pick as P
        self.P = P

    def test_when_a_skip_is_overdue(self):
        P = self.P
        wed = dt.datetime(2026, 12, 23, 6, 0, tzinfo=UTC)
        self.assertTrue(P.skip_overdue("weekly", "2026-12-22", wed))          # Tuesday's weekly, the morning after
        self.assertFalse(P.skip_overdue("weekly", "2026-12-23", wed))         # not a reset day
        self.assertFalse(P.skip_overdue("raid", "2026-12-23", wed))           # raid prep is Tuesday and Friday
        self.assertFalse(P.skip_overdue("daily", "2026-12-23", wed.replace(hour=14)))   # 12:30 start, under two hours
        self.assertTrue(P.skip_overdue("daily", "2026-12-23", wed.replace(hour=15)))
        self.assertFalse(P.skip_overdue("news", "2026-12-23", wed.replace(hour=23)))    # news can rightly have nothing
        self.assertFalse(P.skip_overdue("daily", "2026-12-18", wed))          # older than three days

    def test_reason_is_produce_own_words(self):
        self.assertEqual(self.P.skip_reason("planning weekly\nNo episode scheduled today\n", ""), "No episode scheduled today")
        self.assertEqual(self.P.skip_reason("", "Traceback\nKeyError: 'items'"), "KeyError: 'items'")

    def test_one_issue_then_a_note_per_new_reason(self):
        P, calls, issues = self.P, [], []
        def gh(*args, body=None):
            calls.append(args)
            if args[0].endswith("per_page=50"): return issues
            if args[0].endswith("/issues") and body:
                issues.append({"number": 9, "body": json.loads(body)["body"], "state": "open"}); return {}
            if "comments?" in args[0]: return [{"body": c[2]} for c in calls if len(c) > 2 and "comments" in c[0] and c[1] == "-f"]
            return {}
        wed = dt.datetime(2026, 12, 23, 6, 0, tzinfo=UTC)
        with mock.patch.dict("os.environ", {"GITHUB_REPOSITORY": "o/r"}):
            self.assertEqual(P.skip_alert("weekly", "2026-12-22", "No episode scheduled today", wed, gh), "opened")
            self.assertIn("No episode scheduled today", issues[0]["body"])
            self.assertEqual(P.skip_alert("weekly", "2026-12-22", "No episode scheduled today", wed, gh), "known")
            self.assertEqual(P.skip_alert("weekly", "2026-12-22", "KeyError: 'items'", wed, gh), "noted")
            self.assertEqual(P.skip_alert("weekly", "2026-12-23", "No episode scheduled today", wed, gh), "")


class PipelineWatchTests(unittest.TestCase):
    """Kevin, Dec 23: every automatic pipeline is watched; one alert while it is late or stuck, closed once it works."""
    def test_open_once_and_close_when_ok(self):
        rows = [{"file": "goldcandle-media.yml", "name": "Recaps", "state": "late", "note": "x", "last_ok": ""},
                {"file": "goldcandle-shows-feed.yml", "name": "Feed", "state": "ok", "note": "", "last_ok": "t"},
                {"file": "goldcandle-render-watch.yml", "name": "Watch", "state": "late", "note": "x", "last_ok": ""},
                {"file": "goldcandle-catch-up.yml", "name": "Catch-up", "state": "unknown", "note": "", "last_ok": ""}]
        self.assertEqual([(a, r["file"]) for a, r, _ in rw.pipeline_steps(rows, [])], [("open", "goldcandle-media.yml")])
        issues = [{"number": 5, "body": "x <!-- pipeline-health file=goldcandle-media.yml -->"},
                  {"number": 6, "body": "<!-- pipeline-health file=goldcandle-shows-feed.yml -->"}]
        self.assertEqual([(a, r["file"], i["number"]) for a, r, i in rw.pipeline_steps(rows, issues)],
                         [("close", "goldcandle-shows-feed.yml", 6)])


class WatchCheckoutTests(unittest.TestCase):
    """Dec 24: render_watch.py began to import media/live_day.py, which its workflow doesn't check out, so every check stopped at
    the import while the job said success. A failed show would not have been started again."""
    WF = HERE.parent / ".github" / "workflows" / "goldcandle-render-watch.yml"

    def test_everything_it_loads_is_checked_out(self):
        text = self.WF.read_text(); block = text.split("sparse-checkout: |", 1)[1].split("sparse-checkout-cone-mode", 1)[0]
        files = block.split()
        with tempfile.TemporaryDirectory() as t:
            for f in files:
                src = HERE.parent / f
                if src.exists(): (pathlib.Path(t) / f).parent.mkdir(parents=True, exist_ok=True); shutil.copy(src, pathlib.Path(t) / f)
            r = subprocess.run([sys.executable, "studio3d/render_watch.py", "--help"], cwd=t, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-400:])

    def test_an_error_fails_the_job(self):
        self.assertIn("shell: bash", self.WF.read_text())


class MaintenanceTuesdayTests(unittest.TestCase):
    """Kevin, Dec 24: Week in Gold is up during the Tuesday maintenance (10 to 11 AM Toronto) and Semaine en Or at noon. "Start
    weeklies later": from Dec 29 they start at 6:35 and 8:35 AM Toronto (11:35 and 13:35 UTC in winter)."""
    TUE = "2026-12-29"

    def night(self, now, made=(), built="", news=(), urgent=False, has=("daily", "weekly")):
        """(picked kind and key, produce.py calls, what was kept for the next run) of a run at `now`."""
        import live_day, show_pick, weekly_early
        calls = []
        def fake_run(cmd, **kw):
            if "media/wowhead.py" in cmd: return mock.Mock(stdout=json.dumps(list(news)), stderr="", returncode=0)
            kind, key, out = cmd[cmd.index("--kind") + 1], cmd[cmd.index("--key") + 1], pathlib.Path(cmd[cmd.index("--out") + 1])
            fr = "--lang" in cmd; calls.append((kind, key + ("-fr" if fr else ""), "--recap" in cmd))
            if kind in has or (kind == "news" and "-w" in key):
                out.mkdir(parents=True, exist_ok=True)
                (out / "episode.json").write_text(json.dumps({"key": key, "urgent": urgent and kind == "news", "snapshot": now.timestamp()}))
                stamp = "2026-12-29T11:00:00+00:00" if kind == "weekly" else (now - dt.timedelta(hours=1)).isoformat()
                (out / "publication.json").write_text(json.dumps({"episode_id": f"goldcandle-113-{kind}-{key}", "data_timestamp_utc": stamp}))
            return mock.Mock(stdout="", stderr="", returncode=0)
        def build(key, out, at):
            if not built: pathlib.Path(out).write_text("{}")
            return built
        with tempfile.TemporaryDirectory() as t, mock.patch.object(show_pick, "already_made", side_effect=lambda k, key: (k, key) in made), \
                mock.patch.object(show_pick, "made_title", return_value=""), \
                mock.patch.object(show_pick, "already_posted", return_value=False), mock.patch.object(show_pick, "skip_alert"), \
                mock.patch.object(show_pick, "source_alert"), mock.patch.object(show_pick.subprocess, "run", side_effect=fake_run), \
                mock.patch.object(weekly_early.recap_file, "__defaults__", (lambda key: None, build)), \
                mock.patch.object(live_day.recap_file, "__defaults__", (lambda key, out, at: "not in this test",)), \
                mock.patch.object(show_pick.d, "datetime", wraps=dt.datetime) as fake_dt, \
                mock.patch.dict("os.environ", {"GITHUB_OUTPUT": f"{t}/out", "GITHUB_ENV": f"{t}/env", "GOLDCANDLE_FRENCH_WEEKLY": "on"}), \
                mock.patch.object(sys, "argv", ["show_pick.py", "--out", f"{t}/eps"]):
            fake_dt.now.return_value = now; fake_dt.combine = dt.datetime.combine; fake_dt.fromisoformat = dt.datetime.fromisoformat
            show_pick.main()
            env = pathlib.Path(f"{t}/env").read_text() if pathlib.Path(f"{t}/env").exists() else ""
            key = next((l.split("=")[1] for l in env.splitlines() if l.startswith("SHOW_KEY=")), "")
            kind = next(l.split("=")[1] for l in pathlib.Path(f"{t}/out").read_text().splitlines() if l.startswith("kind="))
            return (kind, key), calls, "WEEKLY_RECAP_KEY=" + self.TUE in env

    def at(self, h, m=46, day=29): return dt.datetime(2026, 12, day, h, m, tzinfo=UTC)

    OLD = {("daily", "2026-12-28"), ("weekly", "2026-12-22"), ("weekly", "2026-12-22-fr")}

    def test_the_english_weekly_starts_at_6_35_from_the_early_week(self):
        pick, calls, kept = self.night(self.at(11), made=self.OLD)
        self.assertEqual(pick, ("weekly", self.TUE)); self.assertIn(("weekly", self.TUE, True), calls); self.assertTrue(kept)
        for before in (self.at(5), self.at(10), self.at(11, 6)):       # nothing of it is planned before
            pick, calls, _ = self.night(before, made=self.OLD)
            self.assertEqual(pick, ("", "")); self.assertFalse([c for c in calls if c[1].startswith(self.TUE) and c[0] == "weekly"])

    def test_the_french_weekly_starts_at_8_35_once_the_english_one_is_made(self):
        done = self.OLD | {("weekly", self.TUE)}; fr = ("weekly", self.TUE + "-fr")
        self.assertEqual(self.night(self.at(13, 6), made=done)[0], ("", ""))
        pick, calls, _ = self.night(self.at(13), made=done)
        self.assertEqual(pick, fr); self.assertIn((*fr, True), calls)
        self.assertEqual(self.night(self.at(14, 6), made=self.OLD)[0], ("weekly", self.TUE))      # the English one first, however late

    def test_a_late_weekly_is_still_made_once(self):
        # Kevin, Dec 24: "make sure shows are not skipped even if they dont start on time"
        fr = ("weekly", self.TUE + "-fr"); day = {("daily", self.TUE), ("raid", self.TUE)}
        for now in (self.at(15), self.at(19), self.at(3, day=30), self.at(15, day=30), self.at(3, day=31)):
            daily = {("daily", "2026-12-30")} if now.day > 29 else set()
            self.assertEqual(self.night(now, made=self.OLD | day | daily)[0], ("weekly", self.TUE), now)
        done = self.OLD | day | {("weekly", self.TUE)}
        for now in (self.at(17), self.at(1, day=30), self.at(12, day=30), self.at(3, day=31), self.at(15, day=31)):
            self.assertEqual(self.night(now, made=done)[0], fr, now)
            self.assertNotEqual(self.night(now, made=done | {fr})[0][0], "weekly", now)           # made once, whatever the window
        # an English one that can't be made doesn't take the French one down with it after noon
        import show_pick
        noon = self.at(17, 6)
        self.assertEqual(show_pick.french_ready(noon, fr[1], self.OLD, [], on=True), "")
        self.assertIn("isn't made", show_pick.french_ready(self.at(16), fr[1], self.OLD, [], on=True))
        self.assertIn("English show", show_pick.french_ready(noon, fr[1], self.OLD, [("weekly",)], on=True))

    def test_urgent_news_first_but_only_one_before_the_weekly(self):
        kw = dict(made=self.OLD, news=["2026-12-29-w9"]); news = ("news", "2026-12-29-w9")
        self.assertEqual(self.night(self.at(11), urgent=True, **kw)[0], news)
        self.assertEqual(self.night(self.at(11), **kw)[0], ("weekly", self.TUE))
        self.assertEqual(self.night(self.at(12), urgent=True, **kw)[0], ("weekly", self.TUE))                 # an hour late: it goes first
        fr = dict(made=self.OLD | {("weekly", self.TUE)}, news=["2026-12-29-w9"])
        self.assertEqual(self.night(self.at(13), **fr)[0], ("weekly", self.TUE + "-fr"))                      # noon is a set minute too
        self.assertEqual(self.night(self.at(13), urgent=True, **fr)[0], news)
        self.assertEqual(self.night(self.at(17, 6), **fr)[0], news)                                           # after noon: English first again

    def test_a_late_show_of_the_day_before_waits_for_the_weekly(self):
        import show_pick
        by = lambda h, day: self.at(h, day=day)
        due = [(0, by(22, 28), 1, 3, 0, "daily", "2026-12-28"), (1, by(11, 29), 1, 2, 0, "weekly", self.TUE)]
        self.assertEqual(show_pick.tuesday_first(due, self.at(11), set())[0][-2], "weekly")
        self.assertEqual(show_pick.tuesday_first(due, self.at(15), set())[0][-2], "daily")                     # past its time: the usual order

    def test_without_the_early_week_the_published_recap_is_used_as_before(self):
        late = "the newest prices are 1 h before the week's end"
        pick, calls, kept = self.night(self.at(11), made=self.OLD, built=late)
        self.assertEqual((pick, kept), (("", ""), False)); self.assertFalse([c for c in calls if c[0] == "weekly"])
        pick, calls, _ = self.night(self.at(15), made=self.OLD | {("daily", self.TUE), ("raid", self.TUE)}, built=late)
        self.assertEqual(pick, ("weekly", self.TUE)); self.assertIn(("weekly", self.TUE, False), calls)

    def test_this_weeks_french_episode_is_untouched(self):
        # The first public Semaine en Or (week of Dec 22) is made in the night of Dec 24 to 25, from the published recap.
        pick, calls, _ = self.night(self.at(2, 29, day=25), made={("daily", "2026-12-24"), ("weekly", "2026-12-22")})
        self.assertEqual(pick, ("weekly", "2026-12-22-fr")); self.assertIn(("weekly", "2026-12-22-fr", False), calls)

    def test_the_watch_starts_a_missing_weekly_again_20_minutes_after_its_time(self):
        import show_pick
        en, fr = ("weekly", self.TUE), ("weekly", self.TUE + "-fr")
        with mock.patch.dict("os.environ", {"GOLDCANDLE_FRENCH_WEEKLY": "on"}):
            self.assertNotIn(en, rw.due_shows(self.at(15, 9))); self.assertIn(en, rw.due_shows(self.at(15, 10)))
            self.assertNotIn(fr, rw.due_shows(self.at(17, 19))); self.assertIn(fr, rw.due_shows(self.at(17, 20)))
            self.assertIn(fr, rw.due_shows(self.at(12, day=31)))
            self.assertNotIn(("weekly", "2026-12-22-fr"), rw.due_shows(dt.datetime(2026, 12, 24, 12, tzinfo=UTC)))
        self.assertNotIn(fr, rw.due_shows(self.at(18)))      # switched off
        self.assertEqual(show_pick.latest_start("weekly", self.TUE), self.at(12, 35))


class EveningShowTests(unittest.TestCase):
    """Kevin, Dec 24: the daily, raid prep and faction show start in the afternoon and evening with the newest prices
    (media/live_day.py) and post when finished."""
    FRI = "2026-12-25"

    def pick(self, now, made=(), why="", news=(), has=("daily", "raid", "gap", "alert", "news"), posted=(), line="all"):
        """(picked kind and key, produce.py calls: kind, key, whether it read the live day)."""
        import live_day, show_pick
        calls = []
        def fake_run(cmd, **kw):
            if "media/wowhead.py" in cmd: return mock.Mock(stdout=json.dumps(list(news)), stderr="", returncode=0)
            kind, key, out = cmd[cmd.index("--kind") + 1], cmd[cmd.index("--key") + 1], pathlib.Path(cmd[cmd.index("--out") + 1])
            calls.append((kind, key, "--live" in cmd))
            if kind in has and (kind != "news" or "-w" in key):
                out.mkdir(parents=True, exist_ok=True)
                (out / "episode.json").write_text(json.dumps({"key": key, "urgent": kind == "news", "snapshot": now.timestamp()}))
                (out / "publication.json").write_text(json.dumps({"episode_id": f"goldcandle-113-{kind}-{key}", "data_timestamp_utc": now.isoformat()}))
            return mock.Mock(stdout="", stderr="", returncode=0)
        def build(key, out, at):
            if not why: pathlib.Path(out).write_text("{}")
            return why
        with tempfile.TemporaryDirectory() as t, mock.patch.object(show_pick, "already_made", side_effect=lambda k, key: (k, key) in made), \
                mock.patch.object(show_pick, "already_posted", side_effect=lambda k, key: (k, key) in posted), \
                mock.patch.object(show_pick, "weekly_args", side_effect=lambda k, n, o: ([], "")), \
                mock.patch.object(show_pick, "made_title", return_value=""), mock.patch.object(show_pick, "skip_alert"), \
                mock.patch.object(show_pick, "source_alert"), mock.patch.object(show_pick.subprocess, "run", side_effect=fake_run), \
                mock.patch.object(live_day.recap_file, "__defaults__", (build,)), \
                mock.patch.object(show_pick.d, "datetime", wraps=dt.datetime) as fake_dt, \
                mock.patch.dict("os.environ", {"GITHUB_OUTPUT": f"{t}/out", "GITHUB_ENV": f"{t}/env", "GOLDCANDLE_FRENCH_WEEKLY": "off"}), \
                mock.patch.object(sys, "argv", ["show_pick.py", "--out", f"{t}/eps", "--line", line]):
            fake_dt.now.return_value = now; fake_dt.combine = dt.datetime.combine; fake_dt.fromisoformat = dt.datetime.fromisoformat
            show_pick.main()
            env = pathlib.Path(f"{t}/env").read_text() if pathlib.Path(f"{t}/env").exists() else ""
            key = next((l.split("=")[1] for l in env.splitlines() if l.startswith("SHOW_KEY=")), "")
            return (next(l.split("=")[1] for l in pathlib.Path(f"{t}/out").read_text().splitlines() if l.startswith("kind=")), key), calls

    def tor(self, h, m=46, day=25):
        import live_day
        return dt.datetime(2026, 12, day, h, m, tzinfo=live_day.TORONTO).astimezone(UTC)

    OLD = {("weekly", "2026-12-22"), ("daily", "2026-12-24")}

    def test_a_friday(self):
        for h in (7, 9, 12):   # nothing in the morning any more
            pick, calls = self.pick(self.tor(h), made=self.OLD)
            self.assertEqual(pick, ("", "")); self.assertFalse([c for c in calls if c[0] in ("daily", "raid")])
        pick, calls = self.pick(self.tor(14), made=self.OLD)
        self.assertEqual(pick, ("raid", self.FRI)); self.assertIn(("raid", self.FRI, True), calls)
        raid = self.OLD | {("raid", self.FRI)}
        self.assertEqual(self.pick(self.tor(16, 6), made=raid)[0], ("alert", self.FRI))
        # the daily goes before an alert and urgent news that are due with it
        pick, calls = self.pick(self.tor(17), made=raid, news=["2026-12-25-w9"])
        self.assertEqual(pick, ("daily", self.FRI)); self.assertIn(("daily", self.FRI, True), calls)
        self.assertEqual(self.pick(self.tor(20, 30), made=raid)[0], ("daily", self.FRI))   # past midnight UTC it is still Friday's

    def test_two_lines_never_pick_the_same_show(self):
        # ROADMAP F18: at 5:46 PM the daily, an alert and a Wowhead story are all due; each line takes its own.
        now, story = self.tor(17), "2026-12-25-w9"
        got, calls = self.pick(now, self.OLD, news=(story,), line="shows")
        self.assertIn(got[0], ("daily", "raid")); self.assertFalse({"alert", "news"} & {k for k, *_ in calls})
        got, calls = self.pick(now, self.OLD, news=(story,), line="news")
        self.assertIn(got[0], ("alert", "news")); self.assertFalse({"daily", "raid", "gap", "weekly"} & {k for k, *_ in calls})

    def test_no_show_is_skipped_for_starting_late(self):
        """Kevin, Dec 24: "make sure shows are not skipped even if they dont start on time"."""
        SAT = "2026-12-26"; raid, daily = ("raid", self.FRI), ("daily", self.FRI)
        # nothing could start all Friday: at midnight and in the morning both are still made, one after the other, before news
        news = ["2026-12-26-w9"]
        for h in (0, 3, 9, 14):
            pick, calls = self.pick(self.tor(h, 10, day=26), made=self.OLD, news=news)
            self.assertEqual(pick, daily, h); self.assertIn((*daily, True), calls); self.assertIn((*raid, True), calls)
            self.assertEqual(self.pick(self.tor(h, 10, day=26), made=self.OLD | {daily}, news=news)[0], raid, h)
        # late the same evening, past raid time: raid prep first, then the daily
        self.assertEqual(self.pick(self.tor(22), made=self.OLD)[0], raid)
        self.assertEqual(self.pick(self.tor(23), made=self.OLD | {raid})[0], daily)
        # once made, never again, and the next day's own show comes at its time
        done = self.OLD | {raid, daily}
        self.assertEqual(self.pick(self.tor(9, day=26), made=done, has=("daily", "raid"))[0], ("", ""))
        self.assertEqual(self.pick(self.tor(17, day=26), made=done, has=("daily", "raid"))[0], ("daily", SAT))
        # a whole day down: Saturday's takes the place of Friday's at 5:35 PM, never both with the same prices
        _, calls = self.pick(self.tor(17, day=26), made=self.OLD | {raid}, has=("daily",))
        self.assertEqual([c[:2] for c in calls if c[0] == "daily"], [("daily", SAT)])
        # raid prep two days late still goes out, but then behind today's daily and news
        late = self.OLD | {daily, ("daily", SAT)}
        self.assertEqual(self.pick(self.tor(9, day=27), made=late, has=("raid",))[0], raid)
        self.assertEqual(self.pick(self.tor(9, day=27), made=late, news=["2026-12-27-w9"], has=("raid", "news"))[0], ("news", "2026-12-27-w9"))
        self.assertEqual(self.pick(self.tor(17, day=27), made=late, has=("raid", "daily"))[0], ("daily", "2026-12-27"))

    def test_a_show_left_from_monday_waits_for_the_tuesday_weekly(self):
        import live_day, show_pick
        TUE = dt.datetime(2026, 12, 29, 11, 46, tzinfo=UTC)   # 6:46 AM Toronto
        self.assertEqual(show_pick.turn("daily", "2026-12-28", TUE), 0)
        pick, _ = self.pick(TUE, made={("daily", "2026-12-27"), ("gap", "2026-12-27")}, has=("daily", "weekly"))
        self.assertEqual(pick, ("weekly", "2026-12-29"))
        pick, _ = self.pick(TUE, made={("weekly", "2026-12-29")}, has=("daily", "weekly"))
        self.assertEqual(pick, ("daily", "2026-12-28"))

    def test_posted_is_made_even_when_its_file_is_gone(self):
        pick, calls = self.pick(self.tor(9, day=26), made=self.OLD, posted={("raid", self.FRI), ("daily", self.FRI)}, has=("daily", "raid"))
        self.assertEqual(pick, ("", "")); self.assertFalse([c for c in calls if c[0] in ("daily", "raid")])

    def test_a_show_that_cannot_be_made_is_never_silent(self):
        import show_pick
        for kind, key, day in (("daily", self.FRI, 25), ("raid", self.FRI, 25), ("gap", "2026-12-27", 27)):
            start = {"daily": 17, "raid": 14, "gap": 15}[kind]
            self.assertFalse(show_pick.skip_overdue(kind, key, self.tor(start, 50, day=day)))
            self.assertTrue(show_pick.skip_overdue(kind, key, self.tor(start + 2, 50, day=day)))
            self.assertTrue(show_pick.skip_overdue(kind, key, self.tor(9, day=day + 1)))   # still told the next morning
            posts = []
            def gh(*a, body=None):
                if body: posts.append(json.loads(body))
                return []
            with mock.patch.dict("os.environ", {"GITHUB_REPOSITORY": "k/r"}):
                self.assertEqual(show_pick.skip_alert(kind, key, "the newest prices are too old", self.tor(23, day=day), gh), "opened")
            self.assertIn(show_pick.SHOW_NAMES[kind], posts[0]["title"]); self.assertIn("as soon as it can be", posts[0]["body"])

    def test_a_sunday_faction_show_then_the_daily(self):
        SUN = "2026-12-27"
        self.assertEqual(self.pick(self.tor(15, day=27), made=self.OLD, has=("gap", "daily"))[0], ("gap", SUN))
        self.assertEqual(self.pick(self.tor(17, day=27), made=self.OLD | {("gap", SUN)}, has=("gap", "daily"))[0], ("daily", SUN))
        self.assertEqual(self.pick(self.tor(19, 30, day=27), made=self.OLD | {("daily", SUN)}, has=("gap", "daily"))[0], ("gap", SUN))   # Monday in UTC

    def test_no_show_from_old_prices(self):
        pick, calls = self.pick(self.tor(17), made=self.OLD | {("raid", self.FRI)}, why="the newest prices are from 9 AM", has=("daily",))
        self.assertEqual(pick, ("", "")); self.assertFalse([c for c in calls if c[0] == "daily"])

    def test_the_last_morning_daily_is_untouched(self):
        pick, calls = self.pick(self.tor(7, day=24), made={("weekly", "2026-12-22"), ("daily", "2026-12-23")}, has=("daily",))
        self.assertEqual(pick, ("daily", "2026-12-24")); self.assertIn(("daily", "2026-12-24", False), calls)

    def test_a_late_weekly_does_not_wait_all_day_for_the_evening_daily(self):
        pick, _ = self.pick(self.tor(9, day=30), made={("daily", "2026-12-29")}, has=("daily",))
        self.assertEqual(pick, ("", ""))   # has no weekly: only checks that nothing else is taken
        _, calls = self.pick(self.tor(9, day=30), made={("daily", "2026-12-29")})
        self.assertIn("weekly", [c[0] for c in calls])

    def test_the_watch(self):
        due = lambda *a, **k: rw.due_shows(self.tor(*a, **k))
        self.assertNotIn(("daily", self.FRI), due(20, 49)); self.assertIn(("daily", self.FRI), due(20, 50))
        self.assertIn(("raid", self.FRI), due(17, 50)); self.assertIn(("raid", self.FRI), due(22, 0))
        self.assertIn(("daily", self.FRI), due(0, 59, day=26)); self.assertIn(("daily", self.FRI), due(9, 0, day=26))
        self.assertNotIn(("daily", self.FRI), due(17, 35, day=26)); self.assertIn(("raid", self.FRI), due(9, 0, day=28))   # until the next one
        self.assertNotIn(("raid", self.FRI), due(14, 35, day=29))
        import show_pick
        self.assertEqual(show_pick.latest_start("daily", self.FRI), self.tor(19, 35))


class ScheduledFirstTests(unittest.TestCase):
    """Dec 22: the weekly (due 15:30 UTC) lost to raid prep, then to two news Shorts, and sat until its day ended. A
    scheduled show counts as due two hours after its normal start at the latest, so urgent news can't keep jumping it."""
    def test_latest_start(self):
        import show_pick as P
        self.assertEqual(P.latest_start("weekly", "2026-12-22"), dt.datetime(2026, 12, 22, 17, 30, tzinfo=UTC))
        self.assertEqual(P.latest_start("daily", "2026-12-23"), dt.datetime(2026, 12, 23, 14, 30, tzinfo=UTC))
        self.assertIsNone(P.latest_start("news", "2026-12-22-w384329"))

    def test_late_weekly_goes_before_urgent_news(self):
        # Dec 22, 20:02 UTC: the weekly (normal start 15:30) was waiting when the Dragonbreath nerfs news came in
        import show_pick
        def fake_run(cmd, **kw):
            if "media/wowhead.py" in cmd:
                return mock.Mock(stdout='["2026-12-22-w384329"]', stderr="", returncode=0)
            kind, out = cmd[cmd.index("--kind") + 1], pathlib.Path(cmd[cmd.index("--out") + 1])
            if kind in ("weekly", "news") and (kind == "weekly" or "-w" in str(out)):
                out.mkdir(parents=True, exist_ok=True)
                (out / "episode.json").write_text(json.dumps({"urgent": kind == "news", "snapshot": 1797969000}))
                (out / "publication.json").write_text(json.dumps({"episode_id": f"goldcandle-113-{kind}-2026-12-22", "title": kind,
                                                                  "data_timestamp_utc": "2026-12-22T15:30:00+00:00"}))
            return mock.Mock(stdout="", stderr="", returncode=0)
        with tempfile.TemporaryDirectory() as t, mock.patch.object(show_pick, "already_made", return_value=False), \
                mock.patch.object(show_pick, "made_title", return_value=""), \
                mock.patch.object(show_pick, "source_alert"), mock.patch.object(show_pick, "skip_alert"), \
                mock.patch.object(show_pick.subprocess, "run", side_effect=fake_run), \
                mock.patch.object(show_pick.d, "datetime", wraps=dt.datetime) as fake_dt, \
                mock.patch.dict("os.environ", {"GITHUB_OUTPUT": f"{t}/out", "GITHUB_ENV": f"{t}/env"}), \
                mock.patch.object(sys, "argv", ["show_pick.py", "--out", f"{t}/eps"]):
            fake_dt.now.return_value = dt.datetime(2026, 12, 22, 20, 2, tzinfo=UTC); fake_dt.combine = dt.datetime.combine
            show_pick.main()
            out = pathlib.Path(f"{t}/out").read_text()
        self.assertIn("kind=weekly", out)


if __name__ == "__main__":
    unittest.main()
