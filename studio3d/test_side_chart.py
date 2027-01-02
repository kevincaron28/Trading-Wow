"""Goblin beside the chart (show3d.py side_window, media/ROADMAP.md item 13). Run: python3 studio3d/test_side_chart.py"""
import json, os, pathlib, random, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "media")]
import broadcast_v2 as v2, show3d as D, show_script as S  # noqa: E402
from test_faces import plan_fn  # noqa: E402


def beat(role, shot, start, length, speaker="grix", scene=None, voice=""):
    words = [(start + .2 + a, start + .2 + b, w) for a, b, w in v2.word_times(voice, 0, S.seconds(voice))] if voice else []
    return dict(role=role, shot=shot, start=start, length=length, speaker=speaker, kind="daily", scene=scene, words=words)


SCENE = dict(label="TOP GAINER", title="EZ-Thro Shell", metric="+84%", tone="up", before=19089, after=35085,
             before_label="1g 90s 89c", after_label="3g 50s 85c", note="Estimated sales/day: 149")
VOICE = "EZ-Thro Shell is up 84 percent in 24 hours, now 3 gold, 51 silver."
BEATS = [beat("hook", "single", 0, 2.5, scene=SCENE, voice=VOICE), beat("story", "single", 2.5, 8.0, scene=SCENE, voice=VOICE),
         beat("story", "chart", 10.5, 6.0, scene=SCENE, voice=VOICE), beat("sign", "quad", 16.5, 3.0)]


def test_switch_is_off_by_default():
    old = os.environ.pop("GOLDCANDLE_SIDE_CHART", None)
    try:
        assert not D.side_chart_on()
        os.environ["GOLDCANDLE_SIDE_CHART"] = "on"; assert D.side_chart_on()
    finally:
        os.environ.pop("GOLDCANDLE_SIDE_CHART", None)
        if old is not None: os.environ["GOLDCANDLE_SIDE_CHART"] = old


def test_the_lead_storys_chart_is_the_one():
    k, t0, t1 = D.side_window(BEATS)
    assert k == 1 and abs(t0 - (2.5 + D.lead_split(BEATS[1], True))) < 1e-6 and t1 == 10.5
    only_chart = [beat("story", "chart", 3, 5, scene=SCENE)]
    assert D.side_window(only_chart) == (0, 3, 8)
    assert D.side_window([beat("open", "quad", 0, 3), beat("sign", "quad", 3, 3)]) is None


def test_side_frames_render_full_size_and_the_rest_stay_light():
    side = D.side_window(BEATS)
    plain, sided = set(D.chart_frames(BEATS, 19.5)), set(D.chart_frames(BEATS, 19.5, side))
    window = {i for i in plain if side[1] <= i / D.ANCHOR_FPS < side[2]}
    assert window and sided == plain - window
    assert any(10.5 <= i / D.ANCHOR_FPS < 16.5 for i in sided)          # the other charts keep their half-size frames
    n, extra = D.side_cost(BEATS, side)
    assert n >= len(window) and extra > 0


def test_points_land_on_the_spoken_figures_inside_the_window():
    side = D.side_window(BEATS); pts = D.side_points(BEATS[1], side)
    cues = dict((p, t) for t, p in v2.card_cues(SCENE, [tuple(w) for w in BEATS[1]["words"]]))
    assert pts and all(side[1] <= t < side[2] for t in pts)
    assert set(pts) <= {round(cues.get(p, -1), 3) for p in ("metric", "after", "before")}


def test_gesture_is_up_before_the_figure_is_said():
    plan = plan_fn(); IN, OUT = .5, .6
    tl = [dict(start=2.5, length=8.0, vstart=2.7, shot="anchor", tone="up", point_at=[5.4]), dict(start=10.5, length=6, vstart=10.7, shot="chart", tone="up")]
    ev = plan(tl, 17.0, random.Random(1), IN, OUT)
    pts = [(t, h) for t, g, h in ev if g == "point" and t < 10.5]
    assert pts and all(t + IN <= 5.4 and t + IN + h >= 5.4 for t, h in pts), ev
    assert not any(g == "rub" and 2.5 <= t < 10.5 for t, g, _ in ev), ev


