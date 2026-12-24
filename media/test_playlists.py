"""One YouTube playlist per show (media/playlists.py): which show goes where, where the ids come from, the playlist step
after every upload (never fails a post), and the one-time setup and sorting against a fake YouTube API."""
import hashlib, json, os, pathlib, tempfile, unittest, urllib.parse
from unittest import mock
import playlists as P, publish

FORCE = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.force-ssl"
UPLOAD_ONLY = "https://www.googleapis.com/auth/youtube.upload"
IDS = {"daily": "PLdaily000001", "weekly": "PLweekly00001", "raid": "PLraid0000001", "news": "PLnews0000001", "french": "PLfrench00001"}


def md(eid, lang="en"):
    return {"episode_id": eid, "youtube": {"language": lang}}


class WhichPlaylist(unittest.TestCase):
    def test_every_kind_has_its_show(self):
        cases = {"goldcandle-113-daily-2026-12-23": "daily", "goldcandle-113-alert-2026-12-23": "daily",
                 "goldcandle-113-gap-2026-12-20": "daily", "goldcandle-113-weekly-2026-12-22": "weekly",
                 "goldcandle-113-raid-2026-12-23": "raid", "goldcandle-113-news-2026-12-21-w384318": "news",
                 "goldcandle-113-weekly-2026-12-22-fr": "french"}
        for eid, show in cases.items():
            self.assertEqual(P.show_of(md(eid)), show, eid)
        self.assertEqual(P.show_of(md("goldcandle-113-weekly-2026-12-22", "fr")), "french")
        self.assertIsNone(P.show_of(md("goldcandle-113-darkmoon-2026-12-23")))
        self.assertIsNone(P.show_of({}))

    def test_five_playlists_plain_words(self):
        self.assertEqual(set(P.PLAYLISTS), set(P.ORDER))
        for show, p in P.PLAYLISTS.items():
            self.assertLessEqual(len(p["title"]), 150); self.assertLessEqual(len(p["description"]), 5000)
            self.assertFalse(any(c.isdigit() for c in p["title"] + p["description"]), show)   # no figures, no claims
        self.assertIn("français", P.PLAYLISTS["french"]["title"])


class Ids(unittest.TestCase):
    def test_env_then_french_setting_then_file(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d); (root / "media").mkdir()
            self.assertEqual(P.ids({}, root), {})
            (root / "media" / "youtube_playlists.json").write_text(json.dumps({"daily": "PLfile0000001", "raid": "bad id!"}))
            self.assertEqual(P.ids({}, root), {"daily": "PLfile0000001"})
            (root / P.FR_ENV).write_text("PLfrfile00001\n")
            self.assertEqual(P.ids({}, root)["french"], "PLfrfile00001")
            self.assertEqual(P.ids({P.FR_ENV: "PLfrenv000001"}, root)["french"], "PLfrenv000001")
            got = P.ids({P.ENV: json.dumps({"daily": "PLenv00000001", "french": "PLfrjson00001", "other": "PLx0000000000"})}, root)
            self.assertEqual(got, {"daily": "PLenv00000001", "french": "PLfrjson00001"})
            self.assertEqual(P.ids({P.ENV: "not json"}, root)["daily"], "PLfile0000001")

    def test_off_switch(self):
        self.assertTrue(P.on({})); self.assertTrue(P.on({P.ENV: json.dumps(IDS)})); self.assertFalse(P.on({P.ENV: "off"}))

    def test_repo_ships_without_ids(self):
        self.assertFalse(P.IDS_FILE.exists(), "ids come from the setup run, not from a hand-written file")


def episode(folder, eid="goldcandle-113-weekly-2026-12-22"):
    folder = pathlib.Path(folder); data = b"fake mp4"
    (folder / f"{eid}.mp4").write_bytes(data)
    m = {"episode_id": eid, "data_timestamp_utc": "2026-12-22T15:00:00+00:00", "sha256": hashlib.sha256(data).hexdigest(),
         "youtube": {"title": "Week in Gold | Blue Sapphire jumps", "description": "D", "language": "en"}, "tiktok": {"caption": "C"}}
    (folder / "publication.json").write_text(json.dumps(m)); return m


class FakeUpload:
    def __init__(self, scope=FORCE, playlist_status=200):
        self.calls, self.scope, self.playlist_status = [], scope, playlist_status
    def __call__(self, method, url, headers=None, body=None):
        self.calls.append((method, url, body))
        if url == publish.YT_TOKEN: return 200, {}, json.dumps({"access_token": "t", "scope": self.scope}).encode()
        if url.startswith(publish.YT_UPLOAD): return 200, {"Location": "https://upload.example/s"}, b""
        if url == "https://upload.example/s": return 200, {}, b'{"id":"vid123"}'
        if url == publish.YT_PLAYLIST_ITEMS:
            return self.playlist_status, {}, b'{"error":{"errors":[{"reason":"quotaExceeded"}]}}' if self.playlist_status != 200 else b"{}"
        raise AssertionError(url)


