"""WoW-style goblin emotes, one per line (show_emotes.py). No Blender needed:
python -m unittest discover -s studio3d -p "test_emotes.py" """
import os, pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import show_emotes as E
from test_habits import show, beat


def with_emotes(meta, names):
    """The script's emote field (scripts PR 279) on every non-story line, in order."""
    it = iter(names)
    for b in meta["timeline"]:
        if b["role"] != "story": b["emote"] = next(it, None) or b.get("emote")
    return meta


class Plan(unittest.TestCase):
    def test_twelve_emotes_match_the_script_list(self):
        self.assertEqual(len(E.EMOTES), 12)
        for e in E.EMOTES:
            self.assertIn(e, E.SPAN)
            self.assertTrue(e in E.SEQ or e in E.LAYER, e)
            for alt in E.ALTERNATES[e]: self.assertIn(alt, E.EMOTES)
        try:   # the scripts' own list, when that file is here (PR 279)
            import show_lines
            self.assertEqual(set(show_lines.EMOTES), set(E.EMOTES))
        except ImportError:
            pass

    def test_fallback_without_script_emotes(self):
        ev = E.plan(show())
        self.assertTrue(ev)
        kinds = {(e["anchor"], e["emote"]) for e in ev}
        self.assertIn(("grix", "wave"), kinds)          # "I'm Grix, with Zip, Fenwick and Mags."
        self.assertTrue(any(e["emote"] in E.SIGN_MOVES and e["anchor"] == "grix" for e in ev))   # sign-off
        for e in ev: self.assertTrue(e["why"].startswith(("role", "story", "sign-off")), e)   # no script tags: role, story or the sign-off

    def test_script_emote_is_used(self):
        meta = with_emotes(show(), ["cheer", "wave", "point", "laugh", "think", "clap", "nod", "bow"])
        ev = E.plan(meta)
        hook = [e for e in ev if e["index"] == 0]
        self.assertEqual(hook[0]["emote"], "cheer")
        self.assertEqual(hook[0]["why"], "script")

    def test_never_twice_in_a_row_and_at_most_two_per_show(self):
        meta = with_emotes(show(), ["point"] * 8)
        ev = E.plan(meta)
        per = {}
        for e in ev: per.setdefault(e["anchor"], []).append(e["emote"])
        for a, seq in per.items():
            for x, y in zip(seq, seq[1:]): self.assertNotEqual(x, y, (a, seq))
        counts = {}
        for e in ev: counts[e["emote"]] = counts.get(e["emote"], 0) + 1
        self.assertLessEqual(max(counts.values()), E.MOST_PER_SHOW)

    def test_only_goblins_on_screen(self):
        ev = E.plan(show())
        self.assertFalse([e for e in ev if e["anchor"] == "zip"])   # plan() alone: the seated goblins
        ev2 = E.plan(show(), seated=E.SEATED + E.STANDING)
        self.assertTrue([e for e in ev2 if e["anchor"] == "zip"])   # apply_stage adds Zip at the wall
        self.assertNotIn("flex", E.STANDING_MOVES)
        self.assertNotIn("think", E.STANDING_MOVES)   # fist grazed the chin standing (Dec 22 checks)
        import show_habits as SH
        vis = SH.on_screen(show()["timeline"])
        for e in ev:
            t0, t1 = vis[e["index"]]
            self.assertGreaterEqual(e["land"], t0 - 0.01)
            self.assertLessEqual(e["land"], t1)

    def test_stories_keep_word_gestures(self):
        # only a big move or a raid line from Mags turns a story into a move; the others keep their word gestures
        ev = E.plan(show())
        tl = show()["timeline"]
        for e in ev:
            b = tl[e["index"]]
            if b["role"] == "story":
                ok = {m for m in ("pump", "facepalm", "pound") + E.DRY_MOVES for m in (m,) + E.ALTERNATES[m]}
                self.assertIn(e["emote"], ok)
        self.assertEqual(E.emote_of(tl[9]), "finger")   # Fenwick's hotfix story: no figure, his patch-note finger (M9)
        tl[9]["speaker"] = "mags"; self.assertIsNone(E.emote_of(tl[9]))   # anyone else's keeps the word gestures

    def test_lands_on_the_figure(self):
        meta = with_emotes(show(), ["cheer"])
        hook = [e for e in E.plan(meta) if e["index"] == 0][0]
        b = meta["timeline"][0]
        fig = next(w0 for w0, w1, w in b["words"] if w.startswith("49"))
        self.assertAlmostEqual(hook["land"], fig - E.LEAD, places=2)

    def test_avoids_the_habit_and_overlaps(self):
        meta = show()
        ev = E.plan(meta)
        sign = [e for e in ev if meta["timeline"][e["index"]]["role"] == "sign"][0]
        ev2 = E.plan(meta, avoid=[(sign["start"] - .5, sign["end"] + .5, "grix")])
        self.assertFalse([e for e in ev2 if e["index"] == sign["index"]])
        for a in {e["anchor"] for e in ev}:
            mine = sorted([e for e in ev if e["anchor"] == a], key=lambda e: e["start"])
            for x, y in zip(mine, mine[1:]): self.assertGreater(y["start"], x["end"])

    def test_off_switch(self):
        os.environ["GOLDCANDLE_EMOTES"] = "0"
        try:
            self.assertFalse(E.on())
        finally:
            del os.environ["GOLDCANDLE_EMOTES"]


