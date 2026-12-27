"""Caption style (media/ROADMAP.md V6): bands, gold words, groups, the switch. Run: python3 studio3d/test_caption_style.py"""
import os, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "media")]
import broadcast_v2 as v2, show3d as D  # noqa: E402
from PIL import Image  # noqa: E402

LINE = "Masterwork Target Dummy jumped 93 percent to 5 gold."
SCENE = {"title": "Masterwork Target Dummy", "metric": "+93%"}


def styled(text, scene=SCENE):
    t = v2.display_words(v2.word_times(text, 0, 3))
    return v2.chunks_styled(t, v2.gold_marks(t, scene))


def test_switch():
    old = os.environ.pop("GOLDCANDLE_CAPTION_STYLE", None)
    try:
        assert v2.caption_style_on()
        os.environ["GOLDCANDLE_CAPTION_STYLE"] = "classic"; assert not v2.caption_style_on()
        os.environ["GOLDCANDLE_CAPTION_STYLE"] = "on"; assert v2.caption_style_on()
    finally:
        os.environ.pop("GOLDCANDLE_CAPTION_STYLE", None)
        if old is not None: os.environ["GOLDCANDLE_CAPTION_STYLE"] = old


def test_groups_keep_names_and_figures_whole():
    g = styled(LINE)
    assert [[w for _, _, w, _ in x] for x in g] == [["Masterwork", "Target", "Dummy"], ["jumped", "93%"], ["to", "5", "gold."]]
    assert [[c for *_, c in x] for x in g] == [[True] * 3, [False, True], [False, True, True]]
    g = styled("Flask of Natural Precision is 41 gold, 50 silver, 11 percent higher.", {"title": "Flask of Natural Precision"})
    assert [w for _, _, w, _ in g[0]] == ["Flask", "of", "Natural", "Precision"]
    for text in (LINE, "Raid prep report: estimated raid consumable sales rose 1.8 percent versus the previous day."):
        g = styled(text)
        assert all(1 <= len(x) <= 4 for x in g)
        assert " ".join(w for x in g for _, _, w, _ in x) == " ".join(w for _, _, w in v2.display_words(v2.word_times(text, 0, 3)))


def test_no_name_without_a_scene_and_figures_always_gold():
    g = styled(LINE, None)
    assert [c for x in g for *_, c in x] == [False, False, False, False, True, False, True, True]


def test_caption_stays_in_its_band_and_the_safe_zone():
    for band in ("upper", "lower"):
        for presenter in (False, True):
            for x in styled(LINE + " Greater Fire Protection Potion, wow.", {"title": "Greater Fire Protection Potion"}):
                im = Image.new("RGB", (v2.W, v2.H))
                v2.caption_styled(im, x, x[0][0] + 0.01, band, presenter)
                box = im.getbbox(); y0, y1 = v2.CAPTION_BANDS[band]
                assert box and y0 <= box[1] and box[3] <= y1, (band, box)
                assert box[0] >= v2.SAFE_L + (v2.CAP_PRESENTER_X if presenter else 0) - 4 and box[2] <= v2.SAFE_R + 4, (band, presenter, box)


def test_chart_words_clear_the_anchor_picture():
    import episode3d as e3
    p = e3.pip(Image.new("RGB", (v2.W, v2.H)), (0.5, 0.5))
    assert v2.SAFE_L - 6 + p.width <= v2.SAFE_L + v2.CAP_PRESENTER_X - 4


def test_spoken_word_changes_the_picture():
    x = styled(LINE)[0]
    a = v2.caption_layer(x, x[0][0] + 0.01, "upper")[0].tobytes(); b = v2.caption_layer(x, x[1][0] + 0.01, "upper")[0].tobytes()
    assert a != b


def test_room_moves_the_words_off_a_high_head():
    up0, up1 = v2.CAPTION_BANDS["upper"]
    assert D.caption_band("room", ()) == "upper"
    assert D.caption_band("room", ((up0 + up1) / 2,)) == "lower"
    assert D.caption_band("chart") == "lower" and D.caption_band("boxes") == "lower"

    class F:   # a Frames stand-in with the shared newsroom's head points
        stage = {"head_uv": {"ESTABLISH": {"grix": [0.5, 0.45], "zip": [1.4, 0.5]}}, "cameras": [{"start": 0, "camera": "ESTABLISH"}]}
        def stage_cam(self, now): return "ESTABLISH"
    assert D.room_heads_y(F(), 1.0) == (0.55 * D.H,)   # Zip is out of the picture


def test_the_hooks_question_is_captioned_and_only_that():
    words = [(k * .3, k * .3 + .25, w) for k, w in enumerate("72 percent above its seven day average: X. Holding any? Here's my call.".split())]
    b = dict(role="hook", words=words, tease="Holding any? Here's my call.")
    assert [w[2] for w in D.tease_words(b)] == ["Holding", "any?", "Here's", "my", "call."]
    assert D.tease_words(dict(b, tease=None)) == [] and D.tease_words(dict(b, tease="Something else entirely.")) == []
    assert v2.chunks_styled(v2.display_words([]), v2.gold_marks([], None)) == [] and v2.chunks([]) == []   # a hook without one: no caption


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try: fn(); print("ok  ", name)
            except Exception as e: fails += 1; print("FAIL", name, repr(e)[:400])  # noqa: BLE001
    sys.exit(1 if fails else 0)
