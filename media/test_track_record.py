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


class Card(unittest.TestCase):
    """Yesterday's card beside Grix (ROADMAP P30e): the follow-up's own traced figures and the item's real hours, or the strap."""
    def test_it_shows_the_straps_figures_and_the_hours_between_them(self):
        H = END // 3600; real = rows(100000, 88000) + [[h, 95000, 95000, 40, 30, 1, 95000] for h in range(H - 23, H - 6)]
        s, _ = T.scene(T.call(timeline()), real, END, produce.short_gold); c = s["card"]; line = c["price_line"]
        for k in ("title", "metric", "before", "after", "before_label", "after_label", "tone"): self.assertEqual(c[k], s[k])
        self.assertEqual((line["rows"][0], line["rows"][-1], line["start"], line["spoken"]), ([H - 24, 100000], [H, 88000], 100000, 88000))
        self.assertTrue(all([h, v] in [[r[0], r[2]] for r in real] for h, v in line["rows"])); self.assertEqual(c["note"], "His call: sell")

    def test_too_few_hours_give_bars_and_trouble_gives_the_strap(self):
        s, _ = T.scene(T.call(timeline()), rows(100000, 88000), END, produce.short_gold)
        self.assertNotIn("price_line", s["card"]); self.assertEqual((s["card"]["before_key"], s["card"]["after_key"]), ("YESTERDAY", "NOW"))
        was, T.card = T.card, lambda *a: 1 / 0
        try: s, _ = T.scene(T.call(timeline()), rows(100000, 88000), END, produce.short_gold)
        finally: T.card = was
        self.assertEqual(s["metric"], "−12%"); self.assertNotIn("card", s)

    def test_off_is_exactly_the_old_follow_up_and_the_words_never_change(self):
        def made():
            ep = episode(); T.attach(ep, "2026-12-25", lambda i: rows(100000, 88000, ep["snapshot"]), produce.short_gold, lambda: timeline(end=ep["snapshot"] - DAY)); return ep
        with_it = made(); os.environ["GOLDCANDLE_CALL_CARD"] = "off"
        try: without = made()
        finally: os.environ.pop("GOLDCANDLE_CALL_CARD")
        self.assertNotIn("card", without["yesterday"]); self.assertEqual({k: v for k, v in with_it["yesterday"].items() if k != "card"}, without["yesterday"])
        a, b = (S.build({"daily": x}, mode="short") for x in (with_it, without))   # so it adds no time and costs no story
        self.assertEqual([(x["voice"], x["shot"], x["role"]) for x in a["beats"]], [(x["voice"], x["shot"], x["role"]) for x in b["beats"]])

    def test_the_icon_comes_along_without_its_line_of_text(self):
        ep = dict(scenes=[], yesterday=dict(card=dict(item="7080", title="Essence of Water")))
        produce.add_item_info(ep, {"7080": ["Essence of Water", "", 2, 7, 10, "132852"]}, lambda p: {})
        self.assertEqual(ep["yesterday"]["card"]["icon"], "132852"); self.assertNotIn("about", ep["yesterday"]["card"])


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


