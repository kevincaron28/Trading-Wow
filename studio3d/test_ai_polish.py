"""The free AI polish pass (script_polish.py): a fake model, no network. Run: python3 studio3d/test_ai_polish.py"""
import http.server, json, os, pathlib, sys, tempfile, threading, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ["GOLDCANDLE_LENGTH"] = "long"
import script_polish as P  # noqa: E402
import show_script as S  # noqa: E402

SAMPLES = HERE.parent / "media" / "ci" / "voice-samples"


def load(*kinds):
    return {k: json.loads((SAMPLES / f"{k}.json").read_text()) for k in kinds}


def fake(rewrites):
    """A model that rewrites lines by their exact text (others come back as sent) and records what it was asked."""
    asked = []
    def ask(msgs, timeout=None):
        asked.append(msgs)
        rows = json.loads(msgs[1]["content"])["lines"]
        return json.dumps(dict(lines=[dict(id=r["id"], text=rewrites.get(r["text"], r["text"])) for r in rows]))
    ask.asked = asked
    return ask


class Gate(unittest.TestCase):
    K = P.known_names(load("daily", "raid", "alert"))
    STORY = "Biggest gainer in 24 hours: EZ-Thro Shell. It jumped 84 percent, to 3 gold, 51 silver."

    def why(self, new, orig=None, role="story"):
        return P.gate(orig or self.STORY, new, role, self.K)

    def test_good_rewrite_kept(self):
        self.assertEqual(self.why("EZ-Thro Shell, the biggest gainer in 24 hours. It jumped 84 percent, to 3 gold, 51 silver."), [])
        self.assertEqual(P.gate("The bell's clanging. Zip, tell us.", "Bell's ringing! Zip, tell us.", "toss", self.K), [])

    def test_cut_words_refused(self):
        # Dec 23 preview with the real model (Qwen2.5-7B): kept by the first gate, refused now
        self.assertTrue(any("drops words" in w for w in P.gate("Down 36 percent in a day: Flasks, elixirs and potions.",
                                                                 "Down 36 percent in a day: Flasks.", "hook", self.K)))
        self.assertTrue(any("drops words" in w for w in P.gate("Raid consumable prices rose 0.7 percent in 24 hours.",
                                                                 "Raid consumables rose 0.7 percent in 24 hours.", "story", self.K)))
        self.assertIn("only cuts words from the line", P.gate("Gap hunting time. Zip, show me.", "Gap hunting time. Zip, show.", "toss", self.K))
        self.assertEqual(P.gate("Ratchet's docks wear ribbons today. Grix here, with Zip.",
                                "Grix here, with Zip. Ratchet's docks wear ribbons today.", "open", self.K), [])

    def test_changed_number_refused(self):
        self.assertTrue(any("figures" in w for w in self.why("Biggest gainer in 24 hours: EZ-Thro Shell. It jumped 85 percent, to 3 gold, 51 silver.")))
        self.assertTrue(any("figures" in w for w in self.why("Biggest gainer in 24 hours: EZ-Thro Shell. It jumped 84 percent, to 3 gold, 15 silver.")))

    def test_reordered_figures_refused(self):
        self.assertTrue(any("figures" in w for w in self.why("EZ-Thro Shell is at 3 gold, 51 silver, up 84 percent in 24 hours.")))

    def test_dropped_item_refused(self):
        self.assertTrue(any("names" in w for w in self.why("Biggest gainer in 24 hours. It jumped 84 percent, to 3 gold, 51 silver.")))
        self.assertTrue(any("figures" in w for w in self.why("Biggest gainer: EZ-Thro Shell. It jumped 84 percent, to 3 gold, 51 silver.")))

    def test_added_name_refused(self):
        self.assertTrue(any("names" in w for w in P.gate("The bell's clanging. Zip, tell us.", "Bell's ringing in Gadgetzan. Zip?", "toss", self.K)))
        self.assertTrue(any("starts a sentence" in w for w in P.gate("The bell's clanging. Zip, tell us.", "Gazzik rings it. Zip, tell us.", "toss", self.K)))
        self.assertTrue(self.why("Biggest gainer in 24 hours: EZ-Thro Shell. Thrall saw it jump 84 percent, to 3 gold, 51 silver."))

    def test_added_figure_refused(self):
        self.assertTrue(any("figures" in w for w in P.gate("Ribbons on every crate today. Grix here.", "Ribbons on two crates today. Grix here.", "open", self.K)))

    def test_too_long_refused(self):
        self.assertTrue(any("longer" in w for w in P.gate("The bell's clanging. Zip, tell us.", "The bell's clanging loud on the floor now. Zip, tell us.", "toss", self.K)))

    def test_direction_flip_refused(self):
        o = "Raid consumable prices fell 36 percent in 24 hours."
        self.assertTrue(any("down" in w for w in P.gate(o, "Raid consumable prices moved 36 percent in 24 hours.", "story", self.K)))

    def test_fact_words_kept(self):
        o = "Its seven day average is 5 gold, 22 silver. About 30 sold in the last twenty four hours, with 23 listed now."
        swapped = "Its seven day average is 5 gold, 22 silver. About 30 listed in the last twenty four hours, with 23 sold now."
        self.assertTrue(any("beside" in w for w in P.gate(o, swapped, "story", self.K)))
        self.assertTrue(any("beside" in w for w in P.gate("The index fell 9.3 percent. Herbs: down 39 percent.",
                                                           "The index went 9.3 percent. Herbs: down 39 percent, fell.", "story", self.K)))
        self.assertEqual(P.gate(o, "Seven day average: 5 gold, 22 silver. About 30 sold in the last twenty four hours, 23 listed now.", "story", self.K), [])
        self.assertTrue(P.gate(o, "Its seven day average is 5 gold, 22 silver. About 30 went in twenty four hours, 23 up now.", "story", self.K))

    def test_advice_and_causes_refused(self):
        self.assertTrue(any("buy" in w.lower() for w in P.gate("The bell's clanging. Zip, tell us.", "Buy fast. Zip, tell us.", "toss", self.K)))
        self.assertTrue(any("because" in w for w in self.why("EZ-Thro Shell jumped because of raids, 24 hours: 84 percent, to 3 gold, 51 silver.")))

    def test_bank_lines_still_pass_the_bank_gate(self):
        self.assertTrue(P.gate("Ribbons on every crate today. Grix here.", "Ribbons everywhere today, Grix here", "open", self.K))   # no end mark

    def test_markup_refused(self):
        self.assertTrue(any("odd" in w for w in P.gate("The bell's clanging. Zip, tell us.", "**Bell's ringing!** Zip?", "toss", self.K)))


