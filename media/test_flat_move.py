"""A move that shows as zero (Kevin, Dec 31: Grix said "The market rose 0 percent" in the Dec 30 daily). Every show is built
from the real recap of Dec 22, 2026 with its index, raid and volume moves set to almost nothing, in every sentence shape:
no line, card, caption or description may give a zero move a direction, a sign or "0 percent"."""
import copy, datetime as dt, json, pathlib, re, sys, unittest
HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "studio3d")]
import produce as P, french as F, podcast as PC, podcast_fr as Q, long_weekly as LW, spoken_money as SM, broadcast_v2 as v2
import show_script as S, show_fr

UTC = dt.timezone.utc
FIX = HERE / "fixtures" / "french-weekly"
ZERO = re.compile(r"(?<![\d.,\u00a0])0(?:[.,]0)?[\s\u00a0]*(?:percent|pour cent)|[+\-−]0(?:[.,]0)?[\s\u00a0]*%"
                  r"|\b(?:rose|fell|up|down|monté|baissé|hausse|baisse)(?: de)? 0(?!\d|[.,]\d)", re.I)
TINY = (0, 0.04, -0.04)


def recap(kind, key, c):
    """The fixture's week as a `kind` recap for `key`, with its overall moves all equal to c."""
    r = json.loads((FIX / "recap/113/weekly-2026-12-22.json").read_text()); day = dt.date.fromisoformat(key)
    for x in r["indexes"]:
        if x[0] in ("gl100", "raidprep"): x[2], x[3] = x[1] * (1 + c / 100), c
    for k in ("raid", "volume"): r[k]["change"] = c
    r["volume"]["prevPerDay"] = r["volume"]["perDay"] / (1 + c / 100)
    end = dt.datetime.combine(day, dt.time(15), UTC).timestamp() if kind == "weekly" else P.day_end(day)
    r.update(kind="daily" if kind == "raid" else kind, key=key, end=end, start=end - 7 * 86400 if kind == "weekly" else P.day_end(day - dt.timedelta(days=1)))
    return r


def texts(x):
    if isinstance(x, dict): return [t for v in x.values() for t in texts(v)]
    if isinstance(x, (list, tuple)): return [t for v in x for t in texts(v)]
    return [x] if isinstance(x, str) else []


