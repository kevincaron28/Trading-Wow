"""Co-articulated mouth (roadmap A10, coartic.py): python3 -m unittest discover -s studio3d -p 'test_coartic.py'"""
import os, pathlib, random, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import coartic as co
import face_track as ft

OPEN = ['viseme_' + v for v in ft.VISEMES if v not in co.CLOSURES]
TL = lambda total: [dict(index=0, shot='anchor', start=0.0, length=total, vstart=0.0, tone='gold', words=[])]


def speech(seed, total):
    """Rhubarb-like cues: fast speech with short closures, as hard as a real show gets."""
    r = random.Random(seed); t = 0.0; out = []
    while t < total - 0.5:
        lab = r.choice('ABCDEFGHX' + 'CDEB')
        d = r.choice([0.04, 0.05, 0.07, 0.09, 0.12, 0.18, 0.25]) if lab != 'X' else r.choice([0.06, 0.2, 0.45])
        out.append(dict(start=round(t, 2), end=round(t + d, 2), value=lab)); t += d
    out.append(dict(start=round(t, 2), end=total, value='X'))
    return out


def build(cues, total, coartic='1', **kw):
    old = os.environ.get('GOLDCANDLE_COARTIC')
    os.environ['GOLDCANDLE_COARTIC'] = coartic
    try:
        return ft.build(cues, TL(total), total, **kw)
    finally:
        if old is None: os.environ.pop('GOLDCANDLE_COARTIC')
        else: os.environ['GOLDCANDLE_COARTIC'] = old


class Pieces(unittest.TestCase):
    sdt = 1 / 120

    def test_blend_is_centred_on_the_boundary(self):
        lab = ['X'] * 60 + ['D'] * 60
        rs = co.runs(lab); out = co.blend(rs, [0.0, 1.0], 120, self.sdt, co.BLEND)
        h = round(co.BLEND / self.sdt)
        self.assertAlmostEqual(out[59] + out[60], 1.0, places=6)          # symmetric about the step
        self.assertEqual(out[60 - h - 1], 0.0); self.assertEqual(out[60 + h], 1.0)
        self.assertGreater(out[60 - h + 1], 0.0)                          # starts into the next shape early ...
        self.assertLess(out[60 + h - 2], 1.0)                             # ... and leaves the last one late

    def test_a_ramp_never_takes_more_than_half_a_cue(self):
        lab = ['X'] * 40 + ['D'] * 6 + ['X'] * 40                         # a 50 ms vowel
        out = co.blend(co.runs(lab), [0.0, 1.0, 0.0], len(lab), self.sdt, co.BLEND)
        self.assertGreater(max(out), 0.97)                                # it gets there at its middle

    def test_closures_hold_full_for_the_whole_cue_and_ramp_outside(self):
        lab = ['C'] * 30 + ['A'] * 12 + ['C'] * 30
        out = co.hold(co.runs(lab), {'A'}, len(lab), self.sdt, co.CLOSE_BLEND)
        self.assertTrue(all(v == 1.0 for v in out[30:42]))
        self.assertTrue(0 < out[28] < 1 and 0 < out[43] < 1)
        self.assertEqual(out[0], 0.0); self.assertEqual(out[-1], 0.0)

    def test_short_vowels_undershoot_long_ones_do_not(self):
        r = co.reach(co.runs(['X'] * 4 + ['C'] * 12 + ['X'] * 4), self.sdt)
        self.assertLess(r[0], 1.0); self.assertEqual(r[1], 1.0)

    def test_jaw_spring_follows_through_a_little(self):
        y = co.spring([0.0] * 10 + [1.0] * 200, self.sdt)
        self.assertGreater(max(y), 1.0); self.assertLess(max(y), 1.2)       # a small overshoot ...
        self.assertAlmostEqual(y[-1], 1.0, places=2)                       # ... then it settles