class More(unittest.TestCase):
    """The story-driven moves (Kevin, Dec 22: "plan and create more animation")."""
    def test_big_gain_pumps_crash_facepalms(self):
        up = beat("zip", "Linen Cloth jumped 41 percent in six hours.", "single", "story", 0, 5)
        down = beat("zip", "Linen Cloth fell 41 percent in six hours.", "single", "story", 0, 5)
        small = beat("zip", "Linen Cloth fell 4 percent in six hours.", "single", "story", 0, 5)
        self.assertEqual(E.emote_of(up), "pump"); self.assertEqual(E.emote_of(down), "facepalm")
        self.assertIsNone(E.emote_of(small))
        down["tone"] = "down"; down["voice"] = "Linen Cloth: 41 percent in six hours."
        self.assertEqual(E.emote_of(down), "facepalm")

    def test_script_tag_wins(self):
        b = beat("grix", "Pristine Scale is up 49 percent today.", "single", "hook", 0, 3); b["emote"] = "cheer"
        self.assertEqual(E.emote_of(b), "cheer")

    def test_mags_pounds_on_raid_lines(self):
        b = beat("mags", "Bring gold, Grix!", "two", "reply", 0, 1.6, kind="raid")
        self.assertEqual(E.emote_of(b), "pound")
        b["speaker"] = "zip"; self.assertNotEqual(E.emote_of(b), "pound")

    def test_grix_pushes_his_glasses_up_on_his_call(self):
        b = beat("grix", "Here's my call. Sell while it's hot.", "single", "verdict", 0, 3); b["emote"] = "point"
        self.assertEqual(E.emote_of(b), "adjust")
        b["shot"] = "two"; self.assertEqual(E.emote_of(b), "point")
        b["speaker"] = "fenwick"; b["shot"] = "single"; self.assertEqual(E.emote_of(b), "point")

    def test_face_touching_moves_only_in_the_close_up(self):
        two = beat("zip", "Linen Cloth fell 41 percent in six hours.", "two", "story", 0, 5)
        self.assertEqual(E.emote_of(two), "shrug")
        for e in E.plan(show()):
            if e["emote"] in E.FACE_TOUCH: self.assertEqual(show()["timeline"][e["index"]]["shot"], "single")

    def test_moves_never_overlap(self):
        ev = E.plan(show())
        for a in {e["anchor"] for e in ev}:
            mine = sorted((e["start"], e["end"]) for e in ev if e["anchor"] == a)
            for (s1, e1), (s2, e2) in zip(mine, mine[1:]): self.assertLess(e1, s2)

    def test_every_move_has_a_sequence_and_span(self):
        for e in E.MORE:
            self.assertTrue(e in E.SEQ or not E.SPAN[e][2], e); self.assertIn(e, E.SPAN); self.assertIn(e, E.FACE)


