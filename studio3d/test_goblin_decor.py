"""Goblin trading-house dressing (studio3d/goblin_decor.py). Run: python3 studio3d/test_goblin_decor.py

The module needs Blender; these checks read its source: it is wired into wow_look, it can be switched off, and the only
words it puts on the set (the pinned notices) carry no numbers (data rule) and no game names, factions or insignia."""
import ast, pathlib, re

HERE = pathlib.Path(__file__).resolve().parent
SRC = (HERE / "goblin_decor.py").read_text()
TREE = ast.parse(SRC)
FORBIDDEN = ("warcraft", "blizzard", "horde", "alliance", "steamwheedle", "booty bay", "gadgetzan", "undermine", "azeroth",
             "kezan", "time is money")


def notice_words():
    out = []
    for n in ast.walk(TREE):
        if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "notice":
            for t in ast.literal_eval(ast.unparse(n.args[3])):
                out.append(t[3])
    return out


def test_wired_into_wow_look():
    wl = (HERE / "wow_look.py").read_text()
    assert "goblin_decor.apply()" in wl
    assert wl.index("desk_life.apply()") < wl.index("goblin_decor.apply()"), "decor runs after the desk life props"


def test_switch_off():
    assert 'GOLDCANDLE_GOBLIN_DECOR' in SRC and '== "0"' in SRC


def test_notices_have_no_numbers_or_game_names():
    words = notice_words()
    assert len(words) >= 8, words
    for w in words:
        assert not re.search(r"\d", w), f"no figures on set dressing: {w!r}"
        assert not any(f in w.lower() for f in FORBIDDEN), w
    for s in re.findall(r'"([^"\n]*)"', SRC):   # nor in any object or material name
        assert not any(f in s.lower() for f in FORBIDDEN), s


def test_no_new_lights():
    assert "light_add" not in SRC, "the room's lanterns light the props; no extra Cycles lights"


if __name__ == "__main__":
    for k, fn in list(globals().items()):
        if k.startswith("test_"):
            fn(); print("ok", k)
