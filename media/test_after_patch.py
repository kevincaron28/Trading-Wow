"""Did the change move the market? (media/after_patch.py, media/ROADMAP.md F2)."""
import datetime as dt, unittest
import after_patch as ap, produce as P

NOW = dt.datetime(2026, 12, 23, 12, 30, tzinfo=dt.timezone.utc)
NH = int(NOW.timestamp()) // 3600


def tracker(*posts):
    """posts: (hours ago, title, category)."""
    return {"posts": [dict(id=k + 1, topic_id=100 + k, topic_title=title, category_id=cat,
                           created_at=(NOW - dt.timedelta(hours=ago)).isoformat().replace("+00:00", "Z"))
                      for k, (ago, title, cat) in enumerate(posts)]}


def series(at_post, now, post_h, step=1):
    return {"hourly": [[h, at_post] for h in range(post_h - 5, post_h + 1)] + [[h, now] for h in range(post_h + 1, NH + 1, step)]}


class AfterPatch(unittest.TestCase):
    def test_a_day_after_hotfixes(self):
        tr = tracker((24, "WoW Forever Hotfixes - December 22", 346))
        ph = NH - 24
        idx = {"gl100": series(100.0, 102.0, ph), "herbs": series(50.0, 46.75, ph), "ores": series(40.0, 40.4, ph)}
        s = ap.scene(tr, idx, NOW, P.SECTORS, P.speech_pct, P.pct)
        self.assertEqual((s["label"], s["title"], s["metric"], s["tone"]), ("AFTER THE PATCH", "Herbs since the hotfixes", "−6.5%", "down"))
        self.assertEqual((s["before"], s["after"], s["before_key"], s["after_key"]), (50.0, 46.75, "AT THE POST", "NOW"))
        self.assertEqual(s["voice"], "A day after Blizzard's hotfixes, herbs fell 6.5 percent on our index. "
                                     "The GoldCandle 100 rose 2 percent in that time.")
        self.assertNotIn("index_id", s)   # the index chart path checks the recap's own period, not this one

    def test_a_week_after_and_what_doesnt_count(self):
        idx = lambda ph: {"herbs": series(50.0, 56.0, ph)}
        s = ap.scene(tracker((7 * 24, "WoW Forever Class Tuning", 347)), idx(NH - 168), NOW, P.SECTORS, P.speech_pct, P.pct)
        self.assertTrue(s["voice"].startswith("A week after Blizzard's class tuning, herbs rose 12 percent"))
        self.assertIsNone(ap.post(tracker((48, "WoW Forever Hotfixes", 346)), NOW))                  # two days: neither
        self.assertIsNone(ap.post(tracker((24, "WoW Forever realm maintenance", 346)), NOW))         # server news
        self.assertIsNone(ap.post(tracker((24, "Retail Hotfixes", 1)), NOW))                         # not Forever
        tr = tracker((24, "WoW Forever Hotfixes", 346))
        self.assertIsNone(ap.scene(tr, {"herbs": series(50.0, 51.0, NH - 24)}, NOW, P.SECTORS, P.speech_pct, P.pct))   # under 3%
        stale = {"herbs": {"hourly": [[NH - 30, 50.0], [NH - 5, 40.0]]}}
        self.assertIsNone(ap.scene(tr, stale, NOW, P.SECTORS, P.speech_pct, P.pct))                  # no value now
        late = {"herbs": {"hourly": [[NH - 35, 50.0], [NH, 40.0]]}}
        self.assertIsNone(ap.scene(tr, late, NOW, P.SECTORS, P.speech_pct, P.pct))                   # nothing near the post

    def test_newest_post_wins(self):
        tr = tracker((22, "WoW Forever Hotfixes - December 22", 346), (7 * 24, "WoW Forever Patch Notes", 346))
        self.assertEqual(ap.post(tr, NOW)[3], "day")

    def test_the_daily_reads_forum_and_index(self):
        tr = tracker((24, "WoW Forever Hotfixes", 346))
        calls = []
        card = P.after_patch_card(lambda f: calls.append(f) or {"indexes": {"herbs": series(50.0, 46.75, NH - 24)}}, NOW, lambda f: tr)
        self.assertEqual(card()["metric"], "−6.5%"); self.assertEqual(calls, ["index/113.json"])
        calls.clear()
        self.assertIsNone(P.after_patch_card(lambda f: calls.append(f), NOW, lambda f: {"posts": []})())
        self.assertEqual(calls, [])                                       # no post: the index file isn't read


if __name__ == "__main__":
    unittest.main()
