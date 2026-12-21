"""TikTok through Buffer (Dec 21): public posts with no tap, free, labeled as AI-generated, once per episode."""
import json, os, pathlib, tempfile, unittest
from unittest import mock
import publish
from test_publish import NOW, episode

ENV = {"GOLDCANDLE_PUBLISH": "live", "GOLDCANDLE_AUTOPUBLISH": "on", "GOLDCANDLE_TIKTOK_MODE": "buffer", "BUFFER_API_KEY": "buf-test"}


class FakeBuffer:
    def __init__(self, channels=None, post_error=None, upload_status=201):
        self.channels = channels if channels is not None else [{"id": "ch-tt", "name": "grix.goldcandle", "service": "tiktok"},
                                                              {"id": "ch-ig", "name": "grix", "service": "instagram"}]
        self.post_error, self.upload_status, self.calls, self.posts = post_error, upload_status, [], []

    def __call__(self, method, url, headers=None, body=None):
        self.calls.append((method, url))
        assert headers["Authorization"] == "Bearer buf-test"
        if url == publish.BUFFER_UPLOAD:
            assert headers["Upload-Length"] == str(len(body)) and "organizationId" in headers["Upload-Metadata"]
            return self.upload_status, {"Location": "https://uploads.buffer.com/uploads/asset-1"}, json.dumps({"id": "asset-1", "status": "ready"}).encode()
        q = json.loads(body)
        if "organizations" in q["query"]: return 200, {}, json.dumps({"data": {"account": {"organizations": [{"id": "org-1", "name": "Kevin"}]}}}).encode()
        if "channels" in q["query"]:
            assert q["variables"] == {"i": {"organizationId": "org-1"}}
            return 200, {}, json.dumps({"data": {"channels": self.channels}}).encode()
        if "createPost" in q["query"]:
            self.posts.append(q["variables"]["input"])
            if self.post_error: return 200, {}, json.dumps({"data": {"createPost": {"message": self.post_error}}}).encode()
            return 200, {}, json.dumps({"data": {"createPost": {"post": {"id": "post-9", "dueAt": None}}}}).encode()
        raise AssertionError(url)


class BufferTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.addCleanup(self.dir.cleanup); self.folder = pathlib.Path(self.dir.name)
        episode(self.folder)

    def go(self, net, env=ENV):
        with mock.patch.dict(os.environ, env, clear=True):
            return publish.run(self.folder, platforms=("tiktok",), now=NOW, send=net)

    def test_posts_publicly_now_with_ai_label_and_no_tiktok_sign_in(self):
        net = FakeBuffer(); r = self.go(net)
        self.assertEqual(r["posted"]["tiktok"], {"buffer_post_id": "post-9", "via": "buffer"})
        post = net.posts[0]
        self.assertEqual((post["channelId"], post["schedulingType"], post["mode"]), ("ch-tt", "automatic", "shareNow"))
        self.assertEqual(post["assets"][0]["video"]["id"], "asset-1"); self.assertEqual(post["text"], "C")
        self.assertTrue(post["metadata"]["tiktok"]["isAiGenerated"])
        self.assertFalse(any("tiktokapis" in u or "oauth" in u for _, u in net.calls))

    def test_no_tiktok_channel_in_buffer_is_a_clear_failure(self):
        r = self.go(FakeBuffer(channels=[{"id": "x", "name": "n", "service": "instagram"}]))
        self.assertIn("no TikTok (grix.goldcandle) channel", r["failed"]["tiktok"])

    def test_buffer_refusing_the_post_says_why(self):
        r = self.go(FakeBuffer(post_error="Queue limit reached"))
        self.assertIn("Queue limit reached", r["failed"]["tiktok"])

    def test_missing_key_is_refused_before_anything_is_sent(self):
        net = FakeBuffer()
        with self.assertRaisesRegex(publish.Refused, "BUFFER_API_KEY"):
            self.go(net, {k: v for k, v in ENV.items() if k != "BUFFER_API_KEY"})
        self.assertEqual(net.calls, [])

    def test_big_video_goes_in_parts(self):
        net = FakeBuffer(); sent = []
        def send(method, url, headers=None, body=None):
            if url.startswith(publish.BUFFER_UPLOAD):
                sent.append((method, len(body or b""), headers.get("Upload-Offset")))
                if method == "POST": return 201, {"Location": "/uploads/asset-2"}, b""
                return 204, {}, b""
            return net(method, url, headers, body)
        with mock.patch.object(publish, "BUFFER_ONE_REQUEST", 4), mock.patch.object(publish, "BUFFER_PART", 5):
            r = self.go(send)
        self.assertEqual(sent, [("POST", 0, None), ("PATCH", 5, "0"), ("PATCH", 5, "5"), ("PATCH", 4, "10")])
        self.assertEqual(net.posts[0]["assets"][0]["video"]["id"], "asset-2"); self.assertIn("tiktok", r["posted"])

    def test_inbox_stays_the_default(self):
        with mock.patch.dict(os.environ, {"GOLDCANDLE_PUBLISH": "dry-run", "GOLDCANDLE_TIKTOK_MODE": "inbox"}, clear=True):
            r = publish.run(self.folder, platforms=("tiktok",), now=NOW)
        self.assertEqual(r["plan"]["platforms"]["tiktok"]["url"], publish.TT_INBOX)

    def test_instagram_and_facebook_reels_through_buffer(self):
        net = FakeBuffer(channels=[{"id": "ch-tt", "name": "grix.goldcandle", "service": "tiktok"},
                                   {"id": "ch-fb", "name": "GoldCandle", "service": "facebook"},
                                   {"id": "ch-ig", "name": "grix.goldcandle", "service": "instagram"}])
        env = {**ENV, "GOLDCANDLE_INSTAGRAM_ROUTE": "buffer"}
        with mock.patch.dict(os.environ, env, clear=True):
            r = publish.run(self.folder, platforms=("tiktok", "instagram", "facebook"), now=NOW, send=net)
        self.assertEqual(set(r["posted"]), {"tiktok", "instagram", "facebook"})
        by = {p["channelId"]: p for p in net.posts}
        self.assertEqual(by["ch-ig"]["metadata"], {"instagram": {"type": "reel", "shouldShareToFeed": True, "isAiGenerated": True}})
        self.assertEqual(by["ch-fb"]["metadata"], {"facebook": {"type": "reel"}})
        self.assertEqual(by["ch-tt"]["mode"], "shareNow")

    def test_instagram_stays_direct_unless_switched(self):
        with mock.patch.dict(os.environ, {"GOLDCANDLE_PUBLISH": "dry-run"}, clear=True):
            r = publish.run(self.folder, platforms=("instagram",), now=NOW)
        self.assertNotIn("buffer", r["plan"]["platforms"]["instagram"])

    def test_facebook_without_a_page_in_buffer_says_so(self):
        r = self.go(FakeBuffer(), env=ENV) if False else None
        with mock.patch.dict(os.environ, ENV, clear=True):
            r = publish.run(self.folder, platforms=("facebook",), now=NOW, send=FakeBuffer())
        self.assertIn("no Facebook (the GoldCandle Page) channel", r["failed"]["facebook"])

    def test_check_lists_channels_and_posts_nothing(self):
        import buffer_check
        net = FakeBuffer()
        with mock.patch.dict(os.environ, {"BUFFER_API_KEY": "buf-test"}, clear=True):
            self.assertEqual(buffer_check.main(send=net), 0)
        self.assertNotIn("createPost", "".join(u for _, u in net.calls)); self.assertEqual(net.posts, [])


if __name__ == "__main__":
    unittest.main()
