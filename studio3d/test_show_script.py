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
            assert b["speaker"] == who and b["strap"] == S.SEGMENT_STRAP[who], (kind, label, b["speaker"])
            assert b["voice"] == next(s for s in scenes if s["label"] == label)["voice"], label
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
        assert line.endswith(S.CTA), line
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
        assert S.length() == "short" and S.target(["daily"]) == S.SHORT_BUDGET and S.hard_max() == S.SHORT_MAX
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
            assert show["estimate"] <= S.SHORT_MAX, (key, kinds, show["estimate"])
            stories = [b for b in beats if b["role"] == "story"]
            assert 1 <= len(stories) <= S.SHORT_KEEP[kind] and all(b["kind"] == kind for b in stories), (kinds, stories)
            assert beats[0]["role"] == "hook" and beats[1]["role"] == "open" and beats[-1]["role"] == "sign", kinds
            assert not {b["role"] for b in beats} & {"link"} and not any(b["strap"] in S.SEGMENT_STRAP.values() for b in beats), kinds
            assert sum(b["role"] == "toss" for b in beats) <= 1 and sum(b["role"] == "react" for b in beats) <= 1, kinds
            items = {b["scene"].get("title") for b in stories if b["scene"].get("label") not in ("MARKET INDEX", "RAID PREP INDEX", "HOTFIXES")}
            assert len(items) <= 1, (kinds, items)                                    # one item per Short
            if kind in ("alert", "raid", "news", "gap"):   # the story is read by its own desk, after one quick toss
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

if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); print("ok  ", name)
            except Exception as e:  # noqa: BLE001
                fails += 1; print("FAIL", name, repr(e)[:300])
    sys.exit(1 if fails else 0)
