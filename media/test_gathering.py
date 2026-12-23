"""Gathered materials (media/gathering.py, media/ROADMAP.md F9)."""
import datetime as dt, sys, unittest
from pathlib import Path
import gathering as ga, produce as P

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "studio3d"))
import show_script  # noqa: E402

# Real figures of index/113.json (US PvP Horde) on Dec 16, 2026, 12:00 UTC, 7 days before, and Nov 18 02:00 UTC.
NOW = dt.datetime(2026, 12, 16, 12, 30, tzinfo=dt.timezone.utc)
NH = int(NOW.timestamp()) // 3600
REAL = {"herbs": (34.81, 53.47, 45.61), "ores": (47.03, 48.02, 43.81), "leather": (40.49, 29.93, 21.35)}


def series(own, week_ago, now, gaps=()):
    hours = {ga.OWN_SINCE: own, NH - ga.WEEK_H: week_ago, NH: now}
    for h in range(ga.OWN_SINCE + 1, NH):
        if h not in hours and h not in gaps: hours[h] = (week_ago + now) / 2
    return {"hourly": [[h, v] for h, v in sorted(hours.items())]}


def indexes(**over):
    v = dict(REAL, **over)
    return {k: series(*x) for k, x in v.items()}


class Gathering(unittest.TestCase):
    def scene(self, idx, env=None):
        return ga.scene(idx, NOW, P.speech_pct, P.pct, env or {})

    def test_all_three_fell(self):
        s = self.scene(indexes())
        self.assertEqual((s["label"], s["title"], s["metric"], s["tone"]), ("GATHERED MATS", "Leather index, 7 days", "−29%", "down"))
        self.assertEqual((s["before"], s["after"], s["before_label"], s["after_label"]), (29.93, 21.35, "29.93 pts", "21.35 pts"))
        self.assertEqual(s["voice"], "Gathered materials all fell in seven days on our indexes: herbs 15 percent, "
                                     "ore 8.8 percent, leather 29 percent. Since our hourly prices began on November 18, "
                                     "leather is down 47 percent.")
        self.assertEqual(s["note"], "Herbs −15% • Ore −8.8% • Leather −29% • 7 days • since Nov 18: Herbs +31%, Ore −6.8%, "
                                    "Leather −47% • what moved, not why")
        for word in ("because", "talent", "Bountiful", "Legacy", "buy", "sell"):
            self.assertNotIn(word.lower(), s["voice"].lower())

    def test_all_three_rose(self):
        s = self.scene(indexes(herbs=(30, 40, 44), ores=(30, 40, 42), leather=(30, 40, 46)))
        self.assertTrue(s["voice"].startswith("Gathered materials all rose in seven days"))
        self.assertEqual(s["tone"], "up")

    def test_what_makes_no_card(self):
        self.assertIsNone(self.scene(indexes(ores=(47.03, 48.02, 46.0))))           # ore only 4.2% down
        self.assertIsNone(self.scene(indexes(ores=(47.03, 40.0, 44.0))))            # ore went up
        no_now = indexes(); no_now["herbs"]["hourly"] = [r for r in no_now["herbs"]["hourly"] if r[0] < NH - 3]
        self.assertIsNone(self.scene(no_now))                                       # no value in the last 3 hours
        gap = indexes(); gap["ores"] = series(*REAL["ores"], gaps=range(NH - ga.WEEK_H - 5, NH - ga.WEEK_H + 1))
        gap["ores"]["hourly"] = [r for r in gap["ores"]["hourly"] if r[0] != NH - ga.WEEK_H]
        self.assertIsNone(self.scene(gap))                                          # nothing near the hour 7 days ago
        idx = indexes(); del idx["leather"]
        self.assertIsNone(self.scene(idx))
        self.assertIsNone(self.scene(None))

    def test_switch(self):
        self.assertIsNone(self.scene(indexes(), {"GOLDCANDLE_GATHERING": "off"}))
        self.assertTrue(ga.on({})); self.assertFalse(ga.on({"GOLDCANDLE_GATHERING": "OFF"}))

    def test_the_daily_reads_the_index_file(self):
        calls = []
        card = P.gathering_card(lambda f: calls.append(f) or {"indexes": indexes()}, NOW)
        self.assertEqual(card()["metric"], "−29%"); self.assertEqual(calls, ["index/113.json"])

    def test_fenwick_reads_it(self):
        self.assertEqual(show_script.SEGMENT["GATHERED MATS"], "fenwick")


if __name__ == "__main__":
    unittest.main()
