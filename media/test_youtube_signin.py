import json, pathlib, tempfile, unittest, urllib.parse
import youtube_signin as ys

class SigninTests(unittest.TestCase):
    def test_link_asks_both_permissions_offline(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(ys.auth_link("abc.apps.googleusercontent.com")).query)
        self.assertEqual(q["redirect_uri"], ["https://developers.google.com/oauthplayground"])
        self.assertIn("youtube.force-ssl", q["scope"][0]); self.assertIn("youtube.upload", q["scope"][0])
        self.assertIn("yt-analytics.readonly", q["scope"][0])   # results log, same Allow
        self.assertEqual(q["access_type"], ["offline"]); self.assertIn("consent", q["prompt"][0])

    def test_code_from_pasted_address_or_code(self):
        url = "https://developers.google.com/oauthplayground/?code=4%2F0AbCdEfGhIjKlMnOp_qr-st&scope=x"
        self.assertEqual(ys.code_in(url), "4/0AbCdEfGhIjKlMnOp_qr-st")
        self.assertEqual(ys.code_in("  4/0AbCdEfGhIjKlMnOp  "), "4/0AbCdEfGhIjKlMnOp")
        self.assertIsNone(ys.code_in("thanks!"))

    def test_backfill_uses_each_shows_timeline(self):
        sent = []
        def send(method, url, headers, body):
            sent.append((url, body)); return 200, {}, b"{}"
        with tempfile.TemporaryDirectory() as t:
            d = pathlib.Path(t)
            (d / "timeline.json").write_text(json.dumps({"video": 3.0, "total": 3.0, "title": 1.0, "timeline": [
                {"start": 0.0, "end": 2.5, "who": "grix",
                 "words": [[0.0, 0.5, "Blizzard"], [0.5, 0.9, "just"], [0.9, 1.3, "made"], [1.3, 1.7, "Barrow"], [1.7, 2.1, "Deeps"], [2.1, 2.5, "easier."]]}]}))
            out = ys.backfill([("2026-12-21-w384318", "QD6XG6eIkqk"), ("bad key", "x")], "o/r", "tok",
                              "https://www.googleapis.com/auth/youtube.force-ssl", send, fetch=lambda repo, name: d)
        self.assertEqual(out["bad key"], "skipped: bad key or video id")
        self.assertEqual(out["2026-12-21-w384318"], "uploaded")
        self.assertIn("QD6XG6eIkqk", sent[0][1].decode()); self.assertIn("Barrow Deeps", sent[0][1].decode())

if __name__ == "__main__":
    unittest.main()
