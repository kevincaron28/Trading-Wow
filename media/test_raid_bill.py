"""Raid prep's bill in gold (media/ROADMAP.md P30g)."""
import copy, datetime as dt, os, pathlib, sys, unittest
sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parent.parent / "studio3d")]
import live_day, produce as P, raid_bill as B, show_script as S, show_verdicts as V, thumbnail as T

KEY = "2026-12-29"   # a Tuesday: the raid before it was Friday, Dec 25


def rows_at(price, day="2026-12-25", n=5):
    h = int(live_day._at(day, (19, 0)).timestamp()) // 3600
    return [[h + i, price, price, 50, 50, 1] for i in range(n)]


def episode(**over):
    lst = dict(label="SHOPPING LIST", title="Tonight's shopping list", metric="TOP 3", tone="up", note="Raid prep index +3.2% in 24h • busiest first",
               voice="Busiest on the list: A, 10 gold; B, 20 gold; C, 30 gold.",
               rows=[dict(item=i, key=k, label="", value=v * 10000.0, tone=None) for i, k, v in ((1, "A", 10), (2, "B", 20), (3, "C", 30))])
    idx = dict(label="RAID PREP INDEX", title="Flasks, elixirs and potions", metric="+3.2%", tone="up", index_id="raidprep",
               voice="Raid prep report. Raid consumable prices rose 3.2 percent in 24 hours.")
    return dict(dict(kind="raid", key=KEY, snapshot=0, scenes=[idx, lst]), **over)


def bill(ep, then=(9, 18, 23), **kw):
    hours = {i + 1: rows_at(v * 10000, **kw) for i, v in enumerate(then)}
    return B.attach(ep, hours.get, P.pct, P.tone, P.gold, P.short_gold, P.speech_gold)


class RaidBill(unittest.TestCase):
    def tearDown(self): os.environ.pop("GOLDCANDLE_RAID_BILL", None)

    def test_the_night_before(self):
        self.assertEqual(B.last_night("2026-12-29"), dt.date(2026, 12, 25)); self.assertEqual(B.last_night("2027-01-01"), dt.date(2026, 12, 29))

    def test_adds_up_the_list_against_that_night(self):
        ep = episode(); self.assertTrue(bill(ep)); s, lst = ep["scenes"]
        self.assertEqual((s["label"], s["metric"], s["before"], s["after"], s["change"]), ("RAID BILL", "60g", 500000, 600000, 20.0))
        self.assertEqual(s["voice"], "Raid prep report. One of each on tonight's list costs 60 gold, 10 gold more than on Friday.")
        self.assertEqual(s["before_key"], "FRIDAY'S RAID"); self.assertNotIn("index_id", s)
        self.assertIn("+20% since Friday", lst["note"]); self.assertEqual(V.rule("raid", lst)[0], "raid_up")

    def test_keeps_the_index_when_the_night_is_not_known(self):
        for kw in (dict(n=2), dict(day="2026-12-22")):
            ep = episode(); self.assertFalse(bill(ep, **kw)); self.assertEqual(ep["scenes"][0]["label"], "RAID PREP INDEX")
        ep = episode(); self.assertFalse(bill(ep, then=(1, 2, 3)))   # twenty times the price: not a bill to compare
        os.environ["GOLDCANDLE_RAID_BILL"] = "off"; self.assertFalse(bill(episode()))

    def test_about_the_same(self):
        ep = episode(); bill(ep, then=(10, 20, 30)); self.assertIn("about the same as on Friday", ep["scenes"][0]["voice"])
        self.assertEqual(ep["scenes"][0]["tone"], "gold"); self.assertEqual(V.rule("raid", ep["scenes"][1])[0], "raid_steady")

    def test_said_once_and_titled_in_gold(self):
        ep = episode(); bill(ep); s = ep["scenes"][0]
        self.assertEqual(S.hook(ep)[0], "Tonight's raid bill: 60 gold.")
        self.assertEqual(S.after_hook("raid", s), "Raid prep report. That's 10 gold more than on Friday, for one of each on the list.")
        self.assertEqual(S.raid_price_mood(ep), "up"); self.assertEqual(T.hook(ep)["headline"], "Raid night bill: 60g for one of each, up 20% since Friday")
        ep = episode(raid_on=True); bill(ep); self.assertEqual(ep["scenes"][0]["after_key"], "THIS RAID")

    def test_the_title_rounds_like_grix(self):
        for p in (4.5, 5.5, 6.5, 8.5, 12.5): self.assertEqual(T.whole(-p), f"{int(p + 0.5)}%")


    def test_every_size_of_move_passes_the_shows_own_check(self):
        # Jan 1: a bill 7.6 percent down stopped raid prep, because Grix's "about 8 percent" was not traced to the note's "−7.6%"
        seen = set()
        for key, day in ((KEY, "2026-12-25"), ("2027-01-01", "2026-12-29"), ("2027-01-05", "2027-01-01")):
            for over in (False, True):
                for then in range(500, 760, 3):
                    ep = episode(key=key, date="JAN 01, 2027", **({"raid_on": True} if over else {}))
                    self.assertTrue(bill(ep, then=(then / 60, then / 30, then / 20), day=day))
                    show = S.build({"raid": ep}); S.check(show, {"raid": ep}); seen.add(V.rule("raid", ep["scenes"][1])[0])
        self.assertEqual(seen, {"raid_up", "raid_down", "raid_steady"})

    def test_a_percent_nobody_measured_still_stops_it(self):
        ep = episode(date="JAN 01, 2027"); bill(ep, then=(10.8, 21.7, 32.5)); show = S.build({"raid": ep})
        show["beats"][-1]["voice"] = "Down about 9 percent."
        with self.assertRaises(ValueError): S.check(show, {"raid": ep})


if __name__ == "__main__":
    unittest.main()
