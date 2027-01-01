"""Checks for the GoldCandle Live show script (run: python3 studio3d/test_show_script.py)."""
import itertools, json, os, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import show_script as S  # noqa: E402

# The checks below are about the full news-team show (GOLDCANDLE_LENGTH=long). Short shows, the default since Dec 21, are
# checked at the end of this file with mode="short".
os.environ["GOLDCANDLE_LENGTH"] = "long"

SAMPLES = HERE.parent / "media" / "ci" / "voice-samples"
KINDS = ["daily", "weekly", "alert", "raid", "news", "gap"]


def load(kinds):
    return {k: json.loads((SAMPLES / f"{k}.json").read_text()) for k in kinds}


def combos():
    for n in range(1, 5):
        for c in itertools.combinations(KINDS, n):
            if "daily" in c and "weekly" in c:  # at most one host episode per show
                continue
            yield list(c)


def test_every_number_comes_from_the_data():
    for kinds in combos():
        eps = load(kinds)
        show = S.build(eps)
        S.check(show, eps)  # raises if a number in any line is not in the source scenes


def test_fits_a_short():
    for kinds in combos():
        show = S.build(load(kinds))
        assert show["estimate"] <= S.BUDGET, (kinds, show["estimate"])


def test_same_data_same_show():
    eps = load(["daily", "alert", "raid", "news"])
    assert S.build(eps)["beats"] == S.build(eps)["beats"]


def test_host_opens_and_closes_and_guests_speak():
    eps = load(["daily", "alert", "raid", "news"])
    show = S.build(eps)
    beats = show["beats"]
    assert [(b["speaker"], b["role"]) for b in beats[:2]] == [("grix", "hook"), ("grix", "open")]
    assert beats[-1]["speaker"] == "grix" and beats[-1]["role"] == "sign"
    speakers = {b["speaker"] for b in beats}
    assert {"zip", "mags", "fenwick"} <= speakers, speakers
    # a guest is always tossed to by the host before it speaks
    seen = set()
    for prev, b in zip(beats, beats[1:]):
        if b["speaker"] != "grix" and b["speaker"] not in seen:
            assert prev["role"] == "toss" and prev["partner"] == b["speaker"], (prev, b)
            seen.add(b["speaker"])


def test_one_desk_episode_is_still_hosted_by_grix():
    # Kevin, Dec 18: Grix hosts everywhere. A raid or news episode on its own: Grix opens, tosses, closes.
    for kind, who in (("raid", "mags"), ("news", "fenwick"), ("alert", "zip"), ("gap", "zip")):
        beats = S.build(load([kind]))["beats"]
        assert [(b["speaker"], b["role"]) for b in beats[:2]] == [("grix", "hook"), ("grix", "open")], kind
        assert beats[2]["role"] == "toss" and beats[2]["partner"] == who, (kind, beats[2])
        assert beats[-1]["speaker"] == "grix" and beats[-1]["role"] == "sign", kind
        assert any(b["speaker"] == who and b["role"] == "story" for b in beats), kind


def test_show_opens_on_the_lead_figure():
    # media/ROADMAP.md item 1: the first story's figure is the first thing said and shown, in every kind of show.
    for kind in KINDS:
        ep = load([kind])[kind]; lead = ep["scenes"][0]; b = S.build({kind: ep})["beats"][0]
        figure = re.search(r"\d+(?:\.\d+)?", lead["metric"]).group()
        assert figure in " ".join(b["voice"].split()[:2]), (kind, b["voice"])        # said within the first two words
        assert figure in b["scene"]["metric"] and b["shot"] == "single", (kind, b["scene"]["metric"])
        assert set(S.numbers(b["voice"])) == {figure}, (kind, b["voice"])
        p = S.pct(lead["metric"])
        if kind != "gap" and p: assert ("Down" in b["voice"] or "below" in b["voice"]) == (p < 0), b["voice"]


def test_hook_without_a_figure_makes_none_up():
    news = load(["news"])["news"]; news["scenes"] = [dict(label="BLUE POST", title="A Letter From the Team…", metric="NEW", tone="gold", voice="Blizzard posted news.")]
    raid = load(["raid"])["raid"]; raid["scenes"] = [s for s in raid["scenes"] if s["label"] != "RAID PREP INDEX"]
    assert S.hook(news)[0] == "New from Blizzard: A Letter From the Team." and not re.search(r"\d", S.hook(raid)[0])


def test_breaking_alert_leads():
    show = S.build(load(["daily", "alert", "raid"]))
    first_guest = next(b for b in show["beats"] if b["speaker"] != "grix")
    assert first_guest["speaker"] == "zip"


def test_banter_has_no_numbers_of_its_own():
    for kinds in combos():
        show = S.build(load(kinds))
        for b in show["beats"]:
            if b["role"] in ("open", "toss", "react", "sign", "link"):
                assert not re.search(r"\d", b["voice"]), b


# ---- Grix's trader verdicts (studio3d/show_verdicts.py; Kevin, Dec 21: "we can include trading advice")
import show_verdicts as V  # noqa: E402


def _mover(label, pct, sold, extra="", spark=None, after=50000):
    sign = "+" if pct > 0 else "−"
    return dict(label=label, title="Test Item", metric=f"{sign}{abs(pct)}%", tone="up" if pct > 0 else "down", after=after, spark=spark,
                note=f"Estimated sales/day: {sold:,}", voice=f"Test Item {'rose' if pct > 0 else 'fell'} {abs(pct)} percent, to 5 gold.{extra}")


