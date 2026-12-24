"""Tests for media/catch_up.py: finished episodes get posted once, and nothing else does."""
import datetime as dt, json, os, pathlib, sys, unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import catch_up as cu, publish

# These tests are about posting; the release times (media/release.py) have their own test below.
os.environ["GOLDCANDLE_RELEASE_TIMES"] = "off"

NOW = dt.datetime(2026, 12, 19, 15, 0, tzinfo=dt.timezone.utc)
BOTH = ("youtube", "tiktok")
DAILY, EID = "goldcandle-live-daily-2026-12-19", "goldcandle-113-daily-2026-12-19"


def art(run=1, created="2026-12-19T14:00:00Z", branch="main", expired=False, id=10):
    return {"id": id, "created_at": created, "expired": expired, "workflow_run": {"id": run, "head_branch": branch}}


class Hub:
    def __init__(self, arts, records=None, runs=None, skip=()):
        self.arts, self.records, self.skip = arts, records or {}, set(skip)
        self.runs = runs or {1: {"event": "repository_dispatch", "status": "completed"}}
        self.told, self.closed, self.eid, self.holds, self.unholds = [], [], EID, [], []
    def artifacts(self, name): return self.arts.get(name, [])
    def run(self, i): return self.runs[i]
    def record(self, p, eid): return self.records.get((p, eid))
    def skipped(self): return self.skip
    last = None
    def last_post(self, p): return self.last
    def download(self, i, folder): pathlib.Path(folder, "publication.json").write_text(json.dumps({"episode_id": self.eid}))
    def tell(self, eid, p, why, retry): self.told.append((eid, p, retry)); return "told Kevin"
    def settled(self, eid, p): self.closed.append((eid, p))
    gate = None
    def held(self, eid): return self.gate
    def hold(self, eid, lines): self.holds.append(eid); return "told Kevin"
    def unhold(self, eid, lines): self.unholds.append(eid)


