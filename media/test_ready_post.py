import json, pathlib, tempfile, unittest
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

    def test_rejects_bad_names_and_markers(self):
        with self.assertRaises(ValueError): ready_post.notice(self.folder, "goldcandle-3d-daily-2026-12-18; rm", "k")
        self.assertIsNone(ready_post.parse("<!-- goldcandle-tap artifact=evil sha256=" + SHA + " -->"))
        self.assertIsNone(ready_post.parse(None))

if __name__ == "__main__":
    unittest.main()
