"""The long YouTube weekly (media/long_weekly.py): figures only from the spoken words, timing from the podcast, chapters
YouTube accepts, posting only with the switch file and from the first public week, frames the right size."""
import json, os, pathlib, re, subprocess, tempfile, unittest
import long_weekly as L
import podcast as PC
import publish, captions
import test_podcast as TP

# Real lines from the Dec 22 episode (podcast run 8), one per card shape.
LINES = [
    ("risers", "Back to Blue Sapphire: it jumped 81 percent, from 6 gold, 85 silver to 12 gold, 40 silver. About 212 sold a day.", "TOP GAINER"),
    ("risers", "Then Truesilver Transformer. It jumped 72 percent, and sits at 4 gold, 90 silver, from 2 gold, 85 silver. About 140 sold a day.", "RISER"),
    ("risers", "Fel Crystal: jumped 61 percent. It started the week at 11 gold, 48 silver and ends at 18 gold, 51 silver. About 169 sold a day.", "RISER"),
    ("fallers", "Refined Deeprock Salt lost more than half its value, down 56 percent this week, from 25 gold, 94 silver to 11 gold, 38 silver. That's its weekly low. About 204 sold a day.", "TOP FALLER"),
    ("record highs", "Elemental Earth set a record, closing at 1 gold, 35 silver, past its old best of 73 silver, 98 copper.", "RECORD HIGH"),
    ("record highs", "Elemental Air closed at 1 gold, 37 silver, the highest in 40 days of data. The old record was 1 gold, 14 silver.", "RECORD HIGH"),
    ("market", "The GoldCandle one hundred index fell 13 percent this week.", "MARKET INDEX"),
    ("market", "Herbs moved the most of the sector indexes: down 44 percent.", "SECTOR INDEX"),
    ("market", "Players traded about 735 thousand gold a day this week, down 27 percent on last week.", "GOLD TRADED"),
    ("workbench", "GoldCandle flagged 34 flips this week, and 28 hit their target.", "FLIP SCORECARD"),
    ("workbench", "The best one was Heavy Brown Bag, about 1 gold, 70 silver profit each.", "DOCKSIDE FLIP"),
    ("workbench", "Best craft at the end of the week: Handguards of Glory, about 90 gold, 47 silver profit each, a 22 percent margin after the auction house cut.", "TOP CRAFT"),
    ("workbench", "Then Greaves of Glory, about 35 gold, 95 silver each.", "CRAFT"),
    ("workbench", "Raid consumable sales fell 4.2 percent from last week.", "RAID SUPPLIES"),
    ("faction gap", "Fused Wiring: 2 gold, 16 silver on Alliance, 3 gold, 60 silver on Horde. That's 40 percent less on Alliance.", "FACTION GAP"),
    ("faction gap", "Now Blackwater, the neutral house. Elixir of the Owl: 1 gold, 50 silver on Alliance, 2 gold, 90 silver at Blackwater. After the 15 percent cut, that leaves 97 silver each, if it sells.", "FACTION GAP"),
    ("faction gap", "Out of 70 items that sell well on both sides, 45 are cheaper on Alliance and 25 on Horde.", "FACTION GAP"),
]


def card_numbers(card):
    shown = " ".join(str(card.get(k, "")) for k in ("metric", "before_label", "after_label", "note", "title"))
    return re.findall(r"\d[\d,.]*\d|\d", shown)


def spoken_numbers(text):
    out = set(re.findall(r"\d[\d,.]*\d|\d", text))
    if "one hundred" in text: out.add("100")        # "GoldCandle one hundred" is the GoldCandle 100
    return out