class CatchUpTests(unittest.TestCase):
    def test_a_show_finished_in_the_night_waits_for_7_am(self):
        # Dec 23: shows go public when finished; one finished at 4 AM Toronto waits for 7 AM (media/release.py).
        hub = Hub({DAILY: [art(created="2026-12-19T09:00:00Z")]})
        with mock.patch.dict(os.environ, {"GOLDCANDLE_RELEASE_TIMES": "on"}):
            sent, rep = self.sweep(hub, now=dt.datetime(2026, 12, 19, 10, 0, tzinfo=dt.timezone.utc))
            self.assertEqual(sent, []); self.assertIn("goes public at 2026-12-19T12:00:00", rep[0])
            sent, _ = self.sweep(hub, now=dt.datetime(2026, 12, 19, 12, 11, tzinfo=dt.timezone.utc))
            self.assertEqual(sent, [BOTH])
            hub = Hub({DAILY: [art()]})   # finished at 9 AM Toronto: out at once
            sent, _ = self.sweep(hub)
            self.assertEqual(sent, [BOTH])

    def test_the_weeklies_wait_for_the_maintenance_and_the_job_waits_for_their_minute(self):
        # Kevin, Dec 24: both up as the servers go down. GitHub starts this job every 20 to 40 minutes, so a run close to the
        # release time waits for it.
        utc = dt.timezone.utc; public = dt.datetime(2026, 12, 29, 14, 50, tzinfo=utc)
        name = "goldcandle-live-weekly-2026-12-29"
        hub = Hub({name: [art(created="2026-12-29T07:10:00Z")]}); hub.eid = "goldcandle-113-weekly-2026-12-29"
        with mock.patch.dict(os.environ, {"GOLDCANDLE_RELEASE_TIMES": "on"}):
            held = []; now = dt.datetime(2026, 12, 29, 14, 6, tzinfo=utc)
            sent, rep = self.sweep(hub, now=now, held=held)
            self.assertEqual((sent, held), ([], [public]))
            self.assertEqual(cu.next_release(held, now), 44 * 60)
            self.assertEqual(self.sweep(hub, now=public + dt.timedelta(seconds=1))[0], [BOTH])
            fr = Hub({name + "-fr": [art(created="2026-12-29T09:30:00Z")]}); fr.eid = "goldcandle-113-weekly-2026-12-29-fr"
            with mock.patch.object(cu.french, "on", return_value=True):   # Semaine en Or: noon Toronto (17:00 UTC), not with the English one
                self.assertEqual(self.sweep(fr, now=public + dt.timedelta(minutes=5))[0], [])
                self.assertEqual(self.sweep(fr, now=dt.datetime(2026, 12, 29, 17, 0, 1, tzinfo=utc))[0], [BOTH])
        self.assertIsNone(cu.next_release([public], public - dt.timedelta(minutes=46))); self.assertIsNone(cu.next_release([public], public))
        self.assertIsNone(cu.next_release([], now))

    def test_an_out_of_date_call_holds_the_first_post(self):
        # Audit P1 (Kevin, Dec 22, changed Dec 23): only bad price data holds the first post; Kevin is told once, it posts when prices are fresh.
        hub = Hub({DAILY: [art()]})
        stale = lambda t, now: (True, ["Dummy: Grix says sell, aired at 6g 00s, now 4g 00s"])
        fine = lambda t, now: (False, ["Dummy: sell still holds"])
        sent, rep = self.sweep(hub, fresh=stale)
        self.assertEqual(sent, []); self.assertEqual(hub.holds, [EID]); self.assertIn("held", rep[0])
        hub.gate = "open"; sent, _ = self.sweep(hub, fresh=fine)
        self.assertEqual(sent, [BOTH]); self.assertEqual(hub.unholds, [EID])

    def test_kevin_can_post_or_skip_a_held_show(self):
        stale = lambda t, now: (True, ["x"])
        hub = Hub({DAILY: [art()]}); hub.gate = "go"
        self.assertEqual(self.sweep(hub, fresh=stale)[0], [BOTH])
        hub = Hub({DAILY: [art()]}); hub.gate = "skip"
        sent, rep = self.sweep(hub, fresh=stale)
        self.assertEqual(sent, []); self.assertIn("skip", rep[0])

    def test_a_show_already_out_somewhere_is_never_held(self):
        hub = Hub({DAILY: [art()]}, {("youtube", EID): "posted abc 2026-12-19 14:01Z"})
        self.assertEqual(self.sweep(hub, fresh=lambda t, now: (True, ["x"]))[0], [("tiktok",)])

    def sweep(self, hub, result=None, now=NOW, **kw):
        sent = []
        def post(folder, platforms):
            sent.append(platforms); return result if result is not None else {"posted": {p: {} for p in platforms}}
        rep = cu.sweep(hub, BOTH, now=now, post=post, **kw)
        return sent, rep

    def test_only_the_missing_platform_is_posted(self):
        hub = Hub({DAILY: [art()]}, {("youtube", EID): "posted abc 2026-12-19 14:01Z"})
        self.assertEqual(self.sweep(hub)[0], [("tiktok",)])
        self.assertEqual(hub.closed, [(EID, "tiktok")])

    def test_instagram_catches_up_one_at_a_time_newest_first(self):
        # Dec 23: newest first, three hours after the last Reel, in four windows a day
        days = ("2026-12-18", "2026-12-19")
        hub = Hub({f"goldcandle-live-daily-{d}": [art()] for d in days},
                  {("youtube", f"goldcandle-113-daily-{d}"): "posted abc 2026-12-19 14:01Z" for d in days})   # out on YouTube already
        slot = NOW.replace(hour=16)
        def go(now=slot):
            sent = []
            def post(folder, platforms): sent.append(platforms); return {"posted": {p: {} for p in platforms}}
            return sent, cu.sweep(hub, ("youtube", "instagram"), now=now, post=post)
        hub.eid = "goldcandle-113-daily-2026-12-19"
        self.assertEqual(go()[0], [("instagram",)]); self.assertEqual(hub.closed, [(hub.eid, "instagram")])
        hub.last = slot - dt.timedelta(hours=2)
        sent, report = go(); self.assertEqual(sent, [])                              # too soon after the last Reel
        self.assertIn("waiting for Instagram's next turn", report[-1])               # and it says so
        hub.last = slot - dt.timedelta(hours=4); self.assertEqual(len(go()[0]), 1)
        self.assertEqual(go(slot + dt.timedelta(hours=1))[0], [])                    # outside the windows nothing is tried
        self.assertEqual(len(go(slot + dt.timedelta(days=9))[0]), 1)                 # still caught up after the others' four days

    def test_a_show_released_at_its_time_takes_instagram_with_it(self):
        # Dec 22: the daily, held for its release time, went out on YouTube, TikTok and Facebook at 17:19 UTC (not an
        # Instagram window, and a Reel had gone out less than six hours before); Instagram never got it
        hub = Hub({DAILY: [art()]}); hub.last = NOW - dt.timedelta(minutes=30)
        sent = []
        cu.sweep(hub, BOTH + ("instagram",), now=NOW.replace(hour=17, minute=19), post=lambda f, p: sent.append(p) or {"posted": {}})
        self.assertEqual(sent, [("youtube", "tiktok", "instagram")])

    def test_old_videos_stay_off_the_other_platforms(self):
        hub = Hub({DAILY: [art()]}); hub.last = None
        sent = []
        cu.sweep(hub, BOTH + ("instagram",), now=NOW.replace(hour=16) + dt.timedelta(days=9), post=lambda f, p: sent.append(p) or {"posted": {}})
        self.assertEqual(sent, [("instagram",)])

    def test_posted_everywhere_is_left_alone(self):
        hub = Hub({DAILY: [art()]}, {(p, EID): "posted x" for p in BOTH})
        self.assertEqual(self.sweep(hub), ([], []))

    def test_live_and_solo_copies_of_one_episode_go_out_once(self):
        hub = Hub({DAILY: [art()], DAILY.replace("live", "3d"): [art(id=11)]})
        self.assertEqual(self.sweep(hub)[0], [BOTH])

    def test_samples_branches_running_and_old_renders_never_post(self):
        runs = {1: {"event": "workflow_dispatch", "status": "completed"}, 2: {"event": "schedule", "status": "in_progress"},
                3: {"event": "schedule", "status": "completed"}}
        for a in (art(1), art(2), art(3, branch="claude/x"), art(3, expired=True), art(3, created="2026-12-18T02:21:00Z")):
            self.assertEqual(self.sweep(Hub({DAILY: [a]}, runs=runs)), ([], []))

    def test_skipped_by_kevin_stays_skipped(self):
        self.assertEqual(self.sweep(Hub({DAILY: [art()]}, skip=[DAILY])), ([], []))

    def test_a_refusal_tells_kevin_and_is_tried_again(self):
        hub = Hub({DAILY: [art()]}, {("youtube", EID): "posted x"})
        sent, rep = self.sweep(hub, {"posted": {}, "failed": {"tiktok": "TikTok refused the saved sign-in"}})
        self.assertEqual(hub.told, [(EID, "tiktok", True)]); self.assertIn("not posted", rep[0])
        self.assertEqual(self.sweep(hub)[0], [("tiktok",)])

    def test_unclear_uploads_are_never_repeated(self):
        for record in ("upload may have gone through; not retried", "uploading since 2026-12-19 12:00Z"):
            hub = Hub({DAILY: [art()]}, {("youtube", EID): "posted x", ("tiktok", EID): record})
            self.assertEqual(self.sweep(hub)[0], []); self.assertEqual(hub.told, [(EID, "tiktok", False)])

    def test_an_upload_going_on_now_is_left_alone(self):
        hub = Hub({DAILY: [art()]}, {("youtube", EID): "posted x", ("tiktok", EID): "uploading since 2026-12-19 14:58Z"})
        self.assertEqual(self.sweep(hub), ([], [])); self.assertEqual(hub.told, [])

    def test_wrong_file_is_refused(self):
        hub = Hub({DAILY: [art()]}); hub.eid = "goldcandle-113-raid-2026-12-19"
        self.assertEqual(self.sweep(hub)[0], []); self.assertEqual(len(hub.told), 2)

    def test_dry_run_sends_nothing(self):
        hub = Hub({DAILY: [art()]})
        sent, rep = self.sweep(hub, dry=True)
        self.assertEqual((sent, hub.told), ([], [])); self.assertIn("would post", rep[0])

    def test_youtube_waits_for_the_tap_in_tap_mode(self):
        with mock.patch.dict(os.environ, {"YOUTUBE_REFRESH_TOKEN": "x", "TIKTOK_REFRESH_TOKEN": "y", "GOLDCANDLE_YT_MODE": "tap"}):
            self.assertEqual(cu.platforms(), ["tiktok"])

    def test_buffer_platforms_are_caught_up_too(self):
        env = {"YOUTUBE_REFRESH_TOKEN": "x", "BUFFER_API_KEY": "k", "GOLDCANDLE_TIKTOK_MODE": "buffer", "GOLDCANDLE_INSTAGRAM_ROUTE": "buffer"}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(cu.platforms(), ["youtube", "tiktok", "instagram", "facebook"])
        with mock.patch.dict(os.environ, {"YOUTUBE_REFRESH_TOKEN": "x", "GOLDCANDLE_INSTAGRAM_ROUTE": "buffer"}, clear=True):
            self.assertEqual(cu.platforms(), ["youtube"])   # no Buffer key: nothing through Buffer
        self.assertEqual(cu.FIRST_DAY["facebook"], "2026-12-21")
        self.assertLess("goldcandle-113-daily-2026-12-20"[-10:], cu.FIRST_DAY["facebook"])   # older episodes never go to Facebook

    def test_weekly_is_looked_for_on_reset_days(self):
        names = [n for n, _ in cu.wanted(NOW)]
        self.assertIn("goldcandle-live-weekly-2026-12-15", names); self.assertNotIn("goldcandle-live-weekly-2026-12-16", names)
        self.assertNotIn("goldcandle-live-daily-2026-12-14", names)


class TikTokLimitTests(unittest.TestCase):
    def test_too_many_drafts_says_so_and_can_be_retried(self):
        answers = iter([(200, {}, b'{"access_token":"a"}'),
                        (403, {}, b'{"error":{"code":"spam_risk_too_many_pending_share"}}')])
        env = {"TIKTOK_CLIENT_KEY": "k", "TIKTOK_CLIENT_SECRET": "s", "TIKTOK_REFRESH_TOKEN": "r"}
        with mock.patch.dict(os.environ, env), self.assertRaises(publish.NotSent) as e:
            publish.upload_tiktok({"url": publish.TT_INBOX, "body": {}}, b"v", lambda *a: next(answers))
        self.assertIn("drafts", str(e.exception))


if __name__ == "__main__":
    unittest.main()