def test_verdict_follows_the_rule_table():
    W = lambda r: r and r[0]
    cases = [
        (_mover("TOP GAINER", 40, 40, " That is its daily high."), "sell_high_thin"),
        (_mover("TOP GAINER", 40, 900, " That is its weekly high."), "sell_high"),
        (_mover("TOP GAINER", 40, 40), "sell_thin"),
        (_mover("TOP GAINER", 40, 900), "sell_up"),
        (_mover("TOP FALLER", -40, 900, " That is its daily low."), "buy_low"),
        (_mover("TOP FALLER", -40, 20, " That is its daily low."), "buy_low_thin"),
        (_mover("TOP FALLER", -40, 900), "wait_down"),
        (_mover("TOP FALLER", -40, 900, spark=[9, 8, 7, 6, 5], after=5), "buy_low"),         # its own chart ends on its lowest point
        (_mover("TOP GAINER", 40, 900, spark=[5, 6, 7, 9, 8], after=8), "sell_up"),          # off its high
        (dict(label="RECORD HIGH", metric="9g", note="Highest daily close in 30 days of data", voice="x"), "sell_record"),
        (dict(label="CHEAPER ON HORDE", metric="17% LESS", voice="17 percent less on Horde."), "gap_buy"),
        (dict(label="THROUGH BLACKWATER", metric="+46s", before_key="ALLIANCE PRICE", note="Sells at 1g • about 30 a day",
              voice="After the cut, that leaves 46 silver each, if it sells."), "bw_skip"),
        (dict(label="THROUGH BLACKWATER", metric="+46s", before_key="HORDE PRICE", note="Sells at 1g • about 110 a day",
              voice="After the cut, that leaves 46 silver each, if it sells."), "bw_flip"),
        (dict(label="FLIP OF THE DAY", metric="+5s", before=10000, after=11000, voice="Flip of the day: X. Spotted at 1 gold, it hit its 1 gold, 10 silver target."), "flip_skip"),
        (dict(label="TOP CRAFT", metric="+2g", note="Profit per craft at today's prices, after the AH cut • 6% margin", voice="x"), "craft_skip"),
        (dict(label="TOP CRAFT", metric="+2g", note="Profit per craft at today's prices, after the AH cut • 45% margin", voice="x"), "craft_go"),
        (dict(label="SHOPPING LIST", metric="19g", note="708 sold/day • −46% in 24h", voice="X: 19 gold, down 46 percent."), "raid_down"),
        (dict(label="SHOPPING LIST", metric="19g", note="708 sold/day • +22% in 24h", voice="X: 19 gold, up 22 percent."), "raid_up"),
        (dict(label="SHOPPING LIST", metric="TOP 3", note="Raid prep index −9.7% in 24h • busiest first", voice="Raiders buy most: X, 5 gold."), "raid_down"),   # Dec 25: "Steady price"
        (dict(label="SHOPPING LIST", metric="19g", note="708 sold/day • +3% in 24h", voice="X: 19 gold."), "raid_steady"),
        (dict(label="SHOPPING LIST", metric="19g", price=5, spark=[9, 8, 7, 6, 5], note="708 sold/day • −4% in 24h", voice="X: 19 gold."), "raid_low"),
    ]
    for shape in ("Flip of the day: X. Spotted at 1 gold, 11 silver, it hit its 1 gold, 87 silver target.",
                  "Today's flip: X. Spotted at 1 gold, 11 silver, it reached its 1 gold, 87 silver target.",
                  "Flip of the day: X, spotted at 1 gold, 11 silver. It hit the 1 gold, 87 silver target."):
        cases.append((dict(label="FLIP OF THE DAY", metric="+66s", before=11108, after=18667, voice=shape), "flip_go"))
    for scene, want in cases:
        assert W(V.rule("daily", scene)) == want, (scene, V.rule("daily", scene), want)
        v = V.verdict("daily", scene)
        assert v and v.rule == want and v.action == V.ACTION[want], (scene, v)
    watch = dict(label="PRICE WATCH", metric="+379%", voice="x"); act = dict(label="MARKET ACTIVITY", metric="30 sold", note="Estimated sales in the last 24 hours • 23 listed now", voice="x")
    assert V.rule("alert", watch, [act]) is None                                             # the call waits for the activity scene
    assert W(V.rule("alert", act, [watch])) == "alert_scarce" and W(V.rule("alert", watch)) == "alert_sell"
    assert W(V.rule("alert", dict(act, note="Estimated sales in the last 24 hours • 230 listed now"), [watch])) == "alert_sell"
    assert W(V.rule("alert", act, [dict(watch, metric="−55%")])) == "alert_buy"
    assert V.verdict("daily", _mover("TOP FALLER", -40, 900, " That is its daily low."), pick=lambda slot, o: o[0]).line.endswith("stock up now.")
    for kind in KINDS:   # index cards, totals, rulesets and Blizzard news get no call
        for s in load([kind])[kind]["scenes"]:
            if s["label"] in ("MARKET INDEX", "RAID PREP INDEX", "ALCHEMY MATS", "GOLD TRADED", "RAID CONSUMABLES", "RAID MARKET",
                              "ALL RULESETS", "FLIP SCORECARD", "WHO'S CHEAPER", "HOTFIXES", "PATCH NOTES", "ITEMS", "BLUE POST"):
                assert V.rule(kind, s) is None, (kind, s["label"])


def test_verdict_never_runs_against_the_data():
    import random
    rnd = random.Random(21)
    sells = re.compile(r"\b(sell now|list now|sell yours|sell what you have|sellers, list)\b", re.I)
    buys = re.compile(r"\b(buy now|stock up|buyers, stock)\b", re.I)
    for n in range(400):
        pct = rnd.choice([1, 5, 12, 30, 84, 150]) * rnd.choice([1, -1]); sold = rnd.choice([3, 40, 99, 100, 900, 6480])
        ext = rnd.choice(["", " That is its daily high.", " That is its daily low.", " That is its weekly low.", " That is its weekly high."])
        if (pct > 0) != ("high" in ext) and ext: ext = ""      # produce.py only says "high" on a rise and "low" on a fall
        scene = _mover("TOP GAINER" if pct > 0 else "TOP FALLER", pct, sold, ext)
        for day in range(6):
            v = V.verdict("daily", scene, pick=S.Picker(f"2026-12-{10 + day}", "daily"))
            if pct < 0:
                assert v.action != "sell" and not sells.search(v.line), (scene, v.line)
            else:
                assert v.action != "buy" and not buys.search(v.line), (scene, v.line)
        raid = dict(label="SHOPPING LIST", metric="19g", note=f"{sold} sold/day • {'+' if pct > 0 else '−'}{abs(pct)}% in 24h", voice="X: 19 gold.")
        v = V.verdict("raid", raid, pick=S.Picker("2026-12-18", "raid"))
        assert v.action in ("buy", "wait") and not sells.search(v.line), v.line          # raiders buy
        if pct >= V.RAID_MOVE: assert v.action == "wait" and not buys.search(v.line), v.line


