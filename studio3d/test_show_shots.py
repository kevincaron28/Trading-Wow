"""Camera grammar of the shared newsroom (studio3d/show_shots.py). Run: python3 studio3d/test_show_shots.py"""
import os, pathlib, sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import show_shots as SH

HEADS = {"grix": 1, "zip": 1, "mags": 1}
STANDING = {"zip"}


def b(role, shot, speaker="grix", partner=None):
    return dict(role=role, shot=shot, speaker=speaker, partner=partner)


def test_open_is_the_studio():
    assert SH.cut(b("open", "quad"), HEADS, STANDING) == "ESTABLISH"


def test_verdict_is_tight_on_the_speaker():
    assert SH.cut(b("verdict", "single"), HEADS, STANDING) == "TIGHT_grix"


def test_wall_anchor_toss_and_reply_go_over_the_shoulder():
    assert SH.cut(b("toss", "two", partner="zip"), HEADS, STANDING) == "OTS_zip"
    assert SH.cut(b("reply", "two", speaker="zip", partner="grix"), HEADS, STANDING) == "OTS_zip"


def test_seated_guest_and_everything_else_keep_the_usual_camera():
    assert SH.cut(b("toss", "two", partner="mags"), HEADS, STANDING) is None
    for role, shot in (("hook", "single"), ("story", "single"), ("story", "chart"), ("sign", "quad")):
        assert SH.cut(b(role, shot), HEADS, STANDING) is None, role


def test_classic_switch():
    os.environ["GOLDCANDLE_SHOTS"] = "classic"
    try:
        assert SH.cut(b("open", "quad"), HEADS, STANDING) is None
        assert SH.cut(b("verdict", "single"), HEADS, STANDING) is None
    finally:
        del os.environ["GOLDCANDLE_SHOTS"]


def test_over_shoulder_only_promises_the_far_face():
    assert SH.must_see("OTS_zip", {"grix", "zip"}) == {"zip"}
    assert SH.must_see("TWO_mags", {"grix", "mags"}) == {"grix", "mags"}


def test_room_wide_never_frames_less_than_the_room():
    assert SH.ROOM_SPAN >= 4.0, "the solo show's room shot was 1.2 m wide before Dec 22"


def test_stage_uses_the_grammar():
    st = (HERE / "show_stage.py").read_text()
    for k in ("SH.room_wide(", "SH.establish(", "SH.crane(", "SH.tight(", "SH.over_shoulder(", "SH.cut(b,", "SH.must_see("):
        assert k in st, k
    assert "'ESTABLISH'" in st and "'OTS_'" in st


if __name__ == "__main__":
    for k, fn in list(globals().items()):
        if k.startswith("test_"):
            fn(); print("ok", k)
