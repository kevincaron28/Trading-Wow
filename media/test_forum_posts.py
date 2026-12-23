"""Kevin, Dec 23: "make sure this works for every alert and wont break in the future". Real Blizzard forum posts of each
kind (saved Dec 23 in media/fixtures) are read the way the news Shorts read them (news.entries). A change Blizzard lists
is found with its section; posts with no list (a letter, PTR notes) find none, so the Short quotes Blizzard instead.
Run: python -m unittest discover -s media -p 'test_forum_posts.py' -v"""
import json, pathlib, sys, unittest
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import news

FIX = HERE / "fixtures"


def post(pid): return json.loads((FIX / f"forum-post-{pid}.json").read_text())


class ForumPostTests(unittest.TestCase):
    def test_dec18_hotfixes(self):
        changes, total = news.entries([post("31387334")], {}, limit=6)
        self.assertEqual(total, 13)
        self.assertEqual(len(changes), 6)
        self.assertIn(("Warrior", "Fixed a bug where Iron Will was failing to grant reduction to fears and stuns."), [c[:2] for c in changes])

    def test_dec17_hotfixes(self):
        changes, total = news.entries([post("31374554")], {}, limit=6)
        self.assertEqual(total, 26)
        self.assertIn("Venomhide Ravasaur now has a cast time of 3 seconds, matching other mounts.", [c[1] for c in changes])

    def test_mage_tuning_says_every_figure(self):
        changes, total = news.entries([post("31414124")], {}, limit=6)
        self.assertEqual(total, 7)
        head, steps = changes[0][:2]
        self.assertEqual(head, "Mage")
        self.assertEqual([s[3] for s in steps], ["11", "9", "13", "12", "13", "14", "19"])

    def test_posts_with_no_list(self):
        for pid in ("31357638", "31387426"):   # PTR development notes; a letter from the team
            self.assertEqual(news.entries([post(pid)], {}, limit=6)[1], 0)


if __name__ == "__main__":
    unittest.main()