def test_verdict_numbers_trace_to_their_scene_and_fit():
    import datetime as dt
    for kind in KINDS:
        scenes = load([kind])[kind]["scenes"]
        for i in range(21):
            pick = S.Picker((dt.date(2026, 12, 21) + dt.timedelta(days=i)).isoformat(), kind)
            for s in scenes:
                for nth in range(3):
                    v = V.verdict(kind, s, scenes, pick, nth)
                    if not v: continue
                    src = set(S.numbers(" ".join(f"{x.get('voice', '')} {x.get('metric', '')} {x.get('title', '')} {x.get('note', '')}" for x in scenes)))
                    assert set(S.numbers(v.line)) <= src, (kind, v.line)
                    assert len(v.line.split()) <= V.MAX_WORDS, (kind, v.line)
    for name, lines in V.PHRASES.items():
        assert len(lines) >= 3 and len(set(lines)) == len(lines), name
        for line in lines:
            assert not re.search(r"\d", line) and not re.search(r"\$|dollar|real money|invest|stock market|crypto", line, re.I), line
        assert set(V.ACTION) >= {name}
    assert not any(re.search(r"\d", p) for p in V.PREFIX)


def test_item_stories_end_with_grix_call():
    for kind in ("daily", "weekly", "alert", "raid", "gap"):
        for key in ("2026-12-21", "2026-12-22", "2026-12-23"):
            ep = load([kind])[kind]; ep["key"] = key
            beats = S.build({kind: ep})["beats"]
            calls = [b for b in beats if b["role"] == "verdict"]
            assert calls and all(b["speaker"] == "grix" for b in calls), (kind, key)
            first = calls[0]; told = beats[beats.index(first) - 1]
            assert told["role"] == "story" and told["scene"] is first["scene"], (kind, told, first)
            assert first["scene"].get("label") not in ("MARKET INDEX", "RAID PREP INDEX", "ALCHEMY MATS"), kind
    assert not [b for b in S.build(load(["news"]))["beats"] if b["role"] == "verdict"]


def test_verdicts_vary_from_day_to_day():
    import datetime as dt
    for kind in ("daily", "alert", "raid", "gap", "weekly"):
        said, step = set(), 7 if kind in S.WEEKLY_KINDS else 1     # the weekly and faction shows move one step a week
        for i in range(14):
            ep = load([kind])[kind]; ep["key"] = (dt.date(2026, 12, 21) + dt.timedelta(days=i * step)).isoformat()
            said |= {b["voice"] for b in S.build({kind: ep})["beats"] if b["role"] == "verdict"}
        # The tight show (default since Dec 22) has no "My take." lead-ins, so the variety is the rule's own phrasings: every
        # one of them is used within two weeks. The looser show keeps its lead-ins and at least six different calls.
        assert len(said) >= (3 if S.tight() else 6), (kind, said)
    os.environ["GOLDCANDLE_TIGHT"] = "0"
    try:
        for kind in ("daily", "alert"):
            said = set()
            for i in range(14):
                ep = load([kind])[kind]; ep["key"] = (dt.date(2026, 12, 21) + dt.timedelta(days=i)).isoformat()
                said |= {b["voice"] for b in S.build({kind: ep})["beats"] if b["role"] == "verdict"}
            assert len(said) >= 6, (kind, said)
    finally:
        os.environ.pop("GOLDCANDLE_TIGHT")


def test_raid_reaction_matches_the_raider_side():
    # Dec 18 raid prep (posted): Mags "Good news for raiders" then Grix "Oof. That's a big drop." Falling raid prices are
    # good for raiders, so the host's reaction has to agree with his guest.
    ep = load(["raid"])["raid"]
    idx = next(s for s in ep["scenes"] if s.get("label") == "RAID PREP INDEX")
    for tone, metric, bad in (("down", "−36%", ("drop", "Ouch", "Oof")), ("up", "+36%", ("Cheaper", "Good news"))):
        e = json.loads(json.dumps(ep))
        for s in e["scenes"]:
            if s.get("label") == "RAID PREP INDEX":
                s.update(tone=tone, metric=metric)
        for key in ("2026-12-18", "2026-12-19", "2026-12-20", "2026-12-21"):
            e["key"] = key
            beats = S.build({"raid": e})["beats"]
            said = " ".join(b["voice"] for b in beats if b["role"] in ("reply", "react"))
            assert not any(w in said for w in bad), (tone, key, said)


def test_raid_without_price_index_stays_neutral():
    # The units-sold scene's tone is about sales; "more bought" must not become "Pricier night".
    ep = json.loads(json.dumps(load(["raid"])["raid"]))
    ep["scenes"] = [s for s in ep["scenes"] if s.get("label") != "RAID PREP INDEX"]
    for s in ep["scenes"]:
        s["tone"] = "up"
    beats = S.build({"raid": ep})["beats"]
    said = " ".join(b["voice"] for b in beats if b["role"] in ("reply", "react"))
    assert "ricier" not in said and "Bring gold" not in said and "Cheaper" not in said, said


def test_wire_leaves_out_items_said_on_air():
    eps = load(["raid", "news"])
    raid = eps["raid"]
    item = next(x for x in raid["scenes"] if x.get("label") == "SHOPPING LIST")["title"]
    eps["news"]["ticker"] = [(f"{item.upper()} −44%", "down"), ("SOMETHING ELSE +5.0%", "up")]
    show = S.build(eps)
    said = any(b["role"] == "story" and (b["scene"] or {}).get("title") == item for b in show["beats"])
    texts = [t[0] for t in show["ticker"]]
    assert ("SOMETHING ELSE +5.0%" in texts) and (not said or not any(t.startswith(item.upper() + " ") for t in texts)), texts


def test_fenwick_and_mags_have_their_own_segments():
    # Kevin, Dec 19: more of Mags and Fenwick. They read Grix's own stories, word for word, each after a toss.
    for kind in ("daily", "weekly"):
        eps = load([kind]); show = S.build(eps); beats = show["beats"]; scenes = eps[kind]["scenes"]
        assert next(b for b in beats if b["role"] == "story")["speaker"] == "grix", kind
        aired = {b["scene"]["label"]: b for b in beats if b["role"] == "story"}
        for label, who in S.SEGMENT.items():
            if label not in aired: continue
            b = aired[label]; before = beats[beats.index(b) - 1]
            assert b["speaker"] == who and b["strap"] == S.LABEL_STRAP.get(label, S.SEGMENT_STRAP[who]), (kind, label, b["speaker"])
            v = next(s for s in scenes if s["label"] == label)["voice"]   # word for word, prices said as people talk (idea 3)
            assert b["voice"] == S.SM.say(v) and b.get("written", v) == v, label
            assert before["role"] == "toss" and before["partner"] == who, label
        assert "fenwick" in show["anchors"], kind


