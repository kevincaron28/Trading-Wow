"""Who looks at whom in GoldCandle Live (show_gaze.py, media/ROADMAP.md item 8). No Blender needed:
python -m unittest discover -s studio3d -p "test_gaze.py" """
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import show_gaze as G


def words(text, start, end):
    ws = text.split(); w = [len(x) + 2 for x in ws]; tot = sum(w); at = start; out = []
    for x, k in zip(ws, w):
        d = (end - start) * k / tot; out.append([at, at + d, x]); at += d
    return out


def beat(speaker, voice, shot, role, start, length, partner=None):
    vs = start + 0.12
    return dict(speaker=speaker, voice=voice, shot=shot, role=role, partner=partner, start=start, length=length,
                vstart=vs, words=words(voice, vs, start + length - 0.3))


def show():
    out, t = [], 0.0
    for spk, voice, shot, role, length, partner in [
            ("grix", "Live from the GoldCandle trading floor, I'm Grix with Zip, Fenwick and Mags.", "quad", "open", 4.0, None),
            ("grix", "Something big on the market wall. Over to you.", "two", "toss", 2.6, "zip"),
            ("zip", "On it, Grix.", "two", "reply", 1.6, "grix"),
            ("zip", "Linen cloth jumped forty one percent in six hours on the Horde side of the auction house, "
                    "the biggest move on the wall today, and the volume behind it doubled since the morning.", "single", "story", 8.0, None),
            ("grix", "Somebody is having a very good day on the wall. Thanks, Zip.", "two", "react", 3.4, "zip"),
            ("grix", "That's the floor for today. GoldCandle is free on Google Play.", "quad", "sign", 3.5, None)]:
        out.append(beat(spk, voice, shot, role, t, length, partner)); t += length
    return out, t


ANCHORS = ["grix", "zip", "fenwick", "mags"]


