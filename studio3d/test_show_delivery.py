"""Checks for the lively delivery plan (ROADMAP item 19; run: python3 studio3d/test_show_delivery.py).

Pure Python, no audio: which lines get a mood, a pause before the figure and a goblin sound, and how word times are
measured around them. media/test_voices_lively.py checks the audio side."""
import itertools, json, os, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "media"))
import show_script as S  # noqa: E402
import show_delivery as D  # noqa: E402
import broadcast_v2 as v2  # noqa: E402

SAMPLES = HERE.parent / "media" / "ci" / "voice-samples"
KINDS = ["daily", "weekly", "alert", "raid", "news", "gap"]


def load(kinds):
    return {k: json.loads((SAMPLES / f"{k}.json").read_text()) for k in kinds}


def shows():
    for mode in ("short", "long"):
        for n in (1, 2, 3):
            for c in itertools.combinations(KINDS, n):
                if "daily" in c and "weekly" in c: continue
                show = S.build(load(c), mode=mode); D.assign(show["beats"], show["key"], mode)
                yield mode, c, show


def test_no_new_words_or_numbers():
    """The script stays as written: a sound has no digits and no words of the data, the pause is silence."""
    for mode, kinds, show in shows():
        S.check(show, load(kinds))
        for b in show["beats"]:
            d = b.get("delivery") or {}
            if "sound" in d:
                assert not re.search(r"\d", d["sound"]) and len(d["sound"].split()) <= 2, d
                assert d["sound"] in D.SOUND[b["speaker"]][D._tone(b)], (b["speaker"], d)


def test_pause_sits_right_before_the_figure():
    for mode, kinds, show in shows():
        n = 0
        for b in show["beats"]:
            at = (b.get("delivery") or {}).get("pause_at")
            if at is None: continue
            n += 1; w = b["voice"].split()
            assert 0 < at < len(w) and re.fullmatch(r"\d[\d.,]*", w[at]), (b["voice"], at)
            assert w[at + 1].strip(".,;:!?") in ("percent", "gold"), (b["voice"], at)
            assert b["role"] in ("hook", "story"), b["role"]
        assert n <= D.PAUSES[mode], (kinds, mode, n)


def test_sounds_are_few_and_never_doubled():
    for mode, kinds, show in shows():
        snd = [b for b in show["beats"] if "sound" in (b.get("delivery") or {})]
        assert len(snd) <= D.SOUNDS[mode], (kinds, mode, len(snd))
        for b in snd:
            assert b["role"] in D.SOUND_ROLES and not D.OPENS_WITH_SOUND.match(b["voice"]), b["voice"]


def test_mood_only_on_big_verified_moves():
    for mode, kinds, show in shows():
        for b in show["beats"]:
            m = (b.get("delivery") or {}).get("mood")
            p = S.pct((b.get("scene") or {}).get("metric"))
            if m:
                assert b["role"] in ("hook", "story") and p is not None and abs(p) >= S.BIG, (b["voice"], p)
                assert m == b["scene"].get("tone", b.get("tone")) and (m == "up") == (p > 0), (b["voice"], m)
            elif b["role"] in ("hook", "story") and p is not None and abs(p) >= S.BIG and (b.get("scene") or {}).get("tone") in ("up", "down"):
                raise AssertionError(("big move without a mood", b["voice"]))


def test_same_show_same_delivery_and_reassign_is_clean():
    eps = load(["daily", "alert", "raid", "news"])
    a = S.build(eps, mode="long"); D.assign(a["beats"], a["key"], "long")
    b = S.build(eps, mode="long"); D.assign(b["beats"], b["key"], "long")
    assert [x.get("delivery") for x in a["beats"]] == [x.get("delivery") for x in b["beats"]]
    before = [x.get("delivery") for x in a["beats"]]
    D.assign(a["beats"], a["key"], "long")
    assert [x.get("delivery") for x in a["beats"]] == before


def test_every_short_story_kind_gets_a_touch():
    """Each posted short (one desk) has at least one lively touch, so the change is heard on every show kind."""
    for kind in ("daily", "weekly", "alert", "raid", "news"):
        show = S.build(load([kind]), mode="short"); D.assign(show["beats"], show["key"], "short")
        assert any(b.get("delivery") for b in show["beats"]), kind


def test_word_times_around_pause_and_sound():
    text = "Biggest gainer in 24 hours: EZ-Thro Shell. It jumped 84 percent, to 3 gold, 51 silver."
    at = D.figure_at(text); w = text.split()
    assert w[at] == "84"
    # clip: sound 0.02-0.30, words 0.42-4.0, a pause 2.0-2.35 before "84"; speech starts (vin) at the sound
    info = {"words": (0.42, 4.0), "pause": (2.0, 2.35), "pause_at": at, "sound": (0.02, 0.30)}
    t = D.word_times(text, info, 0.02, v2.word_times)
    assert [x[2] for x in t] == w
    assert all(t[i][1] <= t[i + 1][0] + 1e-9 for i in range(len(t) - 1))
    assert abs(t[0][0] - 0.40) < 1e-9 and abs(t[-1][1] - 3.98) < 1e-9
    assert abs(t[at - 1][1] - 1.98) < 1e-9 and abs(t[at][0] - 2.33) < 1e-9
    # no pause measured: one even spread over the words
    t2 = D.word_times(text, {"words": (0.0, 3.0), "pause": None, "pause_at": None}, 0.0, v2.word_times)
    assert t2 == v2.word_times(text, 0.0, 3.0)


def test_line_key_follows_delivery():
    import show3d
    b = {"speaker": "grix", "voice": "Up 84 percent in a day."}
    plain = show3d.line_key(b)
    b["delivery"] = {"mood": "up"}
    os.environ["GOLDCANDLE_LIVELY"] = "on"; lively = show3d.line_key(b)
    os.environ["GOLDCANDLE_LIVELY"] = "off"; off = show3d.line_key(b)
    os.environ.pop("GOLDCANDLE_LIVELY")
    assert lively != plain and off == plain
    # the cache key of a line with no delivery is the one used before item 19 (cached lines stay valid)
    import hashlib
    assert plain == hashlib.sha1(b"grix|Up 84 percent in a day.").hexdigest()[:12]


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); print("ok  ", name)
            except Exception as e:  # noqa: BLE001
                fails += 1; print("FAIL", name, repr(e)[:300])
    sys.exit(1 if fails else 0)
