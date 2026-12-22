"""Camera life (show3d.py, media/ROADMAP.md item 14). Run: python3 studio3d/test_camera_life.py"""
import os, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "media")]
import episode3d as e3, show3d as D  # noqa: E402
from PIL import Image  # noqa: E402
from test_faces import FACES  # noqa: E402

STORY = dict(role="story", start=10.0, length=6.0)


def test_switch():
    old = os.environ.pop("GOLDCANDLE_CAMERA_LIFE", None)
    try:
        assert D.camera_life_on()
        os.environ["GOLDCANDLE_CAMERA_LIFE"] = "off"; assert not D.camera_life_on()
    finally:
        os.environ.pop("GOLDCANDLE_CAMERA_LIFE", None)
        if old is not None: os.environ["GOLDCANDLE_CAMERA_LIFE"] = old


def test_push_in_starts_with_the_figure_and_holds():
    fig = 12.0
    assert D.camera_move("single", STORY, fig - 0.5, fig)[0] == 1.0
    mid = D.camera_move("single", STORY, fig + 0.5, fig)[0]
    assert 1.0 < mid < D.PUSH_MAX
    for now in (fig + D.PUSH_SECONDS - 0.3, fig + 3.5):
        assert abs(D.camera_move("single", STORY, now, fig)[0] - D.PUSH_MAX) < 1e-6
    zs = [D.camera_move("single", STORY, 10 + i / 30, fig)[0] for i in range(180)]
    assert all(b >= a for a, b in zip(zs, zs[1:]))           # never pulls back inside a shot


def test_no_figure_creeps_and_sign_off_stays_still():
    assert D.camera_move("single", STORY, 10.0)[0] == 1.0 and abs(D.camera_move("single", STORY, 16.0)[0] - D.CREEP) < 1e-6
    assert D.camera_move("single", dict(STORY, role="sign"), 12.0, 11.0) == (1.0, 0.0, 0.0)
    assert D.camera_move("chart", STORY, 12.0, 11.0) == (1.0, 0.0, 0.0)


def test_pushed_face_stays_clear_of_captions_and_strap():
    # Zoom about the head point: a row y moves to head + (y - head) * zoom.
    for name, (v, eyes, mouth) in FACES.items():
        head = (1 - v) * D.H
        assert head + (eyes - head) * D.PUSH_MAX >= e3.CAPTION_TOP + 20 + 152, name
        assert head + (mouth - head) * D.PUSH_MAX <= 1070, name


def test_team_drift_is_slight_and_stays_inside_the_picture():
    for now in [i / 7 for i in range(200)]:
        z, dx, dy = D.camera_move("quad", dict(role="open", start=0, length=4), now, None, 12345)
        assert z == D.DRIFT_ZOOM and abs(dx) * D.W <= 14 and abs(dy) * D.H <= 10
        x0, y0, x1, y1 = D.camera_box((D.W, D.H), z, D.W / 2, D.H / 2, dx, dy)
        assert x0 >= 0 and y0 >= 0 and x1 <= D.W + 1e-6 and y1 <= D.H + 1e-6


def test_apply_keeps_size_and_the_head_in_place():
    im = Image.new("RGB", (108, 192), (0, 0, 0)); im.putpixel((54, 70), (255, 255, 255))
    assert D.camera_apply(im, (1.0, 0.0, 0.0)) is im
    out = D.camera_apply(im, (1.07, 0.0, 0.0), (0.5, 1 - 70 / 192))
    assert out.size == im.size
    px = max(((x, y) for x in range(108) for y in range(192)), key=lambda p: sum(out.getpixel(p)))
    assert abs(px[0] - 54) <= 1 and abs(px[1] - 70) <= 1, px


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try: fn(); print("ok  ", name)
            except Exception as e: fails += 1; print("FAIL", name, repr(e)[:400])  # noqa: BLE001
    sys.exit(1 if fails else 0)
