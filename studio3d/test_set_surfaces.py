"""Set surfaces and close-up backgrounds (studio3d/set_surfaces.py, media/ROADMAP.md V7).
Run: python3 studio3d/test_set_surfaces.py

The materials need Blender; these checks run the module's plain-Python parts (the switch, the rays past the head, the
camera lowering) on a toy set, and read the source for the rules: wired into show_stage after the other finishing
passes, no image textures, no displacement, no new lights, only the floor and the counter top change."""
import ast, math, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import set_surfaces as S  # noqa: E402

SRC = (HERE / "set_surfaces.py").read_text()
STAGE = (HERE / "show_stage.py").read_text()

# a toy set: floor at z 0, the screen wall at y 2.6 up to z 5, a counter top at z 1.225 from y -1.75 to -0.29 (|x| < 2)
TOP, WALL_Y = 1.225, 2.6


def cast(o, d):
    hits = []
    if d[2] < 0:
        t = -o[2] / d[2]; p = tuple(o[i] + d[i] * t for i in range(3)); hits.append((t, "Studio floor", p, (0, 0, 1)))
        t = (TOP - o[2]) / d[2]; p = tuple(o[i] + d[i] * t for i in range(3))
        if t > 0 and -1.75 < p[1] < -.29 and abs(p[0]) < 2: hits.append((t, "Desk counter", p, (0, 0, 1)))
    if d[1] > 0:
        t = (WALL_Y - o[1]) / d[1]; p = tuple(o[i] + d[i] * t for i in range(3))
        if 0 <= p[2] <= 5: hits.append((t, "Market video wall", p, (0, -1, 0)))
    hits = [h for h in hits if h[0] > 0]
    if not hits: return None, None, None
    t, name, p, n = min(hits)
    return name, p, n


HEAD = (0.0, -.10, 1.80)


def test_switch():
    assert S.enabled({})
    assert S.enabled({"GOLDCANDLE_SET_SURFACES": "on"})
    for v in ("off", "OFF", "0", "classic"):
        assert not S.enabled({"GOLDCANDLE_SET_SURFACES": v}), v


def test_targets_beside_the_head():
    ts = S.targets((0, -3.5, 1.85), HEAD)
    assert len(ts) == 16
    for q in ts:
        side = abs(q[0] - HEAD[0])
        assert .3 <= side <= .56, q                  # beside the head, never through the face
        assert HEAD[2] - .33 <= q[2] <= HEAD[2] + .23, q


def test_level_close_up_sees_the_wall():
    # Grix's close-up: about 3.4 m out, just above head height (show_stage off2): the wall is behind him
    P = (0.0, -3.5, 1.85)
    assert S.floor_hits(P, HEAD, cast) == 0
    assert S.lower_until_wall(P, HEAD, cast, TOP) == (P, 0, 0)


def test_high_camera_shows_floor_and_comes_down():
    # the Dec 22 anchors test (2.1 s): a camera high above the desk looking down at Grix, floor tiles behind his shoulders
    P = (0.0, -1.6, 2.6)
    h0 = S.floor_hits(P, HEAD, cast)
    assert h0 > 0
    P2, left, was = S.lower_until_wall(P, HEAD, cast, TOP)
    assert was == h0 and left == 0 and P2[2] < P[2]
    assert P2[:2] == P[:2], "only the height changes"
    assert P2[2] >= TOP + S.MIN_ABOVE_TOP
    assert round((P[2] - P2[2]) / S.STEP, 6) == round(round((P[2] - P2[2]) / S.STEP)), "whole 10 cm steps"


def test_never_drops_below_the_limit():
    P = (0.0, -.9, 3.4)                                # nearly straight down: no height clears it
    P2, left, was = S.lower_until_wall(P, HEAD, cast, TOP)
    assert P[2] - P2[2] <= S.MAX_DROP + 1e-9 and P2[2] >= TOP + S.MIN_ABOVE_TOP
    assert left <= was


def test_floor_test():
    assert S.is_floor("Studio floor", (0, 0, 0), (0, 0, 1))
    assert S.is_floor("Studio floor inlay", (0, 0, .004), (0, 0, 1))
    assert S.is_floor("Rug", (0, 0, .01), (0, 0, 1))
    assert not S.is_floor("Desk counter", (0, -1, 1.225), (0, 0, 1))
    assert not S.is_floor("Market video wall", (0, 2.6, .5), (0, -1, 0))


def test_wired_into_show_stage():
    assert STAGE.count("import set_surfaces") == 3
    assert STAGE.index("SH.over_shoulder(aim") < STAGE.index("set_surfaces.fix_close_ups(scene, aim, heads, seated, keeps, TOP")
    assert STAGE.index("set_surfaces.fix_close_ups(scene, aim, heads, seated, keeps, TOP") < STAGE.index("show_gaze.apply(")
    assert STAGE.index("anchor_finish.apply(") < STAGE.index("set_surfaces.apply(") < STAGE.index("bpy.ops.file.pack_all()")
    assert "accept=_still_clean" in STAGE, "the second pass keeps show_stage's own camera checks"


def test_render_cost_rules():
    calls = {n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
             for n in ast.walk(ast.parse(SRC)) if isinstance(n, ast.Call)}
    nodes = set()
    for n in ast.walk(ast.parse(SRC)):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.startswith("ShaderNode"): nodes.add(n.value)
    assert "ShaderNodeTexImage" not in nodes, "procedural only"
    assert not any("Displacement" in x or "Bevel" in x or "AmbientOcclusion" in x for x in nodes), nodes
    assert "light_add" not in calls and "lights" not in SRC.replace("no new light", ""), "no new lights"
    assert "displacement_method" not in SRC


def test_only_floor_and_counter_top():
    assert S.DESK_OBJECTS == ("Desk counter", "Desk counter curved")   # show_stage.curve_desk makes the curved copy
    assert S.OLD_FLOOR == ("GC flagstone floor",)
    # the floor is darker and nearly grey: under half the painted floor's albedo, channels within 15 percent
    assert max(S.STONE) < .05 and max(S.STONE) / min(S.STONE) < 1.15


if __name__ == "__main__":
    n = 0
    for k, f in sorted(globals().items()):
        if k.startswith("test_") and callable(f): f(); n += 1
    print(f"set surfaces: {n} checks passed")