def test_a_desk_with_its_own_episode_gets_no_second_segment():
    show = S.build(load(["daily", "news"]))
    ledger = [b for b in show["beats"] if b["strap"] == "FENWICK'S LEDGER"]
    assert not ledger and show["anchors"].count("fenwick") == 1



def test_ruleset_card_is_grix_chart_story_and_adds_a_story():
    # Kevin, Dec 21: the daily's ALL RULESETS card (media/rulesets.py). The four prices must be on screen, so Grix reads it
    # over the card (a segment would show the reader full screen); it is one story more, so the top faller still airs.
    beats = S.build(load(["daily"]))["beats"]
    card = [b for b in beats if (b["scene"] or {}).get("label") == "ALL RULESETS"]
    assert len(card) == 1 and card[0]["speaker"] == "grix" and card[0]["shot"] == "chart", card
    stories = [(b["scene"] or {}).get("label") for b in beats if b["role"] == "story"]
    assert "TOP FALLER" in stories and "FLIP OF THE DAY" in stories, stories


# ---- varied banter (media/ROADMAP.md item 18; Kevin, Dec 21: "always be original and not repetitive")
BANKS = {"COLD_OPEN": S.COLD_OPEN, "SIGN": S.SIGN, "SIGN_SOLO": S.SIGN_SOLO, "SIGN_ONE": S.SIGN_ONE, "BRIDGE": S.BRIDGE,
         **{f"TOSS.{k}": v for k, v in S.TOSS.items()}, **{f"REPLY.{k}": v for k, v in S.REPLY.items()},
         **{f"SEGMENT_TOSS.{k}": v for k, v in S.SEGMENT_TOSS.items()}, **{f"SEGMENT_BACK.{k}": v for k, v in S.SEGMENT_BACK.items()},
         **{f"REACT.{k}": v for k, v in S.REACT.items()}, **{f"LINK.{k}": v for k, v in S.LINK.items()}}
EVERY_SHOW = ["COLD_OPEN", "SIGN", "SIGN_SOLO", "SIGN_ONE", "BRIDGE"] + [f"TOSS.{k}" for k in S.TOSS] + \
             [f"SEGMENT_TOSS.{k}" for k in S.SEGMENT_TOSS] + ["REPLY.alert"]
ADVICE = re.compile(r"\b(buy|sell|sold|invest|should|predict|tomorrow|guarantee|profit|because|due to)\b", re.I)


def test_banks_are_big_and_clean():
    for name, lines in BANKS.items():
        assert len(set(lines)) == len(lines), (name, "duplicate line")
        want = 14 if name in EVERY_SHOW else 6 if name.startswith("LINK") else 8
        assert len(lines) >= want, (name, len(lines))
        for line in lines:
            assert not re.search(r"\d", line), (name, line)            # figures only ever come from the verified scenes
            assert not ADVICE.search(line), (name, line)              # no advice, causes or predictions
            spoken = line.replace(" " + S.CTA, "")
            assert len(spoken.split()) <= 12, (name, line)            # short enough to say in a breath
    for line in S.SIGN + S.SIGN_SOLO + S.SIGN_ONE:
        # Kevin, Dec 21 (ROADMAP item 36): the close is about 2 s, subscribe and WoW Forever deals; the app is in the description
        assert 5 <= len(line.split()) <= 7 and re.search(r"[Ss]ubscribe", line) and "WoW Forever deals" in line, line
        assert not re.search(r"Google|Play|GoldCandle|app\b|\{team\}", line), line
    for line in S.COLD_OPEN:
        assert "Grix{with}" in line or "Grix here{with}" in line, line


def test_a_show_kind_never_repeats_a_line_within_its_list():
    import datetime as dt
    day0 = dt.date(2026, 12, 21)
    for kind in KINDS:
        span = 14
        step = 7 if kind in S.WEEKLY_KINDS else 1
        for name in EVERY_SHOW:
            lines = BANKS[name]
            said = [S.Picker((day0 + dt.timedelta(days=i * step)).isoformat(), kind)(name, lines) for i in range(span)]
            assert len(set(said)) == span, (kind, name, said)


def test_same_day_shows_open_and_close_differently():
    for day in ("2026-12-21", "2026-12-22", "2026-12-27", "2027-01-05"):
        for name in ("COLD_OPEN", "SIGN", "SIGN_ONE", "BRIDGE", "TOSS.alert"):
            said = [S.Picker(day, k)(name, BANKS[name]) for k in S.KIND_ORDER]
            assert len(set(said)) == len(said), (day, name, said)


def test_sign_off_takes_about_two_seconds():
    # ROADMAP item 36: the old close ("That's the floor, live. For Zip, I'm Grix. Search GoldCandle, free on Google Play.") ran
    # about 5 s; the subscribe line is about 2 s at the anchors' speaking speed.
    for kinds in combos():
        sign = S.build(load(kinds))["beats"][-1]
        event = S.LB.event_closes(load(kinds)[kinds[0]].get("key", load(kinds)[kinds[0]].get("date", ""))) or []   # ROADMAP W1
        assert sign["role"] == "sign" and (sign["voice"] in S.CLOSE or sign["voice"] in event), sign
        assert "{" not in sign["voice"] and S.words(sign["voice"]) / S.WPS <= 2.6, sign["voice"]