class FlatMove(unittest.TestCase):
    def setUp(self):
        self.cat = json.loads((FIX / "items.json").read_text())

    def clean(self, *things):
        for t in texts(things): self.assertIsNone(ZERO.search(t), t)

    def test_words_sign_and_color(self):
        for c in (*TINY, 0.0499, -0.0499):
            self.assertEqual((P.moved(c), P.pct(c), P.tone(c), P.move_phrase(c)), ("barely moved", "0%", "gold", "barely moved"))
            self.assertEqual((F.direction(c), F.pct(c)), ("est resté stable", "0\u00a0%"))
        self.assertEqual((P.moved(0.06), P.pct(0.06), P.tone(0.06)), ("rose 0.1 percent", "+0.1%", "up"))   # a small move is still one
        self.assertEqual((P.moved(-0.3), P.pct(-0.3), P.tone(-0.3)), ("fell 0.3 percent", "−0.3%", "down"))
        self.assertEqual(F.direction(-0.3), "a baissé de 0,3 pour cent")
        self.clean(P.moved(0.5), P.pct(10), "10 percent", "100 percent", "0.3 percent")   # what this file refuses is only a zero
        for bad in ("rose 0 percent", "+0.0%", "a monté de 0 pour cent", "−0,0\u00a0%", "ore down 0."): self.assertIsNotNone(ZERO.search(bad), bad)

    def test_index_board(self):
        r = {"indexes": [["ores", 100, 96, -4.0], ["enchanting", 100, 102.9, 2.9], ["cloth", 100, 102, 2.0]]}
        for c in TINY:
            b = P.sector_board(r, "in 24 hours", ["gl100", 100, 100 + c, c])
            self.assertTrue(b["voice"].startswith("The market barely moved: ore down 4 percent, "), b["voice"])   # "percent" once
            self.assertEqual(b["voice"].count("percent"), 1)
            self.assertTrue(b["copy"].startswith("The GoldCandle one hundred barely moved: ore down 4 percent, "))
            self.assertEqual((b["metric"], b["tone"], b["rows"][0]["label"], b["rows"][0]["tone"]), ("0%", "gold", "0%", "gold"))
            lit = [p for _, p in v2.card_cues(b, [(i * .3, i * .3 + .2, w) for i, w in enumerate(SM.say(b["voice"]).split())])]
            self.assertEqual([p for p in lit if p.startswith("row")], ["row1", "row2"])   # each sector lights when it is said

    def test_shorts(self):
        said = set()
        for c in TINY:
            for k in range(6):
                for kind, day in (("daily", dt.date(2026, 12, 14)), ("raid", dt.date(2026, 12, 15)), ("weekly", dt.date(2026, 12, 1))):
                    key = (day + dt.timedelta(days=k if kind == "daily" else 7 * k)).isoformat(); r = recap(kind, key, c)
                    now = dt.datetime.fromtimestamp(r["end"], UTC) + dt.timedelta(hours=2)
                    ep = P.recap_episode(r, self.cat, kind, key, now, manual=True); self.assertIsNotNone(ep, (kind, key))
                    show = S.build({kind: ep}); S.check(show, {kind: ep})
                    self.clean(ep, P.metadata(ep), [b["voice"] for b in show["beats"]])
                    said |= {b["voice"] for b in show["beats"] if "barely moved" in b["voice"]} | {s["voice"] for s in ep["scenes"] if "barely moved" in s["voice"]}
        self.assertTrue(any(t.startswith("The market barely moved: ") for t in said), said)
        self.assertTrue(any("raid" in t.lower() and "prices barely moved" in t for t in said), said)

    def test_raid_sales_line(self):
        """The RAID MARKET card, which the other cards usually push out."""
        said = set()
        for k in range(4):
            key = (dt.date(2026, 12, 14) + dt.timedelta(days=k)).isoformat(); r = recap("daily", key, 0.04)
            for x in ("flips", "crafts", "cooldowns", "highs", "volume"): r.pop(x, None)
            ep = P.recap_episode(r, self.cat, "daily", key, dt.datetime.fromtimestamp(r["end"], UTC) + dt.timedelta(hours=2), manual=True)
            said |= {(s["voice"], s["metric"], s["tone"]) for s in ep["scenes"] if s["label"] == "RAID MARKET"}
        self.assertEqual(said, {("Raid consumable sales barely moved from the day before.", "0%", "gold")})

    def test_french_weekly_and_podcasts(self):
        for c in TINY:
            for k in range(3):
                key = (dt.date(2026, 12, 8) + dt.timedelta(days=7 * k)).isoformat(); r = recap("weekly", key, c)
                now = dt.datetime.fromtimestamp(r["end"], UTC) + dt.timedelta(hours=2)
                ep = F.weekly_episode(copy.deepcopy(r), self.cat, key, now, True)
                self.clean([{x: y for x, y in s.items()} for s in ep["scenes"]], ep.get("ticker"), F.metadata(ep)["youtube"])
                self.assertTrue(any("est resté stable" in s["voice"] for s in ep["scenes"]))
                fr = Q.build(copy.deepcopy(r), self.cat, key, now, True); self.clean(fr)
                self.assertTrue(any("n'a presque pas bougé" in l["text"] for s in fr for l in s["lines"]))
                segs = PC.build(copy.deepcopy(r), self.cat, key, now); self.clean(segs)
                lines = [(s["name"], l["text"]) for s in segs for l in s["lines"] if "barely moved" in l["text"]]
                self.assertEqual([t for _, t in lines], ["The GoldCandle one hundred index barely moved this week.", "Raid consumable sales barely moved from last week."])

    def test_long_weekly_still_has_its_card(self):
        self.assertEqual(LW.pct_text("The GoldCandle one hundred index barely moved this week."), ("0%", "gold"))

    def test_no_arrow_on_a_flat_card(self):
        from PIL import Image, ImageDraw
        for c, arrow in ((0.04, 0), (3.0, 1), (-3.0, -1)):
            s = P.compare("MARKET INDEX", "GoldCandle 100", 100.0, 100.0 + c, c, "x"); im = Image.new("RGBA", (900, 700))
            geo = v2.chart_card(im, ImageDraw.Draw(im), s, 900, 700, 800, dict(kind="daily"), "pts", dict(kind="daily", scenes=[s], snapshot=0))
            self.assertEqual(geo["arrow"], arrow)


if __name__ == "__main__": unittest.main()
