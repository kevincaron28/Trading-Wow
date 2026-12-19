import datetime as dt, json, pathlib, re, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import catch_up, faction_gap as fg, publish, ready_post
from produce import base_episode, gold, metadata, name, short_gold, sign_off, speech_gold

NOW = dt.datetime(2026, 12, 20, 16, tzinfo=dt.timezone.utc); T = NOW.timestamp() - 3600
CAT = {str(i): [f"Item {chr(64 + i)}", ""] for i in range(1, 9)}
FMT = dict(name=name, gold=gold, short_gold=short_gold, speech_gold=speech_gold)
def row(price, week=None, sold=500, listed=100): return [price, price, listed, 9, price, week or price, sold, price, sold]
def snaps(a, h, b, t=T): return {s: {"t": t, "items": x} for s, x in (("alliance", a), ("horde", h), ("blackwater", b))}
def make(s, **k): return fg.episode(s, CAT, "2026-12-20", NOW, base_episode, FMT, **k)
A = {"1": row(30000), "2": row(200000), "3": row(20000), "4": row(50000)}
H = {"1": row(40000), "2": row(160000), "3": row(21000), "4": row(50000)}
B = {"3": row(40000, sold=60)}


class FactionGap(unittest.TestCase):
    def test_the_stories(self):
        ep = make(snaps(A, H, B)); by = {s["label"]: s for s in ep["scenes"]}
        self.assertEqual((by["CHEAPER ON ALLIANCE"]["title"], by["CHEAPER ON ALLIANCE"]["metric"]), ("Item A", "25% LESS"))
        self.assertEqual((by["CHEAPER ON HORDE"]["title"], by["CHEAPER ON HORDE"]["metric"]), ("Item B", "20% LESS"))
        self.assertEqual(by["WHO'S CHEAPER"]["metric"], "2 vs 1")          # the same price on both sides counts for neither

    def test_blackwater_profit_is_after_the_cut(self):
        s = next(s for s in make(snaps(A, H, B))["scenes"] if s["label"] == "THROUGH BLACKWATER")
        self.assertEqual((s["before"], s["after"], s["metric"]), (20000, 34000, "+1g 40s"))   # 4g less 15%, bought at 2g
        self.assertIn("15 percent cut", s["voice"]); self.assertIn("if it sells", s["voice"]); self.assertIn("deposit not included", s["note"])

    def test_one_odd_listing_is_not_a_story(self):
        # Scale of Onyxia, Dec 19: 4g on Alliance, 29g on Horde, near level over the week.
        h = {**H, "5": row(290000, week=45000)}; a = {**A, "5": row(40000)}
        self.assertNotIn("Item E", json.dumps(make(snaps(a, h, {**B, "5": row(155000, week=400000)}))))

    def test_slow_sellers_and_cheap_items_are_left_out(self):
        for bad in (row(30000, sold=3), row(9000), row(30000, listed=2), row(20000, sold=20)):
            self.assertFalse(fg.good(bad), bad)
        self.assertFalse(fg.good([1, 2])); self.assertFalse(fg.good(None))
        self.assertFalse(fg.good_blackwater(row(40000, sold=5)))

    def test_no_show_on_old_or_mismatched_prices(self):
        self.assertIsNone(make(snaps(A, H, B, t=NOW.timestamp() - 6 * 3600)))
        s = snaps(A, H, B); s["blackwater"]["t"] -= 3600; self.assertIsNone(make(s))
        s = snaps(A, H, B); del s["horde"]["t"]; self.assertIsNone(make(s))
        self.assertIsNone(make(snaps(A, A, B)))                             # no gap, no show

    def test_price_must_be_in_this_snapshot(self):
        ep = make(snaps(A, H, B), in_snapshot=lambda side, item, r: item != "1")
        self.assertEqual(ep["scenes"][0]["title"], "Item B")

    def test_labels_and_posting(self):
        ep = sign_off(make(snaps(A, H, B))); md = metadata(ep)
        self.assertEqual((ep["anchor"], md["episode_id"]), ("zip", "goldcandle-113-gap-2026-12-20"))
        self.assertIn("Item A costs 25% less on Alliance", md["youtube"]["title"]); self.assertLessEqual(len(md["youtube"]["title"]), 100)
        self.assertIn("Horde, Alliance and Blackwater", md["tiktok"]["caption"]); self.assertNotIn("US PvP Horde •", md["tiktok"]["caption"])
        self.assertGreater(publish.deadline(md), NOW)
        # the 3D shows refuse an episode whose house label they don't know (Dec 19: stopped the first sample)
        self.assertIn(ep["house"], (pathlib.Path(__file__).resolve().parent.parent / "studio3d" / "episode3d.py").read_text(encoding="utf-8"))
        self.assertTrue(ready_post.ARTIFACT_RE.match("goldcandle-live-gap-2026-12-20"))
        self.assertIn(("goldcandle-live-gap-2026-12-20", "goldcandle-113-gap-2026-12-20"), catch_up.wanted(NOW))


if __name__ == "__main__": unittest.main()