class Figures(unittest.TestCase):
    def test_money_and_gold(self):
        self.assertEqual(L.money("from 6 gold, 85 silver to 12 gold, 40 silver"), [68500, 124000])
        self.assertEqual(L.money("73 silver, 98 copper and 45 gold and 5 copper"), [7398, 450000, 5])
        self.assertEqual(L.money("about 1,234 gold"), [12340000])
        self.assertEqual(L.gold(124000), "12g 40s"); self.assertEqual(L.gold(7398), "73s 98c")

    def test_every_card_figure_is_said(self):
        """Rule 1: a card shows only figures its own sentence says (the sentence was made from the verified recap)."""
        for seg, text, label in LINES:
            card = L.parse_card(seg, text, 0 if label.startswith("TOP") else 1, {})
            self.assertEqual(card.get("label"), label, text)
            said = spoken_numbers(text)
            for n in card_numbers(card):
                self.assertIn(n, said, (text, card))

    def test_moves_keep_their_direction(self):
        self.assertEqual(L.pct_text("down 56 percent this week")[:2], ("−56%", "down"))
        self.assertEqual(L.pct_text("It jumped 81 percent")[:2], ("+81%", "up"))
        self.assertEqual(L.pct_text("Item A more than doubled this week")[0], "MORE THAN DOUBLED")
        c = L.parse_card("risers", LINES[1][1], 1, {})
        self.assertEqual((c["before_label"], c["after_label"]), ("2g 85s", "4g 90s"))   # "sits at B, from A"

    def test_cards_from_the_podcast_script(self):
        """Every figure line podcast.py writes for a week gets a figure card, not the plain words card (except the news and the
        item of the week, which are words)."""
        segs = PC.build(TP.week(), TP.CAT, TP.KEY, TP.NOW, tips=None)
        timed = [dict(name=s["name"], start=i * 10.0, end=i * 10.0 + 9,
                      lines=[dict(l, start=i * 10.0 + k, end=i * 10.0 + k + .9) for k, l in enumerate(s["lines"])]) for i, s in enumerate(segs)]
        p = L.plan(timed, key=TP.KEY)
        for b in p["beats"]:
            if b["card"] is None or not re.search(r"\d", b["text"]): continue
            if b["text"] not in [l["text"] for s in segs for l in s["lines"] if l["fact"]]: continue
            card = b["card"]
            self.assertNotIn("text", card, b["text"])
            for n in card_numbers(card): self.assertIn(n, spoken_numbers(b["text"]), (b["text"], card))
        self.assertTrue(p["ticker"]); self.assertEqual(p["head"]["name"], "Item A")

    def test_event_calendar_cards(self):
        """The podcast's event segment (game_events.podcast_segment) gets its own name and cards: the dates it says, then
        Blizzard's highlights, then the event goods' moves; and no card without an event named first."""
        self.assertEqual(L.SEGMENTS["event calendar"][0], "EVENT CALENDAR"); ctx = {}
        c = L.parse_card("event calendar", "The Feast of Winter Veil is on in WoW Forever. Blizzard's dates run from Tuesday, December "
                         "fifteenth to Saturday, January second. So it ends this week.", 0, ctx)
        self.assertEqual((c["label"], c["title"], c["metric"], c["note"]),
                         ("IN-GAME EVENT", "Feast of Winter Veil", "UNTIL JAN 2", "Blizzard's dates: December 15 to January 2"))
        c = L.parse_card("event calendar", "From Blizzard's post: Ice Cold Milk comes from any innkeeper.", 1, ctx)
        self.assertEqual((c["text"], c["title"]), (["Ice Cold Milk comes from any innkeeper."], "Feast of Winter Veil"))
        c = L.parse_card("event calendar", "Before it ends on Saturday, January second: Holiday quests start in Orgrimmar and Ironforge.", 2, ctx)
        self.assertEqual(len(c["text"]), 2)
        c = L.parse_card("event calendar", "In the Feast of Winter Veil basket: Egg Nog rose 51 percent over seven days, to 45 silver, 30 copper. "
                         "Elixir of Frost Power fell 25 percent over seven days, to 1 gold.", 3, ctx)
        self.assertEqual((c["label"], len(c["text"])), ("EVENT GOODS", 2))
        c = L.parse_card("event calendar", "The Darkmoon Faire starts Monday, January twenty-first in WoW Forever, and runs to Sunday, January "
                         "twenty-seventh, by Blizzard's dates.", 0, {})
        self.assertEqual((c["title"], c["metric"], c["note"]), ("Darkmoon Faire", "FROM JAN 21", "Blizzard's dates: January 21 to January 27"))
        self.assertEqual(L.parse_card("event calendar", "Something else.", 0, {})["text"], ["Something else."])

    def test_event_segment_as_the_podcast_writes_it(self):
        import datetime as dt, game_events as GE
        seg = GE.podcast_segment(dt.date(2026, 12, 29), dt.datetime(2026, 12, 29, 18, tzinfo=dt.timezone.utc), None, None, {}, {}, lambda slot, lst: lst[0])
        ctx = {}; facts = [l["text"] for l in seg["lines"] if l["fact"]]
        cards = [L.parse_card(seg["name"], t, k, ctx) for k, t in enumerate(facts)]
        self.assertEqual(cards[0]["metric"], "UNTIL JAN 2")
        self.assertTrue(all(c["title"] == "Feast of Winter Veil" for c in cards), cards)

    def test_the_short_shows_only_with_the_same_top_item(self):
        pub = {"youtube": {"title": "Week in Gold | Unsanctified Grenade more than doubles this week"}}
        self.assertTrue(L.same_top(pub, "Unsanctified Grenade"))
        self.assertFalse(L.same_top(pub, "EZ-Thro Shell"))
        self.assertFalse(L.same_top(None, "EZ-Thro Shell")); self.assertFalse(L.same_top(pub, None))

    def test_short_card_and_sparks(self):
        cards = {"key": TP.KEY, "scenes": [dict(label="TOP GAINER", title="Blue Sapphire", metric="+81%"), dict(label="MARKET INDEX", title="GoldCandle 100")]}
        self.assertEqual(L.short_card("risers", LINES[0][1], cards)["metric"], "+81%")
        self.assertEqual(L.short_card("market", LINES[6][1], cards)["label"], "MARKET INDEX")
        self.assertIsNone(L.short_card("risers", LINES[1][1], cards))
        catalog = {"7": ["Truesilver Transformer", ""]}
        recap = {"risers": [[7, 28500, 49000, 72, 140]], "sparks": {"7": [28500, 30000, 40000, 45000, 49000]}}
        c = L.add_sparks(L.parse_card("risers", LINES[1][1], 1, {}), recap, catalog)
        self.assertEqual(c["spark"][-1], 49000)
        recap["sparks"]["7"][-1] = 47000                            # the line doesn't end on the published price: no line
        self.assertNotIn("spark", L.add_sparks(L.parse_card("risers", LINES[1][1], 1, {}), recap, catalog))


