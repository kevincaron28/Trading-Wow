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


def test_wall_runs_down_behind_seated_anchors_only():
    # Dec 22 audit P8: heads sat on the lit charts in team shots
    for cam in ("TWO_fenwick", "CLOSE_grix", "THREEQ_mags", "TIGHT_grix"):
        assert SH.wall_level(cam, STANDING) == SH.WALL_LEVEL < 1
    for cam in ("ESTABLISH", "STAGE_WIDE", "OTS_zip", "CLOSE_zip", "THREEQ_zip", "CAM_01 / Anchor wide"):
        assert SH.wall_level(cam, STANDING) == 1.0, cam
    os.environ["GOLDCANDLE_SHOTS"] = "classic"
    try:
        assert SH.wall_level("TWO_fenwick", STANDING) == 1.0
    finally:
        del os.environ["GOLDCANDLE_SHOTS"]


def test_wall_words_leave_every_single_and_the_wall_anchors_captions_miss_his_face():
    # Dec 27 rewatch: the price alert's close shots of Zip had a flat green slab (a cropped price bar) behind his arm, the
    # words "ARKET NOW" cut at the frame's edge and the captions across his forehead
    for cam in ("CLOSE_zip", "THREEQ_zip", "TIGHT_zip", "CLOSE_grix", "TWO_fenwick"):
        assert SH.wall_quiet(cam, STANDING), cam
    for cam in ("ESTABLISH", "STAGE_WIDE", "OTS_zip", "CAM_01 / Anchor wide"):
        assert not SH.wall_quiet(cam, STANDING), cam       # there the wall is the picture
    os.environ["GOLDCANDLE_SHOTS"] = "classic"
    try:
        assert not SH.wall_quiet("CLOSE_zip", STANDING)
    finally:
        del os.environ["GOLDCANDLE_SHOTS"]
    class V(tuple):          # stands in for mathutils.Vector, which only Blender has
        def __add__(self, o): return V(x + y for x, y in zip(self, o))
    shots = {}; keep, SH.Vector = SH.Vector, V
    try:
        SH.wall_singles(lambda name, P, at, lens, f: shots.update({name: (P, at, lens)}), "zip", V((0, 0, 0)))
    finally:
        SH.Vector = keep
    assert set(shots) == {"CLOSE_zip", "THREEQ_zip"}
    for P, at, lens in shots.values():
        assert abs(at[2] + SH.WALL_AIM) < 1e-6 and .15 <= SH.WALL_AIM <= .35


def test_nobody_else_is_in_front_of_the_wall_anchors_lens():
    # Dec 27 on air: Grix's ear, 11 cm from the lens, swung over Zip's mouth in the price alert
    for cam in ("CLOSE_zip", "THREEQ_zip", "TIGHT_zip"):
        assert SH.off_camera(cam, "grix", STANDING) and SH.off_camera(cam, "mags", STANDING), cam
        assert not SH.off_camera(cam, "zip", STANDING)
    for cam in ("ESTABLISH", "STAGE_WIDE", "OTS_zip", "TWO_zip", "CLOSE_grix", "TIGHT_grix"):
        assert not SH.off_camera(cam, "grix", STANDING) and not SH.off_camera(cam, "zip", STANDING), cam   # together, or at the desk
    st = (HERE / "show_stage.py").read_text()
    assert st.index("goblin_polish.painted_skin()") < st.index("SH.clear_singles(scene") < st.index("bpy.ops.file.pack_all()")


def test_opening_crane_lands_on_the_host():
    # Dec 22 audit P6: the crane ended with Grix about 8 percent of the frame
    assert 3.5 <= SH.END_DIST <= 5.0 and SH.END_HEAD_V < 0.5
    st = (HERE / "show_stage.py").read_text()
    assert "host=heads['grix']" in st and "SH.wall_dimmer(scene," in st


def test_team_crane_lands_on_the_pair_not_on_grix():
    # Dec 24 polish: in team shows the crane backed off from Grix until Mags fitted (each about a tenth of the frame);
    # it now frames the seated heads' middle, a metre to spare each side, and lands lower so the desk fills the bottom.
    assert .6 <= SH.GROUP_MARGIN <= 1.2 and 3.0 <= SH.GROUP_MIN <= SH.END_DIST and SH.GROUP_UP < 1.0 and SH.GROUP_HEAD_V < .5
    src = (HERE / "show_shots.py").read_text()
    assert "GOLDCANDLE_GROUP_CRANE" in src and "sum(pts, Vector()) / len(pts)" in src