class StandingBig(unittest.TestCase):
    """Zip's big moves at the wall (roadmap M5, Dec 23): the pump and the facepalm play standing too."""
    def stage(self, meta):
        return E.keep_standing(E.plan(meta, seated=E.SEATED + E.STANDING))

    def test_zip_facepalms_on_his_crash_in_his_close_up(self):
        ev = [e for e in self.stage(show()) if e["anchor"] == "zip"]
        crash = [e for e in ev if e["emote"] == "facepalm"]
        self.assertTrue(crash, ev)
        self.assertEqual(show()["timeline"][crash[0]["index"]]["shot"], "single")

    def test_zip_pumps_on_a_big_gain(self):
        meta = show()
        b = meta["timeline"][4]; b["voice"] = b["voice"].replace("fell", "jumped").replace("drop", "move")
        b["words"] = [[w0, w1, w.replace("fell", "jumped")] for w0, w1, w in b["words"]]
        self.assertTrue([e for e in self.stage(meta) if e["anchor"] == "zip" and e["emote"] == "pump"])

    def test_not_in_a_two_shot_and_never_the_seated_only_moves(self):
        two = beat("zip", "Linen Cloth fell 41 percent in six hours.", "two", "story", 0, 5)
        self.assertNotIn(E.emote_of(two), E.standing_moves())      # a shrug in a two-shot, which he doesn't play standing
        for e in self.stage(show()):
            if e["anchor"] in E.STANDING: self.assertIn(e["emote"], E.standing_moves())
        self.assertNotIn("flex", E.standing_moves()); self.assertNotIn("think", E.standing_moves())

    def test_poses_pushed_off_the_body_and_via_a_pose_off_the_face(self):
        for name in ("facepalm", "facepalmVia", "pumpDown"):
            x, y, z = E.STAND_PUSH[name]
            self.assertLess(y, 0, name)                             # forward, away from his own body
        self.assertEqual(E.STAND_VIA["facepalm"][0], "facepalm")
        self.assertIn(E.STAND_VIA["facepalm"][1], E.STAND_PUSH)
        self.assertLessEqual(E.EXTRA["facepalm"], E.CLEAR_EXTRA)     # the palm stays on the brow, not in front of it

    def test_switch_off(self):
        os.environ["GOLDCANDLE_STAND_BIG"] = "0"
        try:
            self.assertEqual(E.standing_moves(), E.STANDING_MOVES + ("tap",))   # the tap has its own switch (more_gestures.py)
            self.assertFalse([e for e in self.stage(show()) if e["anchor"] == "zip" and e["emote"] in E.STAND_BIG])
        finally:
            del os.environ["GOLDCANDLE_STAND_BIG"]


class Faces(unittest.TestCase):
    def test_laugh_face_rises_holds_and_returns(self):
        ev = [dict(anchor="grix", emote="laugh", land=1.0, start=.75, end=2.15)]
        arr = E.face_arrays(ev, 3.0)
        laugh = arr[("grix", "Grix_Laughing")]
        self.assertAlmostEqual(max(laugh), E.FACE["laugh"]["Grix_Laughing"], places=3)
        self.assertEqual(laugh[0], 0.0); self.assertEqual(laugh[-1], 0.0)
        self.assertGreater(laugh[45], 0.4)        # 1.5 s: held

    def test_no_mouth_opening_keys(self):
        for e, keys in E.FACE.items():
            self.assertIn(e, E.EMOTES + E.MORE)
            for k in keys: self.assertFalse(k.startswith(("jaw", "viseme")), (e, k))