def test_narrow_card_keeps_its_figures_inside():
    w, h = D.SIDE_CARD[2] - D.SIDE_CARD[0], D.SIDE_CARD[3] - D.SIDE_CARD[1]
    assert D.SIDE_CARD[0] >= v2.SAFE_L and D.SIDE_CARD[2] <= v2.SAFE_R
    for k in ("daily", "weekly", "alert", "raid", "news", "gap"):
        for s in json.loads((HERE.parent / f"media/ci/voice-samples/{k}.json").read_text())["scenes"]:
            card, geo = v2.card_static(dict(kind=k), s, (w, h))
            assert card.size == (w, h)
            for name, box in geo["boxes"].items(): assert 0 <= box[0] and box[2] <= w, (k, s["title"], name, box)
            v2.draw_card_dynamic(card, geo, s, 2.0, False, [])


def test_before_after_bars_never_touch_the_words():
    # Dec 27, the faction show: on the narrow card the first bar covered HORDE and the second one the sales line.
    from PIL import Image, ImageDraw
    from unittest.mock import patch
    import item_info
    narrow, wide = (D.SIDE_CARD[2] - D.SIDE_CARD[0], D.SIDE_CARD[3] - D.SIDE_CARD[1]), (v2.CARD[2] - v2.CARD[0], v2.CARD[3] - v2.CARD[1])
    base = dict(label="CHEAPER ON ALLIANCE", metric="27% LESS", tone="gold", before=21916, after=30000, before_label="2g 19s 16c", after_label="3g",
                before_key="ALLIANCE", after_key="HORDE", note="Estimated sales a day: 347 Alliance, 357 Horde", icon="x", about="Parts \u2022 Crafting reagent")
    ep = dict(kind="gap", snapshot=1798401600)
    real_text, real_bar = ImageDraw.ImageDraw.text, ImageDraw.ImageDraw.rounded_rectangle
    for size in (narrow, wide):
        for title in ("Fused Wiring", "SAF-T Ultra Precision Scope", "Elixir of Wicked Regeneration", "Dreamfoil"):
            words, bars = [], []
            def text(d, xy, t, *a, **k): words.append((t, d.textbbox(xy, t, font=k.get("font"), anchor=k.get("anchor")))); return real_text(d, xy, t, *a, **k)
            def bar(d, xy, *a, **k): bars.append(xy); return real_bar(d, xy, *a, **k)
            with patch.object(item_info, "icon", lambda n, z: Image.new("RGB", (z, z))):
                with patch.object(ImageDraw.ImageDraw, "text", text): card, geo = v2.card_static(ep, dict(base, title=title), size)
                with patch.object(ImageDraw.ImageDraw, "text", text), patch.object(ImageDraw.ImageDraw, "rounded_rectangle", bar):
                    v2.draw_card_dynamic(card, geo, dict(base, title=title), 6.0, False, [])
            assert len(bars) == 4, bars
            for t, (a0, b0, a1, b1) in words:
                for x0, y0, x1, y1 in bars: assert a1 <= x0 or a0 >= x1 or b1 < y0 or b0 > y1, (size, title, t, (b0, b1), (y0, y1))
            assert any(t == "HORDE" for t, _ in words)


def test_marker_follows_the_lit_part():
    w, h = D.SIDE_CARD[2] - D.SIDE_CARD[0], D.SIDE_CARD[3] - D.SIDE_CARD[1]
    card, geo = v2.card_static(dict(kind="daily"), SCENE, (w, h))
    assert D.side_marker(geo, [(1.0, "metric")], 0.5) is None
    y, a = D.side_marker(geo, [(1.0, "metric")], 1.2)
    assert a > 0 and D.SIDE_CARD[1] + geo["metric_y"] <= y <= D.SIDE_CARD[1] + geo["metric_y"] + geo["metric_size"] * 1.02


def test_a_short_lead_story_still_gets_its_chart():
    # Dec 22: the lead story stopped repeating the hook (audit P7) and runs about 4 s; it must still cut to its chart.
    b = dict(role="story", shot="single", length=4.2)
    ls = D.lead_split(b, True)
    assert ls is not None and 4.2 - ls >= 2.5, ls
    # Dec 28 (P29e): Loom, the daily's top item, ran 2.9 s and got no card. A short line opens straight on it.
    assert D.lead_split(dict(b, length=2.9), True) == 0.0 and D.lead_split(dict(b, length=2.9), False) is None
    beats = [dict(b, index=0, kind="daily", speaker="grix", role="hook", start=0.0, length=3.0, scene={}, tone="up"),
             dict(b, index=1, kind="daily", speaker="grix", start=3.0, length=2.9, scene={"metric": "+45%"}, tone="up", words=[])]
    assert D.side_window(beats) == (1, 3.0, 5.9) and D.shot_at(beats, D.first_stories(beats), 3.0)[1] == "chart"
    assert sum(n == "turn" for n, _ in D.beat_sounds(beats[1], beats[0], 0.0)) <= 1