class Timing(unittest.TestCase):
    def segs(self):
        return [dict(name="cold open", sting=None, lines=[PC.line("grix", "Item A more than doubled this week, to 4 gold, 80 silver.", True)]),
                dict(name="hello", sting="opening", lines=[PC.line("grix", PC.INTRO[0]), PC.line("grix", PC.CREW[0])]),
                dict(name="market", sting="turn", lines=[PC.line("grix", PC.TO_INDEX[0]),
                                                         PC.line("fenwick", "The GoldCandle one hundred index rose 6 percent this week.", True),
                                                         PC.line("fenwick", "Herbs moved the most of the sector indexes: down 40 percent.", True)]),
                dict(name="sign-off", sting="closing", lines=[PC.line("grix", PC.OUTRO[0]), PC.line("grix", PC.CTA)])]

    def test_podcast_writes_its_timeline_and_the_pauses_agree(self):
        """podcast.render writes when each line is said; for an older episode without that file, align() finds the same
        line starts from the pauses (within a third of a second), with the harbour and bells on. Those older episodes all
        have the pace of Dec 22, so that one is rendered here."""
        keep = PC.speak; PC.speak = TP.fake_voice; os.environ["GOLDCANDLE_PODCAST_PACE"] = "slow"
        try:
            with tempfile.TemporaryDirectory() as tmp:
                segs = self.segs(); mp3 = PC.render(segs, tmp, TP.KEY, "natural")
                tl = json.loads((pathlib.Path(tmp) / "timeline.json").read_text())
                self.assertEqual([[l["text"] for l in s["lines"]] for s in tl["segments"]], [[l["text"] for l in s["lines"]] for s in segs])
                truth = [l for s in tl["segments"] for l in s["lines"]]
                self.assertTrue(all(a["end"] <= b["start"] for a, b in zip(truth, truth[1:])))
                self.assertLessEqual(truth[-1]["end"], L.duration(mp3) + 0.1)
                got = L.align(segs, L.silences(mp3), L.duration(mp3))
                for g, t in zip(got, truth): self.assertLess(abs(g["start"] - t["start"]), 0.35, (g, t["start"], t["text"]))
                # timed_segments prefers the podcast's own file
                (pathlib.Path(tmp) / "script.json").write_text(json.dumps(segs))
                ts = L.timed_segments(pathlib.Path(tmp), L.load_script(pathlib.Path(tmp)), mp3)
                self.assertEqual(ts[2]["lines"][1]["start"], tl["segments"][2]["lines"][1]["start"])
        finally:
            PC.speak = keep; os.environ.pop("GOLDCANDLE_PODCAST_PACE", None)

    def test_script_txt_marks_facts(self):
        with tempfile.TemporaryDirectory() as tmp:
            pathlib.Path(tmp, "script.txt").write_text("[newsroom]\nGRIX: Fenwick?\nFENWICK: From Friday: Blizzard has WoW Forever news.\n"
                                                      "[market]\nFENWICK: The GoldCandle one hundred index fell 13 percent this week.\n")
            s = L.load_script(pathlib.Path(tmp))
            self.assertEqual([[l["fact"] for l in x["lines"]] for x in s], [[False, True], [True]])


