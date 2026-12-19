"""Checks for the GoldCandle Live show script (run: python3 studio3d/test_show_script.py)."""
import itertools, json, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import show_script as S  # noqa: E402

SAMPLES = HERE.parent / "media" / "ci" / "voice-samples"
KINDS = ["daily", "weekly", "alert", "raid", "news"]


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
    assert beats[0]["speaker"] == "grix" and beats[0]["role"] == "open"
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
    for kind, who in (("raid", "mags"), ("news", "fenwick"), ("alert", "zip")):
        beats = S.build(load([kind]))["beats"]
        assert beats[0]["speaker"] == "grix" and beats[0]["role"] == "open", kind
        assert beats[1]["role"] == "toss" and beats[1]["partner"] == who, (kind, beats[1])
        assert beats[-1]["speaker"] == "grix" and beats[-1]["role"] == "sign", kind
        assert any(b["speaker"] == who and b["role"] == "story" for b in beats), kind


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


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); print("ok  ", name)
            except Exception as e:  # noqa: BLE001
                fails += 1; print("FAIL", name, repr(e)[:300])
    sys.exit(1 if fails else 0)
