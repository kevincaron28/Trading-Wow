import json, os, pathlib, tempfile, unittest
from unittest import mock
import thumbnail as T, set_thumbnail as ST
from test_publish import SECRETS


def ep(kind, label, title, metric, tone="gold", second=None, key="2026-12-19"):
    s = [dict(label=label, title=title, metric=metric, tone=tone)]
    if second: s.append(dict(label="ITEMS", title=second, metric="4g", tone="gold"))
    return dict(kind=kind, key=key, scenes=s)


CASES = {
    "Gold News | Death Lotus plunges 41% in a day | WoW Forever, Dec 19": ep("daily", "TOP FALLER", "Death Lotus", "−41%", "down"),
    "Week in Gold | Death Lotus rises 12% this week | WoW Forever, Dec 19": ep("weekly", "TOP GAINER", "Death Lotus", "+12%", "up"),
    "Gold News | Icecap more than doubles in a day | WoW Forever, Dec 19": ep("daily", "TOP GAINER", "Icecap", "+140%", "up"),
    "Price Alert | Icecap is 35% below its 7-day average | WoW Forever, Dec 19": ep("alert", "PRICE WATCH", "Icecap", "−35%", "down"),
    "Raid Prep | Raid night gets cheaper: flasks and potions down 11% | WoW Forever, Dec 19": ep("raid", "RAID PREP INDEX", "Flasks, elixirs and potions", "−11%", "down"),
    "Raid Prep | Raid night gets pricier: flasks and potions up 5% | WoW Forever, Dec 19": ep("raid", "RAID PREP INDEX", "Flasks, elixirs and potions", "+5.0%", "up"),
    # Dec 29's show: the title said "gets pricier" and Grix's call "Little change" (ROADMAP P30-4)
    "Raid Prep | Raid night prices hold steady: flasks and potions up 4% | WoW Forever, Dec 19": ep("raid", "RAID PREP INDEX", "Flasks, elixirs and potions", "+3.9%", "up"),
    "Raid Prep | Raid night prices hold steady: flasks and potions down 2% | WoW Forever, Dec 19": ep("raid", "RAID PREP INDEX", "Flasks, elixirs and potions", "−2.1%", "down"),
    "Raid Prep | Raid night shopping list: today's flask and potion prices | WoW Forever, Dec 19": ep("raid", "RAID CONSUMABLES", "Sold in the last 24 hours", "221K", "up"),
    "Faction Gap | Dark Iron Bar costs 26% less on Alliance | WoW Forever, Dec 19": ep("gap", "CHEAPER ON ALLIANCE", "Dark Iron Bar", "26% LESS"),
    "Blizzard News | A Letter From the WoW Forever Team | Dec 19": ep("news", "BLUE POST", "A Letter From the WoW Forever Team", "NEW"),
    "Blizzard News | Blizzard posts 3 WoW Forever changes: Herbs now drop more | Dec 19": ep("news", "HOTFIXES", "Hotfixes - December 19, 2026", "3", second="Herbs now drop more"),
    "Blizzard News | Blizzard posts new WoW Forever hotfixes | Dec 19": ep("news", "HOTFIXES", "Hotfixes - December 19, 2026", "NEW"),
}


class Titles(unittest.TestCase):
    def test_titles(self):
        for want, e in CASES.items(): self.assertEqual(T.title(e), want)

    def test_title_day_is_the_day_on_screen(self):
        e = dict(ep("gap", "CHEAPER ON ALLIANCE", "Pristine Scale", "20% LESS", "gold"), key="2026-12-20", snapshot=1797721200)   # 6 PM ET on Dec 19
        self.assertIn("Dec 19", T.title(e)); self.assertIn("Dec 18", T.title(dict(e, snapshot=1797643585.028)))                  # 8:26 PM ET on Dec 18

    def test_never_too_long(self):
        for kind in T.SHOW:
            t = T.title(ep(kind, "TOP GAINER", "The Very Long Name of Something " * 5, "+41%", "up"))
            self.assertLessEqual(len(t), 100); self.assertIn("WoW Forever", t)

    def test_words_are_as_strong_as_the_number(self):
        self.assertEqual([T.verb(p) for p in (3, 30, 100, 101, -29, -30)], ["rises", "jumps", "jumps", "more than doubles", "drops", "plunges"])

    def test_every_look_has_its_picture(self):
        for e in CASES.values(): self.assertTrue((T.ART / f"{T.hook(e)['art']}.jpg").exists(), T.hook(e)["art"])

    def test_draws_full_size(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            for i, e in enumerate(CASES.values()):
                f = T.draw(T.hook(e), pathlib.Path(d) / f"{i}.jpg")
                with Image.open(f) as im: self.assertEqual(im.size, (1080, 1920))
                self.assertLess(f.stat().st_size, 2_000_000)



class Shows(unittest.TestCase):
    """Kevin, Dec 21: every Short says which show it is, with tags and hashtags tuned for search."""
    def test_title_opens_with_the_show(self):
        import shows
        for e in CASES.values(): self.assertTrue(T.title(e).startswith(shows.name(e["kind"]) + " | "), T.title(e))
        import pathlib, sys; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "studio3d")); import show_verdicts as V
        self.assertEqual(T.RAID_MOVE, V.RAID_MOVE)   # the title and Grix's call change their words at the same move
        long = T.title(ep("raid", "TOP GAINER", "The Very Long Name of Something " * 5, "+41%", "up"))
        self.assertTrue(long.startswith("Raid Prep | ")); self.assertLessEqual(len(long), 100)

    def test_tags_fit_youtube(self):
        import shows
        for kind in shows.SHOWS:
            t = shows.tags(kind, ["Death Lotus", "death lotus", "A <bad>, tag"])
            cost = sum(len(x) + (2 if " " in x else 0) + 1 for x in t)
            self.assertLessEqual(cost, 500); self.assertEqual(t[0], shows.SHOWS[kind]["tags"][0])
            self.assertIn("WoW Forever", t); self.assertIn("Death Lotus", t)
            self.assertEqual(len({x.lower() for x in t}), len(t)); self.assertFalse(any(c in x for x in t for c in "<>,"))

    def test_hashtags(self):
        import shows
        for kind, s in shows.SHOWS.items():
            h = shows.hashtags(kind).split()
            self.assertEqual(h[:2], ["#WoWForever", s["hashtag"]]); self.assertIn("#Shorts", h); self.assertLessEqual(len(h), 10)
            self.assertTrue(all(x.startswith("#") and " " not in x for x in h))

