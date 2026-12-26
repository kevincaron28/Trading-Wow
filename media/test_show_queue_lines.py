"""The two lines of live shows: scheduled shows, and price alerts with news (media/show_queue_lines.py, ROADMAP F18)."""
import datetime as dt
import os
import pathlib
import sys
import unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "studio3d")]
import render_watch as rw   # noqa: E402
import show_queue_lines as Q   # noqa: E402
import show_status as ss   # noqa: E402

NOW = dt.datetime(2026, 12, 26, 23, 0, tzinfo=dt.timezone.utc)


def iso(hours_ago): return (NOW - dt.timedelta(hours=hours_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


def run(i, title="collector-check", status="completed", conclusion="success", hours_ago=1.0, event="repository_dispatch"):
    return {"id": i, "run_number": i, "run_attempt": 1, "display_title": title, "status": status, "conclusion": conclusion if status == "completed" else None,
            "event": event, "head_branch": "main", "created_at": iso(hours_ago), "run_started_at": iso(hours_ago), "updated_at": iso(hours_ago),
            "html_url": f"https://github.com/x/y/actions/runs/{i}"}


def job(name, conclusion=None, status="completed"): return {"name": name, "status": status, "conclusion": conclusion}


@mock.patch.dict(os.environ, {"GOLDCANDLE_TWO_LINES": ""})
class Lines(unittest.TestCase):
    def test_every_kind_is_in_exactly_one_line(self):
        for kind in ("alert", "raid", "weekly", "daily", "news", "gap"):
            self.assertEqual([Q.has(l, kind) for l in ("shows", "news")].count(True), 1, kind)
            self.assertTrue(Q.has("all", kind))
        self.assertEqual(Q.kind_of("goldcandle-113-news-2026-12-22-w384327"), "news")
        self.assertEqual(Q.kind_of(None), "")

    def test_the_signal_that_started_a_run_says_its_line(self):
        self.assertEqual([Q.of(run(1, t)) for t in ("collector-check", "goldcandle-news-check", "goldcandle-alert")], ["shows", "news", "news"])
        self.assertEqual(Q.of(run(1, "GoldCandle Live show (3D news team, R&D)", event="schedule")), "shows")
        with mock.patch.dict(os.environ, {"GOLDCANDLE_TWO_LINES": "off"}):
            self.assertEqual(Q.of(run(1, "goldcandle-alert")), "all")

    def test_the_workflow_and_this_file_agree(self):
        flow = (HERE.parent / ".github/workflows/goldcandle-studio3d-show.yml").read_text(encoding="utf-8")
        types = next(l for l in flow.splitlines() if l.strip().startswith("types: [collector-check"))
        for t in Q.NEWS_TITLES + (Q.SHOWS_EVENT,): self.assertIn(t, types)
        group = next(l for l in flow.splitlines() if l.strip().startswith("group: studio3d-show-"))
        line = next(l for l in flow.splitlines() if l.strip().startswith("LINE: "))
        same = "github.event_name == 'repository_dispatch' && github.event.action != 'collector-check'"
        self.assertIn(same + " && 'auto-news'", group); self.assertIn(same + " && 'news'", line)
        start = (HERE.parent / ".github/workflows/goldcandle-news-start.yml").read_text(encoding="utf-8")
        self.assertIn("event_type=" + Q.NEWS_EVENT, start)

    def test_a_news_short_leaves_the_scheduled_show_its_machines(self):
        show = job("Show: daily 2026-12-26 | Gold News")
        going = [job("plan", "success"), show, job("render (stage, 1)", status="in_progress")]
        self.assertEqual(Q.machines("news", [going]), 10)
        self.assertEqual(Q.machines("news", [going + [job("compose", status="in_progress")]]), 30)   # its pictures are done
        self.assertEqual(Q.machines("news", [[job("plan", "success"), job("Show: ", "skipped")]]), 30)   # nothing was due
        self.assertEqual(Q.machines("news", []), 30)
        self.assertEqual(Q.machines("shows", [going]), 30)

    def test_a_stopped_news_run_is_started_again_in_its_own_line(self):
        jobs = [job("plan", "success"), job("render (stage, 1)", "failure")]
        for title, event in (("goldcandle-alert", "goldcandle-news-check"), ("collector-check", "collector-check")):
            sent = []
            def gh(*args, body=None):
                path = next(a for a in args if a.startswith("repos/"))
                if path.endswith("/dispatches"): sent.append(args[-1])
                elif "/workflows/" in path: return {"workflow_runs": [run(9, title, conclusion="failure")] if rw.SHOW in path else []}
                elif "/jobs" in path: return {"jobs": jobs}
                return {}
            with mock.patch.object(rw, "gh", gh), mock.patch.object(rw, "alert", lambda *a: "opened"), mock.patch("builtins.print"):
                rw.scan("x/y", "kevin", now=NOW)
            self.assertEqual(sent, [f"event_type={event}"])

    def test_a_news_run_that_worked_says_nothing_about_the_scheduled_line(self):
        stopped = run(5, conclusion="failure"); later = [run(6, "goldcandle-news-check"), run(4)]
        self.assertIsNone(rw.worked_since(stopped, Q.same(stopped, later)))
        self.assertEqual(rw.worked_since(stopped, Q.same(stopped, later + [run(7)]))["id"], 7)
        fails = [run(i, "goldcandle-news-check", conclusion="failure") for i in range(4)]
        self.assertTrue(rw.too_many_tries(Q.same(fails[0], fails), NOW))
        self.assertFalse(rw.too_many_tries(Q.same(run(9), fails), NOW))   # failing news never stops the daily's retries

    def test_health_names_the_line_in_trouble(self):
        def row(runs): return next(r for r in ss.pipeline_health({Q.WORKFLOW: runs}, NOW) if r["file"] == Q.WORKFLOW)
        self.assertEqual(row([run(1, hours_ago=1), run(2, "goldcandle-news-check", hours_ago=1)])["state"], "ok")
        r = row([run(1, hours_ago=1), run(2, "goldcandle-news-check", hours_ago=5)])
        self.assertEqual(r["state"], "late"); self.assertIn("news and alerts", r["note"])
        r = row([run(1, status="in_progress", hours_ago=7), run(2, "goldcandle-news-check", hours_ago=1)])
        self.assertEqual(r["state"], "stuck"); self.assertIn("the scheduled shows", r["note"])
        self.assertEqual(row([run(1, hours_ago=1)])["state"], "ok")   # before the first news run

    def test_the_dashboard_queue_lists_both_lines(self):
        q = ss.merge_queues({"news": {"at": "2026-12-26T22:50", "run": 8, "queue": [{"kind": "news", "key": "k"}]},
                             "shows": {"at": "2026-12-26T22:40", "run": 7, "queue": [{"kind": "daily", "key": "d"}]}})
        self.assertEqual([(x["kind"], x["line"]) for x in q["queue"]], [("daily", "shows"), ("news", "news")])
        self.assertEqual((q["at"], q["run"]), ("2026-12-26T22:50", 7)); self.assertIsNone(ss.merge_queues({}))


if __name__ == "__main__":
    unittest.main()