class Publishing(unittest.TestCase):
    def plan(self):
        names = ["cold open", "hello", "market", "risers", "fallers", "workbench", "sign-off"]
        starts = [0, 12.8, 26.3, 48.6, 112.9, 275.9, 460.1]
        segs = [dict(name=n, start=s, end=(starts[i + 1] if i + 1 < len(starts) else 471.6)) for i, (n, s) in enumerate(zip(names, starts))]
        beats = [dict(seg=0, who="grix", text="The biggest move of the week: Blue Sapphire. It jumped 81 percent, to 12 gold, 40 silver.",
                      start=2.2, end=9.0, card=None, card_id="0-title")]
        return dict(key="2026-12-22", segments=segs, beats=beats, ticker=[], end=471.6, cards_ep=None,
                    head=dict(name="Blue Sapphire", metric="+81%", tone="up", price="12g 40s"))

    def test_chapters(self):
        ch = L.chapters(self.plan()["segments"], 481.6)
        self.assertEqual(ch[0], (0.0, "The biggest move of the week"))
        self.assertTrue(all(b[0] - a[0] >= L.CHAPTER_MIN for a, b in zip(ch, ch[1:])))
        self.assertEqual(L.chapters([dict(name="hello", start=0, end=5), dict(name="market", start=5, end=9)], 9), [])

    def test_metadata_fits_youtube_and_publish(self):
        md = L.metadata(self.plan(), "2026-12-22", None, 481.6)
        y = md["youtube"]
        self.assertLessEqual(len(y["title"]), 100); self.assertIn("Blue Sapphire +81%", y["title"])
        self.assertLessEqual(len(y["description"]), 5000); self.assertNotRegex(y["description"], "[<>]")
        self.assertIn("0:00 The biggest move of the week", y["description"])
        self.assertIn("AI anchors with AI voices", y["description"])
        self.assertIn("https://open.spotify.com/show/6ikgHcuFjhaEnn03KXzGXa", y["description"])
        self.assertEqual(publish.kind_of(md), "weekly")                    # a weekly's freshness rules in publish.py
        self.assertEqual(publish.youtube_request(md)["body"]["snippet"]["title"], y["title"][:100])
        self.assertTrue(captions.cues(L.captions_timeline(self.plan())))

    def test_posting_is_on_from_the_first_public_week(self):
        self.assertTrue(L.SWITCH.exists())         # Kevin, Jan 1: "it posts publicly by itself each week, from Tuesday, January 5"
        self.assertTrue(L.posting_on())
        wf = (L.ROOT / ".github" / "workflows" / "goldcandle-long-weekly.yml").read_text()
        step = wf.split("id: switch\n")[1].split("        run: |\n")[1].split("      - uses:")[0]
        first = re.search(r"FIRST_WEEK: '([0-9-]+)'", wf).group(1)
        self.assertEqual(first, "2027-01-05")
        for key, here, want in (("2026-12-29", True, "false"), ("2027-01-05", True, "true"), ("2027-01-12", True, "true"),
                                ("", True, "false"), ("2027-01-05", False, "false")):
            with self.subTest(key=key, here=here), tempfile.TemporaryDirectory() as d:
                if here: (pathlib.Path(d) / "GOLDCANDLE_LONG_WEEKLY").touch()
                out = pathlib.Path(d) / "out"
                subprocess.run(["bash", "-e", "-c", step], cwd=d, check=True, capture_output=True,
                               env={**os.environ, "KEY": key, "FIRST_WEEK": first, "GITHUB_OUTPUT": str(out), "GITHUB_STEP_SUMMARY": str(pathlib.Path(d) / "sum")})
                self.assertEqual(out.read_text().strip(), f"on={want}")
        os.environ["GOLDCANDLE_LONG_WEEKLY"] = "off"
        try: self.assertFalse(L.on())
        finally: del os.environ["GOLDCANDLE_LONG_WEEKLY"]

    def test_workflow_stays_out_of_the_show_queue(self):
        wf = (L.ROOT / ".github" / "workflows" / "goldcandle-long-weekly.yml").read_text()
        self.assertIn("group: goldcandle-long-weekly", wf)
        self.assertNotIn("studio3d-show", re.sub(r"#.*", "", wf).split("concurrency:")[1].split("\n")[1])
        self.assertIn("hashFiles('GOLDCANDLE_LONG_WEEKLY')", wf)
        self.assertIn("--platform youtube", wf); self.assertNotIn("--platform tiktok", wf)


class Frames(unittest.TestCase):
    def test_frames(self):
        p = Publishing().plan()
        p["beats"] += [dict(seg=2, who="fenwick", text="The GoldCandle one hundred index fell 13 percent this week.", start=30, end=34,
                            card=L.parse_card("market", LINES[6][1], 0, {}), card_id="2-a"),
                       dict(seg=3, who="zip", text="Would you look.", start=50, end=52, card=None, card_id="3-title")]
        fr = L.Frames(p, None, 481.6)
        for t in (1, 31, 31.2, 51, 470):
            im = fr.frame(t); self.assertEqual(im.size, (1920, 1080)); self.assertEqual(im.mode, "RGB")
        with tempfile.TemporaryDirectory() as tmp:
            th = pathlib.Path(tmp) / "thumbnail.jpg"; L.thumbnail(fr, th)
            from PIL import Image
            self.assertEqual(Image.open(th).size, (1280, 720)); self.assertLess(th.stat().st_size, 2_000_000)


if __name__ == "__main__":
    unittest.main()
