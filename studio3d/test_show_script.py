"""Checks for the GoldCandle Live show script (run: python3 studio3d/test_show_script.py)."""
import itertools, json, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import show_script as S  # noqa: E402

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

if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); print("ok  ", name)
            except Exception as e:  # noqa: BLE001
                fails += 1; print("FAIL", name, repr(e)[:300])
    sys.exit(1 if fails else 0)
