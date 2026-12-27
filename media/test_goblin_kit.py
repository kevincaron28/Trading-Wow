"""The goblin graphics kit (goblin_kit.py, ROADMAP V3): its switch, its shared move and where its pieces land.
Run: python3 test_goblin_kit.py (from media/)."""
import os, sys, pathlib, unittest
HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "studio3d")]
from PIL import Image
import broadcast_v2 as v2, goblin_kit as kit

SCENE = {"title": "Masterwork Target Dummy", "label": "TOP GAINER", "metric": "+93%", "tone": "up", "note": "Estimated sales/day: 41",
         "before": 124300, "after": 239900, "before_label": "12g 43s", "after_label": "23g 99s", "spark": [124300, 150000, 172000, 239900]}


class Kit(unittest.TestCase):
    def setUp(self): os.environ.pop("GOLDCANDLE_GRAPHICS_KIT", None)
    def tearDown(self): os.environ.pop("GOLDCANDLE_GRAPHICS_KIT", None)

    def test_on_by_default_and_off_brings_back_the_old_look(self):
        os.environ.pop("GOLDCANDLE_GRAPHICS_KIT", None); self.assertTrue(kit.on()); self.assertIsNotNone(v2.kit())
        for off in ("off", "OFF", "0", "false"):
            os.environ["GOLDCANDLE_GRAPHICS_KIT"] = off; self.assertFalse(kit.on()); self.assertIsNone(v2.kit())

    def test_on_and_off_draw_the_same_sizes_differently(self):
        os.environ["GOLDCANDLE_GRAPHICS_KIT"] = "off"
        old_t = v2.ticker_strip([("A +1%", "up")], 1.0); old_c = v2.card_static(dict(kind="daily"), SCENE)[0]
        os.environ["GOLDCANDLE_GRAPHICS_KIT"] = "on"
        new_t = v2.ticker_strip([("A +1%", "up")], 1.0); new_c = v2.card_static(dict(kind="daily"), SCENE)[0]
        self.assertEqual((old_t.size, old_t.mode), (new_t.size, new_t.mode)); self.assertEqual(old_c.size, new_c.size)
        self.assertNotEqual(old_t.tobytes(), new_t.tobytes()); self.assertNotEqual(old_c.tobytes(), new_c.tobytes())

    def test_the_move_overshoots_a_little_and_settles_on_its_mark(self):
        for dist in (90, 420, 1080):
            xs = [kit.slide(i / 100, dist)[0] for i in range(0, 50)]
            self.assertEqual(xs[0], -dist); self.assertEqual(kit.slide(kit.MOVE_S, dist), (0, 1.0))
            self.assertTrue(0 < max(xs) <= 18, (dist, max(xs)))                      # a small push past the mark
            self.assertTrue(all(a <= b + 1 for a, b in zip(xs, xs[1:xs.index(max(xs)) + 1])))   # no stutter on the way in
        self.assertEqual(kit.slide_out(kit.OUT_S, 300), (0, 1.0)); self.assertLessEqual(kit.slide_out(0.0, 300)[1], 0.0)

    def test_display_font_falls_back_to_inter(self):
        self.assertTrue(kit.FONT_FILE.exists(), "Cinzel is committed with its OFL.txt")
        self.assertTrue((kit.FONT_FILE.parent / "OFL.txt").exists())
        saved = kit.FONT_FILE; kit._display.clear(); kit.FONT_FILE = saved.with_name("missing.ttf")
        try: self.assertEqual(kit.display(40).path, v2.font(40, "Black").path)
        finally: kit.FONT_FILE = saved; kit._display.clear()

    def test_card_frame_keeps_the_card_inside_its_box(self):
        for size in (None, (520, 700)):
            card, geo = v2.card_static(dict(kind="daily"), SCENE, size)
            w, h = card.size; a = card.getchannel("A")
            self.assertEqual(a.getpixel((w // 2, h // 2)), 248)                       # a solid face behind the figures
            self.assertEqual(a.getpixel((0, 0)), 0)                                    # chamfered corners
            v2.draw_card_dynamic(card, geo, SCENE, 1.0, False)                         # the animation still draws on it

    def test_top_strip_ticker_and_bug_stay_in_their_places(self):
        import show3d as s3
        show = {"house": "US • PVP HORDE", "host": "daily", "key": "2026-12-21", "snapshot": 1798203600}
        h = s3.header(show); self.assertEqual(h.size, (s3.W, 420))
        box = h.getbbox(); self.assertGreaterEqual(box[1], s3.STRIP[0]); self.assertLessEqual(box[3], s3.STRIP[1] + 8)
        bug = s3.on_air_bug(0.3, "8:00 AM ET"); self.assertEqual(bug.size, (330, 110))
        self.assertLessEqual(bug.getbbox()[3], s3.STRIP[1] - 246 - 3)               # clear of the gold rule (Dec 27): ON AIR and the AI label stay on the strip
        self.assertEqual(v2.ticker_strip([], 0).size, (v2.W, v2.TICKER[3] - v2.TICKER[1]))
        self.assertIsNotNone(s3.date_tag(show, 1.0)); self.assertIsNone(s3.date_tag(show, s3.DATE_TAG_S))

    def test_strap_settles_inside_the_safe_area_and_below_1070(self):
        import show3d as s3
        b = {"scene": SCENE, "kind": "daily", "speaker": "grix", "role": "story", "strap": None}
        for t, first in ((0.0, True), (2.0, True), (2.0, False), (6.0, False)):
            st = s3.strap(b, t, first); self.assertEqual(st.size, (s3.W, 330))
            box = st.getbbox()
            if t == 0.0: self.assertTrue(box is None or box[2] <= v2.SAFE_L, box); continue   # still off screen
            self.assertGreaterEqual(box[0], v2.SAFE_L); self.assertLessEqual(box[2], v2.SAFE_R + 1); self.assertLessEqual(box[3], 253)


    def test_the_folded_strap_always_names_the_item(self):
        # Kevin, Dec 26: "a missing label nesr the start"; that evening's alert lost it again, its name was too long to fit.
        from PIL import ImageDraw
        d = ImageDraw.Draw(Image.new("RGBA", (4, 4))); room = 484   # beside BREAKING and "+72%"
        for item, lines in (("Mageweave Cloth", 1), ("Elixir of Wicked Regeneration", 1), ("Pattern: Gauntlets of the Whispering Moonstalker", 2)):
            got, f = kit.slim_name(d, item + ", vs its 7-day average", item, room)
            self.assertEqual((" ".join(got).split(",")[0], len(got)), (item, lines))
            self.assertTrue(all(d.textlength(x, font=f) <= room for x in got)); self.assertGreaterEqual(f.size, 20)
        import show3d as s3
        sc = dict(SCENE, metric="+72%", title="Elixir of Wicked Regeneration", strap_title="Elixir of Wicked Regeneration, vs its 7-day average")
        b = {"scene": sc, "kind": "alert", "speaker": "grix", "role": "hook", "strap": "BREAKING"}
        named = s3.strap(b, 6.0, False); bare = s3.strap(dict(b, scene=dict(sc, title="", strap_title="")), 6.0, False)
        self.assertNotEqual(named.tobytes(), bare.tobytes())

    def test_shutter_hides_only_the_cut(self):
        # Audit P4: the brass shutter shuts on the cut frame and leaves the picture alone outside its 0.2 s.
        base = Image.new("RGB", (1080, 1920), (10, 200, 30))
        def changed(t):
            im = base.copy(); kit.shutter(im, t); return sum(1 for p in im.resize((54, 96)).getdata() if p != (10, 200, 30)) / (54 * 96)
        self.assertEqual(changed(-0.2), 0); self.assertEqual(changed(0.11), 0)
        self.assertGreater(changed(0.0), 0.95)                          # shut on the cut
        self.assertLess(changed(-0.067), 0.6); self.assertLess(changed(0.067), 0.6)   # mostly open two frames either side

if __name__ == "__main__":
    unittest.main(verbosity=2)
