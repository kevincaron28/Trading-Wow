"""The recap share pictures (media/recap_share.py): figures copied and rounded as the page does, names whole, never a half-true row.
Run: python media/test_recap_share.py"""
import json, os, pathlib, sys, tempfile, unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import item_info, recap_share as rs  # noqa: E402

META = {"houses": [{"id": 113, "realm": "pvp", "faction": "horde"}]}
ITEMS = {"1": ["Elixir of Wicked Regeneration", "Élixir de régénération maudite", 1, 0, 2, "11"], "2": ["Death Lotus", "Lotus mortifère", 1, 7, 9, "12"],
         "3": ["A Very Long Name for an Engraved Ceremonial Breastplate of Storms", "", 1, 4, 4, None]}
END = 1797951600   # Dec 22 2026, 15:00 UTC


def recap(**kw):
    r = {"house": 113, "kind": "weekly", "key": "2026-12-22", "start": END - 7 * 86400, "end": END,
         "indexes": [["gl100", 37.98, 30.3, -20.221169036334903]],
         "risers": [[1, 13800, 26998, 95.63768115942028, 264]], "fallers": [[2, 86757, 36548, -57.873139919545395, 1365]]}
    r.update(kw); return r


class Words(unittest.TestCase):
    def test_figures_as_the_page_prints_them(self):
        # kcaron site/recaps.mjs pct() and money()
        self.assertEqual([rs.pct(x, "en") for x in (95.6, 9.96, -4.25, -57.9, 10)], ["+96%", "+10.0%", "−4.3%", "−58%", "+10%"])
        self.assertEqual(rs.pct(-2.24, "fr"), "−2,2\u00a0%")
        self.assertEqual([rs.money(c, "en") for c in (13800, 26998, 12_345_678, 1_004_999, 21250, 4550, 7)],
                         ["1.38g", "2.7g", "1,235g", "100g", "2.13g", "45.5s", "7c"])
        self.assertEqual([rs.money(c, "fr") for c in (13800, 12_345_678)], ["1,38g", "1\u00a0235g"])

    def test_dates(self):
        self.assertEqual(rs.when(recap(), "en"), "Week to December 22, 2026")
        self.assertEqual(rs.when(recap(), "fr"), "Semaine au 22 décembre 2026")
        self.assertEqual(rs.when(recap(kind="daily"), "en"), "December 22, 2026")
        self.assertEqual(rs.when(recap(kind="monthly", key="2026-11"), "fr"), "Novembre 2026")
        self.assertEqual(rs.day_text(1798804800, "fr"), "1er janvier 2027")


class Facts(unittest.TestCase):
    def test_date_house_index_and_both_movers(self):
        f = rs.facts(recap(), ITEMS, META, 113, "fr")
        self.assertEqual(f["house"], "JcJ Horde, US")
        self.assertEqual(f["up"]["name"], "Élixir de régénération maudite")
        self.assertEqual((f["down"]["before"], f["down"]["after"]), (86757, 36548))
        self.assertEqual(f["index"]["after"], 30.3)

    def test_a_row_whose_change_does_not_follow_is_left_out(self):
        f = rs.facts(recap(risers=[[1, 13800, 26998, 45.0, 264]]), ITEMS, META, 113, "en")
        self.assertIsNone(f["up"]); self.assertIsNotNone(f["down"])
        for bad in (None, float("nan"), "x", 0):
            self.assertIsNone(rs.mover([[1, bad, 26998, 95.6, 2]], ITEMS, 1, "en"))
        self.assertIsNone(rs.mover([[1, 26998, 13800, -48.9, 2]], ITEMS, 1, "en"))   # a fall is never "rose the most"
        self.assertIsNone(rs.mover([[999, 13800, 26998, 95.6, 2]], ITEMS, 1, "en"))  # no name, no row

    def test_nothing_sound_or_an_unknown_house_gives_no_picture(self):
        self.assertIsNone(rs.facts(recap(risers=[], fallers=None), ITEMS, META, 113, "en"))
        self.assertIsNone(rs.facts(recap(), ITEMS, META, 999, "en"))
        self.assertIsNone(rs.facts(recap(), ITEMS, {"houses": [{"id": 113, "realm": "new", "faction": "horde"}]}, 113, "en"))


