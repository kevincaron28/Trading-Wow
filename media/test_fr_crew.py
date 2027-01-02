"""Zip's and Fenwick's French voice samples (media/fr_crew.py): the lines carry no market figure and pass the French gate's
number rule, no candidate borrows the accent of Grix (G) or Mags (H), the picks exist, and the workflow can only publish to
the private voice-previews branch, from its own branch."""
import pathlib, re, sys, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fr_crew as K  # noqa: E402

FIGURE = re.compile(r"\d|%|pour cent|pièces?\b|\b(deux|trois|quatre|cinq|six|sept|huit|neuf|dix|vingt|cent|mille)\b", re.I)


class Crew(unittest.TestCase):
    def test_no_figure_in_any_line(self):
        for t in [*K.LINES.values(), *(t for _, t in K.TALK)]: self.assertIsNone(FIGURE.search(t), t)

    def test_each_option_stands_apart(self):
        for who, c in K.CANDS.items():
            self.assertEqual(len({(a, t) for _, a, t, _ in c}), len(c), who)          # no two share accent and colour
            self.assertFalse({a for _, a, _, _ in c} & {"G", "H"}, who)               # the accents of Grix and Mags
        ids = [c[0] for v in K.CANDS.values() for c in v]; self.assertEqual(len(ids), len(set(ids)))

    def test_picks_and_talk(self):
        own = {w: {c[0] for c in v} for w, v in K.CANDS.items()}
        for opt, (cid, seed) in K.PICKS.items(): self.assertIn(cid, own[opt.rsplit("-", 1)[0]]); self.assertIn(seed, K.SEEDS)
        if K.PICKS:
            self.assertEqual(set(K.BEST), {"zip", "fenwick"})
            for who, opt in K.BEST.items(): self.assertEqual(opt.rsplit("-", 1)[0], who); self.assertIn(opt, K.PICKS)
        self.assertEqual({w for w, _ in K.TALK}, {"grix", "zip", "mags", "fenwick"})

    def test_workflow_is_private(self):
        y = (HERE.parent / ".github/workflows/goldcandle-fr-crew.yml").read_text(encoding="utf-8")
        self.assertIn("branches: ['claude/goldcandle-fr-crew-voices']", y); self.assertNotIn("secrets.", y)
        self.assertEqual(set(re.findall(r'push -q "\$URL" (\S+)', y)), {"voice-previews"})


if __name__ == "__main__":
    unittest.main()