class Gaze(unittest.TestCase):
    def setUp(self):
        self.beats, self.total = show()
        self.ev = G.plan(self.beats, ANCHORS, seed=11)

    def test_thanks_zip_is_said_to_zip(self):
        react = self.beats[4]
        w0, w1, _ = next(w for w in react["words"] if w[2] == "Zip.")
        self.assertEqual(G.target_at(self.ev["grix"], (w0 + w1) / 2), "zip")
        self.assertEqual(G.target_at(self.ev["grix"], react["words"][0][0] + 0.05), G.CAMERA)   # camera before the name
        sign = self.beats[5]
        self.assertEqual(G.target_at(self.ev["grix"], sign["start"] + 1.5), G.CAMERA)          # and back to the camera

    def test_listeners_watch_the_speaker_most_of_a_beat_with_glances_away(self):
        for a in ("zip", "fenwick", "mags"):
            s = G.summary(self.ev[a], self.beats, a, self.total)
            self.assertGreaterEqual(s["on_speaker"], 0.7, (a, s))
        story = self.beats[3]                     # Zip's long story: Grix watches her, glancing away now and then
        t, on, away, step = story["start"], 0, 0, 0.05
        while t < story["start"] + story["length"]:
            if G.target_at(self.ev["grix"], t) == "zip": on += 1
            else: away += 1
            t += step
        self.assertGreater(on / (on + away), 0.7)
        self.assertGreater(away, 0)

    def test_speaker_on_a_story_holds_the_camera(self):
        story = self.beats[3]
        t = story["start"] + 0.3
        while t < story["start"] + story["length"]:
            self.assertEqual(G.target_at(self.ev["zip"], t), G.CAMERA); t += 0.1

    def test_toss_that_names_nobody_hands_over_at_the_end(self):
        toss = self.beats[1]
        self.assertEqual(G.target_at(self.ev["grix"], toss["start"] + 0.4), G.CAMERA)
        self.assertEqual(G.target_at(self.ev["grix"], toss["words"][-1][0]), "zip")

    def test_reply_looks_back_at_the_host_then_the_camera(self):
        rep, story = self.beats[2], self.beats[3]
        self.assertEqual(G.target_at(self.ev["zip"], rep["vstart"] + 0.1), "grix")   # "On it, Grix." names him
        self.assertEqual(G.target_at(self.ev["zip"], story["start"] + 0.5), G.CAMERA)

    def test_roll_call_gets_one_look(self):
        looks = [tg for t, tg in self.ev["grix"] if t < self.beats[0]["length"] and tg != G.CAMERA]
        self.assertEqual(looks, ["zip"])

    def test_eyes_lead_the_head_by_a_few_frames(self):
        ev = [(0.0, G.CAMERA), (1.0, "zip")]
        c = G.curves(ev, {"zip": (40.0, 0.0)}, 4.0)
        f0 = G.fr(1.0) - 1
        gaze = [h + e for h, e in zip(c["head_yaw"], c["eye_yaw"])]
        g_half = next(i for i in range(f0, len(gaze)) if gaze[i] >= 20.0)
        h_end = c["head_yaw"][-1]
        h_half = next(i for i in range(f0, len(gaze)) if c["head_yaw"][i] >= h_end / 2)
        self.assertGreaterEqual(h_half - g_half, 3, (g_half, h_half))
        self.assertLessEqual(g_half - f0, 3)                       # the eyes land within a few frames
        peak = max(c["eye_yaw"])
        self.assertLess(c["eye_yaw"][-1], 0.6 * peak)                 # and ease back as the head arrives
        self.assertAlmostEqual(gaze[-1], 40.0, delta=1.0)             # the gaze stays on Zip
        self.assertGreater(h_end, c["eye_yaw"][-1])                   # the head takes most of the turn

    def test_turns_stay_inside_what_a_neck_and_eyes_can_do(self):
        ev = [(0.0, "zip")]
        c = G.curves(ev, {"zip": (146.0, 8.0)}, 3.0)                   # Zip at the wall, behind the desk
        self.assertLessEqual(max(map(abs, c["head_yaw"])), G.HEAD_MAX[0] + 1e-6)
        self.assertLessEqual(max(map(abs, c["eye_yaw"])), G.EYE_MAX[0] + 1e-6)
        self.assertGreater(c["head_yaw"][-1] + c["eye_yaw"][-1], 40)  # still clearly turned toward that side

    def test_angle_signs(self):
        yaw, pitch = G.angle_to((0, 0, 0), (0, -1, 0), (1, -1, 0.5))   # facing -y, someone front-left and higher
        self.assertAlmostEqual(yaw, 45.0, places=3); self.assertGreater(pitch, 0)
        self.assertLess(G.angle_to((0, 0, 0), (0, -1, 0), (-1, -1, 0))[0], 0)

    def test_same_show_same_looks(self):
        self.assertEqual(self.ev, G.plan(self.beats, ANCHORS, seed=11))
        self.assertEqual(G.plan(self.beats, ["grix"], seed=11)["grix"], [(0.0, G.CAMERA)])   # alone: nobody to look at

    def test_a_speaker_is_on_the_lens_when_their_shot_cuts_in(self):
        # Dec 23 polish: the raid show's verdict tight shot opened on Grix in profile, still looking at Mags, for about
        # 0.4 s. A line after someone else's that doesn't open on a look starts its turn TURN_LEAD before it.
        beats = [beat("mags", "Flask of Supreme Power, up four percent, seventeen gold seventy silver.", "chart", "story", 0.0, 5.0),
                 beat("grix", "No big move: buy what tonight needs.", "single", "verdict", 5.0, 2.5)]
        ev = G.plan(beats, ["grix", "mags"])["grix"]
        self.assertEqual(G.target_at(ev, 4.9), "camera")
        self.assertEqual(G.target_at(ev, 3.0), "mags")
        a = {"mags": (70.0, 0.0)}
        c = G.curves(ev, a, 7.5)
        self.assertLess(abs(c["head_yaw"][G.fr(5.0) - 1]), 12.0)   # most of the way round when the shot opens
        # a line that follows the same anchor's own line, or opens on a name, keeps its timing
        ev2 = G.plan(self.beats, ANCHORS)["grix"]
        self.assertEqual(G.target_at(ev2, self.beats[4]["start"] - 0.2), "zip")


if __name__ == "__main__":
    unittest.main()
