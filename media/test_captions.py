"""Captions file on YouTube (media/ROADMAP.md item 24): the spoken words, timed to the posted video, sent with
captions.insert after the upload. Every HTTP call is mocked; a captions problem never fails a post."""
import json, os, pathlib, re, tempfile, unittest
from unittest import mock
import captions, publish
from test_publish import episode, FakeHttp, SECRETS, NOW

TIMELINE = {"total": 9.0, "title": 1.2, "video": 10.2, "timeline": [
    {"speaker": "grix", "role": "hook", "voice": "Up 44 percent in a day: Black Lotus.",
     "words": [[0.12, 0.4, "Up"], [0.4, 0.7, "44"], [0.7, 1.1, "percent"], [1.1, 1.3, "in"], [1.3, 1.4, "a"], [1.4, 1.7, "day:"],
               [1.7, 2.0, "Black"], [2.0, 2.4, "Lotus."]]},
    {"speaker": "grix", "role": "open", "voice": "Hi.", "words": [[2.6, 2.8, "Hi."]]},
    {"speaker": "zip", "role": "story", "voice": "x " * 30,
     "words": [[3.0 + 0.1 * i, 3.1 + 0.1 * i, "word"] for i in range(30)]},
    {"speaker": "grix", "role": "sign", "voice": "", "words": []}]}


