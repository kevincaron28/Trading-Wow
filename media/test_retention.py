import datetime as dt, json, unittest
import retention as R

TL = dict(title=1.0, video=11.0, timeline=[dict(role="hook", start=0.0, length=3.0, voice="Up 41 percent."), dict(role="open", start=3.0, length=2.0, voice="Hello, I'm Grix."),
                                           dict(role="story", start=5.0, length=4.0, voice="Now 24 gold."), dict(role="sign", start=9.0, length=1.0, voice="Subscribe.")])
POINTS = [(i / 100, 1.0 if i <= 37 else 0.6 if i <= 80 else 0.5) for i in range(1, 101)]   # 40 points leave as the hello starts
V = dict(id="aaaaaaaaaaa", kind="daily", key="2026-12-22", on="2026-12-22")


class Retention(unittest.TestCase):
    def test_curve_states(self):
        ok = {"rows": [[i / 100, 1 - i / 200] for i in range(1, 101)]}
        self.assertEqual(R.curve("t", "aaaaaaaaaaa", "a", "b", lambda *a: (200, {}, json.dumps(ok).encode()))[1], "on")
        self.assertEqual(R.curve("t", "aaaaaaaaaaa", "a", "b", lambda *a: (200, {}, b'{"rows": []}')), ([], "none"))
        self.assertEqual(R.curve("t", "aaaaaaaaaaa", "a", "b", lambda *a: (403, {}, b"{}")), ([], "error 403"))

    def test_the_line_people_leave_on(self):
        rows = R.lines(TL, POINTS); top = R.leaves(rows)
        self.assertEqual([r["role"] for r in rows], ["title", "hook", "open", "story", "sign"])
        self.assertEqual((top["role"], top["start"], top["at_start"], top["at_end"]), ("open", 4.0, 100, 60))
        self.assertEqual(R.by_role(rows)[0][0], "open"); self.assertNotIn("sign", [k for k, _, _ in R.by_role(rows)])

    def test_update_keeps_old_rows_and_reads_a_new_short_until_it_settles(self):
        asked = []
        curve = lambda v: (asked.append(v), (POINTS, "on"))[1]
        first, notes = R.update("", [V], {}, curve, lambda k, key: TL, dt.date(2026, 12, 25))
        self.assertEqual(len(first.splitlines()), 6); self.assertIn("Grix's hello at 4 s", notes[0])
        again, _ = R.update(first, [V], {}, lambda v: ([], "error 500"), lambda k, key: TL, dt.date(2026, 12, 26)); self.assertEqual(again, first)
        late, _ = R.update(first, [V], {}, curve, lambda k, key: TL, dt.date(2027, 1, 2)); n = len(asked)
        R.update(late, [V], {}, curve, lambda k, key: TL, dt.date(2027, 1, 3)); self.assertEqual(len(asked), n)   # settled
        self.assertEqual(R.update("", [V], {}, curve, lambda k, key: TL, dt.date(2026, 12, 23))[1], [])            # too fresh to ask

    def test_a_missing_timeline_or_curve_is_said_and_stops_nothing(self):
        def gone(*_): raise RuntimeError("expired")
        text, notes = R.update("", [V, dict(V, id="bbbbbbbbbbb", key="2026-12-21", on="2026-12-21")], {}, lambda v: (POINTS, "on") if v[0] == "a" else ([], "none"), gone, dt.date(2026, 12, 25))
        self.assertEqual(len(text.splitlines()), 1); self.assertEqual(len(notes), 2)

    def test_labels_name_the_show_of_a_video(self):
        labels = [dict(name="posted youtube goldcandle-113-news-2026-12-21-w384317", description="posted uzee8s-ntFA 2026-12-23 06:44Z"),
                  dict(name="posted tiktok goldcandle-113-daily-2026-12-22", description="posted x"), dict(name="bug", description=None)]
        self.assertEqual(R.posted("x/y", lambda *a: json.dumps(labels)), [dict(id="uzee8s-ntFA", kind="news", key="2026-12-21-w384317", on="2026-12-23")])


if __name__ == "__main__":
    unittest.main()
