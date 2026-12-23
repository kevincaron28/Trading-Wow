"""In-game events in the shows (media/game_events.py; Kevin, Dec 23: "mention in game wow events ... when they start when
they end important things to do in the event or things not to miss")."""
import datetime as dt, json, os, pathlib, re, sys, tempfile, unittest
import game_events as GE, produce as P, podcast as PC
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "studio3d"))
import show_lines as SL

UTC = dt.timezone.utc
D = dt.date.fromisoformat
FMT = dict(name=P.name, gold=P.gold, speech_gold=P.speech_gold)
SRC = "https://worldofwarcraft.blizzard.com/news/24315750"
VEIL = next(e for e in GE.calendar() if e["id"] == "winter-veil")
# Egg Nog (17198), Holiday Spices (17194), Gingerbread Cookie (17197); Item X is not in the basket.
CAT = {"17198": ["Egg Nog"], "17194": ["Holiday Spices"], "17197": ["Gingerbread Cookie"], "99": ["Item X"]}


def digits(text):
    return re.findall(r"\d[\d,.]*\d|\d", text)


def snapshot(now, prices, week=None):
    """latest/113.json with each item's market now and 24 h ago, and hourly histories that agree with them. week: the
    price seven days back (else the 24 h price)."""
    t = int(now.timestamp()) - 1800; h = t // 3600
    items = {i: [p - 1, p, 40, 10, ref, ref, 30] for i, (p, ref) in prices.items()}
    hist = {i: [[h - k, p, (week or {}).get(i, ref) if k >= 168 else ref if k >= 24 else p, 40, 10] for k in range(200, -1, -1)]
            for i, (p, ref) in prices.items()}
    return {"t": t, "items": items}, (lambda item: hist.get(str(item), []))


class Calendar(unittest.TestCase):
    def test_every_highlight_is_blizzards_own_and_airs(self):
        hl = VEIL["highlights"]
        self.assertGreaterEqual(len(hl), 5)
        for h in hl:
            self.assertEqual(h["source"], SRC)
            self.assertIn(h["kind"], ("do", "vendor", "date"))
            self.assertTrue(GE.line_ok(h["text"], VEIL), h["text"])
            self.assertIsNone(GE.MODERN.search(h["text"]), h["text"])   # nothing from the post's modern-game part
            self.assertFalse(digits(h["text"]), h["text"])              # dates in words
        self.assertEqual(len(GE.highlights(VEIL)), len(hl))
        self.assertEqual([h["day"] for h in hl if h["kind"] == "date"], ["2026-12-25"])
        self.assertEqual(next(e for e in GE.calendar() if e["id"] == "darkmoon-faire")["highlights"], [])

    def test_an_unsourced_or_dated_past_highlight_never_airs(self):
        ev = dict(VEIL, highlights=[dict(VEIL["highlights"][0], source="https://www.wowhead.com/news/1"),
                                    dict(VEIL["highlights"][0], source=""), VEIL["highlights"][-1]])
        self.assertEqual(GE.highlights(ev, D("2026-12-25")), [VEIL["highlights"][-1]])
        self.assertEqual(GE.highlights(ev, D("2026-12-26")), [])
        self.assertEqual(GE.spans(dict(VEIL, spans=[dict(VEIL["spans"][0], source="https://warcrafttavern.com/x")])), [])

    def test_the_gate_refuses_advice_modern_game_and_unknown_names(self):
        for bad in ("Worth stocking up before it ends.", "Buy your Egg Nog now.", "The Greench drops a mount.",
                    "Prices rise because of the holiday.", "Greatfather Winter visits Dalaran Sewers.",
                    "Talk to Gazlowe in Ratchet.", "Gifts from Grommash this week.", "It comes back soon.",
                    "Decor vendors sell wreaths."):
            self.assertFalse(GE.line_ok(bad, VEIL), bad)
        for good in ("The Feast of Winter Veil ends Saturday, January second, by Blizzard's dates.",
                     "Smokywood Pastures vendors are in Stormwind, Thunder Bluff and Undercity."):
            self.assertTrue(GE.line_ok(good, VEIL), good)

    def test_dates_in_words(self):
        self.assertEqual(GE.say_date(D("2027-01-02")), "Saturday, January second")
        self.assertEqual(GE.say_date(D("2026-12-25"), False), "December twenty-fifth")
        self.assertEqual(GE.say_date(D("2026-12-31")), "Thursday, December thirty-first")

    def test_basket_adds_what_the_event_reagents_make(self):
        b = GE.basket(VEIL)
        self.assertEqual(b[:len(VEIL["items"])], VEIL["items"])
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "recipes.json"
            p.write_text(json.dumps({"recipes": [[1, 185, 555, 1, 1, [[17194, 1], [2678, 1]]], [2, 185, 556, 1, 1, [[2678, 1]]]]}))
            self.assertEqual(GE.basket(VEIL, p)[-1], 555)
            self.assertNotIn(556, GE.basket(VEIL, p))


