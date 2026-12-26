"""Where graphics, gestures and card lights land (media/ROADMAP.md items 2 to 4). Run: python3 studio3d/test_faces.py"""
import ast, json, pathlib, random, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "media")]
import broadcast_v2 as v2, episode3d as e3, show3d as D, show_script as S  # noqa: E402

# Eyes to mouth in a close-up, as (head point, first row, last row) of the 1920 high frame. The head point is show_stage.py's
# head_uv; the rows were read off finished frames (seated anchors Dec 19 and 20, Zip at the wall Dec 20).
FACES = {"seated close": (0.6277, 745, 1040), "seated three-quarter": (0.6696, 665, 960), "zip close": (0.7052, 590, 760)}


def test_graphics_stay_off_eyes_and_mouth():
    for name, (_, eyes, mouth) in FACES.items():
        assert e3.CAPTION_TOP + 20 + 152 <= eyes, name          # two caption lines, 20 px into their area
        assert e3.PLAY_BOX[1] >= mouth and 1070 >= mouth, name  # the Play card, and the strap at 1070
    assert e3.PLAY_BOX[0] >= 300 and e3.PLAY_BOX[2] <= v2.SAFE_R and e3.PLAY_BOX[3] <= v2.TICKER[1]  # right of the coin hand


# The room (show_stage.py ESTABLISH and STAGE_WIDE): eyes to mouth of each anchor in the picture, read off the Dec 22 studio
# stills at 1080x1920 (real-grix-establishing: Grix seated, Zip standing at the wall; the room wide: Grix seated).
ROOM_FACES = {"establish grix": (1048, 1100), "establish zip": (952, 990), "room wide grix": (995, 1045)}


def test_captions_stay_off_eyes_and_mouth_in_every_shot():
    # Styled captions (media/ROADMAP.md V6): singles and the room use the upper band, its backing included.
    up0, up1 = v2.CAPTION_BANDS["upper"]; lo0, lo1 = v2.CAPTION_BANDS["lower"]
    assert D.caption_band("single") == "upper" and D.caption_band("room") == "upper"
    for name, (v, eyes, mouth) in FACES.items():
        head = (1 - v) * D.H
        assert up1 <= head + (eyes - head) * D.PUSH_MAX, name     # also with the camera pushed in about the head
    for name, (eyes, mouth) in ROOM_FACES.items():
        assert up1 <= eyes - 200 and not (lo0 < eyes < lo1), name  # the drift and the crane move a room face a few px
        assert D.caption_band("room", (eyes,)) == "upper", name
    assert up0 >= 400 and lo1 < v2.TICKER[1] and lo0 > v2.CARD[3]  # under the header, over the ticker, under the card


def test_sign_off_card_sits_under_the_ticker_not_on_the_face():
    # Dec 26 (Kevin's polish pick): the tall card covered Grix's chin and mouth in the sign-off close-up
    B = D.SUB_BOX
    assert B[1] > v2.TICKER[3] and B[3] <= 1600 and B[0] >= v2.SAFE_L and B[2] <= v2.SAFE_R


