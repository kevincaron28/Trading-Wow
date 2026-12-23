"""Every Short says which show it is (Kevin, Dec 21): the header names the show, and the video opens on a full-screen title
frame (title_frame.py) that the YouTube Shorts feed can use as its cover. Run with python3 (no Blender, no voice model):
  python -m unittest discover -s studio3d -p test_show_card.py
The plan and compose checks stand in a quiet fake voice for the real one (same planner, mixer and encoder)."""
import json, os, pathlib, subprocess as sp, sys, tempfile, types, unittest
from unittest import mock

import numpy as np
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "media"))
import show3d as S3, show_script as S, shows, title_frame as TF  # noqa: E402

SAMPLES = HERE.parent / "media" / "ci" / "voice-samples"
KINDS = ("daily", "weekly", "alert", "raid", "news", "gap")
HAS_FFMPEG = sp.run(["which", "ffmpeg"], capture_output=True).returncode == 0


def episode(kind):
    return json.loads((SAMPLES / f"{kind}.json").read_text())


def show_for(kind):
    return S.build({kind: episode(kind)})


def fake_speak(slow=1.0):
    """render.speak stand-in: a steady hum as long as the line would take to say (show_script.seconds), times `slow`."""
    def speak(txt, wav, anchor=None, **_):
        secs = max(0.5, S.seconds(pathlib.Path(txt).read_text()) - S.GAP) * slow; t = np.arange(int(secs * S3.SR)) / S3.SR
        x = 0.3 * np.sin(2 * np.pi * 180 * t) * np.minimum(1, np.minimum(t / .05, (secs - t) / .05))
        S3.e3.write_wav(wav, np.concatenate([np.zeros(int(.05 * S3.SR)), x, np.zeros(int(.05 * S3.SR))])); return "fake"
    return types.SimpleNamespace(speak=speak)


def plan(kind, out, slow=1.0):
    eps = out / "eps" / kind; eps.mkdir(parents=True); (eps / "episode.json").write_text(json.dumps(episode(kind)))
    with mock.patch.dict(sys.modules, {"render": fake_speak(slow)}), mock.patch.dict(os.environ, {"GOLDCANDLE_LENGTH": "short"}):
        return S3.plan(out / "eps", out / "show")


def seconds_of(path):
    return float(sp.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)]))


def frame_at(video, at):
    with tempfile.TemporaryDirectory() as t:
        p = pathlib.Path(t) / "f.png"
        sp.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{at:.3f}", "-i", str(video), "-frames:v", "1", str(p)], check=True)
        return np.asarray(Image.open(p).convert("RGB"), np.int16)


class Header(unittest.TestCase):
    def test_the_show_knows_its_host(self):
        for kind in KINDS:
            show = show_for(kind)
            self.assertEqual(show["host"], kind); self.assertEqual(S3.show_name(show), shows.name(kind).upper())

    def test_old_plans_without_a_host_still_draw_a_header(self):
        show = {k: v for k, v in show_for("daily").items() if k != "host"}
        self.assertEqual(S3.show_name(show), ""); self.assertEqual(S3.header(show).size, (S3.W, 420))

    def test_header_names_the_show(self):
        self.assertEqual(S3.header(show_for("news")).size, (S3.W, 420))


