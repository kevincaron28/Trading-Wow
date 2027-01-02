"""The desk under a card (studio3d/card_desk.py, ROADMAP P28): every kind of show has one, it stays under the card, the captions,
the ticker and the Next tag, dim enough for the apps' own text, and never stops a show. Run with python3 (no Blender)."""
import os, pathlib, sys, unittest
from unittest import mock

import numpy as np
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "media"))
import broadcast_v2 as v2, card_desk as DESK, next_tease as NT, show3d as S3  # noqa: E402

KINDS = ("daily", "weekly", "raid", "alert", "news", "gap", None)


def frame(): return Image.new("RGB", (v2.W, v2.H), (18, 12, 8))


class Desk(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ); p.start(); self.addCleanup(p.stop); os.environ.pop("GOLDCANDLE_CARD_DESK", None)

    def test_every_show_has_its_picture_in_the_repository(self):
        for name in set(DESK.PICTURE.values()): self.assertTrue((DESK.ART / f"{name}.jpg").is_file(), name)

    def test_it_only_touches_the_empty_part_of_the_frame(self):
        self.assertGreater(DESK.TOP, max(v2.CARD[3], v2.TICKER[3], NT.TOP + NT.HIGH))
        for kind in KINDS:
            im = frame(); DESK.draw(im, kind, 3.0); a = np.asarray(im)
            self.assertTrue((a[:DESK.TOP] == (18, 12, 8)).all(), kind)
            self.assertGreater(a[DESK.TOP + DESK.FADE:].mean(), 30, kind)          # and it is no longer empty
            self.assertLess(np.abs(a[DESK.TOP + 2].astype(int) - (18, 12, 8)).max(), 3, kind)   # no hard edge

    def test_white_app_text_still_reads_on_it(self):
        for kind in KINDS:
            for now in np.arange(0, 12, .5):
                im = frame(); DESK.draw(im, kind, float(now)); self.assertLessEqual(np.asarray(im).max(), DESK.BRIGHTEST + 1)
        srgb = DESK.BRIGHTEST / 255; lum = ((srgb + .055) / 1.055) ** 2.4
        self.assertGreater(1.05 / (lum + .05), 4.5)   # white on the lightest paper (WCAG's ratio)

    def test_the_candlelight_moves_slowly(self):
        at = []
        for f in range(90):
            im = frame(); DESK.draw(im, "daily", f / 30); at.append(np.asarray(im, np.float32)[DESK.TOP + DESK.FADE:].mean())
        self.assertGreater(max(at) - min(at), .5); self.assertLess(np.abs(np.diff(at)).max(), 1)

    def test_off_switch_and_trouble_leave_the_frame_alone(self):
        im = frame()
        with mock.patch.dict(os.environ, {"GOLDCANDLE_CARD_DESK": "off"}): DESK.draw(im, "daily", 1.0)
        with mock.patch.object(DESK, "_desk", side_effect=OSError("no art")): DESK.draw(im, "daily", 1.0)
        self.assertTrue((np.asarray(im) == (18, 12, 8)).all())

    def test_the_show_draws_it_on_cards_only(self):
        src = (HERE / "show3d.py").read_text()
        self.assertIn('if where in ("side", "chart"): DESK.draw(im, show.get("host"), now)', src)
        self.assertLess(src.index("DESK.draw("), src.index("NT.draw("))   # under the Next tag
        self.assertIs(S3.DESK, DESK)


if __name__ == "__main__": unittest.main()
