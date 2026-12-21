"""The bottom of the frame (media/ROADMAP.md item 16, studio3d/desk_life.py). Run: python3 studio3d/test_desk_life.py"""
import ast, math, pathlib

HERE = pathlib.Path(__file__).resolve().parent
SRC = (HERE / "desk_life.py").read_text()
TREE = ast.parse(SRC)


def _ns():
    """Constants and the pure helpers of desk_life.py (the module itself needs Blender)."""
    ns = {"math": math}
    for n in TREE.body:
        names = [e for t in getattr(n, "targets", []) for e in (t.elts if isinstance(t, ast.Tuple) else [t])]
        if isinstance(n, ast.Assign) and names and all(isinstance(e, ast.Name) and e.id.isupper() for e in names):
            exec(ast.unparse(n), ns)
        elif isinstance(n, ast.FunctionDef) and n.name == "beam_top":
            exec(ast.unparse(n), ns)
    return ns


def _front_light_numbers():
    fn = next(n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name == "front_light")
    first = fn.body[1] if isinstance(fn.body[0], ast.Expr) else fn.body[0]
    vals = {}
    exec(ast.unparse(first), {"math": math}, vals)
    return vals


def test_front_light_stays_under_the_counter_top():
    ns = _ns(); v = _front_light_numbers()
    top = ns["beam_top"](v["z"], v["r_off"], v["elev"], v["spread"] / 2, None)
    assert top < 1.055 - .01, top          # the counter slab starts at 1.055 m (build_studio.py): no face is lit from below
    assert v["r_off"] < -1.0                # in front of the desk, below every camera's view of the faces


def test_props_stay_off_the_lettering_and_inside_the_desk_front():
    ns = _ns()
    assert ns["LETTERING"] >= .38           # GOLDCANDLE / MARKET DESK and the blue strips reach about 0.36 to 0.38 rad
    for a in (ns["SCONCES"], ns["GAUGES"]):
        assert ns["LETTERING"] < a < .72     # the fascia inset ends at about 0.73 rad
    assert abs(ns["GAUGES"] - ns["SCONCES"]) >= .1
    assert ns["PRESS"] < 0 < ns["BALANCE"]   # one each side of Grix, on the floor (no text, nothing over the lettering)


def test_no_text_in_the_bottom_band():
    # Phone apps cover the bottom of the frame: nothing written there (ROADMAP item 16).
    assert "text_add" not in SRC and "FONT" not in SRC and "body =" not in SRC


def test_switch_and_hook():
    assert 'os.environ.get("GOLDCANDLE_DESK_LIFE", "1") == "0"' in SRC
    assert "desk_life.apply()" in (HERE / "wow_look.py").read_text()
    assert "scene['gc_desk_arc']" in (HERE / "show_stage.py").read_text()


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