def test_question_ending_runs_every_other_day():
    # Kevin, Dec 25 ("All five"; media/ROADMAP.md G3): for one week, every other day, Grix's last words ask about his own call.
    test = {"name": "question-ending", "switch": "question_ending", "start": "2027-03-01", "end": "2027-03-07",
            "kinds": ["daily", "alert", "news", "raid"], "every_other_day": True}
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        f = pathlib.Path(d) / "experiments.json"; f.write_text(json.dumps({"tests": [test]}))
        runs = S.ARMS.runs; S.ARMS.runs = lambda switch, kind, key: runs(switch, kind, key, f)
        try:
            asked = [q for bank in S.ASK.values() for q in bank]
            for kind in ("daily", "alert", "raid", "news", "weekly", "gap"):
                for day in range(0, 9):
                    key = f"2027-03-{day + 1:02d}" if kind != "news" or day % 3 else f"2027-03-{day + 1:02d}-w38"
                    eps = load([kind]); eps[kind]["key"] = key
                    show = S.build(eps, mode="short"); S.check(show, eps); sign = show["beats"][-1]
                    want = kind in test["kinds"] and day <= 6 and day % 2 == 0
                    assert sign["role"] == "sign" and (sign["voice"] in asked) == want, (kind, key, sign["voice"])
                    call = next((b["verdict"] for b in reversed(show["beats"]) if b.get("verdict")), None)
                    if want and call and kind != "raid": assert sign["voice"] in S.ASK[call], (call, sign["voice"])
        finally: S.ARMS.runs = runs
    for q in asked: assert not re.search(r"\d", q) and S.words(q) / S.WPS <= 3.2, q
    assert S.ARMS.runs("question_ending", "daily", "2027-03-01", pathlib.Path("/nowhere/none.json")) is False   # no file: no test


def test_two_weeks_of_shows_fit_and_keep_their_numbers():
    import datetime as dt
    for i in range(14):
        key = (dt.date(2026, 12, 21) + dt.timedelta(days=i)).isoformat()
        for kinds in combos():
            eps = load(kinds)
            for e in eps.values():
                e["key"] = key
            show = S.build(eps)
            S.check(show, eps)
            assert show["estimate"] <= S.BUDGET, (key, kinds, show["estimate"])
            for b in show["beats"]:
                if b["role"] in ("open", "toss", "react", "sign", "link"):
                    assert not re.search(r"\d", b["voice"]), b


def test_one_change_is_singular():
    assert S.changes(1) == "1 change" and S.changes(3) == "3 changes"


# ---- short episodes (media/ROADMAP.md item 37; Kevin, Dec 21: 25 to 35 s, one item or one flip per Short)
def test_short_is_the_default_and_one_switch_changes_it():
    was = os.environ.pop("GOLDCANDLE_LENGTH", None)
    try:
        assert S.length() == "short" and S.target(["gap"]) == S.MORE_LENGTH["gap"][0] and S.SHORT_BUDGET < S.target(["gap"]) and S.hard_max() == S.SHORT_MAX
        # Dec 23 ("no analysis no stats"): the price alert says its price, trail and sales, so it gets the daily's length
        assert S.target(["alert"]) == S.MORE_LENGTH["alert"][0]
        # Dec 23: the daily, weekly and raid prep Shorts carry more information and get their own length (MORE_LENGTH)
        assert S.target(["daily"]) == S.MORE_LENGTH["daily"][0] and S.hard_max(None, {"daily": {}}) == S.MORE_LENGTH["daily"][1]
        os.environ["GOLDCANDLE_LENGTH"] = "long"
        assert S.length() == "long" and S.target(["daily"]) == S.BUDGET and S.length("short") == "short"
        os.environ["GOLDCANDLE_LENGTH"] = "medium"
        try:
            S.length(); raise AssertionError("a wrong value must not pass silently")
        except ValueError:
            pass
    finally:
        os.environ["GOLDCANDLE_LENGTH"] = was or "long"


def test_short_show_is_one_story_in_35_seconds():
    import datetime as dt
    for i in range(7):
        key = (dt.date(2026, 12, 21) + dt.timedelta(days=i)).isoformat()
        for kinds in combos():
            eps = load(kinds)
            for e in eps.values():
                e["key"] = key
            show = S.build(eps, mode="short"); S.check(show, eps); beats = show["beats"]
            kind = next(k for k in ("alert", "weekly", "daily", "news", "raid", "gap") if k in kinds)   # the most urgent one
            assert show["desks"] == [kind] and show["host"] == kind and show["length"] == "short", (kinds, show["desks"])
            assert show["estimate"] <= S.hard_max("short", {kind: eps[kind]}), (key, kinds, show["estimate"])
            stories = [b for b in beats if b["role"] == "story"]
            assert 1 <= len(stories) <= S.short_keep(kind) and all(b["kind"] == kind for b in stories), (kinds, stories)
            assert beats[0]["role"] == "hook" and beats[-1]["role"] == "sign", kinds
            assert beats[1]["role"] == "open" or (S.price_first() and kind in ("daily", "weekly") and beats[1]["role"] == "story"), kinds
            assert not {b["role"] for b in beats} & {"link"} and not any(b["strap"] in S.SEGMENT_STRAP.values() for b in beats), kinds
            assert sum(b["role"] == "toss" for b in beats) <= 1 and sum(b["role"] == "react" for b in beats) <= 1, kinds
            items = {b["scene"].get("title") for b in stories if b["scene"].get("label") not in ("MARKET INDEX", "RAID PREP INDEX", "HOTFIXES", "INDEX BOARD", "SHOPPING LIST") + S.TIP}
            # one item per Short (news: one post's changes); Dec 23: the daily and weekly add the biggest mover the other way
            assert len(items) <= (2 if kind in S.MORE_KEEP else 1) or kind == "news", (kinds, items)
            if kind == "news" or (S.tight() and kind in ("alert", "raid", "gap")):
                # item 50, and every desk Short since the tight show (Kevin, Dec 22: less filler): the hello names the desk,
                # which reads its story right after it; no toss, reply or "Thanks"
                assert not {b["role"] for b in beats} & {"toss", "reply", "react"} and stories[0]["speaker"] == S.DESK[kind], kinds
                assert beats[2]["role"] == "story" and S.NAMES[S.DESK[kind]] in beats[1]["voice"], kinds
            elif kind in ("alert", "raid", "gap"):   # the looser show: the story is read by its own desk, after one quick toss
                toss = next(b for b in beats if b["role"] == "toss")
                assert toss["partner"] == S.DESK[kind] and stories[0]["speaker"] == S.DESK[kind], kinds
            else:
                assert all(b["speaker"] == "grix" for b in beats), kinds


def test_short_show_opens_on_the_story_it_tells():
    for kind in KINDS:
        beats = S.build(load([kind]), mode="short")["beats"]
        story = next(b for b in beats if b["role"] == "story")
        lead = load([kind])[kind]["scenes"][0]
        told = story["scene"] if kind != "news" else lead
        assert told["title"] == lead["title"] or kind == "news", (kind, story["scene"]["title"])


