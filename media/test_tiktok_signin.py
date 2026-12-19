"""TikTok's new sign-in is saved after each use (Dec 18: the first upload worked, the next was refused)."""
import json, os, unittest
from unittest import mock
import publish


class Done:
    def __init__(self, code=0): self.returncode = code


class SaveTests(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {"TIKTOK_CLIENT_KEY": "k", "TIKTOK_CLIENT_SECRET": "s", "TIKTOK_REFRESH_TOKEN": "old",
                                                "GOLDCANDLE_SECRETS_PAT": "pat", "GITHUB_REPOSITORY": "o/r"})
        self.env.start()

    def tearDown(self): self.env.stop()

    def fake(self, body, status=200):
        return lambda m, u, h=None, b=None: (status, {}, json.dumps(body).encode())

    def test_new_signin_is_saved_on_stdin_with_the_key(self):
        calls = []
        def run(cmd, **kw):
            calls.append((cmd, kw)); return Done()
        with mock.patch.object(publish.subprocess, "run", side_effect=run), mock.patch("builtins.print") as out:
            tok = publish.tiktok_access(self.fake({"access_token": "A", "refresh_token": "new"}))
        self.assertEqual(tok["access_token"], "A")
        cmd, kw = calls[0]
        self.assertEqual(cmd[:4], ["gh", "secret", "set", "TIKTOK_REFRESH_TOKEN"])
        self.assertIn("goldcandle-publish", cmd)
        self.assertEqual(kw["input"], "new"); self.assertEqual(kw["env"]["GH_TOKEN"], "pat")
        self.assertNotIn("new", " ".join(cmd))
        printed = " ".join(str(c) for c in out.call_args_list)
        self.assertNotIn("old", printed)
        self.assertEqual(os.environ["TIKTOK_REFRESH_TOKEN"], "new")

    def test_same_signin_needs_no_save(self):
        with mock.patch.object(publish.subprocess, "run") as run:
            publish.tiktok_access(self.fake({"access_token": "A", "refresh_token": "old"}))
        run.assert_not_called()

    def test_without_the_key_it_warns_and_still_uploads(self):
        os.environ.pop("GOLDCANDLE_SECRETS_PAT")
        with mock.patch.object(publish.subprocess, "run") as run, mock.patch("builtins.print") as out:
            tok = publish.tiktok_access(self.fake({"access_token": "A", "refresh_token": "new"}))
        run.assert_not_called(); self.assertEqual(tok["access_token"], "A")
        self.assertIn("GOLDCANDLE_SECRETS_PAT is not set", " ".join(str(c) for c in out.call_args_list))

    def test_refused_signin_says_reconnect(self):
        with self.assertRaisesRegex(RuntimeError, "reconnect TikTok"):
            publish.tiktok_access(self.fake({"error": "invalid_grant", "error_description": "x"}))


if __name__ == "__main__":
    unittest.main()
