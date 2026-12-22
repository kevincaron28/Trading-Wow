"""Unit tests for Grix's face curves (no Blender needed): python -m unittest discover -s studio3d -p 'test_face*.py'"""
import json, math, pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import face_track as ft

TIMELINE = [
    dict(index=0, shot='anchor', start=0.0, length=3.0, vstart=0.0, tone='up',
         words=[[0.1, 0.5, 'Gold'], [0.6, 1.0, 'jumped'], [1.1, 1.6, '49'], [1.6, 2.0, 'percent']]),
    dict(index=1, shot='chart', start=3.0, length=3.0, vstart=3.2, tone='down', words=[[3.3, 3.8, 'dropped']]),
    dict(index=2, shot='cta', start=6.0, length=2.0, vstart=6.2, tone='gold', words=[]),
]
CUES = [dict(start=0.0, end=0.1, value='X'), dict(start=0.1, end=0.17, value='A'), dict(start=0.17, end=0.4, value='D'),
        dict(start=0.4, end=0.5, value='B'), dict(start=0.5, end=0.62, value='G'), dict(start=0.62, end=0.9, value='E'),
        dict(start=0.9, end=1.1, value='F'), dict(start=1.1, end=1.3, value='C'), dict(start=1.3, end=1.5, value='H'),
        dict(start=1.5, end=8.0, value='X')]


class FaceTrack(unittest.TestCase):
    def setUp(self):
        self.ch = ft.build(CUES, TIMELINE, 8.0, metrics={0: '+49%', 1: '-31%'}, seed=3)

    def test_lengths_and_ranges(self):
        n = ft.fr(8.0)
        for k, arr in self.ch.items():
            self.assertEqual(len(arr), n, k)
            if k not in ('eye_yaw', 'eye_pitch'):
                self.assertTrue(all(0.0 <= v <= 1.0 for v in arr), k)

    def test_wide_vowel_opens_the_jaw(self):
        f = ft.fr(0.3) - 1
        self.assertGreater(self.ch['jaw'][f], 0.6)
        self.assertGreater(self.ch['viseme_aa'][f], 0.8)

    def test_short_closures_land_on_rendered_frames(self):
        for start, end, key in ((0.1, 0.17, 'viseme_PP'), (0.5, 0.62, 'viseme_FF')):
            frames = [i for i in range(len(self.ch[key])) if self.ch[key][i] >= 0.95]
            self.assertTrue(frames, key)
            self.assertTrue(any(i % 2 == 0 for i in frames), key)   # frame index i is frame i+1: 1, 3, 5... render at 15 fps
            for i in frames:
                self.assertLess(self.ch['jaw'][i], 0.05)

    def test_moods_follow_verified_tone(self):
        self.assertEqual(ft.scene_mood(TIMELINE[0], '+49%'), 'excited')
        self.assertEqual(ft.scene_mood(TIMELINE[0], '+4%'), 'pleased')
        self.assertEqual(ft.scene_mood(TIMELINE[1], '-31%'), 'worried')
        self.assertEqual(ft.scene_mood(TIMELINE[1], '-2.6%'), 'concerned')
        self.assertEqual(ft.scene_mood(TIMELINE[2]), 'warm')
        self.assertEqual(ft.scene_mood(dict(shot='chart', tone='gold'), '1,234'), 'neutral')
        worried = ft.fr(4.5) - 1
        self.assertGreater(self.ch['browInnerUp'][worried], 0.4)
        self.assertGreater(self.ch['mouthFrownLeft'][worried], 0.2)
        self.assertLess(self.ch['mouthSmileLeft'][worried], 0.05)
        warm = ft.fr(7.5) - 1
        self.assertGreater(self.ch['mouthSmileLeft'][warm], 0.4)

    def test_the_grin_follows_the_news(self):
        good, bad = ft.fr(2.6) - 1, ft.fr(5.0) - 1
        self.assertGreater(self.ch['Grix_Happy'][good], 0.5); self.assertLess(self.ch['Grix_Happy'][bad], 0.1)
        self.assertGreater(self.ch['Grix_EarDroop'][bad], 0.6); self.assertLess(self.ch['Grix_EarDroop'][good], 0.05)

    def test_the_grin_eases_while_talking_and_returns_in_the_pause(self):
        # Audit P3 (Kevin, Dec 22): an excited story still grins in the pause, but not through every word.
        talking = [self.ch['Grix_Happy'][ft.fr(t) - 1] for t in (0.3, 1.2, 1.4)]
        pause = self.ch['Grix_Happy'][ft.fr(2.6) - 1]
        self.assertGreater(pause, 0.5)
        self.assertTrue(all(v < 0.5 * pause for v in talking), talking)

    def test_rounded_vowels_round_the_lips(self):
        f = ft.fr(0.8) - 1                     # 'E' (AO, ER): viseme_O
        self.assertGreater(self.ch['viseme_O'][f], 0.6)
        self.assertGreater(self.ch['mouthFunnel'][f], 0.3)
        self.assertLess(self.ch['Grix_Happy'][f], 0.15)
        self.assertLess(self.ch['mouthSmileLeft'][f], 0.15)
        f = ft.fr(1.0) - 1                     # 'F' (UW, OW, W): viseme_U
        self.assertGreater(self.ch['mouthPucker'][f], 0.4)

    def test_the_grin_lets_the_lips_meet(self):
        for i, v in enumerate(self.ch['viseme_PP']):
            if v >= 0.95: self.assertLess(self.ch['Grix_Happy'][i], 0.3)

    def test_blinks_close_fully_and_rhythmically(self):
        bl = self.ch['eyeBlinkLeft']
        self.assertGreaterEqual(max(bl), 0.99)
        closed = [i for i in range(1, len(bl)) if bl[i] >= 0.99 and bl[i - 1] < 0.99]
        self.assertGreaterEqual(len(closed), 2)
        self.assertEqual(bl, self.ch['eyeBlinkRight'])

    def test_numbers_lift_the_brows(self):
        f = ft.fr(1.3) - 1   # "49"
        self.assertGreater(self.ch['browOuterUpLeft'][f], 0.35)

    def test_deterministic(self):
        again = ft.build(CUES, TIMELINE, 8.0, metrics={0: '+49%', 1: '-31%'}, seed=3)
        self.assertEqual(json.dumps(again, sort_keys=True), json.dumps(self.ch, sort_keys=True))

    def test_loudness_scales_jaw(self):
        quiet = ft.build(CUES, TIMELINE, 8.0, env=[0.1] * 400, seed=3)['jaw']
        loud = ft.build(CUES, TIMELINE, 8.0, env=[1.0] * 400, seed=3)['jaw']
        f = ft.fr(0.3) - 1
        self.assertGreater(loud[f], quiet[f] + 0.2)
        env = ft.loudness([math.sin(i / 3) * (0.5 if i > 8000 else 0.01) for i in range(16000)], 16000)
        self.assertGreater(env[25], 0.8); self.assertLess(env[5], 0.1)

    def test_unknown_shape_rejected(self):
        with self.assertRaises(ValueError):
            ft.build([dict(start=0, end=1, value='Q')], TIMELINE, 8.0)


if __name__ == '__main__':
    unittest.main()