def test_app_line_on_the_sign_off_card_is_readable_and_stays_inside():
    # ROADMAP N9 (Kevin, Dec 24): the app is on screen only, so a phone must be able to show it, in both languages.
    import french as FR
    B = D.SUB_BOX; w, h = B[2] - B[0], B[3] - B[1]; ip = h - 40; x = 20 + ip + 18; room = w - 330 - 20 - x - 16
    d = D.ImageDraw.Draw(D.Image.new("RGB", (8, 8)))
    try:
        for FR.ACTIVE, want in ((False, "Free app on Google Play"), (True, "Appli gratuite sur Google Play")):
            lines = [FR.tr(t) for t in D.APP_LINES]; assert " ".join(lines) == want
            for t in lines: assert v2.fit(d, t, 40, room, "Black").size >= 36, t   # about 13 points on a phone
            c = D.subscribe_card(1.0); assert c.size == (w, h)
            assert c.getpixel((20 + ip // 2, 20 + ip // 2))[:3] != v2.INK, "the app icon is missing"
            assert D.subscribe_card(0.0).getchannel("A").getextrema()[1] == 0   # still slides in from nothing
    finally: FR.ACTIVE = False


def plan_fn():
    tree = ast.parse((HERE / "grix_motion.py").read_text())   # the module needs Blender; this function doesn't
    import gesture_plan; ns = {"GP": gesture_plan}             # nor its wind-up constants (ROADMAP item 10)
    for n in tree.body:
        if isinstance(n, ast.Assign) and {x.id for t in n.targets for x in ast.walk(t) if isinstance(x, ast.Name)} <= {"PREP", "STROKE", "PREP_SHARE"}:
            exec(ast.unparse(n), ns)
    exec(ast.unparse(next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_plan")), ns)
    return lambda *a, **k: [e[:3] for e in ns["_plan"](*a, **k)]   # (start, gesture, hold): the landing time is not checked here


def test_coin_flip_waits_for_the_close_up():
    plan = plan_fn()
    for L in (3.2, 4.0, 5.3, 6.4, 8.0):
        cut = D.sign_split(dict(length=L)); total = 20 + L
        beats = [dict(start=17.0, length=3.0, vstart=17.2, shot="anchor", tone="up"), dict(start=20.0, length=L, vstart=20.2, shot="cta", tone="gold", cut=cut)]
        ev = plan(beats, total, random.Random(1), .5, .6)
        for t, g, hold in ev:
            if g == "flip": assert t >= 20 + cut and t + .5 + hold <= total, (L, ev)
        assert any(g == "flip" for _, g, _ in ev) or L < 5, (L, ev)   # real sign-offs run 5 seconds or more


def test_two_second_sign_off_keeps_the_coin_flip():
    # ROADMAP item 36: the close is about 2 s of speech and holds show3d.MIN_LEN["sign"] at least; the flip still fits after the cut.
    plan = plan_fn()
    for L in (D.MIN_LEN["sign"], 2.9, 3.4):
        cut = D.sign_split(dict(length=L)); total = 20 + L
        beats = [dict(start=17.0, length=3.0, vstart=17.2, shot="anchor", tone="up"), dict(start=20.0, length=L, vstart=20.1, shot="cta", tone="gold", cut=cut)]
        ev = plan(beats, total, random.Random(1), .5, .6)
        assert any(g == "flip" and t >= 20 + cut for t, g, _ in ev), (L, cut, ev)


def lines():
    for k in ("daily", "weekly", "alert", "raid", "news", "gap"):
        for s in json.loads((HERE.parent / f"media/ci/voice-samples/{k}.json").read_text())["scenes"]:
            yield k, s, v2.word_times(s["voice"], 0, S.seconds(s["voice"]))


def test_lights_follow_the_spoken_figures():
    got = {}
    for k, s, words in lines(): got[(k, s["title"])] = [p for _, p in v2.card_cues(s, words)]
    assert got[("gap", "Dark Iron Bar")] == ["title", "before", "after", "metric"]
    assert got[("gap", "Vulture Gizzard")] == ["title", "before", "note", "note", "metric"] or got[("gap", "Vulture Gizzard")] == ["title", "before", "note", "metric"]
    assert got[("daily", "EZ-Thro Shell")] == ["title", "metric", "after"]
    assert got[("gap", "Items selling well on both sides")][-2:] == ["before", "after"]
    assert got[("daily", "Living Essence")] == ["title", "row2", "row1", "metric"]   # RP, then Normal, then the gap


def test_no_card_is_still_for_three_seconds():
    for k, s, words in lines():
        card, geo = v2.card_static(dict(kind=k), s); cues = v2.card_cues(s, words)
        pics = [v2.draw_card_dynamic(card, geo, s, 2 + i * .5, False, cues).tobytes() for i in range(7)]
        assert all(a != b for a, b in zip(pics, pics[1:])), (k, s["title"])


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try: fn(); print("ok  ", name)
            except Exception as e: fails += 1; print("FAIL", name, repr(e)[:400])  # noqa: BLE001
    sys.exit(1 if fails else 0)
