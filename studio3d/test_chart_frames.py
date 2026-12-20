"""Which frames may render at half size. Run: python -m unittest discover -s studio3d -p 'test_chart_frames.py' -v"""
import pathlib, sys, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "media"))
import show3d as S3


def beat(role, shot, start, length, speaker="grix"):
    return dict(role=role, shot=shot, start=start, length=length, speaker=speaker, kind="daily")


BEATS = [beat("open", "quad", 0, 3), beat("story", "single", 3, 8), beat("story", "chart", 11, 6),
         beat("toss", "two", 17, 2), beat("story", "single", 19, 8, "mags"), beat("sign", "quad", 27, 5)]


class ChartFrameTests(unittest.TestCase):
    def test_only_frames_behind_a_chart_are_light(self):
        light = set(S3.chart_frames(BEATS, 32)); firsts = S3.first_stories(BEATS)
        self.assertTrue(light)
        for f in range(32 * S3.FPS):
            now = f / S3.FPS
            if int(now * S3.ANCHOR_FPS) in light:
                self.assertEqual(S3.shot_at(BEATS, firsts, now)[1], "chart", now)

    def test_anchor_openings_and_sign_off_stay_full_size(self):
        light = set(S3.chart_frames(BEATS, 32)); at = lambda t: int(t * S3.ANCHOR_FPS)
        for t in (0, 2.9, 3.1, 5.5, 17.5, 19.1, 21.5, 27.1, 31.9): self.assertNotIn(at(t), light, t)
        for t in (6, 10.9, 11.1, 16.8, 22, 26.8): self.assertIn(at(t), light, t)

    def test_half_size_still_has_more_face_than_the_circle_shows(self):
        self.assertGreater(int(S3.W / 2 * 0.34) * 2, 230)


if __name__ == "__main__":
    unittest.main()