def call_beat(**more):
    """Grix's opening line on yesterday's call, with its card (media/track_record.py card; ROADMAP P30e)."""
    import track_record as TR
    end = 1798236000; H = end // 3600
    hours = [[h, 0, 100000] for h in range(H - 30, H - 23)] + [[h, 0, 95000] for h in range(H - 23, H - 6)] + [[h, 0, 88000] for h in range(H - 6, H + 1)]
    s, _ = TR.scene(dict(action="sell", item="7080", title="Essence of Water", price=100000, end=end - 86400), hours, end, lambda c: f"{c // 10000}g {c % 10000 // 100}s")
    return dict(beat("callback", "single", 0, 5.5, scene=dict(s, **more), voice="Yesterday I said sell Essence of Water. It's down 12 percent since. Good call."), strap=s["label"])


def test_yesterdays_card_stands_beside_grix_from_the_first_frame():
    from unittest.mock import patch
    from PIL import Image, ImageChops
    beats = [call_beat()] + [dict(b, start=b["start"] + 5.5) for b in BEATS]
    with patch.dict(os.environ, {"GOLDCANDLE_SIDE_CHART": "on"}):
        assert D.call_card(beats) == 0 and D.call_card(BEATS) is None
        assert D.side_window(beats)[0] == 2                                   # the lead story keeps its own chart
        with patch.dict(os.environ, {"GOLDCANDLE_CALL_CARD": "off"}): assert D.call_card(beats) is None
        no = dict(beats[0], scene={k: v for k, v in beats[0]["scene"].items() if k != "card"}); assert D.call_card([no] + beats[1:]) is None
    with patch.dict(os.environ, {"GOLDCANDLE_SIDE_CHART": "off"}): assert D.call_card(beats) is None
    # his frames were full size before, so it costs no render time
    assert not any(i / D.ANCHOR_FPS < 5.4 for i in D.chart_frames(beats, 25, D.side_window(beats)))
    c = D.call_scene(beats[0]); w, h = D.SIDE_CARD[2] - D.SIDE_CARD[0], D.SIDE_CARD[3] - D.SIDE_CARD[1]
    card = v2.card_static(dict(kind="daily", snapshot=1798236000), c, (w, h)); cues = v2.card_cues(c, [tuple(x) for x in beats[0]["words"]])
    assert any(p == "metric" for _, p in cues), cues
    room = Image.new("RGB", (D.W, D.H), (90, 60, 40)); hdr = Image.new("RGBA", (D.W, 420), (0, 0, 0, 0))
    first = D.side_shot(room, (.5, .55), 0.0, hdr, card, c, 0.0, cues, False); blank = D.side_picture(room, (.5, .55), 0, hdr)
    box = ImageChops.difference(first.convert("RGB"), blank.convert("RGB")).getbbox()
    assert box[0] <= D.SIDE_CARD[0] + 4 and box[2] >= D.SIDE_CARD[2] - 4 and box[1] <= D.SIDE_CARD[1] + 4, box   # whole, not sliding in


def test_his_score_is_the_cards_small_print_when_there_is_one():
    b = call_beat(score=dict(n=7, right=4, wrong=2, flat=1, text="Last 7 calls judged: 4 right, 2 wrong, 1 flat"))
    note = D.call_scene(b)["note"]; d = v2.ImageDraw.Draw(v2.Image.new("RGB", (8, 8)))
    lines = [t for t, _ in v2.lines_for(d, note, v2.SMALL, D.SIDE_CARD[2] - D.SIDE_CARD[0] - 80, "Medium", 2)]
    assert [t.replace("\u00a0", " ") for t in lines] == ["Last 7 calls judged:", "4 right, 2 wrong, 1 flat"], lines
    assert D.call_scene(call_beat())["note"] == "His call: sell"


def test_every_copy_of_the_rule_agrees():
    import gesture_plan, show_habits
    for n in (1.0, 2.2, 2.9, 3.49, 3.5, 4.2, 4.5, 9.0):
        for first in (True, False):
            b = dict(role="story", shot="single", length=n)
            assert D.lead_split(b, first) == gesture_plan.lead_split(b, first) == show_habits.lead_split(b, first), n