class Daily(unittest.TestCase):
    def scene(self, day, latest=None, hist=lambda i: [], skip=()):
        now = dt.datetime.combine(D(day), dt.time(12, 30), UTC)
        return GE.daily_scene(D(day), now, latest, hist, CAT, FMT, skip=skip)

    def test_first_day_two_days_before_the_last_and_the_last_day(self):
        self.assertIn("starts today in WoW Forever, and runs to Saturday, January second", self.scene("2026-12-15")["voice"])
        dec31, jan1, jan2 = self.scene("2026-12-31"), self.scene("2027-01-01"), self.scene("2027-01-02")
        self.assertTrue(dec31["voice"].startswith("Three days left of the Feast of Winter Veil: it ends Saturday, January second"))
        self.assertTrue(jan1["voice"].startswith("Two days left of the Feast of Winter Veil: it ends Saturday, January second"))
        self.assertTrue(jan2["voice"].startswith("Today, January second, is the last day of the Feast of Winter Veil on Blizzard's dates."))
        self.assertEqual([s["metric"] for s in (dec31, jan1, jan2)], ["3 DAYS LEFT", "2 DAYS LEFT", "LAST DAY"])
        self.assertNotEqual(dec31["voice"].split(": it ends")[1], jan1["voice"].split(": it ends")[1])   # a new highlight each day
        for s in (dec31, jan1, jan2):
            self.assertEqual((s["label"], s["title"], s["event_source"]), ("IN-GAME EVENT", "Feast of Winter Veil", SRC))
            self.assertTrue(s["note"].startswith("Blizzard's dates: Dec 15 to Jan 2"))
            self.assertFalse(digits(s["voice"]), s["voice"])
            said = s["voice"].split("Blizzard's dates. ", 1)[1]
            self.assertIn(said, [h["text"] for h in VEIL["highlights"] if h["kind"] == "do"])   # something to do, word for word

    def test_no_card_on_the_other_days_or_with_the_switch_off(self):
        for day in ("2026-12-14", "2026-12-16", "2026-12-25", "2026-12-30", "2027-01-03"):
            self.assertIsNone(self.scene(day), day)
        os.environ["GOLDCANDLE_EVENTS"] = "off"
        try:
            self.assertIsNone(self.scene("2027-01-02"))
            self.assertIsNone(GE.weekly_scene(D("2026-12-29")))
            self.assertIsNone(P.event_card(lambda f: 1 / 0, CAT, "2027-01-02", "daily", dt.datetime(2027, 1, 2, 12, 30, tzinfo=UTC)))
            self.assertIsNone(PC.event_week(lambda f: 1 / 0, CAT, "2026-12-29", dt.datetime(2026, 12, 29, 16, tzinfo=UTC)))
        finally: del os.environ["GOLDCANDLE_EVENTS"]
        # off an event's days, the daily reads no price file at all
        self.assertIsNone(P.event_card(lambda f: 1 / 0, CAT, "2026-12-20", "daily", dt.datetime(2026, 12, 20, 12, 30, tzinfo=UTC)))

    def test_the_baskets_biggest_24_hour_move_from_our_prices(self):
        now = dt.datetime(2027, 1, 2, 12, 30, tzinfo=UTC)
        latest, hist = snapshot(now, {"17198": (4520, 3700), "17194": (880, 1000), "99": (90000, 10000)})
        s = self.scene("2027-01-02", latest, hist)
        self.assertTrue(s["voice"].endswith(" In its basket, Egg Nog rose 22 percent in 24 hours, to 45 silver, 20 copper."), s["voice"])
        self.assertEqual((s["before"], s["after"], s["before_key"], s["after_key"]), (3700, 4520, "EGG NOG 24H AGO", "EGG NOG NOW"))
        self.assertIn("Egg Nog +22% in 24h", s["note"])
        self.assertEqual(set(digits(s["voice"])), {"22", "24", "45", "20"})
        self.assertIn("Holiday Spices", self.scene("2027-01-02", latest, hist, skip={"17198"})["voice"])   # fell 12%
        # a move the history doesn't show (the 24 h reference disagrees) is not said
        bad = lambda item: [[r[0], r[1], r[2] * (0.5 if r[0] < latest["t"] // 3600 - 20 else 1)] + r[3:] for r in hist(item)]
        self.assertNotIn("In its basket", self.scene("2027-01-02", latest, bad)["voice"])
        # a stale snapshot says no figures; the card stays
        old = dict(latest, t=latest["t"] - 7 * 3600)
        self.assertNotIn("basket", self.scene("2027-01-02", old, hist)["voice"])
        self.assertNotIn("basket", self.scene("2027-01-02", lambda: 1 / 0, hist)["voice"])   # a read that fails: no figures

    def test_the_daily_carries_it_as_the_first_card_cut(self):
        key = "2027-01-02"; end = P.day_end(key); now = dt.datetime.fromtimestamp(end + 1800, UTC)
        cat = {"1": ["Test Potion"], "2": ["Test Herb"]}
        r = dict(v=1, house=113, kind="daily", key=key, start=P.day_end("2027-01-01"), end=end, indexes=[["gl100", 100, 95, -5]],
                 risers=[[1, 20000, 40000, 100, 200]], fallers=[[2, 40000, 20000, -50, 350]], sparks={}, salesKnown=False)
        latest, hist = snapshot(now, {})
        files = {"latest/113.json": latest}
        card = P.event_card(lambda f: files[f] if f in files else {"items": {}}, cat, key, "daily", now)
        ep = P.recap_episode(r, cat, "daily", key, now, event=card)
        self.assertEqual(ep["scenes"][-1]["label"], "IN-GAME EVENT")
        self.assertEqual(ep["scenes"][-1]["voice"], self.scene(key)["voice"])
        # a long day: a top craft and a flip that fill the word budget push the event card out first
        r["crafts"] = {"rows": [[1, end, 1, 1, 90000, 30]]}
        r["flips"] = {"rows": [[2, end - 3600, 10000, 20000, 8000, 19000, 90, 1, 50]]}
        P.WORD_BUDGET["daily"], old = 60, P.WORD_BUDGET["daily"]
        try: ep = P.recap_episode(r, cat, "daily", key, now, event=card)
        finally: P.WORD_BUDGET["daily"] = old
        labels = [s["label"] for s in ep["scenes"]]
        self.assertNotIn("IN-GAME EVENT", labels); self.assertIn("TOP FALLER", labels)


class Hello(unittest.TestCase):
    def test_first_and_last_day_hellos_even_in_a_one_story_short(self):
        import line_bank as LB
        self.assertEqual(LB.event_edge("2026-12-15"), ("winter-veil", "first"))
        self.assertEqual(LB.event_edge("2027-01-02"), ("winter-veil", "last"))
        self.assertIsNone(LB.event_edge("2026-12-31"))
        for line in LB.event_opens("2027-01-02"): self.assertIn(line.split(". ")[0] + ".", LB.EVENT_EDGE["winter-veil"]["last"])
        self.assertIn(next(iter(LB.event_opens("2026-12-31"))).split(". ")[0] + ".", LB.EVENT_GREET["winter-veil"])   # other days as before
        for lines in LB.EVENT_EDGE.values():
            for x in lines["first"] + lines["last"]: self.assertEqual(SL.vet(x), [], x)
        os.environ["GOLDCANDLE_EVENTS"] = "off"
        try: self.assertIsNone(LB.event_edge("2027-01-02"))
        finally: del os.environ["GOLDCANDLE_EVENTS"]


class Weekly(unittest.TestCase):
    def test_the_week_of_dec_29_says_it_ends_saturday(self):
        s = GE.weekly_scene(D("2026-12-29"))
        self.assertTrue(s["voice"].startswith("On the in-game calendar: the Feast of Winter Veil ends this week, on Saturday, "
                                              "January second, by Blizzard's dates. "), s["voice"])
        self.assertEqual((s["label"], s["metric"]), ("IN-GAME EVENT", "ENDS SAT"))
        self.assertFalse(digits(s["voice"]))

    def test_the_week_of_dec_22_has_the_presents_and_later_weeks_nothing(self):
        s = GE.weekly_scene(D("2026-12-22"))
        self.assertIn("runs all week, to Saturday, January second", s["voice"])
        self.assertTrue(s["voice"].endswith("On December twenty-fifth, Greatfather Winter leaves presents under the tree."))
        self.assertIsNone(GE.weekly_scene(D("2027-01-05")))
        self.assertIsNone(GE.weekly_scene(D("2026-12-08")))   # starts the Tuesday after that week

    def test_an_event_that_starts_mid_week(self):
        ev = dict(VEIL, spans=[dict(VEIL["spans"][0], start="2027-01-08", end="2027-01-14")], highlights=[])
        s = GE.weekly_scene(D("2027-01-05"), [ev])
        self.assertIn("starts Friday, January eighth, and runs to Thursday, January fourteenth", s["voice"])
        s = GE.weekly_scene(D("2027-01-05"), [dict(ev, spans=[dict(ev["spans"][0], end="2027-01-10")])])
        self.assertIn("runs this week, from Friday, January eighth to Sunday, January tenth", s["voice"])

    def test_the_weekly_episode_ranks_it_last(self):
        key = "2026-12-29"; end = P.weekly_end(key); now = dt.datetime.fromtimestamp(end + 3600, UTC)
        cat = {"1": ["Test Potion"], "2": ["Test Herb"]}
        r = dict(v=1, house=113, kind="weekly", key=key, start=end - 7 * 86400, end=end, indexes=[["gl100", 100, 95, -5]],
                 risers=[[1, 20000, 40000, 100, 200]], fallers=[[2, 40000, 20000, -50, 350]], sparks={}, salesKnown=False)
        ep = P.recap_episode(r, cat, "weekly", key, now, event=P.event_card(lambda f: 1 / 0, cat, key, "weekly", now))
        self.assertEqual(ep["scenes"][-1]["voice"], GE.weekly_scene(D(key))["voice"])


class Podcast(unittest.TestCase):
    def seg(self, key, latest=None, hist=lambda i: [], events=None):
        now = dt.datetime.combine(D(key), dt.time(16), UTC); used = PC.Used()
        return GE.podcast_segment(D(key), now, latest, hist, CAT, FMT, lambda slot, lst: PC.pick(key, slot, lst, used), events)

    def test_week_of_dec_29_dates_highlights_and_what_not_to_miss(self):
        now = dt.datetime(2026, 12, 29, 16, tzinfo=UTC)
        latest, hist = snapshot(now, {"17198": (4520, 4500), "17194": (900, 900)}, week={"17198": 3000, "17194": 1200})
        s = self.seg("2026-12-29", latest, hist)
        text = {l["who"]: [] for l in s["lines"]}
        for l in s["lines"]: text[l["who"]].append(l["text"])
        self.assertEqual(s["name"], "event calendar")
        self.assertEqual(text["fenwick"][0], "The Feast of Winter Veil is on in WoW Forever. Blizzard's dates run from Tuesday, "
                                             "December fifteenth to Saturday, January second. So it ends this week.")
        self.assertTrue(text["fenwick"][1].startswith("From Blizzard's post: "))
        self.assertTrue(text["fenwick"][2].startswith("Before it ends on Saturday, January second: "))
        self.assertEqual(text["mags"], ["In the Feast of Winter Veil basket: Egg Nog rose 51 percent over seven days, to 45 silver, "
                                        "20 copper. Holiday Spices fell 25 percent over seven days, to 9 silver."])
        self.assertEqual(set(text), {"grix", "fenwick", "zip", "mags"})
        for l in s["lines"]:
            if l["who"] == "fenwick": self.assertTrue(GE.line_ok(l["text"], VEIL), l["text"])   # Blizzard's facts, no figures
            elif not l["fact"]: self.assertEqual(SL.vet(l["text"]), [], l["text"])              # talk: show_lines' gate
        self.assertEqual(set(digits(" ".join(text["mags"]))), {"51", "45", "20", "25", "9"})
        self.assertEqual(s["source"], SRC)

    def test_week_of_dec_22_points_to_the_presents(self):
        s = self.seg("2026-12-22")
        said = [l["text"] for l in s["lines"]]
        self.assertIn("Not to miss: On December twenty-fifth, Greatfather Winter leaves presents under the tree.", said)
        self.assertFalse(any(l["who"] == "mags" for l in s["lines"]))   # no prices given, no basket line
        self.assertEqual(len(said), len(set(said)))

    def test_an_event_starting_within_seven_days_and_none_after(self):
        ev = dict(VEIL, spans=[dict(VEIL["spans"][0], start="2027-01-14", end="2027-01-20")], highlights=[])
        s = self.seg("2027-01-12", events=[ev])   # the week of Jan 12 holds it; starting Thursday
        self.assertIn("starts Thursday, January fourteenth in WoW Forever", s["lines"][1]["text"])
        s = self.seg("2027-01-05", events=[ev])   # nine days ahead: not yet
        self.assertIsNone(s)
        self.assertIsNone(self.seg("2027-01-05"))  # Winter Veil is over

    def test_the_episode_airs_it_after_the_newsroom_with_its_source_in_the_notes(self):
        from test_podcast import week, KEY, NOW, CAT as PCAT
        r = week()
        ev = lambda pk: GE.podcast_segment(D(KEY), NOW, None, lambda i: [], PCAT, FMT, pk)
        segs = PC.build(r, PCAT, KEY, NOW, news=[("Monday", ["Blizzard posted a hotfix."])], event=ev)
        names = [s["name"] for s in segs]
        self.assertEqual(names[names.index("newsroom") + 1], "event calendar")
        notes = PC.notes(segs, r, KEY)
        self.assertIn(f"In-game event: dates and highlights from Blizzard's own post, {SRC}", notes)
        ev_lines = [l["text"] for s in segs if s["name"] == "event calendar" for l in s["lines"]]
        self.assertFalse(digits(" ".join(ev_lines)))   # no prices given: no figure in the segment
        self.assertEqual(len([l["text"] for s in segs for l in s["lines"]]), len({l["text"] for s in segs for l in s["lines"]}))
        self.assertNotIn("event calendar", [s["name"] for s in PC.build(r, PCAT, KEY, NOW)])   # no builder, no segment


if __name__ == "__main__":
    unittest.main()
