"""Smoother movement plan (rife_frames.py). Run: python -m unittest discover -s studio3d -p 'test_rife_frames.py' -v"""
import json, os, pathlib, sys, tempfile, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rife_frames as R


class SwitchTests(unittest.TestCase):
    def test_off_unless_said_on(self):
        for v in ("", "off", "0", "no", "maybe", None):
            old = os.environ.pop("GOLDCANDLE_RIFE", None)
            try:
                if v is not None: os.environ["GOLDCANDLE_RIFE"] = v
                self.assertFalse(R.enabled(), v)
            finally:
                os.environ.pop("GOLDCANDLE_RIFE", None)
                if old is not None: os.environ["GOLDCANDLE_RIFE"] = old
        for v in ("on", "ON", "1", "true"): self.assertTrue(R.enabled(v))


class PlanTests(unittest.TestCase):
    def test_cut_between_the_two_renders_of_its_neighbours(self):
        # A camera starting at 2.0 s is Blender frame 61; anchor frame 30 renders at Blender frame 61 (1 + 2 * 30),
        # so the cut is between anchor frames 29 and 30.
        self.assertEqual(R.cut_after([dict(start=0, camera="A"), dict(start=2.0, camera="B")]), {29})
        # 2.02 s rounds to Blender frame 62: frame 30 (61) is still the old camera, 31 (63) the new one.
        self.assertEqual(R.cut_after([dict(start=2.02, camera="B")]), {30})

    def test_pairs_skip_cuts_light_frames_and_holes(self):
        idx = [0, 1, 2, 3, 5, 6, 7, 8]
        self.assertEqual(R.pairs(idx, light=[7], cuts=[1]), [0, 2, 5])

    def test_pick_uses_a_halfway_picture_only_on_the_repeat_frame(self):
        rendered = [0, 1, 2, 3]; mids = {0, 2}
        at = lambda f: R.pick(f / 30, rendered, mids)
        self.assertEqual([at(f) for f in range(8)],
                         [("frame", 0), ("mid", 0), ("frame", 1), ("frame", 1), ("frame", 2), ("mid", 2), ("frame", 3), ("frame", 3)])

    def test_pick_without_halfway_pictures_is_the_old_choice(self):
        rendered = [0, 1, 4, 5]
        for f in range(14):
            k, i = R.pick(f / 30, rendered, set())
            self.assertEqual(k, "frame"); self.assertEqual(i, max(x for x in rendered if x <= f // 2))

    def test_plan_folder_reads_names_and_cameras(self):
        with tempfile.TemporaryDirectory() as td:
            d = pathlib.Path(td)
            for i in range(6): (d / R.frame_name(i)).write_bytes(b"")
            (d / "shots.json").write_text(json.dumps(dict(cameras=[dict(start=0, camera="A"), dict(start=4 / 15, camera="B")])))
            idx, todo = R.plan_folder(d, light=[5])
            self.assertEqual(idx, list(range(6))); self.assertEqual(todo, [0, 1, 2])
            self.assertEqual(R.frame_name(0), "frame-00001.png"); self.assertEqual(R.mid_name(0), "mid-00001.png")


if __name__ == "__main__":
    unittest.main()