def test_narrow_card_shows_the_whole_item_name():
    # Kevin, Dec 22: "make sure we see full item names in video": the narrow card cut "Masterwork Target Dummy".
    from PIL import ImageDraw
    from unittest.mock import patch
    w, h = D.SIDE_CARD[2] - D.SIDE_CARD[0], D.SIDE_CARD[3] - D.SIDE_CARD[1]
    texts, real = [], ImageDraw.ImageDraw.text
    def spy(d, xy, text, *a, **k): texts.append(str(text)); return real(d, xy, text, *a, **k)
    for title in ("Masterwork Target Dummy", "Flask of Distilled Wisdom", "Greater Arcane Protection Potion"):
        texts.clear()
        with patch.object(ImageDraw.ImageDraw, "text", spy): v2.item_head(v2.Image.new("RGBA", (w, h)), dict(SCENE, title=title), w, 56, False)
        assert " ".join(texts).split() == title.split() and not any("…" in t for t in texts), (title, texts)


def test_names_stay_whole_with_the_item_icon_and_on_the_title_card():
    # Dec 23: the real daily's narrow card, which has the item's icon, still cut "Major Rejuvenation...", and so did the
    # title card. Both now make the name smaller before they ever cut it.
    from PIL import ImageDraw
    from unittest.mock import patch
    import title_frame as TF
    w, h = D.SIDE_CARD[2] - D.SIDE_CARD[0], D.SIDE_CARD[3] - D.SIDE_CARD[1]
    texts, real = [], ImageDraw.ImageDraw.text
    def spy(d, xy, text, *a, **k): texts.append(str(text)); return real(d, xy, text, *a, **k)
    for title in ("Major Rejuvenation Potion", "Greater Arcane Protection Potion", "Elixir of the Mongoose"):
        texts.clear()
        with patch.object(ImageDraw.ImageDraw, "text", spy), patch.object(v2, "item_icon", lambda *a: 70):
            v2.item_head(v2.Image.new("RGBA", (w, h)), dict(SCENE, title=title), w, 56, False)
        assert " ".join(texts).split() == title.split() and not any("…" in t for t in texts), (title, texts)
    d = ImageDraw.Draw(v2.Image.new("RGB", (10, 10)))
    f = dict(show="GOLD NEWS", story="Major Rejuvenation Potion", span="IN A DAY", big="+101%", tone="up", date="DEC 23, 2026")
    rows = TF._block(d, f, (150, 104, 300, 54, 42), 720, False)
    story = [r[0] for r in rows if r[5] == "story"]
    assert " ".join(story) == "Major Rejuvenation Potion" and len(story) <= 2, story


def test_long_names_split_evenly_even_with_a_wider_font():
    # Dec 23 polish: main's check cut "Arcane Protection…" on GitHub's machine; the old split put one word on the first
    # line and three on the second. The split now evens the two lines, so a wider font still fits without an ellipsis.
    from PIL import ImageDraw
    d = ImageDraw.Draw(v2.Image.new("RGB", (10, 10)))
    f = v2.font(56, "ExtraBold")
    assert v2.balanced_two(d, "Greater Arcane Protection Potion".split(), f) == ["Greater Arcane", "Protection Potion"]
    assert v2.balanced_two(d, ["Elixir"], f) == ["Elixir"]
    from unittest.mock import patch
    from PIL import ImageDraw as ID
    w, h = D.SIDE_CARD[2] - D.SIDE_CARD[0], D.SIDE_CARD[3] - D.SIDE_CARD[1]
    texts, real = [], ID.ImageDraw.text
    def spy(dd, xy, text, *a, **k): texts.append(str(text)); return real(dd, xy, text, *a, **k)
    wide = lambda size, weight="Bold": v2.ImageFont.truetype(str(next(iter(__import__("pathlib").Path("/usr/share/fonts").rglob("DejaVuSans-Bold.ttf")))), size)
    try: wide(20)
    except Exception: return   # no DejaVu here
    with patch.object(ID.ImageDraw, "text", spy), patch.object(v2, "item_icon", lambda *a: 70), patch.object(v2, "font", wide):
        v2.item_head(v2.Image.new("RGBA", (w, h)), dict(SCENE, title="Greater Arcane Protection Potion"), w, 56, False)
    assert " ".join(texts).split() == "Greater Arcane Protection Potion".split() and not any("…" in t for t in texts), texts


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try: fn(); print("ok  ", name)
            except Exception as e: fails += 1; print("FAIL", name, repr(e)[:400])  # noqa: BLE001
    sys.exit(1 if fails else 0)
