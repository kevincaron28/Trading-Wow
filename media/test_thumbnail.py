import json, os, pathlib, tempfile, unittest
from unittest import mock
import thumbnail as T, set_thumbnail as ST
from test_publish import SECRETS


def ep(kind, label, title, metric, tone="gold", second=None, key="2026-12-19"):
    s = [dict(label=label, title=title, metric=metric, tone=tone)]
    if second: s.append(dict(label="ITEMS", title=second, metric="4g", tone="gold"))
    return dict(kind=kind, key=key, scenes=s)


CASES = {
    "Death Lotus plunges 41% in a day | WoW Forever Gold News, Dec 19": ep("daily", "TOP FALLER", "Death Lotus", "−41%", "down"),
    "Death Lotus rises 12% this week | WoW Forever Week in Gold, Dec 19": ep("weekly", "TOP GAINER", "Death Lotus", "+12%", "up"),
    "Icecap more than doubles in a day | WoW Forever Gold News, Dec 19": ep("daily", "TOP GAINER", "Icecap", "+140%", "up"),
    "Icecap is 35% below its 7-day average | WoW Forever Price Alert, Dec 19": ep("alert", "PRICE WATCH", "Icecap", "−35%", "down"),
    "Raid night gets cheaper: flasks and potions down 11% | WoW Forever Raid Prep, Dec 19": ep("raid", "RAID PREP INDEX", "Flasks, elixirs and potions", "−11%", "down"),
    "Raid night shopping list: today's flask and potion prices | WoW Forever Raid Prep, Dec 19": ep("raid", "RAID CONSUMABLES", "Sold in the last 24 hours", "221K", "up"),
    "Dark Iron Bar costs 26% less on Alliance | WoW Forever Faction Gap, Dec 19": ep("gap", "CHEAPER ON ALLIANCE", "Dark Iron Bar", "26% LESS"),
    "A Letter From the WoW Forever Team | Blizzard News, Dec 19": ep("news", "BLUE POST", "A Letter From the WoW Forever Team", "NEW"),
    "Blizzard posts 3 WoW Forever changes: Herbs now drop more | Blizzard News, Dec 19": ep("news", "HOTFIXES", "Hotfixes - December 19, 2026", "3", second="Herbs now drop more"),
    "Blizzard posts new WoW Forever hotfixes | Blizzard News, Dec 19": ep("news", "HOTFIXES", "Hotfixes - December 19, 2026", "NEW"),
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


if __name__ == "__main__":
    unittest.main()
