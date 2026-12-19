"""Each episode uploads once per platform (Dec 19: a retry re-ran publish and the Blizzard news episode went up on
YouTube twice)."""
import json, os, pathlib, tempfile, unittest, urllib.parse
from unittest import mock
import publish
from test_publish import SECRETS, NOW, episode

GH = {"GITHUB_REPOSITORY": "kevincaron28/Trading-Wow", "GH_TOKEN": "gh-test"}
ENV = {**SECRETS, **GH, "GOLDCANDLE_PUBLISH": "live", "GOLDCANDLE_AUTOPUBLISH": "on", "GOLDCANDLE_TIKTOK_MODE": "inbox"}
LABELS = "https://api.github.com/repos/kevincaron28/Trading-Wow/labels"


class Platforms:
    """Fake YouTube, TikTok and GitHub labels. tiktok_token: what TikTok's sign-in answers; yt_put: YouTube's last step."""
    def __init__(self, labels=None, tiktok_token=200, yt_put=200, gh_status=None):
        self.labels = dict(labels or {}); self.uploads = []; self.tt, self.yt_put, self.gh_status = tiktok_token, yt_put, gh_status

    def __call__(self, method, url, headers=None, body=None):
        if url.startswith(LABELS):
            if self.gh_status: return self.gh_status, {}, b"{}"
            name = urllib.parse.unquote(url[len(LABELS) + 1:]) if len(url) > len(LABELS) else None
            if method == "POST":
                d = json.loads(body)
                if d["name"] in self.labels: return 422, {}, b'{"message":"Validation Failed"}'
                self.labels[d["name"]] = d["description"]; return 201, {}, json.dumps(d).encode()
            if method == "GET": return 200, {}, json.dumps({"name": name, "description": self.labels[name]}).encode()
            if method == "PATCH": self.labels[name] = json.loads(body)["description"]; return 200, {}, b"{}"
            if method == "DELETE": self.labels.pop(name, None); return 204, {}, b""
        if "oauth2.googleapis.com" in url: return 200, {}, b'{"access_token":"a"}'
        if "oauth/token" in url:
            return (200, {}, b'{"access_token":"a"}') if self.tt == 200 else (400, {}, b'{"error":"invalid_grant"}')
        if "uploadType=resumable" in url: return 200, {"Location": "https://upload.example/yt"}, b""
        if url == "https://upload.example/yt":
            if self.yt_put == "timeout": raise TimeoutError("timed out")
            self.uploads.append("youtube"); return (200, {}, b'{"id":"VID1"}') if self.yt_put == 200 else (self.yt_put, {}, b"{}")
        if "publish/inbox/video/init" in url:
            return 200, {}, json.dumps({"data": {"publish_id": "p1", "upload_url": "https://tt.example/up"}, "error": {"code": "ok"}}).encode()
        if url == "https://tt.example/up": self.uploads.append("tiktok"); return 201, {}, b""
        raise AssertionError(url)


class PostOnceTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.addCleanup(self.dir.cleanup); self.folder = pathlib.Path(self.dir.name)
        self.md = episode(self.folder, kind="news"); self.yt = publish.record_name("youtube", self.md["episode_id"])

    def go(self, net, env=ENV):
        with mock.patch.dict(os.environ, env, clear=True):
            return publish.run(self.folder, now=NOW, send=net)

    def test_dec19_rerun_after_tiktok_failure_does_not_post_youtube_again(self):
        net = Platforms(tiktok_token=400)
        first = self.go(net)
        self.assertEqual(first["posted"], {"youtube": {"video_id": "VID1"}}); self.assertIn("tiktok", first["failed"])
        self.assertIn("VID1", net.labels[self.yt])
        self.assertNotIn(publish.record_name("tiktok", self.md["episode_id"]), net.labels)  # TikTok can try again
        again = self.go(net)  # the retry that made the duplicate on Dec 19
        self.assertEqual(net.uploads, ["youtube"])
        self.assertIn("already posted", again["skipped"]["youtube"]); self.assertNotIn("youtube", again["posted"])

    def test_second_run_after_full_success_uploads_nothing(self):
        net = Platforms()
        self.go(net); r = self.go(net)
        self.assertEqual(net.uploads, ["youtube", "tiktok"]); self.assertEqual(set(r["skipped"]), {"youtube", "tiktok"})
        self.assertNotIn("failed", r)

    def test_upload_that_may_have_gone_through_is_not_retried(self):
        net = Platforms(yt_put="timeout")
        r = self.go(net)
        self.assertIn("may have gone through", r["failed"]["youtube"])
        self.assertIn(self.yt, net.labels)
        net.yt_put = 200; r2 = self.go(net)
        self.assertEqual(net.uploads, ["tiktok"]); self.assertIn("youtube", r2["skipped"])

    def test_upload_youtube_refused_can_be_tried_again(self):
        net = Platforms(yt_put=503)
        self.go(net); self.assertNotIn(self.yt, net.labels)
        net.yt_put = 200; r = self.go(net)
        self.assertEqual(r["posted"]["youtube"], {"video_id": "VID1"})

    def test_cannot_check_record_means_no_upload(self):
        net = Platforms(gh_status=403)
        r = self.go(net)
        self.assertEqual(net.uploads, []); self.assertEqual(r["posted"], {}); self.assertIn("record", r["failed"]["youtube"])

    def test_record_is_off_without_a_github_token(self):
        net = Platforms(); env = {k: v for k, v in ENV.items() if k != "GH_TOKEN"}
        self.go(net, env); self.go(net, env)
        self.assertEqual(net.labels, {})

    def test_label_names_fit_githubs_limit(self):
        self.assertEqual(publish.record_name("youtube", "goldcandle-113-news-2026-12-19"), "posted youtube goldcandle-113-news-2026-12-19")
        self.assertLessEqual(len(publish.record_name("tiktok", "goldcandle-113-" + "x" * 80)), 50)


if __name__ == "__main__":
    unittest.main()