class Picture(unittest.TestCase):
    def setUp(self):
        from PIL import Image
        icon = Image.new("RGBA", (96, 96), (90, 60, 120, 255))
        p = mock.patch.object(item_info, "icon", return_value=icon); p.start(); self.addCleanup(p.stop)

    def test_size_weight_and_names_in_both_languages(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as t:
            sent = []
            files = rs.make(recap(), ITEMS, META, 113, t, r2=True, put=lambda p, k: sent.append(k))
            self.assertEqual(sent, ["recap/113/share/weekly-2026-12-22-en.jpg", "recap/113/share/weekly-2026-12-22-fr.jpg"])
            for f in files:
                with Image.open(f) as im: self.assertEqual(im.size, (1200, 630))
                self.assertLessEqual(f.stat().st_size, rs.MAX_BYTES)

    def test_every_text_stays_on_its_plate_and_whole(self):
        from PIL import ImageDraw
        seen, real = [], ImageDraw.ImageDraw.text
        def text(d, xy, t, *a, **k):
            seen.append((t, d.textbbox(xy, t, font=k.get("font"), anchor=k.get("anchor")))); return real(d, xy, t, *a, **k)
        long = recap(risers=[[3, 10000, 1210000, 12000.0, 20]])
        with tempfile.TemporaryDirectory() as t, mock.patch.object(ImageDraw.ImageDraw, "text", text):
            rs.draw(rs.facts(long, ITEMS, META, 113, "en"), pathlib.Path(t) / "x.jpg")
        words = " ".join(t for t, _ in seen)
        self.assertIn(ITEMS["3"][0], words); self.assertNotIn("…", words)
        boxes = [b for _, b in seen]
        for t, b in seen: self.assertTrue(b[0] >= 30 and b[2] <= 830 and b[1] >= 0 and b[3] <= 630, (t, b))
        for i, a in enumerate(boxes):
            for b in boxes[i + 1:]:
                self.assertFalse(min(a[2], b[2]) - max(a[0], b[0]) > 1 and min(a[3], b[3]) - max(a[1], b[1]) > 1, (seen[i], b))


class Run(unittest.TestCase):
    def data(self, t):
        root = pathlib.Path(t) / "d"; (root / "recap/113").mkdir(parents=True)
        for rel, doc in (("items.json", ITEMS), ("meta.json", META), ("recap/113/weekly-2026-12-22.json", recap())):
            (root / rel).write_text(json.dumps(doc), encoding="utf-8")
        return root

    def test_off_switch_draws_nothing(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ, {"GOLDCANDLE_RECAP_SHARE": "off"}):
            self.assertEqual(rs.main([str(self.data(t)), "--kind", "weekly", "--key", "2026-12-22", "--out", f"{t}/o"]), 0)
            self.assertFalse(pathlib.Path(t, "o").exists())
        self.assertTrue(rs.on({"GOLDCANDLE_RECAP_SHARE": ""}))   # an unset repository variable arrives empty

    def test_without_r2_it_draws_and_uploads_nothing(self):
        env = {k: "" for k in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET", "GOLDCANDLE_RECAP_SHARE")}
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ, env), mock.patch.object(item_info, "icon", return_value=None), \
                mock.patch.object(rs, "upload", side_effect=AssertionError("uploaded")), mock.patch.object(rs, "_fetch", side_effect=AssertionError("fetched")):
            rs.main([str(self.data(t)), "--kind", "weekly", "--key", "2026-12-22", "--out", f"{t}/o", "--r2", "--missing"])
            self.assertEqual(sorted(p.name for p in pathlib.Path(t, "o").iterdir()), ["weekly-2026-12-22-en.jpg", "weekly-2026-12-22-fr.jpg"])

    def test_missing_lists_only_recaps_with_a_page_and_no_picture(self):
        doc = {"daily": [["2026-12-22"]], "weekly": [["2026-12-22"], ["2026-12-14"]], "monthly": [["2026-11"], ["../x"]]}
        have = {"recap/113/share/weekly-2026-12-22-en.jpg", "recap/113/share/weekly-2026-12-22-fr.jpg", "recap/113/share/weekly-2026-12-14-en.jpg"}
        self.assertEqual(rs.missing(113, lambda rel: doc, lambda rel: rel in have), [("weekly", "2026-12-14"), ("monthly", "2026-11")])


if __name__ == "__main__": unittest.main()