def test_tv_moves():
    # Kevin, Dec 22: "camera zooms like real tv news broadcasts"
    k = SH.move_keys("single", 10.0, 16.0, fig=12.0)
    assert k[0] == (10.0, 1.0) and abs(k[-1][1] - (1 - SH.SLOW_PUSH - SH.PUNCH)) < 1e-9
    assert [t for t, _ in k] == sorted(t for t, _ in k) and all(b <= a for (_, a), (_, b) in zip(k, k[1:]))
    assert SH.move_keys("single", 10.0, 16.0)[-1][1] == 1 - SH.SLOW_PUSH        # no number said: the slow push only
    assert SH.move_keys("tight", 4.0, 7.0) == [(4.0, SH.TIGHT_FROM), (4.0 + SH.TIGHT_SECONDS, 1.0)]
    assert SH.move_keys("pullback", 30.0, 33.0, pull=.2)[-1] == (33.0, 1.2)
    assert SH.move_keys("single", 1.0, 1.1) == []
    assert SH.figure_at({"words": [[1.0, 1.2, "Up"], [1.2, 1.5, "6.4"]]}) == 1.2
    bs = [{"start": 0.0, "length": 4.0, "words": [[0.1, 0.4, "6.4"], [2.0, 2.3, "17"]]},
          {"start": 4.0, "length": 4.0, "words": [[4.5, 4.8, "24"]]}]
    assert SH.figure_in(bs, 0.0, 8.0) == 2.0        # the number said in the first breath is too early to punch on
    assert SH.figure_in(bs, 3.0, 8.0) == 4.5        # a segment that runs into the next beat finds its number
    assert SH.figure_in(bs, 0.0, 2.3) is None
    assert SH.segment_kind("ESTABLISH", "open", False) is None                       # the crane keeps its own move
    assert SH.segment_kind("OTS_zip", "toss", False) is None
    assert SH.segment_kind("CLOSE_grix", "sign", True) == "pullback"
    assert SH.segment_kind("CLOSE_grix", "sign", False) is None
    assert SH.segment_kind("TWO_mags", "toss", False) == "group"
    assert "SH.tv_moves(merged, beats, heads, fr, end_t, _clear)" in (HERE / "show_stage.py").read_text()



def test_news_pace():
    # Dec 22 evening (Kevin: "match professional news broadcasts"): motivated, slow moves; locked-off otherwise
    assert SH.segment_kind("CLOSE_grix", "hook", False) == "single"
    assert SH.segment_kind("CLOSE_mags", "story", False, opens_beat=True) == "single"
    assert SH.segment_kind("THREEQ_mags", "story", False, opens_beat=False) is None      # a cut inside a beat holds
    assert SH.segment_kind("CLOSE_grix", "react", False) is None
    assert SH.move_keys("group", 0.0, 4.0) == []                                          # two-shots hold still
    assert SH.move_keys("single", 0.0, 2.0) == []                                         # too short to move
    k = SH.move_keys("single", 0.0, 6.0, fig=2.0)
    speeds = [(a[1] - b[1]) / (b[0] - a[0]) for a, b in zip(k, k[1:])]
    assert max(speeds) <= 0.05, speeds                                                    # no snap zoom: at most 5 % a second
    assert SH.PUNCH_SECONDS >= 1.2 and SH.CRANE_SPEED <= 1.0 and SH.MIN_SHOT >= 1.2
    p = [(0.0, "CLOSE_grix", "grix"), (4.0, "STAGE_WIDE", "grix"), (4.6, "CLOSE_grix", "grix"), (8.0, "TWO_mags", "grix")]
    assert SH.tidy_cuts(p) == [(0.0, "CLOSE_grix", "grix"), (8.0, "TWO_mags", "grix")]  # the 0.6 s flash goes
    st = (HERE / "show_stage.py").read_text()
    assert "SH.tidy_cuts(plan)" in st and "moves3d=not SH.classic()" in st
    assert 'fr.stage.get("moves3d")' in (HERE / "show3d.py").read_text()


def test_wall_words_and_bars_leave_close_shots():
    # Dec 26 (Kevin's polish pick): "-3.0%", "861 sold" and a flat green bar read behind Grix's head in close-ups
    from types import SimpleNamespace as N
    assert SH.quiet_on_close(N(type='FONT', name='Item metric.003'))
    assert SH.quiet_on_close(N(type='MESH', name='Bar.012')) and SH.quiet_on_close(N(type='MESH', name='Bar top'))
    assert not SH.quiet_on_close(N(type='MESH', name='Price line.002'))   # the soft chart line stays


if __name__ == "__main__":
    for k, fn in list(globals().items()):
        if k.startswith("test_"):
            fn(); print("ok", k)
