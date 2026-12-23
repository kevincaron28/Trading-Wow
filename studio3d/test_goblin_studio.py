"""The goblin broadcast studio (studio3d/goblin_studio.py). Run: python3 studio3d/test_goblin_studio.py

The module needs Blender; these checks read its source and the files it works with: wired into wow_look after the Dec 21
dressing, can be switched off, no game names, factions or insignia anywhere, the only words it adds are ON AIR, and
nothing it keeps or places stands in front of a face."""
import ast, pathlib, re

HERE = pathlib.Path(__file__).resolve().parent
SRC = (HERE / "goblin_studio.py").read_text()
FORBIDDEN = ("warcraft", "blizzard", "horde", "alliance", "steamwheedle", "booty bay", "gadgetzan", "undermine", "azeroth",
             "kezan", "time is money", "trade prince")


def test_wired_into_wow_look_after_decor():
    wl = (HERE / "wow_look.py").read_text()
    assert "goblin_studio.apply()" in wl
    assert wl.index("goblin_decor.apply()") < wl.index("goblin_studio.apply()"), "the studio tidies the Dec 21 dressing"


def test_switch_off():
    assert "GOLDCANDLE_GOBLIN_STUDIO" in SRC and '== "0"' in SRC


def test_no_game_names_anywhere():
    for s in re.findall(r'"([^"\n]*)"', SRC):
        assert not any(f in s.lower() for f in FORBIDDEN), s


def test_only_words_are_on_air():
    words = [n.args[1].value for n in ast.walk(ast.parse(SRC))
             if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "text" and isinstance(n.args[1], ast.Constant)]
    assert words == ["ON AIR"], words


def test_nothing_hangs_behind_the_host_head():
    # wow_look's lanterns hung at x +-0.7 just above Grix's head in his close-up (Dec 21): now out at the frame's edges
    wl = (HERE / "wow_look.py").read_text()
    m = re.search(r'run\("lanterns".*', wl).group(0)
    xs = [float(x) for x in re.findall(r"\(\((-?[\d.]+), ", m)]
    assert len(xs) == 4 and min(abs(x) for x in xs) >= 1.4, xs


def test_front_floor_clutter_is_cleared():
    for k in ("Goblin coin sack 0", "Goblin crate 0", "Goblin rope coil", "Goblin porthole", "Goblin wheel"):
        assert k in SRC, k


def test_desk_life_props_move_to_the_cargo_corners():
    assert '"Desk life coin press"' in SRC and '"Desk life coin balance"' in SRC
    assert "gc_studio_moved" in SRC, "moved once, even if the studio is built twice"


def test_built_with_bmesh_not_one_object_per_bolt():
    assert "bpy.ops.mesh" not in SRC


def test_clear_set_keeps_the_screens_free():
    # Kevin, Dec 23: "I dont understand the arch and background ... that hides the screens"
    src = (HERE / "goblin_studio.py").read_text()
    assert 'os.environ.get("GOLDCANDLE_STUDIO_SET", "replica")' in src
    assert "def header_beam(" in src and "def clear_wall(" in src
    import re
    by = float(re.search(r"BEAM_Y, BEAM_Z = ([0-9.]+), ([0-9.]+)", src).group(2))
    assert by - .15 > 5.14, "the header beam must sit above the header display (top 5.14 m)"


def test_clear_set_part_two():
    # Kevin, Dec 23: "All three together": seamless wall, tall side screens, a harbour window
    for k in ("def seamless_wall(", "def side_screens(", "def big_window(", "import studio_pictures"):
        assert k in SRC, k
    try:
        import numpy  # noqa: F401
    except ImportError:
        return
    import sys; sys.path.insert(0, str(HERE)); import studio_pictures as SP
    t = SP.ticker_column(64, 220); w = SP.harbour_dusk(160, 120)
    assert t.shape == (220, 64, 4) and w.shape == (120, 160, 4)
    assert 0 <= t.min() and t.max() <= 1 and 0 <= w.min() and w.max() <= 1
    assert w[-1].mean() < w[60].mean() + .5            # a real picture, not blank: sky and sea differ
    assert abs(w[-5, :, :3].mean() - w[5, :, :3].mean()) > .02


def test_trading_floor_pieces():
    # Kevin, Dec 23: his inspiration picture (brass-framed emerald chart wall, auction goods in cases, arched harbour
    # windows, green banners and lanterns, pipes and gauges overhead, a golden desk emblem, a round polished platform)
    for k in ("def screen_frame(", "def overhead_machinery(", "def display_cases(", "def arched_window(",
              "def desk_emblem(", "def round_platform(", "def floor_materials("):
        assert k in SRC, k


def test_replica_set():
    # Kevin, Dec 23 morning: "we need to create a replica of the image i sent you": one big emerald chart screen, goods
    # panels, arched windows, a clean room; nothing from any game
    src = (HERE / "studio_replica.py").read_text()
    for k in ("def big_screen(", "def top_works(", "def goods_panels(", "def arched_windows(", "def desk_front(",
              "def platform(", "def clear_out(", "def back_window(", "def build(", "def live_screen("):
        assert k in src, k
    import studio_pictures as SP
    if SP.np is not None:
        a = SP.emerald_chart(256, 110)
        assert a.shape == (110, 256, 4) and 0 <= a.min() and a.max() <= 1
        assert a[..., 1].mean() > a[..., 0].mean()          # green
        b = SP.emerald_backdrop(128, 64); assert b.shape == (64, 128, 4) and b[..., 1].mean() > b[..., 0].mean()
    # Kevin, Dec 23: "make sure the screen in back works to visually show information or charts": the episode's own lead
    # screen (real candles, title, move) is moved onto the big screen, not left out
    assert 'LIVE_ROOT = "Wall lead"' in src and "live_screen()" in src


def test_story_screens():
    # Kevin, Dec 23: the big screen follows the show: one chart screen per story, switched at its beats, built before
    # the wall dimmer (show_stage) so it runs down with the wall on close shots; emerald, not navy
    src = (HERE / "studio_replica.py").read_text(); stage = (HERE / "show_stage.py").read_text()
    for k in ("def story_scenes(", "def screen_plan(", "def story_screens(", "def _emeraldize(", "HIDE_Y ="):
        assert k in src, k
    assert stage.index("studio_replica.story_screens(beats, fr)") < stage.index("SH.wall_dimmer(scene")
    assert '"Header bar navy": (.010, .16, .07)' in src


if __name__ == "__main__":
    for k, fn in list(globals().items()):
        if k.startswith("test_"):
            fn(); print("ok", k)