class Dry(unittest.TestCase):
    """Fenwick's dry moves (roadmap M9, Dec 23): a slow head shake on a crash, a raised finger on a patch note."""
    def test_head_shake_on_a_crash_not_a_facepalm(self):
        b = beat("fenwick", "Since the hotfix, cloth fell 14 percent on our index.", "single", "story", 0, 5,
                 scene=dict(metric="-14%", tone="down", after_patch=dict(post="Hotfixes")))
        self.assertEqual(E.emote_of(b), "headshake")
        b["speaker"] = "zip"; self.assertEqual(E.emote_of(b), "facepalm")     # the others keep theirs
        r = beat("fenwick", "Oh dear, young Grix. Down 30 percent.", "two", "reply", 0, 2)
        self.assertEqual(E.emote_of(r), "headshake")

    def test_finger_on_a_patch_note(self):
        b = beat("fenwick", "Blizzard posted two hotfixes overnight, both for the auction house.", "single", "story", 0, 4.8,
                 kind="news")
        self.assertEqual(E.emote_of(b), "finger")
        up = beat("fenwick", "Since the patch notes, herbs rose 6 percent on our index.", "single", "story", 0, 5,
                  scene=dict(metric="+6%", tone="up", after_patch=dict(post="Patch notes")))
        self.assertEqual(E.emote_of(up), "finger")
        plain = beat("fenwick", "The ledger shows a quiet market.", "single", "story", 0, 4, kind="daily")
        self.assertIsNone(E.emote_of(plain))

    def test_planned_in_a_show_on_screen_and_the_shake_has_no_hands(self):
        ev = [e for e in E.plan(show()) if e["anchor"] == "fenwick"]
        self.assertIn("finger", [e["emote"] for e in ev])
        self.assertFalse(E.SPAN["headshake"][2])
        self.assertNotIn("headshake", E.SEQ)

    def test_shake_is_slow_small_and_back_to_zero(self):
        arr = E.yaw_arrays([dict(anchor="fenwick", emote="headshake", land=1.0)], 3.0)[("fenwick", "head")]
        self.assertLessEqual(max(abs(v) for v in arr), 6.0)
        self.assertGreater(max(arr), 4); self.assertLess(min(arr), -4)       # both ways
        self.assertEqual(arr[0], 0.0); self.assertEqual(arr[-1], 0.0)
        swings = [k for k in range(1, len(arr) - 1) if (arr[k] - arr[k - 1]) * (arr[k + 1] - arr[k]) < 0]
        self.assertEqual(len(swings), 3)                                     # three turns, over about a second
        self.assertGreater((swings[-1] - swings[0]) / 30, .6)

    def test_switch_off(self):
        os.environ["GOLDCANDLE_DRY_MOVES"] = "0"
        try:
            b = beat("fenwick", "Blizzard posted two hotfixes overnight.", "single", "story", 0, 4, kind="news")
            self.assertIsNone(E.emote_of(b))
        finally:
            del os.environ["GOLDCANDLE_DRY_MOVES"]


class Idle(unittest.TestCase):
    def test_sway_is_small_and_glances_only_while_listening(self):
        meta = show()
        arr = E.idle_arrays(meta, ["grix", "mags", "fenwick"], meta["total"])
        yaw = arr[("mags", "spine03")][0]
        self.assertLessEqual(max(abs(v) for v in yaw), E.IDLE["sway_deg"] + 1e-9)
        pitch = arr[("mags", "head")][1]
        own = [b for b in meta["timeline"] if b["speaker"] == "mags"]
        for b in own:
            for i in range(int(b["start"] * 30) + 1, int((b["start"] + b["length"]) * 30)):
                self.assertEqual(pitch[i], 0.0)
        self.assertTrue(any(v < -3 for v in pitch))          # he does glance down while Zip reads his story

    def test_glances_keep_clear_of_emotes(self):
        meta = show()
        free = E.idle_arrays(meta, ["mags"], meta["total"])[("mags", "head")][1]
        i = next(k for k, v in enumerate(free) if v < -1)
        busy = [(i / 30 - 1, i / 30 + 1, "mags")]
        held = E.idle_arrays(meta, ["mags"], meta["total"], busy=busy)[("mags", "head")][1]
        self.assertEqual(held[i], 0.0)


def sign_move(meta, avoid=()):
    return next((e["emote"] for e in E.plan(meta, avoid=avoid) if meta["timeline"][e["index"]]["role"] == "sign"), None)


