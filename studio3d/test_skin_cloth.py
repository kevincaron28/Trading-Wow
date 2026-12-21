"""Skin and cloth up close (media/ROADMAP.md item 17, studio3d/skin_cloth.py). Run: python3 studio3d/test_skin_cloth.py"""
import ast, pathlib

HERE = pathlib.Path(__file__).resolve().parent
SRC = (HERE / "skin_cloth.py").read_text()


def _consts():
    ns = {}
    for n in ast.parse(SRC).body:
        if isinstance(n, ast.Assign) and all(isinstance(t, ast.Name) and t.id.isupper() for t in n.targets):
            exec(ast.unparse(n), ns)
    return ns


def test_stays_matte_and_painted():
    c = _consts()
    lo, hi = c["CLOTH"]["rough"]; assert .8 <= lo < 1 < hi <= 1.2          # roughness only varies around the painted value
    lo, hi = c["SKIN"]["rough"]; assert .8 <= lo < 1 < hi <= 1.25
    _, lo, hi = c["SKIN"]["tone"]; assert .9 <= lo < 1 < hi <= 1.08          # a mottle, never a new colour
    for w, r in c["SHEEN"].values(): assert 0 < w <= .6 and r >= .4         # soft sheen, not a shine
    assert '("Coat Weight", 0.0)' in SRC and "Metallic" not in SRC         # no clear coat, nothing metallic
    assert c["SKIN"]["sss_max"] >= .012                                     # still soft skin, only less waxy


def test_bumps_stay_subtle():
    # Dec 18 review: strong fine bump read as "corrugated rubber" on the team's skin. Keep every added layer gentle.
    c = _consts()
    for key in ("twill", "fibre"): assert c["CLOTH"][key][1] <= .12, key
    assert c["CLOTH"]["crumple"][1] <= .2                                    # soft folds, not wrinkled foil
    for key in ("pores", "micro"): assert c["SKIN"][key][1] <= .35, key
    assert c["SHEEN"]["grix"][0] > c["SHEEN"]["default"][0]                 # Grix's velvet catches the most light


def test_rest_space_coordinates_and_switch():
    assert c_attr("SKIN_ATTR") == "GC rest head units" and c_attr("CLOTH_ATTR") == "grix_tailor_native"
    assert '"Object"' not in SRC                                            # object coordinates crawl on a moving arm
    assert 'os.environ.get("GOLDCANDLE_SKIN_CLOTH", "1") == "0"' in SRC
    stage = (HERE / "show_stage.py").read_text()
    assert "skin_cloth.apply(rigs)" in stage and stage.index("wow_look.apply()") < stage.index("skin_cloth.apply(rigs)")


def c_attr(name):
    return _consts()[name]


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
