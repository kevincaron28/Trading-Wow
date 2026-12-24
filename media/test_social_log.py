import csv, io, json, unittest
import publish, social_log as S

CAP = "Daily Market • US PvP Horde • DEC 23, 2026 (24H • ENDS 12:00 UTC). Major Rejuvenation Potion: +101%. Track your auction house. #WoW"
def node(i, ch, views, text=CAP, **m):
    metrics = None if views is None else [{"type": "views", "value": float(views)}] + [{"type": k, "value": v} for k, v in m.items()]
    return {"id": i, "text": text, "dueAt": "2026-12-23T19:20:00Z", "channelId": ch, "metrics": metrics}
def rows(text): return list(csv.DictReader(io.StringIO(text)))


class SocialLog(unittest.TestCase):
    def test_caption_says_the_show_and_its_headline(self):
        self.assertEqual(S.about(CAP), ("daily", "Major Rejuvenation Potion"))
        self.assertEqual(S.about("Weekly Market • US PvP Horde • DEC 22, 2026 (7D • RESET). Blue Sapphire: +81%. x")[0], "weekly")
        self.assertEqual(S.about("Something else"), ("", "")); self.assertEqual(S.about(None), ("", ""))

    def test_fetch_reads_every_page_and_only_reads(self):
        sent = []
        def send(method, url, headers, body):
            q = json.loads(body)["query"]; sent.append(q)
            if "organizations" in q: d = {"account": {"organizations": [{"id": "o1", "name": "K"}]}}
            elif "channels(" in q: d = {"channels": [{"id": "c1", "service": "tiktok"}, {"id": "c2", "service": "facebook"}, {"id": "c3", "service": "twitter"}]}
            elif "after:" in q: d = {"posts": {"edges": [{"node": node("b", "c2", 3)}], "pageInfo": {"hasNextPage": False}}}
            else: d = {"posts": {"edges": [{"node": node("a", "c1", 41, reactions=2)}, {"node": node("new", "c1", None)}], "pageInfo": {"hasNextPage": True, "endCursor": 'x"y'}}}
            return 200, {}, json.dumps({"data": d}).encode()
        posts, connected = S.fetch("k", send, publish.buffer_call)
        self.assertEqual([(p["platform"], p["id"], p["views"], p["likes"]) for p in posts], [("tiktok", "a", 41, 2), ("facebook", "b", 3, "")])
        self.assertEqual(connected, {"tiktok", "facebook"})
        self.assertFalse([q for q in sent if "mutation" in q]); self.assertIn(r'after: "x\"y"', sent[-1]); self.assertNotIn('"c3"', sent[-1])

    def test_history_keeps_changes_and_a_total_every_day(self):
        services = {"c1": "tiktok"}; post = lambda i, v: S.read_post(node(i, "c1", v), services)
        one, _ = S.merge("", [post("a", 10), post("b", 5)], {"tiktok"}, "2026-12-24")
        self.assertEqual([(r["id"], r["views"]) for r in rows(one)], [("a", "10"), ("b", "5"), ("total", "15")])
        # Next day: a grew, b didn't change and has left Buffer's list; it still counts in the total.
        two, _ = S.merge(one, [post("a", 30)], {"tiktok"}, "2026-12-25")
        self.assertEqual([(r["id"], r["views"]) for r in rows(two)[3:]], [("a", "30"), ("total", "35")])
        again, _ = S.merge(two, [post("a", 30)], {"tiktok"}, "2026-12-25"); self.assertEqual(again, two)

    def test_no_views_from_a_network_is_empty_not_zero(self):
        p = S.read_post({"id": "x", "text": CAP, "channelId": "c2", "metrics": [{"type": "reactions", "value": 1}]}, {"c2": "facebook"})
        text, totals = S.merge("", [p], {"facebook"}, "2026-12-24")
        self.assertEqual((totals[0]["views"], totals[0]["likes"]), ("", "1"))
        # Facebook's views can come under their old name; no other network's impressions count as views.
        seen = {"id": "x", "channelId": "c2", "metrics": [{"type": "impressions", "value": 12}]}
        self.assertEqual(S.read_post(seen, {"c2": "facebook"})["views"], 12); self.assertEqual(S.read_post(seen, {"c2": "instagram"})["views"], "")

    def test_an_account_without_numbers_adds_nothing(self):
        text, totals = S.merge("", [], {"tiktok"}, "2026-12-24"); self.assertEqual((rows(text), totals), ([], []))


if __name__ == "__main__":
    unittest.main()