class Pass(unittest.TestCase):
    def setUp(self):
        self.eps = load("daily", "raid", "alert", "news")
        self.show = S.build(self.eps); S.check(self.show, self.eps)
        self.by = {b["voice"]: b for b in self.show["beats"]}

    def toss(self, speaker):
        return next(b["voice"] for b in self.show["beats"] if b["role"] == "toss" and b.get("partner") == speaker)

    def test_off_by_default_never_asks(self):
        os.environ.pop("GOLDCANDLE_AI_POLISH", None)
        ask = fake({})
        self.assertEqual(P.polish(self.show, self.eps, ask=ask), {})
        self.assertEqual(ask.asked, [])

    def test_kept_lines_go_in_and_check_still_passes(self):
        t = self.toss("zip")
        ask = fake({t: "Zip, what's ringing?"})
        m = P.polish(self.show, self.eps, ask=ask, force=True)
        self.assertEqual(m, {("grix", t): "Zip, what's ringing?"})
        beats = [dict(b) for b in self.show["beats"]]
        self.assertEqual(P.apply(beats, m), 1)
        S.check(dict(self.show, beats=beats), self.eps)
        self.assertEqual(next(b for b in beats if b.get("polished_from") == t)["voice"], "Zip, what's ringing?")

    def test_failing_line_keeps_its_original(self):
        story = next(b["voice"] for b in self.show["beats"] if b["role"] == "story" and b["kind"] == "raid")
        t = self.toss("zip")
        m = P.polish(self.show, self.eps, ask=fake({story: story.replace("36", "63"), t: "Zip, what's ringing?"}), force=True)
        self.assertNotIn(("mags", story), m)
        self.assertIn(("grix", t), m)

    def test_never_sends_the_sign_off_verdicts_or_blizzard_news(self):
        ask = fake({})
        P.polish(self.show, self.eps, ask=ask, force=True)
        sent = {r["text"] for r in json.loads(ask.asked[0][1]["content"])["lines"]}
        for b in self.show["beats"]:
            if b["role"] in ("sign", "verdict") or (b["kind"] == "news" and b["role"] == "story"):
                self.assertNotIn(b["voice"], sent)
        self.assertTrue(any(b["role"] == "story" and b["kind"] == "daily" and b["voice"] in sent for b in self.show["beats"]))

    def test_prompt_lists_what_to_keep(self):
        ask = fake({})
        P.polish(self.show, self.eps, ask=ask, force=True)
        rows = json.loads(ask.asked[0][1]["content"])["lines"]
        raid = next(r for r in rows if "36 percent" in r["text"])
        self.assertIn("36 percent", raid["keep"])
        self.assertIn("Mags", ask.asked[0][0]["content"]); self.assertIn("before The Burning Crusade", ask.asked[0][0]["content"])

    def test_api_failure_timeout_and_junk_fall_back(self):
        def boom(msgs, timeout=None): raise OSError("connection refused")
        def slow(msgs, timeout=None): raise TimeoutError("timed out")
        for ask in (boom, slow, lambda m, timeout=None: "Sure! Here are some lines.", lambda m, timeout=None: None):
            self.assertEqual(P.polish(self.show, self.eps, ask=ask, force=True), {})

    def test_whole_show_never_longer(self):
        # with the per-line limit loosened, lines that each grow may not make the show as a whole any longer
        rew = {b["voice"]: b["voice"][:-1] + " today" + b["voice"][-1] for b in self.show["beats"] if b["role"] in ("toss", "react")}
        keep = P.GROWTH; P.GROWTH = 2.0
        try:
            m = P.polish(self.show, self.eps, ask=fake(rew), force=True)
        finally:
            P.GROWTH = keep
        self.assertLessEqual(sum(S.seconds(m.get((b["speaker"], b["voice"]), b["voice"])) for b in self.show["beats"]),
                             sum(S.seconds(b["voice"]) for b in self.show["beats"]) + 1e-9)
        self.assertEqual(m, {})   # every one of them grew, so none is kept

    def test_log_written(self):
        t = self.toss("zip")
        with tempfile.TemporaryDirectory() as d:
            P.polish(self.show, self.eps, out=pathlib.Path(d), ask=fake({t: "Zip, what's ringing?", "x": "y"}), force=True)
            log = json.loads((pathlib.Path(d) / "polish.json").read_text())
        self.assertEqual(log["kept"], 1)
        self.assertEqual(log["lines"][0]["before"], t); self.assertEqual(log["lines"][0]["after"], "Zip, what's ringing?")

    def test_parse(self):
        self.assertEqual(P.parse('```json\n{"lines":[{"id":2,"text":"Hi."}]}\n```'), {2: "Hi."})
        self.assertEqual(P.parse('[{"id":"3","text":"\\"Ok.\\""}]'), {3: "Ok."})
        self.assertEqual(P.parse("no json"), {})


