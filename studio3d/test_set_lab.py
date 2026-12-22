"""Set lab plan (studio3d/set_lab.py): the stand-in show cuts through every kind of shot. Run: python3 studio3d/test_set_lab.py"""
import json, pathlib, sys, tempfile
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import set_lab


def test_plan_has_every_role_the_grammar_cuts_on():
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d); set_lab.plan(d, ["grix", "zip", "mags"])
        beats = json.loads((d / "timeline.json").read_text())["timeline"]
        roles = {b["role"] for b in beats}
        assert {"hook", "open", "verdict", "toss", "reply", "sign"} <= roles, roles
        assert all((d / "anchors" / g / "cams.json").exists() for g in ("grix", "zip", "mags"))
        t = 0
        for b in beats:
            assert abs(b["start"] - t) < 1e-6; t += b["length"]


def test_standin_names_match_what_the_pipeline_reads():
    src = (HERE / "set_lab.py").read_text()
    for k in ("viseme_PP", "'head'", "neck01", "lowerarm01", "wrist.", "eye."):
        assert k in src, k


if __name__ == "__main__":
    for k, fn in list(globals().items()):
        if k.startswith("test_"):
            fn(); print("ok", k)
