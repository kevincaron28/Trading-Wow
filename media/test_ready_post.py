import datetime as dt, json, pathlib, tempfile, unittest
import ready_post

SHA = "a" * 64

class ReadyPostTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.addCleanup(self.dir.cleanup); self.folder = pathlib.Path(self.dir.name)
        (self.folder / "publication.json").write_text(json.dumps({"episode_id": "goldcandle-3d-daily-2026-12-18", "sha256": SHA,
            "youtube": {"title": "Gold prices today"}, "tiktok": {"caption": "Cap #wow"}}))

    def test_notice_round_trips_and_mentions_owner(self):
        n = ready_post.notice(self.folder, "goldcandle-3d-daily-2026-12-18", "kevincaron28", "https://run", "https://watch")
        self.assertEqual(n["title"], "Ready to post: GoldCandle daily 2026-12-18")
        self.assertIn("@kevincaron28", n["body"]); self.assertIn("close this issue", n["body"]); self.assertIn("Cap #wow", n["body"])
        self.assertEqual(ready_post.parse(n["body"]), ("goldcandle-3d-daily-2026-12-18", SHA))

    def test_tiktok_states(self):
        (self.folder / "publish-result.json").write_text(json.dumps({"posted": {"tiktok": {"inbox": True}}}))
        self.assertIn("TikTok inbox", ready_post.notice(self.folder, "goldcandle-3d-daily-2026-12-18", "k")["body"])
        (self.folder / "publish-result.json").write_text(json.dumps({"posted": {}, "failed": {"tiktok": "needs reconnect"}}))
        self.assertIn("didn't go through (needs reconnect)", ready_post.notice(self.folder, "goldcandle-3d-daily-2026-12-18", "k")["body"])

    def test_notice_has_no_post_by_deadline(self):
        # Kevin, Dec 19: no posting deadlines, so the notice no longer says "Post by".
        md = json.loads((self.folder / "publication.json").read_text())
        md["data_timestamp_utc"] = "2026-12-18T00:00:00+00:00"
        (self.folder / "publication.json").write_text(json.dumps(md))
        self.assertNotIn("Post by", ready_post.notice(self.folder, "goldcandle-live-raid-2026-12-18", "k")["body"])
        self.assertEqual(ready_post.post_by(md, "raid").isoformat(), "2026-12-18T00:00:00-05:00")  # data from 7 PM Dec 17 Toronto: meant for that night

    def test_rejects_bad_names_and_markers(self):
        with self.assertRaises(ValueError): ready_post.notice(self.folder, "goldcandle-3d-daily-2026-12-18; rm", "k")
        # the live show (Grix hosts, tosses to the desk) posts as goldcandle-live-<kind>-<day>
        n = ready_post.notice(self.folder, "goldcandle-live-raid-2026-12-18", "k")
        self.assertEqual(ready_post.parse(n["body"]), ("goldcandle-live-raid-2026-12-18", SHA))
        self.assertIsNone(ready_post.parse("<!-- goldcandle-tap artifact=evil sha256=" + SHA + " -->"))
        self.assertIsNone(ready_post.parse(None))

if __name__ == "__main__":
    unittest.main()