class Model(unittest.TestCase):
    """ask_model against a loopback stand-in for llama-server's OpenAI-compatible endpoint (no internet)."""

    def test_chat_call_and_server_that_dies(self):
        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                assert body["messages"][0]["role"] == "system"
                out = json.dumps(dict(choices=[dict(message=dict(content='{"lines": []}'))])).encode()
                self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(out)
        srv = http.server.HTTPServer(("127.0.0.1", 0), H); th = threading.Thread(target=srv.serve_forever, daemon=True); th.start()
        try:
            os.environ["GOLDCANDLE_AI_POLISH_URL"] = f"http://127.0.0.1:{srv.server_port}/v1/chat/completions"
            os.environ.pop("GOLDCANDLE_AI_POLISH_SERVER", None)
            self.assertEqual(P.ask_model([dict(role="system", content="x"), dict(role="user", content="{}")], timeout=10), '{"lines": []}')
            os.environ["GOLDCANDLE_AI_POLISH_SERVER"] = f"{sys.executable} -c \"raise SystemExit(3)\""
            with self.assertRaises(RuntimeError):
                P.ask_model([dict(role="system", content="x")], timeout=10)
        finally:
            srv.shutdown(); srv.server_close(); os.environ.pop("GOLDCANDLE_AI_POLISH_URL", None); os.environ.pop("GOLDCANDLE_AI_POLISH_SERVER", None)


if __name__ == "__main__":
    unittest.main()
