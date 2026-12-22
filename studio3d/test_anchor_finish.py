"""Finishing light on the anchors (anchor_finish.py). No Blender needed:
python -m unittest discover -s studio3d -p "test_anchor_finish.py" """
import math, os, pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import anchor_finish as AF


class Kicker(unittest.TestCase):
    def test_behind_the_head_and_away_from_the_key(self):
        head, cam, key = (0, 0, 2), (0, -3, 2), (-2, -3, 4.5)     # camera in front, key on the camera's left
        x, y, z = AF.kicker_spot(head, cam, key)
        self.assertGreater(y, head[1])          # behind the head, seen from the camera
        self.assertGreater(x, 0)                # on the side away from the key
        self.assertGreater(z, head[2])          # a little above

    def test_turned_guest(self):
        head, cam = (-2.0, -.5, 2.0), (-.8, -3.0, 2.0)
        x, y, z = AF.kicker_spot(head, cam, (-2.2, -3.2, 4.5))
        d_cam = math.hypot(cam[0] - head[0], cam[1] - head[1])
        self.assertGreater(math.hypot(x - cam[0], y - cam[1]), d_cam)   # further from the camera than the head

    def test_off_switch(self):
        os.environ["GOLDCANDLE_ANCHOR_FINISH"] = "0"
        try: self.assertFalse(AF.on())
        finally: del os.environ["GOLDCANDLE_ANCHOR_FINISH"]


if __name__ == "__main__":
    unittest.main()
