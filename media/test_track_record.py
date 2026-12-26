"""Grix's track record (media/track_record.py): only real calls, traced prices, one rule for right and wrong, never a held show."""
import json, os, pathlib, subprocess, sys, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "studio3d")]
import produce, show_script as S, track_record as T

END = 1798236000                      # Dec 25 2026, 22:00 UTC
DAY = 86400


def rows(then, now, end=END):
    """Hourly rows: `then` for the 7 hours up to a day before `end`, `now` for the 7 hours up to it."""
    H = end // 3600
    return [[h, then, then, 40, 30, 1, then] for h in range(H - 30, H - 23)] + [[h, now, now, 40, 30, 1, now] for h in range(H - 6, H + 1)]


def timeline(verdict="sell", label="TOP GAINER", price=100000.0, item="7080", end=END - DAY):
    story = dict(label=label, title="Essence of Water", item=item, after=price, metric="+46%")
    return dict(show=dict(snapshot=end), timeline=[dict(role="hook", scene=story), dict(role="story", scene=story), dict(role="verdict", verdict=verdict, scene=story)])


def episode():
    """A real daily from the show script's own sample data."""
    sys.path.insert(0, str(HERE.parent / "studio3d")); import test_show_script as TS
    return TS.load(["daily"])["daily"]


class Score(unittest.TestCase):
    def test_one_rule_for_every_call(self):
        self.assertEqual(T.score("sell", 100, 80), (-20, "right")); self.assertEqual(T.score("sell", 100, 120), (20, "wrong"))
        self.assertEqual(T.score("buy", 100, 120), (20, "right")); self.assertEqual(T.score("buy", 100, 80), (-20, "wrong"))
        self.assertEqual(T.score("wait", 100, 90), (-10, "wrong")); self.assertEqual(T.score("sell", 100, 102), (2, "flat"))

    def test_only_a_scored_call_with_a_price_counts(self):
        self.assertEqual(T.call(timeline())["action"], "sell")
        for bad in (timeline("skip"), timeline("craft"), timeline("flip", "FLIP OF THE DAY"), timeline(label="CHEAPER ON HORDE"), timeline(item=None), timeline(price=None), {}, None):
            self.assertIsNone(T.call(bad))

    def test_the_price_then_must_be_the_one_the_show_said(self):
        last = T.call(timeline())
        s, why = T.scene(last, rows(100000, 88000), END, produce.short_gold)
        self.assertEqual((s["metric"], s["how"], s["way"], s["percent"], s["tone"]), ("−12%", "right", "down", 12, "down"))
        self.assertEqual(s["strap_title"], "Essence of Water, 10g to 8g 80s")
        s, why = T.scene(last, rows(101000, 88000), END, produce.short_gold); self.assertIsNone(s); self.assertIn("the show said", why)
        self.assertIsNone(T.scene(last, rows(100000, 88000)[:7], END, produce.short_gold)[0])   # no price today
        self.assertIsNone(T.scene(dict(last, end=END - 3 * DAY), rows(100000, 88000), END, produce.short_gold)[0])


class Attach(unittest.TestCase):
    def test_no_trouble_ever_stops_the_daily(self):
        plain = episode()
        def boom(*_): raise subprocess.TimeoutExpired("gh", 90)
        for last, hist in ((lambda: None, boom), (boom, boom), (lambda: timeline(), boom), (lambda: {"show": 3}, boom), (lambda: timeline(), lambda i: []), (lambda: timeline(), lambda i: [["x"]])):
            ep = episode(); T.attach(ep, "2026-12-25", hist, produce.short_gold, last); self.assertEqual(ep, plain)
        self.assertEqual(S.build({"daily": plain}, mode="short")["beats"][0]["role"], "hook")

    def test_only_the_daily_and_only_when_on(self):
        ep = dict(kind="weekly", scenes=[], snapshot=END); T.attach(ep, "2026-12-25", lambda i: rows(100000, 88000), produce.short_gold, timeline); self.assertNotIn("yesterday", ep)
        os.environ["GOLDCANDLE_TRACK_RECORD"] = "off"
        try: ep = dict(kind="daily", scenes=[], snapshot=END); T.attach(ep, "2026-12-25", lambda i: rows(100000, 88000), produce.short_gold, timeline); self.assertNotIn("yesterday", ep)
        finally: os.environ.pop("GOLDCANDLE_TRACK_RECORD")

    def test_only_a_show_that_went_out_is_quoted(self):
        os.environ["GITHUB_REPOSITORY"] = "x/y"; asked = []
        def gh(posted, event):
            def ask(*a):
                asked.append(a)
                if "labels/" in a[1]:
                    if not posted: raise RuntimeError("Not Found")
                    return "{}"
                if a[0] == "run": pathlib.Path(a[-1], "timeline.json").write_text(json.dumps(timeline())); return ""
                return "11\n" if "artifacts" in a[1] else event
            return ask
        try:
            self.assertEqual(T.last_show("2026-12-25", gh(True, "schedule"))["show"]["snapshot"], END - DAY)
            self.assertIn("2026-12-24", asked[0][1])                                  # yesterday's, not today's
            self.assertIsNone(T.last_show("2026-12-25", gh(False, "schedule")))       # never posted
            self.assertIsNone(T.last_show("2026-12-25", gh(True, "workflow_dispatch")))   # a sample
        finally: os.environ.pop("GITHUB_REPOSITORY")


class Script(unittest.TestCase):
    def show(self, action="sell", then=100000, now=88000, item="7080"):
        ep = episode(); T.attach(ep, "2026-12-25", lambda i: rows(then, now, ep["snapshot"]), produce.short_gold, lambda: timeline(action, price=float(then), item=item, end=ep["snapshot"] - DAY))
        self.assertIn("yesterday", ep); s = S.build({"daily": ep}, mode="short"); S.check(s, {"daily": ep}); return ep, s

    def test_the_daily_opens_on_the_call_then_todays_news(self):
        ep, s = self.show(); a, b = s["beats"][:2]
        self.assertEqual((a["role"], b["role"]), ("callback", "hook"))
        self.assertIn("sell Essence of Water", a["voice"]); self.assertIn("It's down 12 percent since.", a["voice"])
        self.assertTrue(b["voice"].startswith("And today, ")); self.assertIn(S.pct(b["scene"]["metric"]) and str(abs(int(S.pct(b["scene"]["metric"])))), b["voice"])
        self.assertLessEqual(s["estimate"], S.hard_max("short", {"daily": ep}))
        plain = S.build({"daily": episode()}, mode="short")   # the follow-up costs the daily no story
        stories = lambda x: [b["scene"]["title"] for b in x["beats"] if b["role"] == "story"]
        self.assertEqual(stories(s), stories(plain))

    def test_a_wrong_call_is_said_as_plainly_as_a_right_one(self):
        for action, now, how in (("sell", 120000, "wrong"), ("buy", 80000, "wrong"), ("buy", 120000, "right"), ("sell", 101000, "flat"), ("wait", 120000, "right")):
            ep, s = self.show(action, now=now); v = s["beats"][0]["voice"]
            self.assertTrue(any(v.endswith(j) for j in S.CALLBACK_JUDGED[how]), v)
            self.assertIn(T.SAID[action] + " Essence of Water", v)

    def test_the_cover_still_shows_todays_story(self):
        import title_frame as TF
        ep, s = self.show(); plain = S.build({"daily": episode()}, mode="short")
        self.assertEqual(TF.facts(s, "DEC 25"), TF.facts(plain, "DEC 25"))


if __name__ == "__main__":
    unittest.main()