class TitleFrame(unittest.TestCase):
    def test_its_number_is_the_hook_figure(self):
        """Rule 1: the big figure is the hook card's metric, the same string the strap shows a second later."""
        for kind in KINDS:
            show = show_for(kind); hook = show["beats"][0]
            f = TF.facts(show, S3.header_date(show))
            self.assertEqual(hook["role"], "hook")
            self.assertEqual(f["big"], hook["scene"]["metric"], kind); self.assertTrue(f["big"])
            self.assertEqual(f["show"], shows.name(kind).upper())
            self.assertIn(f["story"].lower(), (hook["scene"].get("strap_title") or hook["scene"]["title"]).lower())
            self.assertIn(S3.header_date(show), f["date"])
            if "%" in f["big"]:   # the percentage on the frame is the one Grix says right after the cut
                self.assertIn(f["big"].split("%")[0].lstrip("+-−") + " percent", hook["voice"])

    def test_every_word_is_inside_the_safe_area_and_readable(self):
        x0, y0, x1, y1 = TF.SAFE
        with tempfile.TemporaryDirectory() as empty:
            for kind in KINDS:
                show = show_for(kind); f = TF.facts(show, S3.header_date(show))
                for art in (TF.ART_DIR, empty):
                    im, rep = TF.draw(f, art_dir=art)
                    self.assertEqual(im.size, (1080, 1920))
                    self.assertIn(f["big"], [r[2] for r in rep["rows"]])
                    for _k, (a, b, c, d), text, size in rep["rows"]:
                        self.assertGreaterEqual(a, x0, text); self.assertLessEqual(c, x1, text)
                        self.assertGreaterEqual(b, y0, text); self.assertLessEqual(d, y1, text)   # the bottom 530 px stay clear
                        self.assertGreaterEqual(size, 28, text)          # about 10 px even on a 360 px wide phone tile
                    big = next(r for r in rep["rows"] if r[0] == "big"); self.assertGreaterEqual(big[3], 120)   # 40 px tall on a phone

    def test_a_long_story_ends_in_two_lines(self):
        f = TF.facts(show_for("news"), "DEC 18, 2026")
        f["story"] = "Upcoming changes to the Auction House, Blackwater Raiders and the Darkmoon Faire in the next Season of Discovery phase"
        rows = TF.draw(f)[1]["rows"]; story = [r[2] for r in rows if r[0] == "story"]
        self.assertEqual(len(story), 2); self.assertTrue(story[1].endswith("…"))
        self.assertTrue(all(r[1][3] <= TF.SAFE[3] for r in rows))

    def test_missing_art_falls_back_cleanly(self):
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t); none, thumbs, cards = t / "none", t / "thumbs", t / "cards"; thumbs.mkdir(); cards.mkdir()
            f = TF.facts(show_for("daily"), "DEC 18, 2026")
            # no title art, no thumbnail art: the navy and gold gradient
            self.assertEqual(TF.pick_art("daily", f["look"], none, thumbs), (None, "gradient"))
            im, rep = TF.draw(f, none, thumbs); self.assertEqual((im.size, rep["source"]), ((1080, 1920), "gradient"))
            # no title art: Grix's thumbnail portrait (already in the repo)
            self.assertEqual(TF.pick_art("daily", f["look"], none)[1], "thumb-art")
            # Kevin's cards, under their own names and at ChatGPT's 1024x1536
            Image.new("RGB", (1024, 1536), (90, 40, 20)).save(cards / "GoldCandle - Gold News title card.png")
            Image.new("RGB", (1080, 1920), (20, 40, 90)).save(cards / "price_alert.JPG")
            self.assertEqual(TF.pick_art("daily", "x", cards, thumbs)[1], "title-art")
            self.assertEqual(TF.pick_art("weekly", "x", cards, thumbs)[1], "shared:daily")   # same desk, same card
            self.assertEqual(TF.pick_art("alert", "x", cards, thumbs)[0].name, "price_alert.JPG")
            self.assertEqual(TF.pick_art("gap", "x", cards, thumbs)[1], "shared:alert")
            self.assertEqual(TF.pick_art("raid", "raid", cards, thumbs), (None, "gradient"))
            im, rep = TF.draw(f, cards, thumbs); self.assertEqual((im.size, rep["source"]), ((1080, 1920), "title-art"))
            # a card whose art already says the show's name: the frame doesn't say it twice
            with mock.patch.object(TF, "LETTERED", {"daily"}):
                self.assertNotIn("GOLD NEWS", [r[2] for r in TF.draw(f, cards, thumbs)[1]["rows"]])

    def test_every_listed_name_finds_its_show(self):
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t)
            for kind, names in TF.ART_NAMES.items():
                for n in names:
                    for p in t.iterdir(): p.unlink()
                    stem = n.upper().replace("-", " "); Image.new("RGB", (8, 8)).save(t / f"{stem}.png")
                    self.assertEqual(TF.own_art(kind, t).stem, stem, (kind, n))


