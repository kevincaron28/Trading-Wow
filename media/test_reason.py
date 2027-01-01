"""The reason in the headline (media/reason.py, ROADMAP P30c): said only when our rows or Blizzard's post show it."""
import datetime as dt, json, os, pathlib, sys, unittest
from unittest.mock import patch
HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "studio3d")]
import news, reason as R, thumbnail, title_frame as TF, show_script as S
H = 500_000


def rows(listed=60, sold=4, now_listed=None, now_sold=None, days=8):
    """Hourly rows [hour, low, price, listed, auctions, sold, high]: a week as usual, then the last day."""
    out = []
    for h in range(H - days * 24 + 1, H + 1):
        day = h > H - 24
        out.append([h, 1, 20000, now_listed if day and now_listed is not None else listed, 5, now_sold if day and now_sold is not None else sold, 1])
    return out


def episode(up=True, kind="daily", change=.5):
    lead = dict(label="TOP GAINER" if up else "TOP FALLER", title="Felblood Soul Bag", metric="+50%" if up else "−50%", tone="up" if up else "down",
                before=20000, after=20000 * (1 + change if up else 1 - change), item=7, note="Estimated sales/day: 96", voice="Felblood Soul Bag jumped 50 percent in 24 hours, to 3 gold.")
    idx = dict(label="MARKET INDEX", title="GoldCandle 100", metric="+1%", tone="up", voice="The GoldCandle one hundred index rose 1 percent in 24 hours.", note="")
    return dict(kind=kind, key="2027-01-06", date="2027-01-06", snapshot=H * 3600, scenes=[lead, idx], ticker=[("X +1%", "up")], house="US • PVP HORDE")


class Reason(unittest.TestCase):
    def test_nothing_stands_out_says_nothing(self):
        self.assertIsNone(R.find(True, rows(), H)); self.assertIsNone(R.find(False, rows(), H))
        self.assertIsNone(R.find(True, rows(now_sold=7), H)); self.assertIsNone(R.find(True, rows(now_listed=40), H))
        ep = episode(); self.assertIsNone(R.attach(ep, lambda i: rows())); self.assertNotIn("why", ep["scenes"][0])
        self.assertEqual(thumbnail.hook(ep)["headline"], "Felblood Soul Bag jumps 50% in a day")
        self.assertEqual(S.hook(ep)[0], "Up 50 percent in a day: Felblood Soul Bag.")

    def test_sales_and_listings(self):
        for x, want in ((7, None), (8, "double"), (11, "double"), (12, "triple"), (16, "quadruple"), (40, "more than quadruple")):
            got = R.find(True, rows(now_sold=x), H); self.assertEqual(got and got["clause"], want and f"as sales {want}", x)
        self.assertEqual(R.find(True, rows(now_listed=30), H)["clause"], "as listings halve")
        self.assertEqual(R.find(True, rows(now_listed=18), H)["clause"], "as listings dry up")
        self.assertEqual(R.find(False, rows(now_listed=130), H)["clause"], "as listings double")
        self.assertIsNone(R.find(False, rows(now_sold=40), H))      # busy sales don't go with a fall
        self.assertIsNone(R.find(False, rows(now_listed=18), H)); self.assertIsNone(R.find(True, rows(now_listed=130), H))

    def test_one_empty_hour_is_not_a_reason(self):
        r = rows(); r[-3][3] = 2; r[-10][3] = 1; self.assertIsNone(R.find(True, r, H))

    def test_too_little_history_or_trade(self):
        self.assertIsNone(R.find(True, rows(now_sold=40, days=4), H)); self.assertIsNone(R.find(True, [], H))
        self.assertIsNone(R.find(True, rows(sold=0, now_sold=0), H)); self.assertIsNone(R.find(True, rows(listed=6, now_listed=2, sold=0), H))

    def test_a_hotfix_only_when_it_names_the_item(self):
        post = dict(cooked="<h2>Items</h2><ul><li>Felblood Soul Bag now has 28 slots.</li></ul>"); other = dict(cooked="<ul><li>Soul Bags stack in the bank.</li></ul>")
        ep = episode(); R.attach(ep, lambda i: rows(now_sold=12), lambda: [other, post])
        self.assertEqual(ep["scenes"][0]["why"]["kind"], "hotfix"); self.assertIn("after a Blizzard hotfix", S.hook(ep)[0])
        ep = episode(); R.attach(ep, lambda i: rows(now_sold=12), lambda: [other]); self.assertEqual(ep["scenes"][0]["why"]["kind"], "sales")
        def down(): raise OSError("forum down")
        ep = episode(); R.attach(ep, lambda i: rows(now_sold=12), down); self.assertEqual(ep["scenes"][0]["why"]["kind"], "sales")
        now = dt.datetime(2026, 12, 23, tzinfo=dt.timezone.utc)
        t = dict(posts=[dict(id=1, topic_id=1, topic_title="WoW Forever Hotfixes", created_at="2026-12-22T20:00:00Z", category_id=0),
                        dict(id=2, topic_id=2, topic_title="WoW Forever Hotfixes", created_at="2026-12-19T20:00:00Z", category_id=0),
                        dict(id=3, topic_id=3, topic_title="WoW Forever realm maintenance", created_at="2026-12-22T21:00:00Z", category_id=0)])
        self.assertEqual(R.recent_posts(now, lambda f: t if f == "t" else {"cooked": f}, "t", news), [{"cooked": "posts/1.json"}])

    def test_headline_hook_strap_cover_and_wire_agree(self):
        ep = episode(); R.attach(ep, lambda i: rows(now_sold=12)); line, card = S.hook(ep)
        self.assertEqual(line, "Up 50 percent in a day as sales triple: Felblood Soul Bag."); self.assertEqual(card["strap_title"], "Felblood Soul Bag, sales tripled")
        self.assertEqual(thumbnail.title(ep), "Gold News | Felblood Soul Bag jumps 50% in a day as sales triple | WoW Forever, " + thumbnail.title(ep).rsplit(", ", 1)[1])
        self.assertEqual(ep["ticker"][0][0], "FELBLOOD SOUL BAG: 288 SOLD, USUALLY 96 A DAY")
        show = S.build({"daily": ep}, mode="short"); S.check(show, {"daily": ep}); f = TF.facts(show, "JAN 6, 2027")
        self.assertEqual((f["story"], f["span"]), ("Felblood Soul Bag", "IN A DAY, SALES TRIPLED"))
        self.assertEqual(S.after_callback(line, {"item": 1}, card), "And today, up 50 percent as sales triple: Felblood Soul Bag.")
        self.assertEqual(S.after_callback("Up 50 percent in a day: X.", {"item": 1}, card), "And today, up 50 percent: X.")

    def test_switch_small_moves_and_other_shows(self):
        for ep, env in ((episode(change=.15), {}), (episode(kind="weekly"), {}), (episode(), {"GOLDCANDLE_REASON": "off"})):
            with patch.dict(os.environ, env): self.assertIsNone(R.attach(ep, lambda i: rows(now_sold=12)))
        self.assertIsNone(R.attach(episode(), lambda i: 1 / 0)); self.assertIsNone(R.attach(None, None))


if __name__ == "__main__": unittest.main()
