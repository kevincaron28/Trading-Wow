"""The "Next" line (studio3d/next_tease.py, ROADMAP P30h): it names only the show's own next story, never a figure, never on the
hook, the last story or the sign-off, and stays in its own place on screen. Run with python3 (no Blender, no voice model)."""
import os, pathlib, sys, tempfile, unittest
from unittest import mock

import numpy as np
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "media"))
import broadcast_v2 as v2, show3d as S3, show_script as S, show_fr as SF, next_tease as NT  # noqa: E402
import test_show_card as TC, test_show_fr as TF  # noqa: E402



def timed(show, seconds=S.seconds):
    t = 0.0
    for b in show["beats"]: b["start"] = t; b["length"] = seconds(b["voice"]); t += b["length"]
    return show["beats"]


def scene(label, title, kind="daily", start=0.0, role="story"):
    return dict(role=role, kind=kind, start=start, scene=dict(label=label, title=title))


class Says(unittest.TestCase):
    def setUp(self):
        for p in (mock.patch.dict(os.environ, {"GOLDCANDLE_LENGTH": "short"}),): p.start(); self.addCleanup(p.stop)
        os.environ.pop("GOLDCANDLE_NEXT", None)

    def test_every_show_names_only_its_own_next_story(self):
        seen = 0
        for mode in ("short", "long"):
            for kind in TC.KINDS:
                beats = timed(S.build({kind: TC.episode(kind)}, mode=mode)); tell = [b for b in beats if b["role"] == "story" and b["scene"]]
                for a, z, says in NT.spans(beats):
                    seen += 1; nxt = next(b for b in tell if b["start"] == round(z, 3) or abs(b["start"] - z) < .002)
                    self.assertEqual(says, NT.what(nxt["scene"], nxt["kind"])); self.assertGreaterEqual(z - a, NT.LEAST)
                    self.assertGreater(a, tell[0]["start"]); self.assertLessEqual(z, tell[-1]["start"] + .001)   # not on the hook, nor the last story
                    for t in says: self.assertNotRegex(t, r"\d", t)
        self.assertGreater(seen, 12)

    def test_words(self):
        self.assertEqual(NT.what(dict(label="TOP FALLER", title="Black Lotus"))[0], "Top faller: Black Lotus")
        self.assertEqual(NT.what(dict(label="MARKET INDEX", title="GoldCandle 100")), ("The whole market",))
        self.assertEqual(NT.what(dict(label="CHEAPER ON HORDE", title="Fel Crystal"))[0], "Cheaper on Horde: Fel Crystal")
        self.assertEqual(NT.what(dict(label="TOP FALLER", title="Powder Keg 9")), ("Top faller",))     # a figure in the name: the kind of card alone
        self.assertEqual(NT.what(dict(label="ITEMS", title="Mana Potion has a 2 minute cooldown"), "news"), ("Items",))   # the change stays for its card
        self.assertEqual(NT.what(dict(label="CHANGE", title="Mages hit harder"), "news"), ())
        self.assertEqual(NT.what(dict(label="NEW CARD", title="Rugged Hide"))[0], "New card: Rugged Hide")  # a card added later

    def test_same_story_or_heading_twice_says_nothing(self):
        self.assertEqual(NT.spans([scene("TOP GAINER", "A"), scene("TOP GAINER", "A", start=6)]), [])
        self.assertEqual(NT.spans([scene("ITEMS", "A", "news"), scene("ITEMS", "B", "news", 6)]), [])
        self.assertEqual(NT.spans([scene("TOP GAINER", "A"), scene("TOP FALLER", "B", start=2.5)]), [])   # no time to read it

    def test_french(self):
        ep = TF.episode(); beats = timed(SF.build({"weekly": ep}), SF.seconds); said = [s[0] for _, _, s in NT.spans(beats, "fr")]
        self.assertEqual(said[:3], ["Plus forte baisse : Sel de Fonderoc raffiné", "Le marché au complet", "Le calendrier du jeu"])   # P30j: the faller comes first
        self.assertEqual(NT.what(dict(label="PLUS FORTE BAISSE", key_label="TOP FALLER", title="Lotus noir"), "weekly", "fr")[0], "Plus forte baisse : Lotus noir")

    def test_off_and_trouble(self):
        two = [scene("TOP GAINER", "A"), scene("TOP FALLER", "B", start=6)]
        self.assertEqual(len(NT.spans(two)), 1)
        with mock.patch.dict(os.environ, {"GOLDCANDLE_NEXT": "off"}): self.assertEqual(NT.spans(two), [])
        self.assertEqual(NT.spans([dict(role="story", scene=5), dict(role="story", scene=6)]), [])
        teases = [(0.0, 9.0, None)]; im = Image.new("RGB", (v2.W, v2.H)); NT.draw(im, teases, 2.0); self.assertEqual(teases, [])


class Place(unittest.TestCase):
    def test_it_keeps_to_its_row(self):
        """Under the ticker, over the apps' text, left of their buttons: the longest names too, kit on and off."""
        long = max((t for d in NT.WHAT.values() for t in d.values()), key=len).format(t="Elixir of Wicked Regeneration and Brute Force")
        for kit in ("on", "off"):
            with mock.patch.dict(os.environ, {"GOLDCANDLE_GRAPHICS_KIT": kit}):
                for says, lang in (((long, "Elixir of Wicked Regeneration"), "en"), (("Meilleur artisanat : Espauliers de gardien du bosquet",), "fr")):
                    NT.tag.cache_clear(); im = Image.new("RGB", (v2.W, v2.H)); NT.draw(im, [(0.0, 9.0, says)], 3.0, lang)
                    x0, y0, x1, y1 = im.getbbox()
                    self.assertGreaterEqual(x0, v2.SAFE_L); self.assertLessEqual(x1, v2.SAFE_R); self.assertGreater(y0, v2.TICKER[3]); self.assertLessEqual(y1, 1450)
        NT.tag.cache_clear()

    @unittest.skipUnless(TC.HAS_FFMPEG, "ffmpeg")
    def test_in_the_real_show(self):
        """One moment of a composed daily: on against off differ in the tag's own row only, and the sign-off shows none."""
        with tempfile.TemporaryDirectory() as t, mock.patch.object(S3.e3, "loud_filter", lambda p: "anull"):
            t = pathlib.Path(t); meta = TC.plan("daily", t); st = t / "stills"; st.mkdir()
            for a in meta["anchors"]: Image.new("RGB", (270, 480), (60, 80, 60)).save(st / f"{a}.png")
            a, z, _ = NT.spans(meta["timeline"])[0]
            def at(now, value):
                out = t / f"{value}{now:.2f}.mp4"
                with mock.patch.dict(os.environ, {"GOLDCANDLE_NEXT": value}): S3.compose(t / "show", out, stills=st, start=now, end=now + .07)
                return TC.frame_at(out, 0)
            now = (a + z) / 2; d = np.abs(at(now, "on") - at(now, "off")).max(axis=2) > 40; ys, xs = np.nonzero(d)
            self.assertGreater(len(ys), 500); self.assertGreaterEqual(ys.min(), NT.TOP - 4); self.assertLessEqual(ys.max(), NT.TOP + NT.HIGH + 4); self.assertLessEqual(xs.max(), v2.SAFE_R + 4)
            end = meta["timeline"][-1]["start"] + 1; self.assertLess(np.abs(at(end, "on") - at(end, "off")).max(), 3)


if __name__ == "__main__":
    unittest.main()