def test_long_mode_keeps_the_45_second_faction_and_weekly_shows():
    # PR 215 (Kevin's 45 s pick, Dec 20), folded in: the long show keeps it for these two shows on their own. The weakest stories
    # go first; the lead and a team-mate always stay (a second story too while it fits, which depends on the other lines' length).
    assert S.target(["gap"], "long") == S.target(["weekly"], "long") == 45 and S.target(["daily"], "long") == S.target(["gap", "daily"], "long") == S.BUDGET
    for kind in ("gap", "weekly"):
        show = S.build(load([kind]), mode="long"); stories = [b for b in show["beats"] if b["role"] == "story"]
        assert stories and stories[0]["scene"]["title"] == load([kind])[kind]["scenes"][0]["title"], kind
        assert show["estimate"] <= 45 and any(b["speaker"] != "grix" for b in show["beats"]), (kind, show["estimate"])


def test_a_paying_cooldown_airs_as_grix_chart_story():
    # Kevin, Dec 21 ("love both"): on a day a cooldown craft pays, the daily's COOLDOWN PICK card airs, on screen.
    ep = load(["daily"])["daily"]
    card = dict(label="COOLDOWN PICK", title="Mooncloth", metric="+39g 54s", tone="up", icon_item=14342, before=10652, after=406002,
                before_label="1g 6s 52c", after_label="40g 60s 2c", before_key="MATERIALS", after_key="SELLS FOR",
                note="≈ 9g 99s a day • 2× Felcloth at 53s 26c • every 95 h, after the AH cut",
                voice="Cooldown pick: Mooncloth, about 39 gold, 54 silver per cooldown, or 9 gold, 99 silver a day.")
    ep["scenes"].append(card)
    for mode in ("short", "long"):
        show = S.build({"daily": ep}, mode=mode); S.check(show, {"daily": ep})
        aired = [b for b in show["beats"] if b["role"] == "story" and b["scene"] is card]
        assert len(aired) == 1 and aired[0]["speaker"] == "grix" and aired[0]["shot"] == "chart", (mode, [b["scene"]["label"] for b in show["beats"] if b["role"] == "story"])
        assert show["estimate"] <= S.hard_max(mode, {"daily": ep}), (mode, show["estimate"])
    # Without the card the show is as before.
    plain = load(["daily"])
    assert S.build(plain, mode="short")["beats"] == S.build(load(["daily"]), mode="short")["beats"]

def test_prices_are_said_the_way_people_talk():
    # script research idea 3 (Kevin, Dec 23): rounded in the voice, exact on the card, and every rounded figure traces
    import spoken_money as SM
    assert SM.say("now 3 gold, 51 silver.") == "now 3 and a half gold."
    assert SM.say("to 8 gold, 82 silver.") == "to almost 9 gold."
    assert SM.say("Flask of Supreme Power, 19 gold, 75 silver; Major Mana Potion, 1 gold, 20 silver.") == \
        "Flask of Supreme Power, about 20 gold; Major Mana Potion, 1 gold, 20 silver."
    assert SM.say("trades near 8 gold, 57 silver") == "trades near 8 and a half gold"
    assert SM.say("old best of 73 silver, 98 copper") == "old best of about 74 silver"
    assert SM.say("fell 9.3 percent. Sectors: mats down 5.8 percent, herbs up 3.1, ore down 2.") == \
        "fell about 9 percent. Sectors: mats down 6 percent, herbs up 3.1, ore down 2."
    assert SM.say("was 0.56, at 25 gold, 1,439 sold") == "was 0.56, at 25 gold, 1,439 sold"
    for kind in KINDS:
        eps = load([kind]); show = S.build(eps); S.check(show, eps)
        hook = show["beats"][0]; assert "written" not in hook, kind   # the hook's figure is the card's, unrounded
    try:
        os.environ["GOLDCANDLE_SPOKEN_ROUND"] = "off"
        assert SM.say("now 3 gold, 51 silver.") == "now 3 gold, 51 silver."
    finally:
        os.environ.pop("GOLDCANDLE_SPOKEN_ROUND", None)


def test_rounding_never_hides_a_move():
    # Kevin, Dec 25: "some times it moves a couple silver but anchors says twice a gold because of rounding"
    import spoken_money as SM
    # the Dec 25 raid prep said "about 14 gold" for both flasks; a price that sounds like no other stays rounded
    assert SM.say("Raiders buy most: Elixir of Minor Force, 4 gold, 85 silver; Flask of Supreme Power, 14 gold, 35 silver; Flask of the Titans, 13 gold, 74 silver.") == \
        "Raiders buy most: Elixir of Minor Force, almost 5 gold; Flask of Supreme Power, 14 gold, 35 silver; Flask of the Titans, 13 gold, 74 silver."
    # "just over 3" and "almost 3" are the same amount to a listener; so are two prices a few copper apart
    assert SM.say("from 2 gold, 74 silver to 3 gold, 20 silver") == "from 2 gold, 74 silver to 3 gold, 20 silver"
    assert SM.say("73 silver, 98 copper, now 74 silver, 40 copper") == "73 silver, 98 copper, now 74 silver, 40 copper"
    # the other way round: 6 silver would sound like a jump from "just over 2" to "2 and a half"
    assert SM.say("from 2 gold, 27 silver to 2 gold, 33 silver") == "from 2 gold, 27 silver to 2 gold, 33 silver"
    # a big step still sounds like itself, so it stays rounded, and the same price twice is no move
    assert SM.say("from 16 gold, 8 silver to 7 gold, 50 silver") == "from about 16 gold to 7 and a half gold"
    assert SM.say("8 gold, 57 silver, still 8 gold, 57 silver") == "8 and a half gold, still 8 and a half gold"
    # an index that moved never "rose about 0 percent"
    assert SM.say("rose 0.3 percent in 24 hours. Sectors: cloth up 5.9 percent") == "rose 0.3 percent in 24 hours. Sectors: cloth up about 6 percent"
    # across the lines of one story (a real alert, Dec 21): usual price and the price a day ago both came out "4 and a half gold"
    eps = load(["alert"]); title = eps["alert"]["scenes"][0]["title"]
    def price_scene(label, voice, metric): return dict(label=label, title=title, metric=metric, tone="up", voice=voice, note="")
    eps["alert"]["scenes"] = [price_scene("PRICE WATCH", f"{title} is at 7 gold; this week it usually sells for 4 gold, 31 silver.", "+62%"),
                              price_scene("PRICE TRAIL", "A day ago it was 4 gold, 50 silver.", "+56%")]
    show = S.build(eps); S.check(show, eps); said = " ".join(b["voice"] for b in show["beats"])
    assert "4 gold, 31 silver" in said and "4 gold, 50 silver" in said and "4 and a half" not in said, said