class Setting(unittest.TestCase):
    def go(self, *codes):
        self.sent = []; left = list(codes)
        def send(method, url, headers=None, body=None):
            if "thumbnails" not in url: return 200, {}, b'{"access_token":"T"}'
            self.sent.append((url, body)); return left.pop(0), {}, b'{"error":{"errors":[{"reason":"forbidden"}]}}'
        with mock.patch.dict(os.environ, SECRETS): return ST.set_thumbnail("VID", b"jpg", send, lambda s: None)

    def test_sets_it(self):
        self.assertIsNone(self.go(200)); self.assertTrue(self.sent[0][0].endswith("videoId=VID")); self.assertEqual(self.sent[0][1], b"jpg")

    def test_tries_again_then_gives_up_quietly(self):
        self.assertIsNone(self.go(500, 200)); self.assertIn("500", self.go(500, 500, 500))

    def test_unverified_channel_says_what_to_do(self):
        self.assertIn("youtube.com/verify", self.go(403)); self.assertEqual(len(self.sent), 1)


class TitleCardCover(unittest.TestCase):
    """Kevin, Dec 23: YouTube showed the same Grix portrait on every show; the cover is now the show's own title card."""
    def make(self, folder, card=True):
        from PIL import Image
        (folder / "publication.json").write_text(json.dumps({"thumbnail": T.hook(CASES[next(iter(CASES))])}))
        if card: Image.new("RGB", (1080, 1920), (200, 40, 160)).save(folder / T.COVER, quality=92)

    def run_main(self, folder, env=None):
        with mock.patch.object(T.sys, "argv", ["thumbnail.py", str(folder)]), mock.patch.dict(os.environ, env or {"GOLDCANDLE_YT_THUMB": ""}), \
             mock.patch.object(T, "draw", side_effect=lambda h, out, art=None: (pathlib.Path(out).write_bytes(b"GRIX"), out)[1]) as d:
            T.main(); return d

    def test_the_title_card_becomes_the_youtube_thumbnail(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t); self.make(t); d = self.run_main(t)
            d.assert_not_called()
            im = Image.open(t / "thumbnail.jpg"); self.assertEqual(im.size, (1080, 1920)); self.assertEqual(im.format, "JPEG")
            self.assertLess((t / "thumbnail.jpg").stat().st_size, T.MAX_BYTES)
            r, g, b = im.convert("RGB").getpixel((540, 960)); self.assertGreater(r, 150); self.assertLess(g, 90)

    def test_without_a_title_card_the_grix_portrait_still_comes(self):
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t); self.make(t, card=False); d = self.run_main(t)
            d.assert_called_once(); self.assertEqual((t / "thumbnail.jpg").read_bytes(), b"GRIX")

    def test_the_switch_brings_the_portrait_back(self):
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t); self.make(t); d = self.run_main(t, {"GOLDCANDLE_YT_THUMB": "grix"})
            d.assert_called_once(); self.assertEqual((t / "thumbnail.jpg").read_bytes(), b"GRIX")

    def test_a_huge_card_is_squeezed_under_2_mb(self):
        import numpy as np
        from PIL import Image
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t); src = t / "noisy.png"
            Image.fromarray(np.random.default_rng(1).integers(0, 255, (1920, 1080, 3), dtype=np.uint8)).save(src)
            T.from_title_card(src, t / "thumbnail.jpg"); self.assertLessEqual((t / "thumbnail.jpg").stat().st_size, T.MAX_BYTES)


if __name__ == "__main__":
    unittest.main()
