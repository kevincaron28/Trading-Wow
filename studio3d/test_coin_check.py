"""Grix's coin never plays without his hand (coin_check.py). No Blender needed:
python -m unittest discover -s studio3d -p "test_coin_check.py" """
import contextlib, datetime as dt, io, json, pathlib, sys, tempfile, types, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import coin_check as C, show_emotes as E, show_habits as H
from test_habits import beat


def motion():
    """grix_motion with Blender stubbed out: only its plan is used."""
    stubs = [n for n in ("bpy", "bpy_extras", "bpy_extras.object_utils", "mathutils") if n not in sys.modules]
    for n in stubs: sys.modules[n] = types.ModuleType(n)
    for k in ("Vector", "Matrix", "Quaternion", "Euler"): setattr(sys.modules["mathutils"], k, getattr(sys.modules["mathutils"], k, object))
    o = sys.modules["bpy_extras.object_utils"]; o.world_to_camera_view = getattr(o, "world_to_camera_view", None)
    try:
        import grix_motion, hand_polish
        return grix_motion, hand_polish.IN, hand_polish.OUT
    finally:
        for n in stubs + ["grix_motion", "hand_polish"]: sys.modules.pop(n, None)


# who is in each kind of show; the sign-off is Grix's in all of them
CASTS = {"daily": ("grix",), "raid": ("grix", "mags"), "alert": ("grix", "zip"), "news": ("grix", "fenwick"), "gap": ("grix", "zip"),
         "weekly": ("grix",), "full": ("grix", "zip", "fenwick", "mags")}


def show(host, key, sign):
    out, t = [], 0.0
    def add(*a, length):
        nonlocal t
        out.append(beat(a[0], a[1], a[2], a[3], t, length, host if host != "full" else "daily", dict(metric="+49%"))); t += length
    add("grix", "And today, up 39 percent: Nexus Crystal.", "single", "hook", length=4.3)
    for g in CASTS[host][1:]:
        add("grix", "%s, you're up." % g.title(), "two", "toss", length=2.0)
        add(g, "Flask of Power is 18 percent cheaper tonight, and Phial of Truth is down 6 percent.", "single", "story", length=5.6)
    add("grix", "About 306 sell a day at this price: sell yours now. Buyers, wait.", "single", "verdict", length=5.6)
    add("grix", "The market fell 2.1 percent: herbs down about 5, consumables down 4.4.", "chart", "story", length=6.4)
    add("grix", "I'd list mine now. Would you?", "quad", "sign", length=sign)
    return dict(timeline=out, total=t, anchors=list(CASTS[host]), seed=5, show=dict(key=key, host="daily" if host == "full" else host))


def his_lines(meta):
    """Grix's own timeline, as show3d.py writes it for perform_grix.py."""
    return [dict(index=k, start=b["start"], length=b["length"], vstart=b["vstart"], tone="gold", words=b["words"] if b["speaker"] == "grix" else [],
                 cut=H.sign_split(b) if b["role"] == "sign" else 0.0,
                 shot="cta" if b["role"] == "sign" else "listen" if b["speaker"] != "grix" else "chart" if b["shot"] == "chart" else "anchor")
            for k, b in enumerate(meta["timeline"])]


class EveryGoodbye(unittest.TestCase):
    """Every kind of show, every length of goodbye, eight days running: the coin and another move never share his hand."""
    @classmethod
    def setUpClass(cls): cls.GM, cls.IN, cls.OUT = motion()

    def plans(self, host, key, sign, tmp):
        meta = show(host, key, sign); d = pathlib.Path(tmp) / "show"; (d / "anchors" / "grix").mkdir(parents=True, exist_ok=True)
        (d / "timeline.json").write_text(json.dumps(meta))
        gm = types.SimpleNamespace(_plan=self.GM._plan)
        with contextlib.redirect_stdout(io.StringIO()): H.perform(gm, d / "anchors" / "grix", {})
        ev = gm._plan(his_lines(meta), meta["total"], None, self.IN, self.OUT, master=meta["timeline"], polished=True)
        c = H.pick(meta)
        return meta, [e for e in ev if e[1] == "flip"], c, E.plan(meta, avoid=[(c["start"], c["end"], c["anchor"])] if c else [])

    def test_the_coin_has_the_hand_to_itself(self):
        flips = other = 0; shortest = 9
        with tempfile.TemporaryDirectory() as tmp:
            for host in CASTS:
                for day in range(8):
                    key = (dt.date(2026, 12, 29) + dt.timedelta(day)).isoformat()
                    for sign in [1.4 + .06 * k for k in range(20)] + [2.62, 2.7, 2.71, 3.17, 3.7, 4.2, 5.0]:
                        meta, flip, c, moves = self.plans(host, key, round(sign, 2), tmp); at = (host, key, round(sign, 2))
                        self.assertEqual(bool(flip), bool(c) and c["anchor"] == "grix", at)   # one rule decides
                        for t, _, hold in flip:
                            up, leaves = t, t + self.IN + hold - .1
                            self.assertLessEqual(t + self.IN + .27 + .62, leaves, at)         # caught before the hand leaves
                            self.assertLessEqual(leaves, meta["total"], at)                    # and before the show ends
                            hit = [m["emote"] for m in moves if m["anchor"] == "grix" and m["start"] < leaves and m["end"] > up and E.SPAN[m["emote"]][2]]
                            self.assertEqual(hit, [], at)
                            flips += 1; shortest = min(shortest, sign - min(.6, .25 * sign))
                        other += not flip
        self.assertGreater(flips, 100); self.assertGreater(other, 100); self.assertLess(shortest, 2.2)   # both kinds were tried

    def test_jan_1_daily(self):
        with tempfile.TemporaryDirectory() as tmp:
            meta, flip, c, moves = self.plans("daily", "2027-01-01", 2.62, tmp)   # 2.02 s alone: the coin hung by his ear
        self.assertIsNone(c); self.assertEqual(flip, [])
        self.assertEqual([m["emote"] for m in moves if meta["timeline"][m["index"]]["role"] == "sign"], ["salute"])


class Apart(unittest.TestCase):
    def flip(self, off=lambda k: (0, 0, 0)):
        s = []
        for k in range(44):
            u = (k - 10) / 18; z = .1 + (4 * 1.5 * u * (1 - u) if 0 <= u <= 1 else 0); x, y, dz = off(k)
            s.append((1080 + k, (.05 + x, y, z + dz), 1.0))
        return s

    def test_a_flip_in_his_hand_passes(self): self.assertEqual(C.apart(self.flip()), [])

    def test_a_hand_that_went_elsewhere_does_not(self):
        self.assertTrue(C.apart(self.flip(lambda k: (.9, 0, 0))))                            # beside him
        self.assertTrue(C.apart(self.flip(lambda k: (0, 0, 1.2) if k > 30 else (0, 0, 0))))   # hanging over a hand back on the desk
        self.assertTrue(C.apart(self.flip(lambda k: (0, 0, -1)))); self.assertEqual(C.apart([]), [])


if __name__ == "__main__":
    unittest.main()