def test_hook_question_points_at_the_call():
    # script research idea 1 (Kevin, Dec 23): the figure stays first; a short question follows only when Grix calls that story
    for kind in KINDS:
        eps = load([kind])
        for mode in ("short", "long"):
            beats = S.build(eps, mode=mode)["beats"]; hook = beats[0]["voice"]
            teased = any(hook.endswith(" " + t) for ts in S.TEASE.values() for t in ts)
            if teased:
                title = beats[0]["scene"]["title"]
                assert any(b["role"] == "verdict" and title in [b["scene"]["title"], *b.get("covers", ())] for b in beats), (kind, mode, hook)
            if kind == "news": assert not teased
    for ts in S.TEASE.values():
        for t in ts: assert not S.L.vet(t) and not re.search(r"\d", t), t


def test_lead_figure_is_said_once():
    # Audit P7 (Kevin, Dec 22): the hook says the figure and the name; the lead story then says what the hook didn't.
    import re
    for kind in ("daily", "weekly"):
        eps = load([kind]); show = S.build(eps); S.check(show, eps)
        beats = show["beats"]
        hook = next(b for b in beats if b["role"] == "hook")
        story = next(b for b in beats if b["role"] == "story")
        figure = re.search(r"(\d[\d.,]*) percent", hook["voice"]).group(1)
        assert f"{figure} percent" not in story["voice"], (kind, story["voice"])
        assert eps[kind]["scenes"][0]["title"] not in story["voice"], (kind, story["voice"])
    # the alert's first story is its chart moment: it keeps its own line
    eps = load(["alert"]); story = next(b for b in S.build(eps)["beats"] if b["role"] == "story")
    assert story["voice"] == S.unlabel(eps["alert"]["scenes"][0]["voice"]), story["voice"]
    # raid prep keeps its opening words over the index chart, without the hook's percent (PR 411, Kevin Dec 23)
    eps = load(["raid"]); beats = S.build(eps)["beats"]; story = next(b for b in beats if b["role"] == "story")
    assert "percent" in beats[0]["voice"] and "percent" not in story["voice"], story["voice"]
    assert story["voice"] and story["voice"] in eps["raid"]["scenes"][0]["voice"], story["voice"]
    # A story that is not the lead keeps its own full line.
    eps = load(["daily"]); beats = S.build(eps)["beats"]
    assert any(b["voice"] == sc["voice"] for sc in eps["daily"]["scenes"][1:] for b in beats if b["role"] == "story")


def test_a_short_skips_the_hello_and_gets_to_the_price():
    # ROADMAP P29h (Dec 28): 37 of 100 viewers had left by second 10, before most first prices. The room shot stays, with the
    # question that was in the hook and the guest's name; Grix alone goes straight on when there is nothing to ask.
    def sooner(kind, key, **more):
        eps = load([kind]); eps[kind].update(key=key, date=key, **more); out = []
        for hello in ("on", "off"):
            os.environ["GOLDCANDLE_HELLO"] = hello
            try: show = S.build(eps, mode="short")
            finally: os.environ.pop("GOLDCANDLE_HELLO")
            S.check(show, eps); out.append(show["beats"])
        before = lambda beats: sum(S.seconds(b["voice"]) for b in beats[:next(i for i, b in enumerate(beats) if b["role"] == "story")])
        return out[0], out[1], before(out[0]) - before(out[1])
    plain = "2026-12-28"   # inside Winter Veil, not a day it starts or ends
    for kind, who in (("alert", "Zip"), ("gap", "Zip"), ("raid", "Mags"), ("news", "Fenwick")):
        old, new, saved = sooner(kind, plain)
        room = new[1]
        assert room["role"] == "open" and room["shot"] == "quad" and who in room["voice"] and "Grix" not in room["voice"], (kind, room)
        assert new[2]["role"] == "story" and new[2]["speaker"] == S.DESK[kind], kind
        assert "tease" not in new[0] and [b["voice"] for b in old[2:3]] == [b["voice"] for b in new[2:3]], kind
        if kind in ("alert", "gap"): assert room["voice"].endswith(" Zip?") and saved > 1.5, (kind, saved)
    old, new, saved = sooner("daily", plain)
    assert "Grix" not in new[1]["voice"] and saved > 1, (new[1], saved)
    y = dict(label="YESTERDAY'S CALL", title="Test Item", said="sell", how="right", way="down", percent=39, item=1, before=100, after=61, metric="\u221239%", tone="down")
    old, new, saved = sooner("daily", plain, yesterday=y)
    assert [b["role"] for b in new[:3]] == ["callback", "hook", "story"], [b["role"] for b in new]
    # Jan 1 (P30b): the same on a holiday, a reset day and an event's last day, which go to the date line and the goodbye
    for day, tag, bye in (("2026-12-25", "WINTER VEIL", "Veil|Feast"), ("2026-12-29", "RESET DAY", "reset|week"), ("2027-01-02", "WINTER VEIL ENDS", "Winter Veil"),
                          ("2027-01-01", "NEW YEAR'S DAY", "[Nn]ew [Yy]ear")):
        for kind in ("daily", "alert", "raid"):
            old, new, _ = sooner(kind, day)
            first = next(i for i, b in enumerate(new) if b["role"] == "story")
            assert first <= 2 and not any("Grix" in b["voice"] for b in new[1:first]), (day, kind, new[1])
            eps = load([kind]); eps[kind].update(key=day, date=day); show = S.build(eps, mode="short")
            assert show["day_tag"] == tag, (day, show.get("day_tag"))
            asked = S.ask(kind, day, show["beats"])   # the question ending's days (its test runs to Jan 3) keep the question
            assert asked or S.re.search(bye, show["beats"][-1]["voice"]), (day, show["beats"][-1]["voice"])
    eps = load(["daily"]); eps["daily"].update(key=plain, date=plain); assert "day_tag" not in S.build(eps, mode="short")
    # the long show and the looser one keep theirs
    eps = load(["daily", "alert"]); eps["daily"]["key"] = eps["alert"]["key"] = plain
    assert "Grix" in S.build(eps, mode="long")["beats"][1]["voice"]


