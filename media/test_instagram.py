"""Tests for media/instagram.py: one Reel, on the right account, with the temporary copy always removed."""
import datetime as dt, json, os, pathlib, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import instagram, publish
from test_publish import episode, NOW

ENV = {"GOLDCANDLE_PUBLISH": "live", "GOLDCANDLE_AUTOPUBLISH": "on", "INSTAGRAM_TOKEN": "OLD-TOKEN", "R2_ACCOUNT_ID": "acc",
       "R2_ACCESS_KEY_ID": "kid", "R2_SECRET_ACCESS_KEY": "shh", "R2_BUCKET": "box"}


class Fake:
    def __init__(self, user="grix.goldcandle", states=("IN_PROGRESS", "FINISHED"), publish=200):
        self.calls, self.user, self.states, self.publish = [], user, list(states), publish
    def __call__(self, method, url, headers=None, body=None):
        self.calls.append((method, url, body or b"")); j = lambda d, s=200: (s, {}, json.dumps(d).encode())
        if "r2.cloudflarestorage.com" in url: return 200, {}, b""
        if "/me?" in url: return j({"user_id": "17", "username": self.user})
        if "refresh_access_token" in url: return j({"access_token": "NEW-TOKEN"})
        if url.endswith("/17/media"): return j({"id": "box1"})
        if "/box1?" in url: return j({"status_code": self.states.pop(0) if len(self.states) > 1 else self.states[0]})
        if url.endswith("/media_publish"): return j({"id": "reel1"} if self.publish == 200 else {"error": {"message": "limit"}}, self.publish)
        if "/reel1?" in url: return j({"permalink": "https://www.instagram.com/reel/x/"})
        raise AssertionError(url)
    def sent(self, part): return [c for c in self.calls if part in c[1]]


class InstagramTests(unittest.TestCase):
    def run_it(self, fake, env=ENV):
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(instagram.time, "sleep"), mock.patch.object(publish, "save_secret") as save:
            episode(t); instagram.upload.__defaults__ = (lambda s: None,)
            return publish.run(t, platforms=("instagram",), now=NOW, send=fake), save

    def test_posts_one_labelled_reel_and_renews_the_sign_in(self):
        f = Fake(); r, save = self.run_it(f)
        self.assertEqual(r["posted"]["instagram"], {"media_id": "reel1", "link": "https://www.instagram.com/reel/x/"})
        body = f.sent("/17/media")[0][2].decode()
        for part in ("media_type=REELS", "is_ai_generated=true", "caption=C", "NEW-TOKEN"): self.assertIn(part, body)
        self.assertEqual(len(f.sent("media_publish")), 1); self.assertEqual(f.sent("cloudflarestorage")[-1][0], "DELETE")
        self.assertEqual(save.call_args[0][:3], ("INSTAGRAM_TOKEN", "NEW-TOKEN", "OLD-TOKEN"))
        self.assertNotIn("TOKEN", json.dumps(r))

    def test_wrong_account_gets_nothing(self):
        f = Fake(user="someone.else"); r, _ = self.run_it(f)
        self.assertIn("another account", r["failed"]["instagram"]); self.assertEqual(f.sent("cloudflarestorage") + f.sent("/17/"), [])

    def test_a_refused_video_can_be_tried_again_and_leaves_no_copy(self):
        for f in (Fake(states=["ERROR"]), Fake(states=["IN_PROGRESS"]), Fake(publish=400)):
            r, _ = self.run_it(f); self.assertNotIn("may have gone through", r["failed"]["instagram"])
            self.assertEqual(f.sent("cloudflarestorage")[-1][0], "DELETE")

    def test_an_unclear_publish_is_never_repeated(self):
        r, _ = self.run_it(Fake(publish=500)); self.assertIn("may have gone through", r["failed"]["instagram"])

    def test_nothing_changes_until_it_is_connected(self):
        self.assertNotIn("instagram", publish.PLATFORMS)
        import catch_up
        with mock.patch.dict(os.environ, {"TIKTOK_REFRESH_TOKEN": "x"}, clear=True): self.assertEqual(catch_up.platforms(), ["tiktok"])
        with mock.patch.dict(os.environ, {"INSTAGRAM_TOKEN": "x"}, clear=True): self.assertEqual(catch_up.platforms(), ["instagram"])

    def test_link_is_for_one_file_and_one_method(self):
        at = dt.datetime(2026, 12, 20, tzinfo=dt.timezone.utc); a, b = (instagram.r2_link(m, "social-temp/a.mp4", ENV, at) for m in ("GET", "PUT"))
        self.assertEqual(a, instagram.r2_link("GET", "social-temp/a.mp4", ENV, at)); self.assertNotEqual(a, b)
        self.assertIn("/box/social-temp/a.mp4?", a); self.assertIn("X-Amz-Expires=7200", a); self.assertNotIn("shh", a)


if __name__ == "__main__": unittest.main()