class Cues(unittest.TestCase):
    def test_words_timed_to_the_posted_video(self):
        cs = captions.cues(TIMELINE)
        self.assertEqual(cs[0][2], "Up 44% in a day: Black Lotus.")            # figures as the screen writes them
        self.assertAlmostEqual(cs[0][0], 0.12 + 1.2)                            # after the title frame
        self.assertAlmostEqual(cs[0][1], 2.4 + 1.2)
        self.assertEqual(cs[1][2], "Hi.")
        for a, b, t in cs: self.assertLessEqual(len(t), captions.MAX_CHARS); self.assertGreater(b, a)
        for (a, b, _), (c, _, _) in zip(cs, cs[1:]): self.assertLessEqual(b, c)  # never two at once
        self.assertEqual(" ".join(t for _, _, t in cs[2:]).split(), ["word"] * 30)
        self.assertLessEqual(cs[-1][1], TIMELINE["video"])

    def test_twenty_four_hours_reads_as_on_screen(self):
        said = [(i, i + .9, w) for i, w in enumerate("sold in the last twenty four hours.".split())]
        self.assertEqual([w for _, _, w in captions._display(said)][-2:], ["24", "hours."])

    def test_srt_and_vtt(self):
        s = captions.srt([(1.2, 3.456, "Hello there.")])
        self.assertEqual(s, "1\n00:00:01,200 --> 00:00:03,456\nHello there.\n\n")
        self.assertTrue(captions.vtt([(61.0, 62.5, "A")]).startswith("WEBVTT\n\n00:01:01.000 --> 00:01:02.500\nA"))

    def test_folder_without_a_show_timeline(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(captions.for_episode(d))
            pathlib.Path(d, "timeline.json").write_text("{broken")
            self.assertIsNone(captions.for_episode(d))
            pathlib.Path(d, "timeline.json").write_text(json.dumps({"timeline": [{"words": []}]}))
            self.assertIsNone(captions.for_episode(d))
            # the solo 3D episode's timeline.json has another shape: no captions, no error
            for other in ([1, 2], {"timeline": ["scene"]}, {"timeline": [{"words": [[0.1, "x"]]}]}):
                pathlib.Path(d, "timeline.json").write_text(json.dumps(other))
                self.assertIsNone(captions.for_episode(d))


class CapHttp(FakeHttp):
    """FakeHttp plus a token reply with the given scope and a captions endpoint answering `status`."""
    def __init__(self, scope=None, status=200, boom=False):
        super().__init__(); self.scope, self.status, self.boom, self.bodies = scope, status, boom, {}
    def __call__(self, method, url, headers=None, body=None):
        if "oauth2.googleapis.com" in url:
            self.calls.append((method, url)); tok = {"access_token": "SECRET-ACCESS-XYZ"}
            if self.scope is not None: tok["scope"] = self.scope
            return 200, {}, json.dumps(tok).encode()
        if "/youtube/v3/commentThreads" in url:
            self.calls.append((method, url)); self.bodies[url] = (headers, body)
            return self.status, {}, b'{"id":"c1"}'
        if "/upload/youtube/v3/captions" in url:
            self.calls.append((method, url)); self.bodies[url] = (headers, body)
            if self.boom: raise OSError("connection reset")
            return self.status, {}, (b'{"id":"cap1"}' if self.status == 200 else b'{"error":{"errors":[{"reason":"insufficientPermissions"}]}}')
        return super().__call__(method, url, headers, body)


FORCE = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.force-ssl"
UPLOAD_ONLY = "https://www.googleapis.com/auth/youtube.upload"


class Publishing(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.addCleanup(self.dir.cleanup); self.folder = pathlib.Path(self.dir.name)
        self.md = episode(self.folder); (self.folder / "timeline.json").write_text(json.dumps(TIMELINE))

    def live(self, fake, **env):
        with mock.patch.dict(os.environ, {"GOLDCANDLE_PUBLISH": "live", "GOLDCANDLE_APPROVED_SHA": self.md["sha256"], **SECRETS, **env}, clear=True):
            return publish.run(self.folder, platforms=("youtube",), now=NOW, send=fake)

    def cap_calls(self, fake): return [c for c in fake.calls if "captions" in c[1]]

    def test_dry_run_plans_the_captions(self):
        with mock.patch.dict(os.environ, {"GOLDCANDLE_PUBLISH": "dry-run"}, clear=True):
            r = publish.run(self.folder, platforms=("youtube",), now=NOW, send=FakeHttp())
        cap = r["plan"]["platforms"]["youtube"]["captions"]
        self.assertEqual(cap["snippet"], {"language": "en", "name": "English", "isDraft": False})
        self.assertIn("Up 44% in a day: Black Lotus.", cap["srt"])
        self.assertTrue(cap["url"].startswith("https://www.googleapis.com/upload/youtube/v3/captions?"))

    def test_uploads_when_the_sign_in_allows_captions(self):
        fake = CapHttp(scope=FORCE); r = self.live(fake)
        self.assertEqual(r["posted"]["youtube"], {"video_id": "yt123", "captions": "uploaded"})
        (headers, body), = fake.bodies.values()
        edge = re.search(r"boundary=(\S+)", headers["Content-Type"]).group(1)
        parts = body.decode().split("--" + edge)
        meta = json.loads(parts[1].split("\r\n\r\n", 1)[1])
        self.assertEqual(meta, {"snippet": {"language": "en", "name": "English", "isDraft": False, "videoId": "yt123"}})
        self.assertIn("00:00:01,320 --> 00:00:03,600\nUp 44% in a day: Black Lotus.", parts[2])
        self.assertEqual(headers["Authorization"], "Bearer SECRET-ACCESS-XYZ")
        self.assertNotIn("SECRET-ACCESS-XYZ", (self.folder / "publish-result.json").read_text())

    def test_todays_sign_in_skips_and_still_posts(self):
        fake = CapHttp(scope=UPLOAD_ONLY); r = self.live(fake)
        self.assertEqual(r["posted"]["youtube"]["video_id"], "yt123")
        self.assertIn("youtube.force-ssl", r["posted"]["youtube"]["captions"]); self.assertTrue(r["posted"]["youtube"]["captions"].startswith("skipped"))
        self.assertEqual(self.cap_calls(fake), [])            # no call that is bound to fail
        self.assertNotIn("failed", r)

    def test_refused_or_broken_captions_never_fail_the_post(self):
        for fake in (CapHttp(scope=None, status=403), CapHttp(scope=FORCE, status=500), CapHttp(scope=FORCE, boom=True)):
            r = self.live(fake)
            self.assertEqual(r["posted"]["youtube"]["video_id"], "yt123"); self.assertNotIn("failed", r)
            self.assertTrue(r["posted"]["youtube"]["captions"].startswith("skipped"), r)
            self.assertEqual(len(self.cap_calls(fake)), 1)
        self.assertIn("youtube.force-ssl", self.live(CapHttp(scope=None, status=403))["posted"]["youtube"]["captions"])

    def test_switch_off_and_episodes_without_a_timeline(self):
        fake = CapHttp(scope=FORCE); r = self.live(fake, GOLDCANDLE_YT_CAPTIONS="off")
        self.assertEqual(r["posted"]["youtube"], {"video_id": "yt123"}); self.assertEqual(self.cap_calls(fake), [])
        (self.folder / "timeline.json").unlink()
        fake = CapHttp(scope=FORCE); r = self.live(fake)
        self.assertEqual(r["posted"]["youtube"], {"video_id": "yt123"}); self.assertEqual(self.cap_calls(fake), [])

    def test_a_moved_price_note_goes_under_the_video_as_a_comment(self):
        # Kevin, Dec 23: a call whose price moved posts anyway, with the new price in a note (media/fresh_check.py).
        self.md["youtube"]["comment"] = "Price has moved since this show: Black Lotus is now 4g 00s (the show had 6g 00s)."
        (self.folder / "publication.json").write_text(json.dumps(self.md))
        fake = CapHttp(scope=FORCE); r = self.live(fake, GOLDCANDLE_YT_CAPTIONS="off")
        self.assertEqual(r["posted"]["youtube"], {"video_id": "yt123", "comment": "posted"})
        (headers, body), = [v for k, v in fake.bodies.items() if "commentThreads" in k]
        sent = json.loads(body)["snippet"]
        self.assertEqual(sent["videoId"], "yt123"); self.assertIn("is now 4g 00s", sent["topLevelComment"]["snippet"]["textOriginal"])
        r = self.live(CapHttp(scope=UPLOAD_ONLY), GOLDCANDLE_YT_CAPTIONS="off")    # no permission: still posted, note skipped
        self.assertTrue(r["posted"]["youtube"]["comment"].startswith("skipped")); self.assertNotIn("failed", r)


if __name__ == "__main__":
    unittest.main()