def test_more_information_daily_weekly_and_raid():
    # Kevin, Dec 23 ("include more information"), all five picks: the other mover, the sector board, the full raid
    # shopping list, a money tip, and no aside with a shorter hello.
    import re as _re
    for kind, want in (("daily", ["TOP GAINER", "TOP FALLER", "INDEX BOARD", "FLIP OF THE DAY"]),
                       ("weekly", ["TOP GAINER", "TOP FALLER", "INDEX BOARD", "FLIP SCORECARD"]),
                       ("raid", ["RAID PREP INDEX", "RAID CONSUMABLES", "SHOPPING LIST"])):   # what raiders bought: PR 411
        eps = load([kind]); show = S.build(eps, mode="short"); S.check(show, eps)
        stories = [b["scene"]["label"] for b in show["beats"] if b["role"] == "story"]
        assert stories == want, (kind, stories)
        assert "aside" not in {b["role"] for b in show["beats"]}, kind
        hello = next((b["voice"] for b in show["beats"] if b["role"] == "open"), "")   # none when Grix is alone and has no question
        assert len(S.re.sub(r", with \w+", "", hello).split()) <= 7, hello   # the hello names its guest, if any
        assert show["estimate"] <= S.MORE_LENGTH[kind][0] + 0.01, (kind, show["estimate"])
    said = " ".join(b["voice"] for b in S.build(load(["raid"]), mode="short")["beats"])
    for item in ("Flask of Supreme Power", "Major Mana Potion", "Flask of the Titans"):
        assert item in said, said


def test_the_weekly_keeps_its_money_tip_by_shortening_it():
    # Kevin's Dec 23 pick; the "Best: ..." sentence goes first, never the whole story, and comes back when there is room
    tip = lambda show: next(b["voice"] for b in show["beats"] if b["role"] == "story" and b["scene"]["label"] == "FLIP SCORECARD")
    eps = load(["weekly"]); full = next(s["voice"] for s in eps["weekly"]["scenes"] if s["label"] == "FLIP SCORECARD")
    assert "Best: " in full
    short = tip(S.build(eps, mode="short", budget=S.MORE_LENGTH["weekly"][0] - 2)); roomy = tip(S.build(eps, mode="short", budget=60))
    assert short == full.split(" Best: ")[0] and short.endswith("target."), short
    assert "Best: " in roomy and "Best: " in tip(S.build(eps, mode="short")), roomy   # P29h: without the hello it fits on an ordinary day


def _two_sides():
    gap = lambda side, far, title, lo, hi, opener="": dict(label=f"CHEAPER ON {side.upper()}", title=title, metric="27% LESS", tone="gold",
        note=f"Estimated sales a day: 347 {side}, 357 {far}", voice=f"{opener}{title}: {lo} gold on {side}, {hi} gold on {far}. That's 27 percent less on {side}.")
    bw = dict(label="THROUGH BLACKWATER", title="Sewing Machine", metric="+1g 34s", tone="up", note="about 53 a day",
              voice="Now Blackwater, the neutral house. Sewing Machine: 2 gold on Horde, 4 gold at Blackwater. After the 15 percent cut, that leaves 1 gold, 34 silver each, if it sells.")
    return [gap("Alliance", "Horde", "Fused Wiring", 22, 30), gap("Horde", "Alliance", "Test Scope", 51, 70, "And the other way. "), bw]


def test_the_faction_show_says_a_deal_on_each_side():
    # ROADMAP P29f (Dec 28): the Dec 27 show priced one item in 27 s, and its bar promised Blackwater, which it never named.
    house = "US \u2022 PVP \u2022 HORDE, ALLIANCE, BLACKWATER"; calls = set()
    for key in ("2026-12-27", "2027-01-03", "2027-01-10", "2027-01-17"):
        ep = dict(load(["gap"])["gap"], key=key, date=key, house=house, scenes=_two_sides())
        show = S.build({"gap": ep}, mode="short"); S.check(show, {"gap": ep}); beats = show["beats"]
        assert [b["scene"]["title"] for b in beats if b["role"] == "story"] == ["Fused Wiring", "Test Scope"]
        call = [b for b in beats if b["role"] == "verdict"]
        assert len(call) == 1 and beats.index(call[0]) == max(i for i, b in enumerate(beats) if b["role"] == "story") + 1   # one, after both
        assert "Alliance" in call[0]["voice"] and call[0]["voice"].index("Alliance") < call[0]["voice"].index("Horde"), call[0]["voice"]
        assert any("Stay" in b["voice"] or "Stick" in b["voice"] or "Hear" in b["voice"] for b in beats[:2]), beats[0]["voice"]   # the question still points at it
        assert show["house"] == house.replace(", BLACKWATER", "") and show["estimate"] <= S.MORE_LENGTH["gap"][0] + .01; calls.add(call[0]["voice"])
    assert len(calls) >= 3, calls
    # no deal the other way: Blackwater comes second, the bar keeps its name, and the call is about the first item again
    ep = dict(ep, scenes=[_two_sides()[0], _two_sides()[2]]); show = S.build({"gap": ep}, mode="short"); beats = show["beats"]
    assert show["house"] == house and [b["scene"]["title"] for b in beats if b["role"] == "story"] == ["Fused Wiring", "Sewing Machine"]
    assert [b["scene"]["title"] for b in beats if b["role"] == "verdict"] == ["Fused Wiring"]


def test_more_information_switch_gives_back_the_old_shorts():
    os.environ["GOLDCANDLE_MORE_INFO"] = "off"
    try:
        show = S.build(load(["daily"]), mode="short")
        assert [b["scene"]["label"] for b in show["beats"] if b["role"] == "story"] == ["TOP GAINER", "MARKET INDEX"]
        assert S.target(["daily"], "short") == S.SHORT_BUDGET
    finally:
        os.environ.pop("GOLDCANDLE_MORE_INFO", None)


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); print("ok  ", name)
            except Exception as e:  # noqa: BLE001
                fails += 1; print("FAIL", name, repr(e)[:300])
    sys.exit(1 if fails else 0)