class SignOff(unittest.TestCase):
    """Sign-off variety (roadmap M8, Dec 23): four goodbyes, never the same two shows running."""
    def test_four_moves_with_sequences_and_faces(self):
        self.assertEqual(len(set(E.SIGN_MOVES)), 4)
        for m in E.SIGN_NEW:
            self.assertIn(m, E.MORE); self.assertIn(m, E.SEQ); self.assertIn(m, E.SPAN); self.assertIn(m, E.FACE)

    def test_every_move_in_four_days_and_never_two_days_running(self):
        import datetime as dt
        day0 = dt.date(2026, 12, 1); seen = []
        for d in range(70):
            seen.append(sign_move(show(key=(day0 + dt.timedelta(d)).isoformat())))
        self.assertNotIn(None, seen)
        self.assertEqual(set(seen[:4]), set(E.SIGN_MOVES))
        for x, y in zip(seen, seen[1:]): self.assertNotEqual(x, y)

    def test_a_move_that_does_not_fit_gives_way_to_the_opposite_one_and_still_never_repeats(self):
        # whatever each show could fit, a show plays its place's move or the one two places on, the next show the other two
        for p in range(8):
            today = {E.SIGN_MOVES[p % 4], E.SIGN_MOVES[(p + 2) % 4]}
            tomorrow = {E.SIGN_MOVES[(p + 1) % 4], E.SIGN_MOVES[(p + 3) % 4]}
            self.assertFalse(today & tomorrow)
        meta = show(key="2026-12-10")
        first, other = E.sign_options(meta, meta["timeline"][-1])
        b = meta["timeline"][-1]
        import show_habits as SH
        t0, t1 = SH.on_screen(meta["timeline"])[len(meta["timeline"]) - 1]
        land = E.sign_landing(b, first, t0, t1)
        blocked = [(land - .1, land + .1, "grix")]         # something else of Grix's on the first move's word
        got = sign_move(meta, avoid=blocked)
        self.assertIn(got, (other, None))

    def test_weekly_shows_move_one_place_a_week_and_kinds_differ_on_a_day(self):
        a, b = show(key="2026-12-07"), show(key="2026-12-14")
        for m in (a, b): m["show"]["host"] = "weekly"
        self.assertNotEqual(E.sign_place(a) % 4, E.sign_place(b) % 4)
        d, al = show(key="2026-12-07"), show(key="2026-12-07")
        al["show"]["host"] = "alert"
        self.assertNotEqual(sign_move(d), sign_move(al))

    def test_lands_on_the_goodbye_after_the_cut_to_grix(self):
        meta = show(key="2026-12-03")
        ev = [e for e in E.plan(meta) if meta["timeline"][e["index"]]["role"] == "sign"][0]
        b = meta["timeline"][ev["index"]]
        import show_habits as SH
        self.assertGreaterEqual(ev["land"], b["start"] + SH.sign_split(b))
        self.assertGreater(ev["land"], b["words"][len(b["words"]) // 2][0])   # the last words, not the first
        self.assertEqual(ev["why"], "sign-off rotation")

    def test_the_coin_flip_day_keeps_the_flip(self):
        import show_habits as SH
        meta = show(key="2026-12-03")
        s, e, k, why = SH.moment(meta["timeline"], "grix")
        self.assertIsNone(sign_move(meta, avoid=[(s, e, "grix")]))

    def test_switch_off_goes_back_to_the_script(self):
        os.environ["GOLDCANDLE_SIGNOFF_ROTATION"] = "0"
        try:
            self.assertIsNone(E.sign_options(show(), show()["timeline"][-1]))
            self.assertEqual(sign_move(show()), "salute")
        finally:
            del os.environ["GOLDCANDLE_SIGNOFF_ROTATION"]


class Layers(unittest.TestCase):
    def test_nod_tips_the_head_forward_then_back_to_zero(self):
        ev = [dict(anchor="grix", emote="nod", land=1.0)]
        arr = E.layer_arrays(ev, 3.0)
        pitch, lift = arr[("grix", "head")]
        self.assertLess(min(pitch), -5)              # forward (show_react: negative is a nod)
        self.assertEqual(pitch[0], 0.0); self.assertEqual(pitch[-1], 0.0)

    def test_laugh_rocks_back_and_lifts_the_shoulders(self):
        arr = E.layer_arrays([dict(anchor="mags", emote="laugh", land=1.0)], 3.0)
        self.assertGreater(max(arr[("mags", "spine03")][0]), 4)
        self.assertGreater(max(arr[("mags", "clavicle")][1]), 3)

    def test_bow_keeps_the_chest_small(self):
        arr = E.layer_arrays([dict(anchor="grix", emote="bow", land=1.0)], 3.0)
        chest = [a + b for a, b in zip(arr[("grix", "spine02")][0], arr[("grix", "spine03")][0])]
        self.assertGreaterEqual(min(chest), -8)      # more would carry the hands into the desk


class Lap(unittest.TestCase):
    """Hand to lap (roadmap M7, Dec 23): one hand off the desk while others talk for a while, back before his line."""
    def setUp(self):
        self.meta = show()
        self.laps = E.lap_plan(self.meta, ["grix", "mags", "fenwick"])

    def test_while_others_talk_and_back_before_his_line(self):
        self.assertTrue(self.laps)
        beats = self.meta["timeline"]
        for lp in self.laps:
            self.assertLess(lp["start"], lp["down"]); self.assertLess(lp["down"], lp["up"]); self.assertLess(lp["up"], lp["end"])
            self.assertGreaterEqual(lp["up"] - lp["down"], E.LAP["min_hold"])
            for b in beats:
                if b["speaker"] != lp["anchor"]: continue
                s, e = b["vstart"], b["start"] + b["length"]
                self.assertFalse(s < lp["end"] and lp["start"] < e, (lp, b["voice"]))      # never while he talks
                if s >= lp["end"]: self.assertGreaterEqual(s - lp["end"], E.LAP["back_before"] - 1e-6)
        self.assertIn(self.laps[0]["side"], ("L", "R"))

    def test_guests_rest_a_hand_before_their_first_line_and_out_of_step(self):
        mags = [lp for lp in self.laps if lp["anchor"] == "mags"]
        fen = [lp for lp in self.laps if lp["anchor"] == "fenwick"]
        self.assertTrue(mags and fen)
        self.assertNotEqual(mags[0]["start"], fen[0]["start"])
        opn = next(b for b in self.meta["timeline"] if b["role"] == "open")
        self.assertGreaterEqual(mags[0]["start"], opn["start"] + opn["length"])     # after the room shot's hello

    def test_short_stretches_and_busy_moments_get_none(self):
        busy = [(lp["start"] + 1, lp["start"] + 2, lp["anchor"]) for lp in self.laps]
        self.assertFalse(E.lap_plan(self.meta, ["grix", "mags", "fenwick"], busy))
        lines = [("grix", "Pristine Scale is up 49 percent today.", "single", "hook", 3.0, "daily", None),
                 ("zip", "On it, Grix!", "two", "reply", 1.6, "alert", None),
                 ("grix", "That's the floor for today.", "quad", "sign", 3.0, "daily", None)]
        self.assertFalse(E.lap_plan(show(lines=lines), ["grix"]))

    def test_at_most_twice_a_show_each_and_the_same_plan_twice(self):
        per = {}
        for lp in self.laps: per[lp["anchor"]] = per.get(lp["anchor"], 0) + 1
        self.assertLessEqual(max(per.values()), E.LAP["most"])
        self.assertEqual(self.laps, E.lap_plan(show(), ["grix", "mags", "fenwick"]))

    def test_switch_off(self):
        os.environ["GOLDCANDLE_LAP"] = "0"
        try:
            self.assertEqual(E.lap_plan(show(), ["grix", "mags", "fenwick"]), [])
        finally:
            del os.environ["GOLDCANDLE_LAP"]


if __name__ == "__main__":
    unittest.main()
