import json, tempfile, unittest
import results_log as R

FEED = """<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns:media="http://search.yahoo.com/mrss/">
<entry><yt:videoId>a9ZOQeAUAeg</yt:videoId><title>Blizzard News | No WoW Token | WoW Forever, Dec 21</title><published>2026-12-22T01:05:06+00:00</published>
<media:group><media:community><media:statistics views="220"/></media:community></media:group></entry>
<entry><yt:videoId>zBLf55XdnqQ</yt:videoId><title>Price Alert | Truesilver | WoW Forever, Dec 20</title><published>2026-12-20T15:00:00+00:00</published>
<media:group><media:community><media:statistics views="5"/></media:community></media:group></entry>
</feed>"""


def ep(i, kind, day, views):
    return {"id": f"vid{i:08d}", "title": f"{kind} {i}", "kind": kind, "published": int(__import__("datetime").datetime.fromisoformat(day + "T18:00:00+00:00").timestamp())}, views


class ResultsLog(unittest.TestCase):
    def test_feed_views(self):
        self.assertEqual(R.feed_views(FEED), {"a9ZOQeAUAeg": 220, "zBLf55XdnqQ": 5})

    def test_analytics_rows_and_states(self):
        ok = {"columnHeaders": [{"name": n} for n in ["video", "views", "engagedViews", "averageViewPercentage"]],
              "rows": [["a9ZOQeAUAeg", 230, 150, 61.234]]}
        rows, state = R.analytics("t", "2026-12-01", "2026-12-22", lambda *a: (200, {}, json.dumps(ok).encode()))
        self.assertEqual(state, "on"); self.assertEqual(rows["a9ZOQeAUAeg"], {"views": 230, "engaged": 150, "avg_pct": 61.2})
        off = {"error": {"errors": [{"reason": "accessNotConfigured"}]}}
        self.assertEqual(R.analytics("t", "a", "b", lambda *a: (403, {}, json.dumps(off).encode()))[1], "api_off")
        scope = {"error": {"status": "PERMISSION_DENIED", "message": "Request had insufficient authentication scopes."}}
        self.assertEqual(R.analytics("t", "a", "b", lambda *a: (403, {}, json.dumps(scope).encode()))[1], "needs_allow")
        seen = []
        def send(m, url, h, b):
            seen.append(url); return (400, {}, b"{}") if "engagedViews" in url else (200, {}, json.dumps(ok).encode())
        self.assertEqual(R.analytics("t", "a", "b", send)[1], "on"); self.assertNotIn("engagedViews", seen[-1])

    def test_one_test_at_a_time(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump({"tests": [{"name": "a", "change": "x", "start": "2026-12-01", "end": "2026-12-10"},
                                 {"name": "b", "change": "y", "start": "2026-12-09"}]}, f)
        with self.assertRaises(ValueError): R.load_tests(f.name)
        self.assertLessEqual(len(R.load_tests()), 1)   # the committed file is valid

    def test_every_other_day_compares_within_the_same_week(self):
        test = {"name": "ending", "change": "a question", "start": "2026-12-28", "end": "2027-01-03", "kinds": ["alert", "news"], "every_other_day": True}
        rows = [ep(i, "alert" if i % 2 else "news", f"2026-12-{28 + i // 4:02d}", 10) for i in range(16)] + [ep(40, "weekly", "2026-12-29", 9), ep(41, "news", "2026-12-20", 9)]
        res = R.build([e for e, _ in rows], {}, {e["id"]: {"avg_pct": 70 if e["title"].split()[1] in "0 1 2 3 8 9 10 11".split() else 50} for e, _ in rows}, "on", [test])
        self.assertEqual(res["tests"][0]["verdict"], "better on percent watched (50.0 with today's version, 70.0 with the new one)")
        self.assertEqual([s["test"] for s in res["shorts"][-2:]], ["", ""])
        # a show made after midnight counts for its own day, not the day it went up
        late, _ = ep(1, "news", "2026-12-29", 5)
        self.assertEqual(R.build([late], {}, {}, "on", [test], keys={late["id"]: "2026-12-28"})["shorts"][0]["test"], "ending:during")

    def test_compare_needs_enough_shorts(self):
        test = {"name": "hook", "change": "new opening", "start": "2026-12-15", "end": "2026-12-21"}
        eps, views = zip(*[ep(i, "daily", f"2026-12-{d:02d}", v) for i, (d, v) in enumerate(
            [(8, 10), (9, 12), (10, 8), (11, 11), (12, 9), (15, 30), (16, 25), (17, 28), (18, 31), (19, 27)])])
        res = R.build(list(eps), {e["id"]: v for e, v in zip(eps, views)}, {}, "needs_allow", [test])
        self.assertTrue(res["tests"][0]["verdict"].startswith("better on views"), res["tests"][0])
        res = R.build(list(eps[:3]), {}, {}, "needs_allow", [test])
        self.assertTrue(res["tests"][0]["verdict"].startswith("too few"))

    def test_lead_only_with_enough_shorts(self):
        rows = [ep(i, "news", "2026-12-20", 200) for i in range(10)] + [ep(20 + i, "daily", "2026-12-20", 20) for i in range(5)]
        res = R.build([e for e, _ in rows], {e["id"]: v for e, v in rows}, {}, "on", [])
        self.assertIn("news leads", res["lead"])
        res = R.build([e for e, _ in rows[5:]], {e["id"]: v for e, v in rows[5:]}, {}, "on", [])
        self.assertEqual(res["lead"], "")

    def test_csv_replaces_today(self):
        res = R.build([ep(1, "daily", "2026-12-20", 0)[0]], {"vid00000001": 7}, {}, "needs_allow", [])
        once = R.merge_csv("", R.csv_rows(res, "2026-12-22"))
        twice = R.merge_csv(once, R.csv_rows(res, "2026-12-22"))
        self.assertEqual(once, twice); self.assertEqual(len(twice.strip().splitlines()), 2)

    def test_shorts_that_left_the_feed_keep_their_history(self):
        old = R.merge_csv("", [{"date": "2026-12-22", "id": "vid00000001", "kind": "news", "published": "2026-12-19 07:33Z", "views": 270, "likes": 1}])
        rows = R.older_rows(old, [{"id": "vid00000001", "views": 300, "likes": 1}, {"id": "neverlogged", "views": 9}], "2026-12-24")
        self.assertEqual([(r["id"], r["kind"], r["views"]) for r in rows], [("vid00000001", "news", 300)])
        self.assertEqual(R.older_rows(old, [{"id": "vid00000001", "views": 120, "likes": 1}], "2026-12-24"), [])   # lagging figure: no change


if __name__ == "__main__":
    unittest.main()
