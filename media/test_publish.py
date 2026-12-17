import datetime as dt, hashlib, json, os, pathlib, tempfile, unittest
from unittest import mock
import publish

NOW = dt.datetime(2026, 12, 17, 18, 0, tzinfo=dt.timezone.utc)
SECRETS = {"YOUTUBE_CLIENT_ID": "id", "YOUTUBE_CLIENT_SECRET": "sec", "YOUTUBE_REFRESH_TOKEN": "ref",
           "TIKTOK_CLIENT_KEY": "k", "TIKTOK_CLIENT_SECRET": "s", "TIKTOK_REFRESH_TOKEN": "r"}

def episode(folder, kind="daily", stamp="2026-12-17T13:00:00+00:00", tamper=False):
    folder = pathlib.Path(folder); eid = f"goldcandle-113-{kind}-2026-12-17"
    data = b"fake mp4 bytes"; (folder / f"{eid}.mp4").write_bytes(data + (b"x" if tamper else b""))
    md = {"episode_id": eid, "data_timestamp_utc": stamp, "sha256": hashlib.sha256(data).hexdigest(),
          "youtube": {"title": "T" * 120, "description": "D", "language": "en", "made_for_kids": False},
          "tiktok": {"caption": "C", "own_brand": True}}
    (folder / "publication.json").write_text(json.dumps(md)); return md

class FakeHttp:
    def __init__(self): self.calls = []
    def __call__(self, method, url, headers=None, body=None):
        self.calls.append((method, url))
        if "oauth2.googleapis.com" in url or "oauth/token" in url: return 200, {}, b'{"access_token":"SECRET-ACCESS-XYZ"}'
        if "upload/youtube" in url: return 200, {"Location": "https://upload.example/session"}, b""
        if url == "https://upload.example/session": return 200, {}, b'{"id":"yt123"}'
        if "publish/video/init" in url: return 200, {}, json.dumps({"data": {"publish_id": "p1", "upload_url": "https://tt.example/up"}, "error": {"code": "ok"}}).encode()
        if url == "https://tt.example/up": return 201, {}, b""
        raise AssertionError(url)

class PublishTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.addCleanup(self.dir.cleanup); self.folder = pathlib.Path(self.dir.name)

    def run_with(self, env, **kw):
        with mock.patch.dict(os.environ, env, clear=True):
            return publish.run(self.folder, now=NOW, **kw)

    def test_off_by_default_sends_nothing(self):
        episode(self.folder); fake = FakeHttp()
        r = self.run_with({}, send=fake)
        self.assertEqual(r["mode"], "off"); self.assertEqual(fake.calls, [])
        self.assertFalse((self.folder / "publish-plan.json").exists())

    def test_dry_run_builds_safe_requests_without_network(self):
        episode(self.folder); fake = FakeHttp()
        r = self.run_with({"GOLDCANDLE_PUBLISH": "dry-run"}, send=fake)
        self.assertEqual(fake.calls, [])
        yt = r["plan"]["platforms"]["youtube"]["body"]; tt = r["plan"]["platforms"]["tiktok"]["body"]
        self.assertEqual(yt["status"]["privacyStatus"], "private")
        self.assertFalse(yt["status"]["selfDeclaredMadeForKids"])
        self.assertLessEqual(len(yt["snippet"]["title"]), 100)
        self.assertEqual(tt["post_info"]["privacy_level"], "SELF_ONLY")
        self.assertTrue(tt["post_info"]["is_aigc"])
        self.assertEqual(tt["source_info"]["total_chunk_count"], 1)
        self.assertTrue((self.folder / "publish-plan.json").exists())

    def test_live_needs_approval(self):
        episode(self.folder)
        with self.assertRaisesRegex(publish.Refused, "No approval"):
            self.run_with({"GOLDCANDLE_PUBLISH": "live", **SECRETS}, send=FakeHttp())

    def test_live_refuses_changed_video(self):
        md = episode(self.folder, tamper=True)
        with self.assertRaisesRegex(publish.Refused, "sha256"):
            self.run_with({"GOLDCANDLE_PUBLISH": "live", "GOLDCANDLE_APPROVED_SHA": md["sha256"], **SECRETS}, send=FakeHttp())

    def test_live_refuses_stale_alert(self):
        md = episode(self.folder, kind="alert", stamp="2026-12-17T06:00:00+00:00")
        with self.assertRaisesRegex(publish.Refused, "too old"):
            self.run_with({"GOLDCANDLE_PUBLISH": "live", "GOLDCANDLE_APPROVED_SHA": md["sha256"], **SECRETS}, send=FakeHttp())

    def test_live_refuses_without_secrets(self):
        md = episode(self.folder)
        with self.assertRaisesRegex(publish.Refused, "Missing secrets"):
            self.run_with({"GOLDCANDLE_PUBLISH": "live", "GOLDCANDLE_APPROVED_SHA": md["sha256"]}, send=FakeHttp())

    def test_approved_episode_uploads_to_both(self):
        md = episode(self.folder); fake = FakeHttp()
        r = self.run_with({"GOLDCANDLE_PUBLISH": "live", "GOLDCANDLE_APPROVED_SHA": md["sha256"], **SECRETS}, send=fake)
        self.assertEqual(r["posted"], {"youtube": {"video_id": "yt123"}, "tiktok": {"publish_id": "p1"}})
        self.assertIn(("PUT", "https://upload.example/session"), fake.calls)
        self.assertNotIn("SECRET-ACCESS-XYZ", (self.folder / "publish-result.json").read_text())

    def test_unknown_mode_is_refused(self):
        episode(self.folder)
        with self.assertRaises(publish.Refused): self.run_with({"GOLDCANDLE_PUBLISH": "yes"})

class WorkflowTests(unittest.TestCase):
    def test_publishing_is_gated_by_repo_variable(self):
        wf = (pathlib.Path(__file__).parent.parent / ".github/workflows/goldcandle-media.yml").read_text()
        self.assertIn("GOLDCANDLE_PUBLISH: dry-run", wf)
        self.assertIn("vars.GOLDCANDLE_PUBLISH == 'auto'", wf)
        manual = (pathlib.Path(__file__).parent.parent / ".github/workflows/goldcandle-publish.yml").read_text()
        self.assertIn("vars.GOLDCANDLE_PUBLISH", manual)

if __name__ == "__main__":
    unittest.main()
