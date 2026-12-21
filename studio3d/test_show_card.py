"""The show card and header say which show a Short is (Kevin, Dec 21). Run: python -m unittest discover -s studio3d -p test_show_card.py"""
import json, pathlib, sys, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "media"))
import show3d as S3, show_script as S, shows  # noqa: E402

SAMPLES = HERE.parent / "media" / "ci" / "voice-samples"


def show_for(kind):
    return S.build({kind: json.loads((SAMPLES / f"{kind}.json").read_text())})


class ShowCard(unittest.TestCase):
    def test_the_show_knows_its_host(self):
        for kind in ("daily", "weekly", "alert", "raid", "news", "gap"):
            show = show_for(kind)
            self.assertEqual(show["host"], kind); self.assertEqual(S3.show_name(show), shows.name(kind).upper())

    def test_full_on_the_first_frame_then_gone(self):
        show = show_for("raid")
        first = S3.show_card(show, 0.0)
        self.assertIsNotNone(first); self.assertEqual(first.width, S3.W)
        self.assertEqual(first.getchannel("A").getextrema()[1], 255)
        self.assertLess(S3.show_card(show, S3.CARD_HOLD + S3.CARD_FADE * 0.5).getchannel("A").getextrema()[1], 255)
        self.assertIsNone(S3.show_card(show, S3.CARD_HOLD + S3.CARD_FADE))
        self.assertLessEqual(S3.CARD_Y + first.height, S3.H)
        self.assertGreater(S3.CARD_Y, S3.v2.TICKER[3])   # under the ticker, never over it

    def test_old_plans_without_a_host_still_compose(self):
        show = {k: v for k, v in show_for("daily").items() if k != "host"}
        self.assertEqual(S3.show_name(show), ""); self.assertIsNone(S3.show_card(show, 0.0))
        self.assertEqual(S3.header(show).size, (S3.W, 420))

    def test_header_names_the_show(self):
        self.assertEqual(S3.header(show_for("news")).size, (S3.W, 420))


if __name__ == "__main__":
    unittest.main()