@unittest.skipUnless(HAS_FFMPEG, "needs ffmpeg")
class PlannedShort(unittest.TestCase):
    def test_short_mode_total_with_the_title_frame_stays_under_35_s(self):
        for kind in KINDS:
            for slow in (1.0, 1.25):
                with tempfile.TemporaryDirectory() as t:
                    meta = plan(kind, pathlib.Path(t), slow)
                    self.assertEqual(meta["title"], TF.TITLE_SECONDS)
                    self.assertAlmostEqual(meta["video"], meta["total"] + TF.TITLE_SECONDS, places=2)
                    self.assertLessEqual(meta["video"], S.hard_max("short", {kind: {}}), (kind, slow))   # Dec 23: own length per kind
                    self.assertAlmostEqual(seconds_of(pathlib.Path(t) / "show" / "mix.wav"), meta["video"], delta=0.05)
                    self.assertEqual(meta["timeline"][0]["role"], "hook")

    def test_frame_0_is_the_title_frame_then_the_hook(self):
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t); meta = plan("daily", t)
            stills = t / "stills"; stills.mkdir()
            for a in meta["anchors"]: Image.new("RGB", (1080, 1920), (30, 160, 40)).save(stills / f"{a}.png")
            out = t / "short.mp4"
            S3.compose(t / "show", out, stills=stills, end=1.5)
            self.assertAlmostEqual(seconds_of(out), TF.TITLE_SECONDS + 1.5, delta=0.1)
            card = np.asarray(S3.title_card(meta["show"], meta["timeline"])[0], np.int16)
            first, held, after = frame_at(out, 0), frame_at(out, TF.TITLE_SECONDS - 0.1), frame_at(out, TF.TITLE_SECONDS + 0.2)
            self.assertLess(np.abs(first - card).mean(), 6)            # frame 0 is the title frame, no fade from black
            self.assertLess(np.abs(held - card).mean(), 6)             # held still for the whole second
            self.assertGreater(np.abs(after - card).mean(), 20)        # then the cut to the hook
            cover = np.asarray(Image.open(t / S3.COVER_NAME).convert("RGB"), np.int16)   # frame 0 kept as the YouTube cover
            self.assertEqual(cover.shape, card.shape); self.assertLess(np.abs(cover - card).mean(), 3)
            # the sting plays under the title frame, the voice starts with the hook after the cut
            mix, voice = S3.v2.read_wav(t / "show" / "mix.wav"), S3.v2.read_wav(t / "show" / "voice.wav")
            n = int(TF.TITLE_SECONDS * S3.SR); hook = meta["timeline"][0]
            self.assertGreater(np.abs(mix[:n]).max(), 0.05)
            self.assertLess(np.abs(voice[: int(hook["vstart"] * S3.SR)]).max(initial=0), 0.03)
            self.assertGreater(np.abs(voice[int(hook["vstart"] * S3.SR): int((hook["vstart"] + .5) * S3.SR)]).max(), 0.1)

    def test_a_plan_from_before_the_title_frame_composes_as_it_did(self):
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t); plan("raid", t)
            tl = t / "show" / "timeline.json"; meta = json.loads(tl.read_text()); del meta["title"]; tl.write_text(json.dumps(meta))
            stills = t / "stills"; stills.mkdir()
            for a in meta["anchors"]: Image.new("RGB", (1080, 1920), (30, 160, 40)).save(stills / f"{a}.png")
            S3.compose(t / "show", t / "old.mp4", stills=stills, end=1.0)
            self.assertAlmostEqual(seconds_of(t / "old.mp4"), 1.0, delta=0.1)


if __name__ == "__main__":
    unittest.main()