LIVE = {"GOLDCANDLE_PUBLISH": "live", "GOLDCANDLE_AUTOPUBLISH": "on", "YOUTUBE_CLIENT_ID": "i", "YOUTUBE_CLIENT_SECRET": "s",
        "YOUTUBE_REFRESH_TOKEN": "r", "GOLDCANDLE_YT_CAPTIONS": "off", "GITHUB_REPOSITORY": "", "GH_TOKEN": "", "GITHUB_TOKEN": ""}


class AfterUpload(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.addCleanup(self.dir.cleanup)
        self.root = pathlib.Path(self.dir.name) / "repo"; (self.root / "media").mkdir(parents=True)
        self.folder = pathlib.Path(self.dir.name) / "ep"; self.folder.mkdir()
        p = mock.patch.object(P, "ROOT", self.root); p.start(); self.addCleanup(p.stop)

    def post(self, env, fake, eid="goldcandle-113-weekly-2026-12-22"):
        episode(self.folder, eid)
        with mock.patch.dict(os.environ, {**LIVE, **env}):
            return publish.run(self.folder, ("youtube",), send=fake)

    def test_added_to_its_shows_playlist(self):
        fake = FakeUpload()
        r = self.post({P.ENV: json.dumps(IDS)}, fake)
        self.assertEqual(r["posted"]["youtube"]["playlist"], "added")
        body = json.loads(next(b for m, u, b in fake.calls if u == publish.YT_PLAYLIST_ITEMS))
        self.assertEqual(body["snippet"], {"playlistId": "PLweekly00001", "resourceId": {"kind": "youtube#video", "videoId": "vid123"}})
        plan = json.loads((self.folder / "publish-plan.json").read_text())["platforms"]["youtube"]
        self.assertEqual(plan["playlist"], {"url": publish.YT_PLAYLIST_ITEMS, "playlist_id": "PLweekly00001"})

    def test_alert_goes_to_the_daily_show(self):
        fake = FakeUpload()
        self.post({P.ENV: json.dumps(IDS)}, fake, "goldcandle-113-alert-2026-12-22")
        body = json.loads(next(b for m, u, b in fake.calls if u == publish.YT_PLAYLIST_ITEMS))
        self.assertEqual(body["snippet"]["playlistId"], "PLdaily000001")

    def test_no_ids_yet_still_posts_and_says_why(self):
        fake = FakeUpload()
        r = self.post({P.ENV: ""}, fake)
        self.assertEqual(r["posted"]["youtube"]["video_id"], "vid123")
        self.assertTrue(r["posted"]["youtube"]["playlist"].startswith("skipped: no weekly playlist id yet"))
        self.assertNotIn(publish.YT_PLAYLIST_ITEMS, [u for _, u, _ in fake.calls])

    def test_no_permission_still_posts(self):
        fake = FakeUpload(scope=UPLOAD_ONLY)
        r = self.post({P.ENV: json.dumps(IDS)}, fake)
        self.assertIn("no playlist permission", r["posted"]["youtube"]["playlist"])
        self.assertNotIn(publish.YT_PLAYLIST_ITEMS, [u for _, u, _ in fake.calls])
        self.assertNotIn("failed", r)

    def test_refused_or_broken_never_fails_the_post(self):
        r = self.post({P.ENV: json.dumps(IDS)}, FakeUpload(playlist_status=403))
        self.assertEqual(r["posted"]["youtube"]["playlist"], "skipped: YouTube refused the playlist (403 quotaExceeded)")
        self.assertNotIn("failed", r)
        def boom(method, url, headers=None, body=None):
            if url == publish.YT_PLAYLIST_ITEMS: raise OSError("network")
            return FakeUpload()(method, url, headers, body)
        r = self.post({P.ENV: json.dumps(IDS)}, boom)
        self.assertEqual(r["posted"]["youtube"]["playlist"], "skipped: playlist error (OSError)")

    def test_off_switch_leaves_no_step(self):
        fake = FakeUpload()
        r = self.post({P.ENV: "off"}, fake)
        self.assertNotIn("playlist", r["posted"]["youtube"])
        self.assertIsNone(publish.playlist_request(md("goldcandle-113-darkmoon-2026-12-22")))


class FakeChannel:
    """A tiny YouTube Data API: the channel's playlists, its uploads and each playlist's items, with paging."""
    def __init__(self, playlists=(), uploads=(), inside=None, refuse_add=None):
        self.playlists = [{"id": i, "snippet": {"title": t}} for i, t in playlists]
        self.uploads = [{"snippet": {"title": t, "description": d}, "contentDetails": {"videoId": v}} for v, t, d in uploads]
        self.inside = {k: list(v) for k, v in (inside or {}).items()}
        self.refuse_add, self.writes, self.n = refuse_add, [], 0

    def page(self, items, q):
        at = int(q.get("pageToken", "0")); out = {"items": items[at:at + 2]}   # two per page, so paging is exercised
        if at + 2 < len(items): out["nextPageToken"] = str(at + 2)
        return 200, {}, json.dumps(out).encode()

    def __call__(self, method, url, headers=None, body=None):
        u = urllib.parse.urlparse(url); q = dict(urllib.parse.parse_qsl(u.query)); path = u.path.rsplit("/", 1)[-1]
        assert headers["Authorization"] == "Bearer tok"
        if method == "GET" and path == "playlists": return self.page(self.playlists, q)
        if method == "GET" and path == "channels":
            return 200, {}, json.dumps({"items": [{"contentDetails": {"relatedPlaylists": {"uploads": "UUgold"}}}]}).encode()
        if method == "GET" and path == "playlistItems":
            if q["playlistId"] == "UUgold": return self.page(self.uploads, q)
            return self.page([{"contentDetails": {"videoId": v}} for v in self.inside.get(q["playlistId"], [])], q)
        if method == "POST" and path == "playlists":
            b = json.loads(body); self.n += 1; pid = f"PLnew{self.n:08d}"
            self.writes.append(("create", b)); self.playlists.append({"id": pid, "snippet": b["snippet"]})
            return 200, {}, json.dumps({"id": pid}).encode()
        if method == "POST" and path == "playlistItems":
            b = json.loads(body)["snippet"]; vid = b["resourceId"]["videoId"]
            if vid == self.refuse_add: return 403, {}, b'{"error":{"errors":[{"reason":"forbidden"}]}}'
            self.writes.append(("add", b["playlistId"], vid)); self.inside.setdefault(b["playlistId"], []).append(vid)
            return 200, {}, b"{}"
        raise AssertionError((method, url))


UPLOADS = [
    ("v1", "Week in Gold | Blue Sapphire jumps 81% this week | WoW Forever, Dec 22", "Week in Gold | ...\n#WeekInGold"),
    ("v2", "Gold News | Death Lotus plunges 41% in a day", "Gold News | ...\n#GoldNews"),
    ("v3", "Price Alert | Black Lotus far below its average", "#PriceAlert #GoldCandle"),
    ("v4", "Blizzard News | Barrow Deeps made easier", "#BlizzardNews"),
    ("v5", "Raid Prep | Flask of the Titans", "#RaidPrep"),
    ("v6", "Semaine en Or | Le saphir bleu bondit de 81 %", "Semaine en Or ... #SemaineEnOr #WeekInGold"),
    ("v7", "Blue Sapphire jumps 81%", "GoldCandle test upload"),        # an old test with no show name: listed, not guessed
    ("v8", "Faction Gap | Arcanite Bar", "#FactionGap"),
    ("v9", "My holiday video", "nothing to do with the shows"),         # not a GoldCandle video: left alone
]


class Setup(unittest.TestCase):
    def test_dry_run_reads_only(self):
        ch = FakeChannel(playlists=[("PLmine0000001", "Semaine en Or (en français)")], uploads=UPLOADS)
        lines = []
        r = P.setup(P.YouTube("tok", ch), FORCE, apply=False, log=lines.append)
        self.assertEqual(ch.writes, [])
        self.assertTrue(r["dry_run"]); self.assertEqual(r["ids"], {"french": "PLmine0000001"})   # Kevin's own playlist is found
        self.assertEqual(sum("would create" in l for l in lines), 4)
        self.assertEqual(sorted(r["added"]), ["daily v2", "daily v3", "daily v8", "french v6", "news v4", "raid v5", "weekly v1"])
        self.assertEqual([u.split()[0] for u in r["unsorted"]], ["v7"])

    def test_apply_creates_sorts_and_is_idempotent(self):
        ch = FakeChannel(playlists=[("PLweekly00001", P.PLAYLISTS["weekly"]["title"])], uploads=UPLOADS,
                         inside={"PLweekly00001": ["v1"]})
        r = P.setup(P.YouTube("tok", ch), FORCE, apply=True, log=lambda *_: None)
        created = [w[1] for w in ch.writes if w[0] == "create"]
        self.assertEqual([c["snippet"]["title"] for c in created], [P.PLAYLISTS[s]["title"] for s in ("daily", "raid", "news", "french")])
        self.assertTrue(all(c["status"]["privacyStatus"] == "public" for c in created))
        self.assertEqual(next(c for c in created if "Semaine" in c["snippet"]["title"])["snippet"]["defaultLanguage"], "fr")
        self.assertEqual(r["ids"]["weekly"], "PLweekly00001"); self.assertEqual(set(r["ids"]), set(P.ORDER))
        self.assertEqual(r["already"], 1)   # v1 was already in Week in Gold
        adds = {(pl, v) for kind, pl, v in (w for w in ch.writes if w[0] == "add")}
        self.assertEqual(adds, {(r["ids"]["daily"], "v2"), (r["ids"]["daily"], "v3"), (r["ids"]["daily"], "v8"),
                                (r["ids"]["news"], "v4"), (r["ids"]["raid"], "v5"), (r["ids"]["french"], "v6")})
        before = len(ch.writes)
        again = P.setup(P.YouTube("tok", ch), FORCE, apply=True, known=r["ids"], log=lambda *_: None)
        self.assertEqual(len(ch.writes), before, "a second run adds and creates nothing")
        self.assertEqual(again["ids"], r["ids"]); self.assertEqual(again["already"], 7)

    def test_post_once_record_beats_the_title(self):
        ch = FakeChannel(uploads=[("FAVGdfoif5k", "Blue Sapphire jumps 81%", "GoldCandle")])
        labels = [{"name": "posted youtube goldcandle-113-weekly-2026-12-15", "description": "posted FAVGdfoif5k 2026-12-15 17:01Z"},
                  {"name": "posted youtube 1658d37f5c87c705", "description": "posted QD6XG6eIkqk 2026-12-21 17:00Z"},
                  {"name": "posted tiktok goldcandle-113-daily-2026-12-15", "description": "posted p1 2026-12-15 17:01Z"}]
        self.assertEqual(P.posted_episodes(labels), {"FAVGdfoif5k": "goldcandle-113-weekly-2026-12-15"})
        r = P.setup(P.YouTube("tok", ch), FORCE, apply=False, labels=labels, log=lambda *_: None)
        self.assertEqual(r["added"], ["weekly FAVGdfoif5k"]); self.assertEqual(r["unsorted"], [])

    def test_max_adds_and_refusals(self):
        ch = FakeChannel(playlists=[(IDS[s], P.PLAYLISTS[s]["title"]) for s in P.ORDER], uploads=UPLOADS, refuse_add="v2")
        r = P.setup(P.YouTube("tok", ch), FORCE, apply=True, max_adds=3, log=lambda *_: None)
        self.assertEqual(len(r["added"]), 3)
        self.assertTrue(any("v2" in s and "forbidden" in s for s in r["skipped"]))
        self.assertTrue(any("over --max-adds" in s for s in r["skipped"]))

    def test_no_permission_changes_nothing(self):
        ch = FakeChannel(uploads=UPLOADS); lines = []
        r = P.setup(P.YouTube("tok", ch), UPLOAD_ONLY, apply=True, log=lines.append)
        self.assertEqual(ch.writes, []); self.assertEqual(r["skipped"], ["no playlist permission"])
        self.assertIn("youtube.force-ssl", lines[0])

    def test_classify(self):
        self.assertEqual(P.classify("Semaine en Or | Week in Gold reprise", ""), "french")
        self.assertEqual(P.classify("Something", "blah #RaidPrep"), "raid")
        self.assertEqual(P.classify("Our Blizzard News today", ""), "news")
        self.assertIsNone(P.classify("Blue Sapphire jumps", "GoldCandle"))
        for title, show in (("WoW Forever: EZ-Thro Shell +84% | GoldCandle Daily 2026-12-18", "daily"),   # the first titles
                            ("WoW Forever: Crimson Lotus +2528% | GoldCandle Alert 2026-12-19", "daily"),
                            ("WoW Forever: Flasks, elixirs and potions -36% | GoldCandle Raid 2026-12-18", "raid"),
                            ("WoW Forever Blue Post: A Letter From the WoW Forever Team | GoldCandle News 2026-12-19", "news")):
            self.assertEqual(P.classify(title, ""), show, title)
        self.assertEqual(P.classify("x", "", "goldcandle-113-gap-2026-12-20"), "daily")

    def test_save_ids_uses_the_environment_variable(self):
        seen = {}
        def run(cmd, **kw):
            seen["cmd"], seen["token"] = cmd, kw["env"]["GH_TOKEN"]
            return type("R", (), {"returncode": 0})()
        self.assertTrue(P.save_ids(IDS, "pat", "o/r", run))
        self.assertEqual(seen["cmd"][:6], ["gh", "variable", "set", P.ENV, "--env", "goldcandle-publish"])
        self.assertEqual(json.loads(seen["cmd"][-1]), IDS); self.assertEqual(seen["token"], "pat")
        self.assertFalse(P.save_ids(IDS, "", "o/r", run))


if __name__ == "__main__":
    unittest.main()