class RunningScore(unittest.TestCase):
    """"LAST 7 CALLS JUDGED" on the follow-up (ROADMAP P30f): only calls judged on air, misses told, never counted twice."""
    def kept(self, n, now=80, since="2026-12-23"):
        import datetime as dt
        return [dict(day=(dt.date.fromisoformat(since) - dt.timedelta(days=k)).isoformat(), item=str(k), title=f"Item {k}", call="sell", before=100, after=now) for k in range(n)][::-1]

    def posted(self, calls=None, **show):
        t = timeline(); t["show"].update(show, key="2026-12-24", **({} if calls is None else {"calls": calls})); return t

    def daily(self, last, key="2026-12-25", earlier=None, now=88000):
        ep = episode(); T.attach(ep, key, lambda i: rows(100000, now, ep["snapshot"]), produce.short_gold, lambda: last and dict(last, show=dict(last["show"], snapshot=ep["snapshot"] - DAY)), earlier); return ep

    def test_it_waits_for_three_then_tells_the_misses_too(self):
        ep = self.daily(self.posted(self.kept(1))); self.assertNotIn("score", ep["yesterday"]); self.assertEqual(len(ep["calls"]), 2)
        ep = self.daily(self.posted(self.kept(1) + self.kept(1, now=130, since="2026-12-20") + self.kept(1, now=101, since="2026-12-19")))
        self.assertEqual(ep["yesterday"]["score"], dict(n=4, right=2, wrong=1, flat=1, text="Last 4 calls judged: 2 right, 1 wrong, 1 flat"))

    def test_only_the_last_seven_count(self):
        ep = self.daily(self.posted(self.kept(9))); self.assertEqual(ep["yesterday"]["score"]["n"], 7); self.assertEqual(ep["calls"][-1]["day"], "2026-12-24")

    def test_the_same_day_made_again_counts_once(self):
        one = self.daily(self.posted(self.kept(3))); again = self.daily(self.posted(one["calls"]))
        self.assertEqual(again["calls"], one["calls"]); self.assertEqual(again["yesterday"]["score"], one["yesterday"]["score"])

    def test_the_list_goes_from_show_to_show_and_no_figure_of_it_is_said(self):
        ep = self.daily(self.posted(self.kept(4))); s = S.build({"daily": ep}, mode="short"); S.check(s, {"daily": ep})
        self.assertEqual(s["calls"], ep["calls"]); plain = self.daily(self.posted()); del plain["calls"]
        self.assertEqual([b["voice"] for b in s["beats"]], [b["voice"] for b in S.build({"daily": plain}, mode="short")["beats"]])
        self.assertEqual(T.judged(json.loads(json.dumps(dict(show=s, timeline=[]))), "2026-12-26"), ep["calls"])

    def test_a_day_with_no_follow_up_keeps_the_list(self):
        last = self.posted(self.kept(4)); last["timeline"] = []
        ep = self.daily(last); self.assertNotIn("yesterday", ep); self.assertEqual(len(ep["calls"]), 4)
        self.assertEqual(S.build({"daily": ep}, mode="short")["calls"], ep["calls"])

    def test_the_first_list_starts_at_the_follow_up_that_aired(self):
        ep = self.daily(self.posted()); s = S.build({"daily": ep}, mode="short"); old = {k: v for k, v in s.items() if k not in ("calls", "beats")}
        got = T.judged(dict(show=dict(old, key="2026-12-25"), timeline=s["beats"]), "2026-12-26")
        self.assertEqual([(c["day"], c["title"], c["call"]) for c in got], [("2026-12-24", "Essence of Water", "sell")])
        self.assertEqual(T.judged(dict(show=dict(key="2026-12-25"), timeline=[]), "2026-12-26"), [])

    def test_damaged_or_future_entries_drop_out(self):
        bad = [None, 3, {}, dict(self.kept(1)[0], call="flip"), dict(self.kept(1)[0], after=0), dict(self.kept(1)[0], day="soon"), dict(self.kept(1)[0], day="2026-12-25"), dict(self.kept(1)[0], before="x")]
        self.assertEqual(T.last_calls(bad + self.kept(2, since="2026-12-20"), "2026-12-25"), self.kept(2, since="2026-12-20"))

    def test_after_a_day_without_a_daily_it_reads_the_one_before_and_never_skips_one_it_cant_read(self):
        os.environ["GITHUB_REPOSITORY"] = "x/y"
        def gh(days, error="gh: Not Found (HTTP 404)", files=True):
            def ask(*a):
                day = next((d for d in days if d in " ".join(a)), None)
                if "labels/" in a[1]:
                    if day is None: raise RuntimeError(error)
                    return "{}"
                if a[0] == "run": pathlib.Path(a[-1], "timeline.json").write_text(json.dumps(self.posted(self.kept(5)))); return ""
                return ("11\n" if files else "") if "artifacts" in a[1] else "schedule"
            return ask
        try:
            self.assertEqual(len(T.earlier_calls("2026-12-26", gh(["2026-12-24"]))), 5)
            self.assertEqual(T.earlier_calls("2026-12-26", gh(["2026-12-24"], files=False)), [])      # posted, gone: start over
            self.assertEqual(T.earlier_calls("2026-12-26", gh(["2026-12-24"], "HTTP 502")), [])        # GitHub won't say: start over
            self.assertEqual(T.earlier_calls("2026-12-31", gh(["2026-12-24"])), [])                     # too long ago
        finally: os.environ.pop("GITHUB_REPOSITORY")
        ep = self.daily(None, earlier=lambda: self.kept(4)); self.assertEqual(len(ep["calls"]), 4); self.assertNotIn("yesterday", ep)

    def test_no_trouble_with_it_costs_the_follow_up(self):
        def boom(): raise RuntimeError("no")
        ep = episode(); T.attach(ep, "2026-12-25", lambda i: [], produce.short_gold, lambda: None, boom); self.assertEqual(ep, episode())
        ep = self.daily(self.posted("nonsense")); self.assertIn("yesterday", ep)
        ep = self.daily(dict(self.posted(), timeline=self.posted()["timeline"] + [dict(role="callback", scene=3)])); self.assertIn("yesterday", ep); self.assertNotIn("calls", ep)

    def test_off_is_exactly_the_old_follow_up(self):
        os.environ["GOLDCANDLE_SCORE"] = "off"
        try: ep = self.daily(self.posted(self.kept(6)))
        finally: os.environ.pop("GOLDCANDLE_SCORE")
        self.assertNotIn("calls", ep); self.assertNotIn("score", ep["yesterday"]); self.assertNotIn("calls", S.build({"daily": ep}, mode="short"))

    def test_the_strap_keeps_every_count_inside_and_stays_up(self):
        import show3d as D
        from PIL import Image, ImageDraw
        from unittest.mock import patch
        real, seen = ImageDraw.ImageDraw.text, []
        def text(d, xy, t, *a, **k): seen.append((str(t), d.textbbox(xy, t, font=k.get("font"), anchor=k.get("anchor")))); return real(d, xy, t, *a, **k)
        for metric in ("−19%", "+1240%", "FLAT"):
            for right, wrong, flat in ((3, 3, 1), (0, 7, 0), (3, 0, 0)):
                sc = dict(label="YESTERDAY'S CALL", title="Essence of Water", metric=metric, tone="down", score=dict(n=right + wrong + flat, right=right, wrong=wrong, flat=flat))
                b = dict(role="callback", kind="daily", speaker="grix", scene=sc, strap="YESTERDAY'S CALL"); seen.clear()
                with patch.object(ImageDraw.ImageDraw, "text", text): late = D.strap(b, 5.5, False)
                words = [t for t, _ in seen]; self.assertIn("RIGHT", words); self.assertIn("WRONG", words); self.assertEqual("FLAT" in [w for w in words if w != metric], bool(flat) and metric != "FLAT")
                box = next(x for t, x in seen if t.startswith("LAST ")); fig = next((x[2] for t, x in seen if t == metric), 0)
                self.assertGreater(box[0], fig); self.assertLessEqual(max(x[2] for _, x in seen), D.v2.SAFE_R)
                self.assertEqual(late.tobytes(), D.strap(b, 2.0, False).tobytes())        # no fold while the score is up
        del sc["score"]; self.assertNotEqual(D.strap(b, 5.5, False).tobytes(), D.strap(b, 2.0, False).tobytes())


if __name__ == "__main__":
    unittest.main()