class Mouth(unittest.TestCase):
    total = 60.0

    @classmethod
    def setUpClass(cls):
        cls.cues = speech(5, cls.total)
        cls.env = [0.5 + 0.5 * ((i // 7) % 2) for i in range(ft.fr(cls.total))]
        cls.new = build(cls.cues, cls.total, env=cls.env)
        cls.old = build(cls.cues, cls.total, coartic='0', env=cls.env)

    def test_switch_changes_only_the_mouth(self):
        mouth = {'jaw'} | {'viseme_' + v for v in ft.VISEMES}
        self.assertNotEqual(self.new['viseme_aa'], self.old['viseme_aa'])
        for k in self.new:
            if k not in mouth and not k.startswith(('Grix_Happy', 'Grix_Smug', 'mouth', 'cheekSquint')):
                self.assertEqual(self.new[k], self.old[k], k)

    def test_never_opens_wider_than_one_held_shape(self):
        n = len(self.new['jaw'])
        worst = max(sum(self.new[k][i] for k in OPEN) for i in range(n))
        self.assertLessEqual(worst, co.CAP + 1e-3)
        old_worst = max(sum(self.old[k][i] for k in OPEN) for i in range(n))
        self.assertGreater(old_worst, co.CAP + 0.1)                       # the Dec 22 mouth did over-open

    def test_every_closure_is_seen_shut_on_a_rendered_frame(self):
        ch, n = self.new, len(self.new['jaw'])
        for c in self.cues:
            if c['value'] not in 'AG': continue
            key = 'viseme_PP' if c['value'] == 'A' else 'viseme_FF'
            f0, f1 = ft.fr(float(c['start']) - ft.LEAD), ft.fr(float(c['end']) - ft.LEAD)
            shut = [i for i in range(max(0, f0 - 2), min(n, f1 + 2))
                    if i % 2 == 0 and ch[key][i] >= 0.95 and ch['jaw'][i] < 0.06]
            self.assertTrue(shut, c)
            for i in shut:
                for k in OPEN: self.assertLess(ch[k][i], 0.1, (c, k))

    def test_long_closures_stay_shut_instead_of_popping(self):
        cues = [dict(start=0.0, end=0.5, value='X'), dict(start=0.5, end=0.7, value='D'),
                dict(start=0.7, end=0.95, value='A'), dict(start=0.95, end=1.2, value='D'), dict(start=1.2, end=3.0, value='X')]
        ch = build(cues, 3.0)
        inside = range(ft.fr(0.7 - ft.LEAD), ft.fr(0.95 - ft.LEAD) - 1)
        self.assertGreaterEqual(len(inside), 6)
        for f in inside:
            self.assertGreaterEqual(ch['viseme_PP'][f - 1], 0.99, f); self.assertLess(ch['jaw'][f - 1], 0.02, f)
        old = build(cues, 3.0, coartic='0')
        self.assertLess(min(old['viseme_PP'][f - 1] for f in inside), 0.95)   # Dec 22: shut on one frame only

    def test_no_drift_first_second_to_last(self):
        cues = [dict(start=0.0, end=1.0, value='X'), dict(start=1.0, end=1.3, value='D'), dict(start=1.3, end=58.0, value='X'),
                dict(start=58.0, end=58.3, value='D'), dict(start=58.3, end=60.0, value='X')]
        ch = build(cues, 60.0)
        for s, e in ((1.0, 1.3), (58.0, 58.3)):
            full = [i for i, v in enumerate(ch['viseme_aa']) if v >= 0.99 and s - 1 < i / ft.FPS < e + 1]
            mid = (full[0] + full[-1]) / 2 / ft.FPS
            self.assertAlmostEqual(mid, (s + e) / 2 - ft.LEAD, delta=1.0 / ft.FPS)

    def test_quick_vowel_between_closures_is_no_jaw_flick(self):
        cues = [dict(start=0.0, end=0.5, value='X'), dict(start=0.5, end=0.6, value='A'), dict(start=0.6, end=0.633, value='D'),
                dict(start=0.633, end=0.75, value='A'), dict(start=0.75, end=2.0, value='X')]
        ch = build(cues, 2.0)
        self.assertLess(max(ch['jaw']), 0.5)                              # a wide "aa" for one frame opens part way

    def test_lengths_and_speed(self):
        import time
        t = time.time(); ch = build(self.cues, self.total, env=self.env)
        self.assertLess(time.time() - t, 5.0)
        self.assertEqual(len(ch['viseme_PP']), ft.fr(self.total))


if __name__ == '__main__':
    unittest.main()
