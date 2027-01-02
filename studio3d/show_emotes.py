"""GoldCandle Live: WoW-style goblin emotes, one per line, on the word that matters (Kevin, Dec 22 2026).

Kevin asked for "more animations all in WoW reference": the goblins had five arm moves (open palms, shrug, rubbing hands,
a point and Grix's coin flip), so every show looked alike. This adds the twelve emote words a WoW player knows, as
original animation (nothing is copied or extracted from the game; the names are ordinary words):

  cheer   a fist pumped twice at chest height ("yes!")         flex    both fists up beside the head, a goblin "strong!"
  laugh   shoulders bounce, chest rocks back, a slap on desk  wave    a raised hand, palm out, waggling at the wrist
  shrug   palms up and the shoulders lifted                   salute  two fingers to the brow, then flicked off
  point   the index finger at the viewer, a little poke        nod     two nods of the head with a dip of the chest
  rub     the greedy goblin hand rub, slow circles            clap    three quick claps in front of the chest
  bow     a seated bow, a hand on the heart                  think   a loose fist under the chin, head tilted

Which emote a line gets: the script's own "emote" field on the beat (studio3d/show_lines.EMOTES, scripts PR 279) when
it has one, else a choice from the line's role and tone (fallback()). A story line keeps its word gestures
(gesture_plan.py) unless the script names an emote for it. Rules, all in plan():
* at most one emote per line, landing on its stressed word (gesture_plan.stressed: the first figure, else the item,
  else a long word); greetings (wave, salute, bow, nod) land as the line starts, a sign-off's salute or bow on its last
  word (Grix's own sign-off goes round four goodbyes on its last words: SIGN_MOVES, roadmap M8);
* only while that goblin's body is on screen in its own line (show_habits.on_screen); Zip, standing at the screen wall,
  gets the moves that read standing (standing_moves(): STANDING_MOVES, and the pump and facepalm since Dec 23) from his
  own hanging rest, and keeps stand_wall.py's gestures on his other lines;
* never the same emote twice in a row for one goblin, and no emote more than twice in one show (the next free one in
  ALTERNATES takes its place);
* never over the show's signature habit (show_habits.py) or Grix's coin flip.
* Fenwick's own on a crash and a patch note: a slow head shake, a raised finger (dry_move(), roadmap M9).

Render cost: none (keys only). GOLDCANDLE_EMOTES=0 turns it off and the show is as before.
plan(), fallback() and the timing are plain Python (studio3d/test_emotes.py); library() and apply_stage() key them in
Blender, in show_stage.py after the habits.
* Grix's coin bite, Zip's tap at the wall and a shrug at a flat market: more_gestures.py (roadmap item 49).
Between lines: idle life (a weight shift, glances, and a hand resting in the lap while others talk, roadmap M7).
"""
import math, os, random, re
import more_gestures as MG

FPS = 30
EMOTES = ("cheer", "laugh", "shrug", "point", "rub", "bow", "flex", "wave", "salute", "nod", "clap", "think")
# More moves (Kevin, Dec 22: "plan and create more animation"), picked by the story, not named by scripts:
# pump (a short "yes!" fist pulled down on a big gain), facepalm (hand to the brow on a crash), pound (a fist to the
# chest on raid lines, a rallying raid leader) and adjust (Grix pushes his glasses up as he gives his call).
# facepalm and adjust touch the face, and their poses are solved for a head that faces the camera, so they only play in
# the speaker's own close-up (shot "single"); in a two-shot the speaker looks at the partner and the hand would miss.
FACE_TOUCH = ("facepalm", "adjust")
MORE = ("pump", "facepalm", "pound", "adjust")
BIG = 10.0         # percent: a story or hook move this big gets pump (up) or facepalm (down)
GLASSES = ("grix",)   # who wears glasses to push up (Fenwick's monocle has its own habit)
SEATED = ("grix", "mags", "fenwick")
STANDING = ("zip",)      # at the screen wall (stand_wall.py): the same moves from his hanging rest, no desk fitting
# think is left out standing for now (Dec 22 stand_wall checks: his fist still grazes the chin on a few frames).
STANDING_MOVES = ("cheer", "wave", "salute", "point", "clap", "bow", "nod", "laugh")
# Zip's big moves at the wall (roadmap M5, Dec 23): alerts are where the big moves are, so the fist pump on a big gain and
# the facepalm on a crash (in his own close-up only, as at the desk) play standing too. Their poses go through the same
# body test as the others (stand_wall.check's, in library(standing=True)): the pump's low fist is pushed off his hip, the
# palm comes off the brow until no hand skin is inside the head, and the facepalm comes and goes by a pose held off the
# face (STAND_VIA). GOLDCANDLE_STAND_BIG=0 keeps them for the seated goblins only.
STAND_BIG = ("pump", "facepalm")


def standing_moves():
    """The emotes Zip plays at the screen wall."""
    big = STAND_BIG if os.environ.get("GOLDCANDLE_STAND_BIG", "1") != "0" else ()
    return STANDING_MOVES + big + (("tap",) if MG.on() else ())


def keep_standing(events):
    """plan()'s events without the moves that don't read standing, for a goblin at the wall."""
    ok = standing_moves()
    return [e for e in events if e["anchor"] not in STANDING or e["emote"] in ok]
# how long each emote takes around its landing: (seconds before the word, seconds after it, arms used?)
SPAN = {"cheer": (.42, .9, True), "laugh": (.25, 1.15, True), "shrug": (.4, .85, True), "point": (.38, .8, True),
        "rub": (.4, 1.2, True), "bow": (.35, 1.0, True), "flex": (.45, .95, True), "wave": (.35, 1.0, True),
        "salute": (.4, .75, True), "nod": (.1, .8, False), "clap": (.3, .95, True), "think": (.45, 1.05, True),
        "pump": (.35, .75, True), "facepalm": (.45, 1.2, True), "pound": (.4, .95, True), "adjust": (.45, .85, True)}
START = {"wave", "salute", "bow", "nod", "adjust"}            # land as the line starts (a greeting reads first)
# what to use instead when the named emote was just used or is used up, in order
ALTERNATES = {"cheer": ("flex", "clap", "rub"), "flex": ("cheer", "clap"), "clap": ("cheer", "nod"),
              "laugh": ("clap", "nod"), "shrug": ("think", "nod"), "think": ("shrug", "nod"),
              "point": ("nod", "wave"), "rub": ("cheer", "clap"), "bow": ("salute", "nod"), "salute": ("bow", "wave"),
              "wave": ("salute", "nod"), "nod": ("think", "point"),
              "pump": ("cheer", "rub"), "facepalm": ("shrug", "think"), "pound": ("nod",), "adjust": ()}
MOST_PER_SHOW = 2
LEAD = 0.05
FIGURE = re.compile(r"\d|percent", re.I)

# Sign-off variety (roadmap M8, Dec 23). Grix's goodbye was the coin flip (the show's habit, show_habits.py), else the
# script's wave, which fell back to a salute nearly every show (he had just waved hello, or the wave didn't fit after
# the cut to him alone). Now the sign-off
# move goes round four: a wave, a tip of two fingers off the desk ("tip"), a salute, and a "see you" point at the lens
# with a wink ("seeyou"). Shows of one kind take the next place each day (each week for the weekly kinds), and when the
# place's move doesn't fit the line, the move two places on plays instead: a show only ever plays its place's move or
# the one opposite it, the next show of that kind the other two, so no two shows running sign off the same way. On
# the habit's days the coin flip is the sign-off (the move doesn't fit around it). The sign-off keeps its move even if
# Grix waved hello or someone saluted earlier: it is the show's goodbye. GOLDCANDLE_SIGNOFF_ROTATION=0 goes back to
# the script's move.
SIGN_MOVES = ("wave", "tip", "salute", "seeyou")   # neighbours differ, and so do moves two apart
SIGN_NEW = ("tip", "seeyou")
SIGN_SHIFT = {"daily": 0, "alert": 1, "news": 2, "raid": 3, "weekly": 1, "gap": 2}
SIGN_WEEKLY = ("weekly", "gap")
MORE += SIGN_NEW
SPAN.update({"tip": (.4, .8, True), "seeyou": (.4, .85, True)})
ALTERNATES.update({"tip": ("salute",), "seeyou": ("point",)})


def sign_rotation():
    return os.environ.get("GOLDCANDLE_SIGNOFF_ROTATION", "1") != "0"


def sign_place(meta):
    """The show's place in SIGN_MOVES: its day (week for a weekly kind) plus its kind's offset; a second show of a kind
    on one day (a key with more after the date) takes the place after the first's."""
    show = meta.get("show") or {}
    key = str(show.get("key") or show.get("date") or "")
    m = re.match(r"(\d{4}-\d{2}-\d{2})(.*)", key)
    if m:
        import datetime as dt
        day = dt.date.fromisoformat(m.group(1)).toordinal()
        extra = 1 if m.group(2).strip("-_ ") else 0
    else:
        import hashlib
        day = int(hashlib.sha1(str(meta.get("seed", 7)).encode()).hexdigest()[:6], 16); extra = 0
    beats = meta.get("timeline") or []
    kind = show.get("host") or (beats[0].get("kind") if beats else "daily")
    step = day // 7 if kind in SIGN_WEEKLY else day
    return step + SIGN_SHIFT.get(kind, 0) + extra


def sign_options(meta, b):
    """[move, the move opposite] for Grix's sign-off line, or None (another line, or the rotation is off)."""
    if not sign_rotation() or b.get("role") != "sign" or b.get("speaker") != "grix": return None
    p = sign_place(meta) % len(SIGN_MOVES)
    return [SIGN_MOVES[p], SIGN_MOVES[(p + 2) % len(SIGN_MOVES)]]


def sign_landing(b, emote, t0, t1):
    """A sign-off move lands on the line's last words (the goodbye), inside [t0, t1], or None."""
    before, after, _ = SPAN[emote]
    ws = [(float(w0), float(w1), w) for w0, w1, w in b.get("words") or []]
    lo, hi = t0 + before - 0.25, t1 - after + 0.35
    cand = [w0 - LEAD for w0, _, _ in ws[::-1][:3]] + [(t0 + t1) / 2]
    for c in cand:
        if lo <= c <= hi: return round(max(c, t0 + before - 0.25), 3)
    return None


def on():
    return os.environ.get("GOLDCANDLE_EMOTES", "1") != "0"


def _pct(text):
    m = re.search(r"([+-]?\d+(?:\.\d+)?)\s*(?:%|percent)", str(text or "").replace("\u2212", "-"))
    return float(m.group(1)) if m else None


def fallback(b):
    """An emote for a line whose script named none (shows made before PR 279), from its role and tone. None: no emote
    (the line keeps the gestures it has)."""
    role, tone = b.get("role"), b.get("tone")
    text = str(b.get("voice") or "")
    if role == "open": return "wave"
    if role == "sign": return "salute"
    if role in ("toss", "handoff"): return None      # the word gesture opens a palm to the partner; a point aims at the viewer
    if role in ("reply", "link", "react"): return "nod"
    if role == "aside": return "laugh" if "!" in text else "nod"
    if role == "hook":
        p = _pct(text)
        if tone == "up" or (p is not None and p >= 25): return "cheer"
        if tone == "down": return "shrug"
        return "point"
    if role == "verdict": return "point" if re.search(r"\bnow\b", text, re.I) else "think"
    return None


DOWN_WORDS = re.compile(r"\b(fell|falls?|down|drop(ped|s)?|cheaper|crash(ed|es)?|slid|slips?|sank|lower|plunge[ds]?|tank(ed|s)?)\b", re.I)


def direction(b):
    """'up' or 'down' for a line's move: its tone when the plan set one, else its words."""
    tone = b.get("tone")
    if tone in ("up", "down"): return tone
    return "down" if DOWN_WORDS.search(str(b.get("voice") or "")) else "up"


# Fenwick's dry moves (roadmap M9, Dec 23). The old ledger-keeper never facepalms or pumps a fist: on a crash he gives a
# slow shake of the head ("young Grix..."), no hands, and on a patch note (his Blizzard news, and the AFTER THE PATCH
# story where he reads how the market moved since Blizzard's post) he raises one finger beside his head, a schoolmaster's
# "note this", on the line's stressed word. GOLDCANDLE_DRY_MOVES=0 gives him the others' moves again.
DRY = ("fenwick",)
DRY_MOVES = ("headshake", "finger")
PATCH_WORDS = re.compile(r"\b(patch(es)?|hotfix(es|ed)?|notes?|changes?|fix(es|ed)?|update[ds]?|nerf(s|ed)?|buff(s|ed)?)\b", re.I)


def dry_on():
    return os.environ.get("GOLDCANDLE_DRY_MOVES", "1") != "0"


def _scene_pct(b):
    p = _pct((b.get("scene") or {}).get("metric"))
    return p if p is not None else _pct(b.get("voice"))


def dry_move(b):
    """Fenwick's own move for a line, or None: a head shake on a crash, a raised finger on a patch note."""
    if not dry_on() or b.get("speaker") not in DRY: return None
    role, sc = b.get("role"), b.get("scene") or {}
    if role in ("story", "hook", "reply", "react", "tag"):
        p = _scene_pct(b) if role == "story" else _pct(b.get("voice"))
        if p is not None and abs(p) >= BIG and (direction(b) == "down" or p < 0): return "headshake"
    if role == "story" and (sc.get("after_patch") or (b.get("kind") == "news" and PATCH_WORDS.search(str(b.get("voice") or "")))):
        return "finger"
    return None


def mood_move(b):
    """A move the story itself calls for when the script named none: a raid line from Mags, a big gain or a crash."""
    role = b.get("role")
    if role not in ("story", "hook", "reply"): return None
    if b.get("kind") == "raid" and b.get("speaker") == "mags" and role in ("story", "reply"): return "pound"
    if role == "reply": return None
    p = _pct(b.get("voice"))
    if p is None or abs(p) < BIG: return None
    if direction(b) == "down" or p < 0:
        return "facepalm" if b.get("shot") == "single" else "shrug"
    return "pump"


def emote_of(b):
    e = b.get("emote")
    # Grix gives his call by pushing his glasses up first ("Here's my call."), in his own close-up
    if b.get("role") == "verdict" and b.get("speaker") in GLASSES and b.get("shot") == "single": return "adjust"
    if e in EMOTES: return e                      # the script's own tag first
    d = dry_move(b)                               # Fenwick's own: a head shake on a crash, a finger on a patch note
    if d: return d
    m = mood_move(b)                              # then a big gain, a crash or a raid line
    if m: return m
    if b.get("role") == "story": return None      # other stories keep their word gestures
    return fallback(b)


def _bare(w):
    return re.sub(r"[^a-z0-9']", "", str(w).lower()).strip("'")


def landing(b, emote, t0, t1):
    """When the emote lands (seconds) inside [t0, t1], the part of the line the body is on screen, or None."""
    before, after, _ = SPAN[emote]
    ws = [(float(w0), float(w1), w) for w0, w1, w in b.get("words") or []]
    lo, hi = t0 + before - 0.25, t1 - after + 0.35
    if hi < lo: return None
    if b.get("role") == "sign" and emote in ("salute", "bow") and ws:
        cand = [ws[-1][0] - LEAD]
    elif emote in START:
        first = ws[0][0] if ws else float(b.get("vstart", b["start"]))
        cand = [first + 0.12, first + 0.35]
    else:
        figs = [w0 - LEAD for w0, w1, w in ws if FIGURE.search(w)]
        longest = sorted([x for x in ws[: max(1, int(len(ws) * .75))] if len(_bare(x[2])) >= 4],
                         key=lambda x: (-len(_bare(x[2])), x[0]))
        cand = figs + [w0 - LEAD for w0, w1, w in longest[:2]] + [(t0 + t1) / 2]
    for c in cand:
        if lo <= c <= hi: return round(max(c, t0 + before - 0.25), 3)
    return None


def plan(meta, anchors=None, seated=SEATED, avoid=()):
    """[{anchor, emote, land, start, end, index, why}] in show order. meta: the show's timeline.json. anchors: the goblins
    in the show (default: every speaker). avoid: (start, end, anchor) windows already taken (habits, coin flip)."""
    import show_habits as SH
    beats = meta.get("timeline") or []
    vis = SH.on_screen(beats)
    anchors = set(anchors or {b["speaker"] for b in beats})
    seed = meta.get("seed", 7)
    rnd = random.Random("emotes|%s" % seed)
    last, used, out = {}, {}, []
    flat = MG.flat_windows(beats); vis = {**vis, **{k: w[:2] for k, w in flat.items()}}   # his shrug on a flat index card
    for k, b in enumerate(beats):
        a = b.get("speaker")
        if a not in anchors or a not in seated or k not in vis: continue
        want = emote_of(b)
        if want == "point" and b.get("role") in ("toss", "handoff"): want = "nod"   # point aims at the viewer, not the partner
        sign = sign_options(meta, b)                  # Grix's goodbye goes round the sign-off moves (roadmap M8)
        if sign: want = sign[0]
        new = None if sign else "shrug" if k in flat else MG.extra(meta, b, want)   # roadmap item 49
        want = want or new
        if want is None: continue
        why = ("sign-off rotation" if sign else "script" if b.get("emote") == want
               else "story" if mood_move(b) == want or want == "adjust" else "role %s" % b.get("role"))
        options = sign or [want] + [x for x in ALTERNATES.get(want, ()) if x != want]
        if k in flat: options = ["shrug"]
        elif new and new != want: options = [new] + options
        t0, t1 = vis[k]
        pick = None
        for e in options:
            if not sign and (e == last.get(a) or used.get(e, 0) >= MOST_PER_SHOW): continue
            if e in FACE_TOUCH and b.get("shot") != "single": continue
            land = (sign_landing(b, e, t0, t1) if sign else flat[k][2] if k in flat else MG.bite_landing(b, t0, t1) if e == "bite"
                    else landing(b, e, t0, t1))
            if land is None: continue
            s, f = land - SPAN[e][0], land + SPAN[e][1]
            if any(a2 == a and s < e2 + 0.15 and f > s2 - 0.15 for s2, e2, a2 in avoid): continue
            if any(o["anchor"] == a and s < o["end"] + 0.2 for o in out if o["end"] > s - 1): continue
            pick = dict(anchor=a, emote=e, land=land, start=round(s, 3), end=round(f, 3), index=k,
                        why="item 49" if e == new else why if e == want else "%s, instead of %s" % (why, want))
            break
        if pick is None: continue
        out.append(pick); last[a] = pick["emote"]; used[pick["emote"]] = used.get(pick["emote"], 0) + 1
    out.sort(key=lambda o: o["start"])
    rnd.random()
    return MG.force(meta, out, [a for a in anchors if a in seated]) if MG.on() and MG.forced() else out


# ----------------------------------------------------------------------------- Blender

def _heads(H):
    """(centre, radius) of the head in armature space, measured from the skin weighted to the head bone (ears left out:
    they are the far points, so the 60th percentile of the distances is used)."""
    import bpy
    from mathutils import Vector
    rig = H.rig; hb = rig.pose.bones.get("head")
    if hb is None: return None
    c = hb.head.lerp(hb.tail, .45)
    face = next((o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == rig and o.data.shape_keys), None)
    if face is None: return c, (hb.tail - hb.head).length * .6
    g = face.vertex_groups.get("head")
    if g is None: return c, (hb.tail - hb.head).length * .6
    inv = rig.matrix_world.inverted() @ face.matrix_world
    d = []
    for v in face.data.vertices:
        for gg in v.groups:
            if gg.group == g.index and gg.weight > .6:
                d.append(((inv @ v.co) - c).length); break
    d.sort()
    return c, (d[int(len(d) * .6)] if d else (hb.tail - hb.head).length * .6)


def _clear_head(H, spec, centre, radius, keep=1.0):
    """Push each hand's target away from the head until its finger joints stay outside radius*keep (no hand in a face)."""
    import grix_motion as GM
    from mathutils import Vector
    for _ in range(6):
        pose = H.pose(spec); H.apply(pose)
        worst = {}
        for s in spec:
            pts = [H.rig.pose.bones[f"wrist.{s}"].head] + [b.tail for b in H.rig.pose.bones
                                                             if b.name.endswith("." + s) and b.name.startswith("finger")]
            worst[s] = min((p - centre).length for p in pts)
        H.apply(H.rest)
        bad = {s: w for s, w in worst.items() if w < radius * keep}
        if not bad: return spec
        for s in bad:
            t = spec[s]["target"]; away = (t - centre); away.z = max(0.0, away.z) * .3
            away = away.normalized() if away.length > 1e-6 else Vector((1 if s == "L" else -1, -1, 0)).normalized()
            spec[s] = dict(spec[s], target=t + away * (radius * keep - bad[s] + .01 * H.arm[s]))
    return spec


# Standing goblin at the wall (roadmap A4): stand_wall.check found the poses that touch the body sinking into it on Zip
# (Dec 22, stage run 50933073543): salute's fingers in the brow, think's fist in the mouth, the bow's hand inside the
# chest. Each such pose moves its hand along its own way out (goblin space: +x his left, -y forward, +z up; "out" is
# away from the middle on the hand's own side) a step at a time until no hand skin is inside the body or head skin,
# then CLEAR_EXTRA steps more, so the overshoot and the bow's chest tip do not carry it back in.
STAND_PUSH = {"salute": (.55, -.8, .1), "saluteOff": (.55, -.8, 0), "think": (.1, -.85, -.5), "heart": (0, -1, .05)}
# M5: the facepalm's palm straight forward off the brow (and its lift-off with it), the pump's low fist out and forward
# off the hip it is yanked down to.
STAND_PUSH.update({"facepalm": (.15, -1, .05), "facepalmVia": (.15, -1, .05), "pumpDown": (.6, -.75, .15)})
CLEAR_STEP, CLEAR_STEPS, CLEAR_EXTRA = .02, 20, 2      # step in arm lengths, most steps, extra steps once clear
EXTRA = {"think": 5}     # think holds the fist under the chin while the head tips down 4 degrees and turns to the speaker
EXTRA["facepalm"] = 1     # the palm rests on the brow: one step clear of the skin, not a hand's width in front of it
# The hanging arm swings up to a pose on the body and back down by blending each bone's rotation, which sweeps the hand
# through the belly (Dec 22 checks: the bow's wind-up and return). Standing, these emotes come and go by a pose held off
# the body (`via`, the pose pushed VIA_OUT arm lengths further along its way out): the wind-up aims at it and the arm
# passes it on the way home.
STAND_VIA = {"bow": ("heart", "heartOff"), "think": ("think", "thinkOff")}
STAND_VIA["facepalm"] = ("facepalm", "facepalmVia")   # M5: up to the brow and away from it in front of the face
VIA_OUT = .16
# ... and between the hanging rest and the via pose the hand first swings forward off the thigh ("lift": the wrist a
# quarter arm in front of where it hangs and a little up, the hand still relaxed), instead of sweeping across the hip.
LIFT = (.03, -.25, .10)     # x (share of shoulder width, out), y (arm lengths, forward), z (arm lengths, up)


def push_dir(push, side):
    """A STAND_PUSH direction for one hand, its x mirrored for the right hand, normalised."""
    x, y, z = push; x = x if side == "L" else -x
    n = math.sqrt(x * x + y * y + z * z) or 1.0
    return (x / n, y / n, z / n)


def clear_loop(count, move, steps=CLEAR_STEPS, extra=CLEAR_EXTRA):
    """Move a pose out of the body: count(k) -> skin points inside after k steps; returns (steps taken, counts seen).
    Stops `extra` steps after the first clear count, or at `steps`."""
    seen = []; clear_at = None
    for k in range(steps + 1):
        n = count(k); seen.append(n)
        if n == 0 and clear_at is None: clear_at = k
        if clear_at is not None and k >= clear_at + extra: return k, seen
        if k < steps: move(k + 1)
    return steps, seen


def _clear_body(H, body, spec, push, name):
    from mathutils import Vector
    start = {s: h["target"].copy() for s, h in spec.items()}
    cur = dict(spec)

    def move(k):
        for s in cur:
            d = Vector(push_dir(push, s)) * (CLEAR_STEP * H.arm[s] * k)
            cur[s] = dict(cur[s], target=start[s] + d)

    def count(k):
        return body.inside(H, H.pose(cur))
    k, seen = clear_loop(count, move, extra=EXTRA.get(name, CLEAR_EXTRA))
    print("EMOTE body clear %s: %d steps, inside %s" % (name, k, seen), flush=True)
    return cur


class _BodyCheck:
    """stand_wall.check's hand test on one goblin: hand skin (wrist, fingers, palm, forearm end) of the face mesh
    inside the body, suit or head skin (spine, pelvis, neck, clavicle, chest, thighs, root, head), within 4 cm."""
    HAND = ("wrist", "finger", "metacarpal", "lowerarm02")
    TORSO = ("spine", "pelvis", "neck", "clavicle", "breast", "upperleg", "root", "head")

    def __init__(self, rig):
        import bpy
        self.rig = rig
        self.objs = [o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == rig and not o.hide_render]
        self.base = next((o for o in self.objs if o.data.shape_keys and "viseme_PP" in o.data.shape_keys.key_blocks),
                         next((o for o in self.objs if o.data.shape_keys), None))
        self.masks = {o.name: (self._mask(o, self.HAND), self._mask(o, self.TORSO)) for o in self.objs}

    @staticmethod
    def _mask(o, prefixes, thr=.5):
        idx = {g.index for g in o.vertex_groups if g.name.split(".")[0].startswith(prefixes)}
        if not idx: return None
        return [sum(g.weight for g in v.groups if g.group in idx) >= thr for v in o.data.vertices]

    def inside(self, H, pose):
        import bpy
        from mathutils.bvhtree import BVHTree
        if self.base is None: return 0
        H.apply(pose)
        off = []
        for o in self.objs:
            for m in o.modifiers:
                if m.type != "ARMATURE" and m.show_viewport: m.show_viewport = False; off.append(m)
        try:
            bpy.context.view_layer.update()
            dg = bpy.context.evaluated_depsgraph_get(); hand, obst = [], []
            for o in self.objs:
                hm, tm = self.masks[o.name]
                ev = o.evaluated_get(dg); me = ev.to_mesh(); mw = o.matrix_world
                vs = [mw @ v.co for v in me.vertices]
                if hm and o is self.base: hand += [vs[i] for i, f in enumerate(hm) if f and i < len(vs)]
                if tm and len(tm) == len(me.vertices):
                    polys = [list(pl.vertices) for pl in me.polygons if all(tm[i] for i in pl.vertices)]
                    if polys: obst.append(BVHTree.FromPolygons(vs, polys))
                ev.to_mesh_clear()
        finally:
            for m in off: m.show_viewport = True
            H.apply(H.rest)
        n = 0
        for v in hand[::2]:
            for bvh in obst:
                hit = bvh.find_nearest(v)
                if hit[0] is not None and hit[3] < .04 and (v - hit[0]).dot(hit[1]) < -1e-4: n += 1
        return n


def library(H, cam=None, standing=False):
    """Emote poses for this goblin, measured from the rig (as hand_polish.library). Returns {name: local quaternions}.
    standing: a goblin at the screen wall (Zip): poses that touch the body (salute, think, the bow's hand on the heart)
    are also pushed clear of his own skin with stand_wall.check's test (roadmap A4)."""
    import hand_polish as HP
    from mathutils import Vector
    # Hands.pose() solves by setting bone matrices, which also writes each bone's scale; hundreds of solves (the fits
    # below) let float error pile up until a finger tip is scaled by thousands and the mesh shatters (Dec 22 test).
    # Every solve here starts from, and leaves, the bones' own location and scale.
    keep = {pb.name: (pb.location.copy(), pb.scale.copy()) for pb in H.rig.pose.bones}
    def reset():
        for n, (loc, sc) in keep.items():
            pb = H.rig.pose.bones[n]; pb.location = loc; pb.scale = sc
    solve = H.pose
    def pose(spec):
        reset(); out = solve(spec); reset(); return out
    H.pose = pose
    try:
        return _library(H, cam, HP, Vector, _BodyCheck(H.rig) if standing else None)
    finally:
        H.pose = solve; reset()


def _library(H, cam, HP, Vector, body=None):
    lib = {"rest": H.rest}
    A = sum(H.arm.values()) / max(1, len(H.arm)); sw = H.sw
    desk = sum(H.rest_wrist[s].z for s in H.rest_wrist) / max(1, len(H.rest_wrist))
    mid = H.chest
    side = lambda s: 1 if s == "L" else -1
    head = _heads(H)
    centre, radius = head if head else (H.chin, .1 * A)
    # Heights are shares of desk -> jaw, the bottom of the face: a goblin's big head hangs low (Grix's head bone is
    # scaled 1.48), so "chin height" from the neck put hands over his mouth in the first test stills.
    jaw = min(H.chin.z, centre.z - radius * 1.25); rise = max(.05 * A, jaw - desk)
    out_x = lambda share: max(share * sw, abs(centre.x) + radius * 1.45)   # beside the head, not in front of it
    fist = dict(curl=(1.05, 1.15, 1.2, 1.25), thumb=.6)
    R = "R" if "R" in H.shoulder else next(iter(H.shoulder))
    x = side(R)

    def fit(name, spec, keep=1.0, gap=0.0, wide=False):
        """wide: a big move (cheer, flex, wave) may leave a tight close-up a little; pulling it into the frame would
        pull the hand in front of the face, so only the head is kept clear."""
        spec = _clear_head(H, spec, centre, radius, keep)
        push = STAND_PUSH.get(name, STAND_PUSH.get(name[:-3]) if name.endswith("Off") else None) if body is not None else None
        if push: spec = _clear_body(H, body, spec, push, name)
        pose = HP._fit(H, name, spec, None if wide else cam, margin=.04, gap=gap)
        if push and body.inside(H, pose):      # the framing pass pulled a hand back in: clear it again
            spec = _clear_body(H, body, spec, push, name); pose = H.pose(spec)
        return pose

    # cheer: fist at chin height in front of the shoulder, forearm up, then pumped down a little and up again
    up = dict(target=Vector((x * .70 * sw, mid.y - .40 * A, desk + .78 * rise)), pole=Vector((x, .2, -1)),
              along=Vector((x * .1, -.25, 1)), normal=Vector((-x, -.2, 0)), **fist)
    lib["cheerUp"] = fit("cheerUp", {R: up}, keep=1.3, wide=True)
    lib["cheerDown"] = fit("cheerDown", {R: dict(up, target=up["target"] - Vector((0, 0, .14 * rise)))}, keep=1.3, wide=True)
    # flex: both fists up beside the head, elbows out and down (a goblin "look at these arms")
    lib["flexA"] = fit("flexA", {s: dict(target=Vector((side(s) * out_x(.98), mid.y - .10 * A, desk + .92 * rise)),
                                         pole=Vector((side(s), .3, -.35)), along=Vector((side(s) * -.15, -.1, 1)),
                                         normal=Vector((-side(s), -.1, 0)), **fist) for s in H.shoulder}, keep=1.35, wide=True)
    lib["flexB"] = {b: q.slerp(lib["rest"][b], .12) for b, q in lib["flexA"].items()}
    # wave: hand raised beside the shoulder, palm to the viewer, waggling at the wrist
    wv = dict(target=Vector((x * out_x(.88), mid.y - .38 * A, desk + 1.15 * rise)), pole=Vector((x, .3, -1)),
              along=Vector((x * .25, -.1, 1)), normal=Vector((0, -1, 0)), curl=(.04, .05, .08, .12), thumb=.05)
    lib["waveA"] = fit("waveA", {R: wv}, keep=1.35, wide=True)
    lib["waveB"] = fit("waveB", {R: dict(wv, along=Vector((-x * .22, -.1, 1)))}, keep=1.35, wide=True)
    # salute: two fingers to the brow, outside the glasses/monocle, then flicked off to the side
    hb = H.rig.pose.bones.get("head")
    brow = hb.head.lerp(hb.tail, .62) if hb else H.chin + Vector((0, 0, .3 * A))
    sal = dict(target=brow + Vector((x * (radius * .95), -radius * .55, -.02 * A)), pole=Vector((x, .1, -1)),
               along=Vector((-x * .6, -.2, .55)), normal=Vector((0, -.4, -1)), curl=(0, 0, .9, 1.0), thumb=.5)
    lib["salute"] = fit("salute", {R: sal}, keep=1.0)
    lib["saluteOff"] = fit("saluteOff", {R: dict(sal, target=sal["target"] + Vector((x * .14 * A, -.12 * A, -.03 * A)),
                                                 along=Vector((-x * .1, -.5, .7)))}, keep=1.1)
    # point at the viewer: index finger to the lens at chest height, then a little poke
    pt = dict(target=Vector((x * .30 * sw, mid.y - .52 * A, desk + .55 * rise)), pole=Vector((x, .3, -1)),
              along=Vector((-x * .12, -1, .12)), normal=Vector((-x * .3, 0, -1)), curl=(0, 1.0, 1.1, 1.15), thumb=.6)
    lib["pointYou"] = fit("pointYou", {R: pt})
    lib["pointPoke"] = fit("pointPoke", {R: dict(pt, target=pt["target"] + Vector((0, -.07 * A, 0)))})
    # clap: hands apart, then together (a finger's width apart), palms facing
    finger = (H.rig.pose.bones["finger3-1.L"].head - H.rig.pose.bones["wrist.L"].head).length \
        if H.rig.pose.bones.get("finger3-1.L") else .05 * A
    def clap(gap_x):
        return {s: dict(target=Vector((side(s) * gap_x * sw, mid.y - .46 * A, desk + .62 * rise)), pole=Vector((side(s), .4, -1)),
                        along=Vector((-side(s) * .25, -.75, .6)), normal=Vector((-side(s), 0, .05)),
                        curl=(.08, .1, .14, .18), thumb=.15) for s in H.shoulder}
    lib["clapOpen"] = fit("clapOpen", clap(.34))
    lib["clapShut"] = fit("clapShut", clap(.10), gap=.25 * finger)
    # think: a loose fist under the chin (outside the jaw), the elbow down
    th = dict(target=Vector((x * .30 * radius, centre.y - radius * .95, jaw - radius * .22)), pole=Vector((x, .2, -1)),
              along=Vector((-x * .25, -.35, .9)), normal=Vector((-x * .4, 1, .2)), curl=(.75, .85, .95, 1.0), thumb=.45)
    lib["think"] = fit("think", {R: th}, keep=.92)
    # laugh: the hands lift a touch off the desk and slap back down; the shoulders and chest do the rest (layers)
    lift = {s: dict(target=H.rest_wrist[s] + Vector((0, -.04 * A, .16 * rise)), pole=Vector((side(s), .3, -1)),
                    along=Vector((side(s) * .2, -1, -.05)), normal=Vector((0, 0, -1)), curl=(.2, .25, .3, .35), thumb=.1)
            for s in H.shoulder}
    lib["laughUp"] = fit("laughUp", lift)
    # bow: the right hand flat on the chest (a seated bow with a hand on the heart), off the desk before the chest tips
    ht = dict(target=Vector((x * .05 * sw, mid.y - .20 * A, mid.z - .42 * A)), pole=Vector((x, .3, -1)),
              along=Vector((-x * .85, -.1, .45)), normal=Vector((0, 1, -.1)), curl=(.1, .12, .15, .2), thumb=.1)
    lib["heart"] = fit("heart", {R: ht})
    # pump: a fist at chest height in front, then yanked down and back to the ribs ("yes!"), elbow driving back
    # (first test: the fist only rose to the chest and read as a raised hand; now it starts at the shoulder and ends
    # low at the side with the elbow driven back)
    pu = dict(target=Vector((x * .62 * sw, mid.y - .40 * A, desk + .88 * rise)), pole=Vector((x, .5, -1)),
              along=Vector((x * .1, -.3, 1)), normal=Vector((-x, -.2, 0)), **fist)
    lib["pumpUp"] = fit("pumpUp", {R: pu})
    lib["pumpDown"] = fit("pumpDown", {R: dict(pu, target=Vector((x * .74 * sw, mid.y - .10 * A, desk + .22 * rise)),
                                               pole=Vector((x * .6, 1, -.6)), along=Vector((x * .05, -.55, .8)))})
    # facepalm: the palm flat on the brow above the eyes, fingers up over the forehead; the head tips into it (LAYER)
    fp_at = brow + Vector((x * radius * .12, -radius * 1.02, radius * .05))
    fp = dict(target=fp_at, pole=Vector((x, .1, -1)), along=Vector((-x * .35, -.15, 1)), normal=Vector((0, 1, .1)),
              curl=(.08, .1, .12, .16), thumb=.1)
    lib["facepalm"] = fit("facepalm", {R: fp}, keep=.97)
    lib["facepalmOff"] = fit("facepalmOff", {R: dict(fp, target=fp_at + Vector((x * .05 * A, -.08 * A, -.04 * A)))}, keep=1.05)
    # pound: a fist on the chest over the heart, knocked twice (a raid leader rallying the guild)
    po_at = Vector((-x * .05 * sw, mid.y - .36 * A, mid.z - .22 * A))   # in front of the chest: .28 was inside Mags
    po = dict(target=po_at, pole=Vector((x, .35, -1)), along=Vector((-x, -.1, .15)), normal=Vector((0, .6, -.8)),
              curl=(1.3, 1.4, 1.45, 1.5), thumb=.85)
    lib["poundIn"] = fit("poundIn", {R: po})
    lib["poundOut"] = fit("poundOut", {R: dict(po, target=po_at + Vector((0, -.09 * A, .02 * A)))})
    # finger (roadmap M9, Fenwick on a patch note): the right hand up beside the head, the index finger straight up and the
    # palm to the viewer, the other fingers curled, then a small lift of the finger ("note this")
    fg_at = Vector((x * out_x(.82), mid.y - .30 * A, desk + .95 * rise))
    fg = dict(target=fg_at, pole=Vector((x, .3, -1)), along=Vector((x * .05, -.15, 1)), normal=Vector((0, -1, 0)),
              curl=(0, 1.1, 1.2, 1.25), thumb=.7)
    lib["fingerUp"] = fit("fingerUp", {R: fg}, keep=1.3)
    lib["fingerTap"] = fit("fingerTap", {R: dict(fg, target=fg_at + Vector((0, 0, .035 * A)))}, keep=1.3)
    # adjust: the index finger pushes the glasses up by the hinge beside the right eye (from the front the hand stays
    # beside the face; at the bridge the forearm hid his mouth and nose in the first test still)
    eb = H.rig.pose.bones.get("eye." + R)
    eye = eb.head.copy() if eb else Vector((x * radius * .35, centre.y - radius * .8, brow.z - radius * .2))
    ad_at = eye + Vector((x * radius * .42, -radius * .05, radius * .02))
    ad = dict(target=ad_at, pole=Vector((x, .1, -1)), along=Vector((-x * .15, -.1, 1)), normal=Vector((-x, -.1, 0)),
              curl=(0, 1.1, 1.2, 1.25), thumb=.7)
    lib["adjust"] = fit("adjust", {R: ad}, keep=.9)
    lib["adjustUp"] = fit("adjustUp", {R: dict(ad, target=ad_at + Vector((0, 0, .02 * A)))}, keep=.9)
    # tip (roadmap M8): the right hand comes up off the desk, index and middle finger together and straight, the others
    # curled, fingertips up, then flicked forward to the lens (a casual two-finger "so long")
    tp_at = H.rest_wrist[R] + Vector((x * .06 * sw, -.12 * A, .42 * rise))
    tp = dict(target=tp_at, pole=Vector((x, .3, -1)), along=Vector((-x * .12, -.35, 1)), normal=Vector((0, -1, .1)),
              curl=(0, 0, 1.05, 1.15), thumb=.65)
    lib["tipUp"] = fit("tipUp", {R: tp}, keep=1.2)
    lib["tipOff"] = fit("tipOff", {R: dict(tp, target=tp_at + Vector((x * .05 * A, -.10 * A, -.03 * A)),
                                           along=Vector((-x * .05, -1, .5)))}, keep=1.2)
    # seeyou (roadmap M8): "see you": the index finger points at the lens with the arm out at shoulder height, a little
    # higher and further out than "point", one small poke, and a wink (FACE)
    sy_at = Vector((x * .34 * sw, mid.y - .62 * A, desk + .68 * rise))
    sy = dict(target=sy_at, pole=Vector((x, .3, -1)), along=Vector((-x * .15, -1, .2)), normal=Vector((-x * .3, 0, -1)),
              curl=(0, 1.0, 1.1, 1.15), thumb=.6)
    lib["seeYou"] = fit("seeYou", {R: sy})
    lib["seeYouPoke"] = fit("seeYouPoke", {R: dict(sy, target=sy_at + Vector((0, -.06 * A, .01 * A)))})
    if body is not None:   # standing: the off-the-body poses the arm comes and goes by (STAND_VIA, LIFT)
        lift_spec = {R: dict(target=H.rest_wrist[R] + Vector((x * LIFT[0] * sw, LIFT[1] * A, LIFT[2] * A)),
                             pole=Vector((x, .3, -1)), along=Vector((x * .1, -.35, -1)), normal=Vector((-x, .1, 0)),
                             curl=(.2, .25, .3, .35), thumb=.15)}
        lib["lift"] = fit("lift", lift_spec)
        for pose_name, via in STAND_VIA.values():
            src = {"heart": {R: ht}, "think": {R: th}, "facepalm": {R: fp}}[pose_name]
            spec = {s: dict(h, target=h["target"] + Vector(push_dir(STAND_PUSH[pose_name], s)) * (VIA_OUT * H.arm[s]))
                    for s, h in src.items()}
            lib[via] = fit(via, spec)
        if MG.on(): lib.update(MG.tap_poses(H, fit, R, A))
    # shrug and rub come from the polished library (hand_polish.library)
    return lib


# keyed sequences: (seconds after the landing, pose); the first entry is the arrival on the word
SEQ = {
    "cheer": [(0, "cheerUp"), (.16, "cheerDown"), (.32, "cheerUp"), (.62, "cheerUp")],
    "flex": [(0, "flexA"), (.2, "flexB"), (.38, "flexA"), (.7, "flexA")],
    "wave": [(0, "waveA"), (.17, "waveB"), (.34, "waveA"), (.51, "waveB"), (.68, "waveA")],
    "salute": [(0, "salute"), (.3, "salute"), (.5, "saluteOff")],
    "point": [(0, "pointYou"), (.14, "pointPoke"), (.3, "pointYou"), (.55, "pointYou")],
    "clap": [(-.14, "clapOpen"), (0, "clapShut"), (.14, "clapOpen"), (.28, "clapShut"), (.42, "clapOpen"),
             (.56, "clapShut"), (.68, "clapOpen")],
    "think": [(0, "think"), (.75, "think")],
    "bow": [(0, "heart"), (.5, "heart")],
    "laugh": [(0, "laughUp"), (.14, "rest"), (.3, "laughUp"), (.44, "rest")],
    "shrug": [(0, "shrug"), (.55, "shrug")],
    "rub": [(0, "rubA"), (.3, "rubB"), (.6, "rubA"), (.9, "rubB")],
    "pump": [(-.12, "pumpUp"), (0, "pumpDown"), (.4, "pumpDown")],
    "facepalm": [(0, "facepalm"), (.85, "facepalm"), (1.0, "facepalmOff")],
    "pound": [(0, "poundIn"), (.16, "poundOut"), (.32, "poundIn"), (.65, "poundIn")],
    "adjust": [(0, "adjust"), (.12, "adjustUp"), (.4, "adjustUp")],
}
# chest, shoulder and head layers: (bone, [(seconds after landing, pitch degrees, lift degrees)]); added on top of
# what is keyed (breathing, gaze, nods), the way show_react adds its nods. Pitch follows show_react: negative tips the
# head or chest forward (a nod), positive pulls it back (a laugh).
LAYER = {
    # small: every degree the chest tips forward carries the hands toward the desk (grix_motion._breathe)
    "bow": [("spine02", [(-.3, 0, 0), (0, -4, 0), (.45, -4, 0), (.9, 0, 0)]),
            ("spine03", [(-.3, 0, 0), (0, -3, 0), (.45, -3, 0), (.9, 0, 0)]),
            ("head", [(-.3, 0, 0), (0, -10, 0), (.45, -10, 0), (.9, 0, 0)])],
    "nod": [("head", [(-.1, 0, 0), (.1, -9, 0), (.28, 1, 0), (.45, -6, 0), (.7, 0, 0)]),
            ("spine03", [(-.1, 0, 0), (.1, -2, 0), (.45, -1.5, 0), (.7, 0, 0)])],
    "laugh": [("spine03", [(-.2, 0, 0), (0, 5, 0), (.15, 2, 0), (.3, 6, 0), (.45, 2, 0), (.6, 5, 0), (1.0, 0, 0)]),
              ("head", [(-.2, 0, 0), (0, 7, 0), (.3, 9, 0), (.6, 6, 0), (1.0, 0, 0)]),
              ("clavicle", [(-.2, 0, 0), (0, 0, 4), (.15, 0, 0), (.3, 0, 4), (.45, 0, 0), (.6, 0, 3), (.8, 0, 0)])],
    "shrug": [("clavicle", [(-.35, 0, 0), (0, 0, 7), (.55, 0, 6), (.85, 0, 0)])],
    "think": [("head", [(-.4, 0, 0), (0, -4, 0), (.75, -4, 0), (1.05, 0, 0)])],
    "cheer": [("spine03", [(-.3, 0, 0), (0, 3, 0), (.6, 2, 0), (.9, 0, 0)])],
    "flex": [("spine03", [(-.3, 0, 0), (0, 4, 0), (.7, 3, 0), (.95, 0, 0)])],
    "pump": [("spine03", [(-.2, 0, 0), (0, -3, 0), (.4, -2, 0), (.75, 0, 0)])],
    "facepalm": [("head", [(-.3, 0, 0), (0, -9, 0), (.4, -11, 0), (.85, -10, 0), (1.2, 0, 0)]),
                 ("spine03", [(-.3, 0, 0), (0, -3, 0), (.85, -3, 0), (1.2, 0, 0)])],
    "pound": [("head", [(-.3, 0, 0), (0, 5, 0), (.65, 4, 0), (.95, 0, 0)]),
              ("spine03", [(-.3, 0, 0), (0, 3, 0), (.65, 2, 0), (.95, 0, 0)])],
    "adjust": [("head", [(-.3, 0, 0), (0, 2, 0), (.4, 2, 0), (.85, 0, 0)])],
}


# Faces that go with the moves (roadmap A6): shape-key offsets at full strength, eased in just before the landing and out
# at the end, added on top of the lip sync and the mood like show_react's reactions. No jaw or viseme keys: the mouth
# keeps talking. Keys a face does not have are skipped.
FACE = {
    "cheer": {"mouthSmileLeft": .45, "mouthSmileRight": .45, "cheekSquintLeft": .3, "cheekSquintRight": .3,
              "Grix_Happy": .4, "Grix_EarPerk": .6},
    "laugh": {"Grix_Laughing": .55, "eyeSquintLeft": .35, "eyeSquintRight": .35, "cheekSquintLeft": .4,
              "cheekSquintRight": .4, "Grix_Happy": .3, "Grix_EarPerk": .4},
    "flex": {"Grix_Smug": .5, "browDownLeft": .15, "browDownRight": .15},
    "think": {"browDownLeft": .28, "browInnerUp": .2, "eyeSquintLeft": .22, "mouthPressLeft": .15, "mouthPressRight": .15},
    "clap": {"mouthSmileLeft": .3, "mouthSmileRight": .3, "Grix_Happy": .3},
    "wave": {"mouthSmileLeft": .3, "mouthSmileRight": .3, "Grix_Happy": .25, "Grix_EarPerk": .4},
    "salute": {"Grix_Smug": .35, "browOuterUpRight": .15},
    "bow": {"mouthSmileLeft": .2, "mouthSmileRight": .2},
    "shrug": {"browInnerUp": .35, "browOuterUpLeft": .25, "browOuterUpRight": .25, "mouthStretchLeft": .12,
              "mouthStretchRight": .12},
    "rub": {"Grix_Smug": .45, "eyeSquintLeft": .15, "eyeSquintRight": .15},
    "point": {"browOuterUpLeft": .2, "mouthSmileLeft": .2, "mouthSmileRight": .2},
    "nod": {"mouthSmileLeft": .15, "mouthSmileRight": .15},
    "pump": {"mouthSmileLeft": .45, "mouthSmileRight": .45, "Grix_Happy": .35, "Grix_EarPerk": .5, "cheekSquintLeft": .25,
             "cheekSquintRight": .25},
    # negative offsets take the show's grin off for the moment (the face keys clamp at 0)
    "facepalm": {"eyeBlinkLeft": .55, "eyeBlinkRight": .55, "browInnerUp": .3, "mouthFrownLeft": .3, "mouthFrownRight": .3,
                 "Grix_Happy": -.6, "Grix_Smug": -.4, "Grix_Laughing": -.5, "mouthSmileLeft": -.5, "mouthSmileRight": -.5},
    "pound": {"browDownLeft": .3, "browDownRight": .3, "mouthPressLeft": .15, "mouthPressRight": .15},
    "adjust": {"Grix_Smug": .35, "eyeSquintLeft": .15, "eyeSquintRight": .15},
}
FACE_IN, FACE_OUT = .25, .35

# the sign-off moves (roadmap M8): keyed sequences, a small dip of the head, and their faces (a smug grin; a wink)
SEQ.update({"tip": [(0, "tipUp"), (.18, "tipOff"), (.45, "tipOff")],
            "seeyou": [(0, "seeYou"), (.14, "seeYouPoke"), (.3, "seeYou"), (.6, "seeYou")]})
LAYER.update({"tip": [("head", [(-.2, 0, 0), (0, -4, 0), (.4, -3, 0), (.8, 0, 0)])],
              "seeyou": [("head", [(-.2, 0, 0), (.05, 3, 0), (.5, 2, 0), (.85, 0, 0)]),
                         ("spine03", [(-.3, 0, 0), (0, -2, 0), (.6, -2, 0), (.85, 0, 0)])]})
FACE.update({"tip": {"Grix_Smug": .4, "mouthSmileLeft": .3, "mouthSmileRight": .3, "browOuterUpRight": .12},
             "seeyou": {"eyeBlinkLeft": .7, "cheekSquintLeft": .3, "mouthSmileLeft": .4, "mouthSmileRight": .3,
                        "Grix_Happy": .3, "Grix_EarPerk": .4}})


def face_arrays(events, total, fps=FPS):
    """{(anchor, shape key): offset per frame} for the events' faces (plain Python, tested)."""
    n = 1 + round(total * fps); out = {}
    for ev in events:
        keys = FACE.get(ev["emote"]) or {}
        s, e, land = ev["start"], ev["end"], ev["land"]
        a, b = land - FACE_IN, max(land + .2, e - FACE_OUT)
        for i in range(max(0, int(a * fps)), min(n, int(math.ceil(e * fps)) + 1)):
            t = i / fps
            if t <= a or t >= e: w = 0.0
            elif t < land: u = (t - a) / FACE_IN; w = u * u * (3 - 2 * u)
            elif t < b: w = 1.0
            else: u = (e - t) / max(1e-6, e - b); w = u * u * (3 - 2 * u)
            if w <= 0: continue
            for k, v in keys.items():
                arr = out.setdefault((ev["anchor"], k), [0.0] * n); arr[i] += v * w
    return out


# Fenwick's dry moves (roadmap M9): the finger's keys, the head shake as a turn about the neck (YAW_LAYER: (bone,
# [(seconds after landing, yaw degrees)]), slow: three swings over about a second), and their faces.
MORE += DRY_MOVES
SPAN.update({"headshake": (.15, 1.25, False), "finger": (.4, .9, True)})
ALTERNATES.update({"headshake": ("shrug",), "finger": ("point", "nod")})
SEQ.update({"finger": [(0, "fingerUp"), (.15, "fingerTap"), (.3, "fingerUp"), (.7, "fingerUp")]})
LAYER.update({"headshake": [("head", [(-.15, 0, 0), (.15, -3, 0), (.95, -3, 0), (1.25, 0, 0)])],
              "finger": [("head", [(-.3, 0, 0), (0, 2.5, 0), (.6, 2, 0), (.9, 0, 0)])]})
YAW_LAYER = {"headshake": [("head", [(-.15, 0), (.2, 5.5), (.55, -5.5), (.9, 4), (1.25, 0)])]}
FACE.update({"headshake": {"browDownLeft": .25, "browDownRight": .25, "browInnerUp": .2, "mouthPressLeft": .2,
                           "mouthPressRight": .2, "eyeSquintLeft": .12, "eyeSquintRight": .12, "Grix_Happy": -.3},
             "finger": {"browOuterUpLeft": .35, "browOuterUpRight": .1, "mouthPressLeft": .12, "mouthPressRight": .12}})


# Roadmap item 49 (more_gestures.py): the coin bite and the tap at the wall.
MORE += tuple(MG.SPAN)
SPAN.update(MG.SPAN); SEQ.update(MG.SEQ); FACE.update(MG.FACE)
ALTERNATES.update({"bite": ("adjust",), "tap": ("pump",)})
FACE_TOUCH += ("bite",)


def yaw_arrays(events, total, fps=FPS):
    """{(anchor, bone): yaw per frame} for the head shakes (plain Python, tested)."""
    n = 1 + round(total * fps); out = {}
    for ev in events:
        for bone, pts in YAW_LAYER.get(ev["emote"], []):
            yaw = out.setdefault((ev["anchor"], bone), [0.0] * n)
            pts3 = [(t, y, 0.0) for t, y in pts]
            for i in range(max(0, int((ev["land"] + pts[0][0]) * fps)), min(n, int((ev["land"] + pts[-1][0]) * fps) + 2)):
                yaw[i] += _layer_curve(pts3, i / fps - ev["land"])[0]
    return out


# Idle life (roadmap A9): between moves the goblins only breathed. Two small layers, seeded per show and goblin:
# a slow weight shift (the chest turns a degree or two and back over several seconds) the whole show, and while someone
# else talks for a while, a short glance down at the desk (as at notes) now and then. Gaze (show_gaze) still points the
# eyes and head at the speaker the rest of the time.
IDLE = dict(sway_deg=1.6, sway_period=(6.5, 9.5), glance_every=(6.0, 9.0), glance_deg=-7.0, glance_len=1.0, min_listen=3.5)


def idle_arrays(meta, anchors, total, fps=FPS, busy=()):
    """{(anchor, bone): (yaw per frame, pitch per frame)}: weight shift on spine03, glances on the head. busy: the
    (start, end, anchor) of emotes, kept clear of glances (plain Python, tested)."""
    n = 1 + round(total * fps); out = {}
    beats = meta.get("timeline") or []
    for a in anchors:
        rnd = random.Random("idle|%s|%s" % (meta.get("seed", 7), a))
        per = rnd.uniform(*IDLE["sway_period"]); ph = rnd.uniform(0, 6.283)
        yaw = [IDLE["sway_deg"] * math.sin(2 * math.pi * i / fps / per + ph) * min(1.0, i / (fps * 1.5)) for i in range(n)]
        out[(a, "spine03")] = (yaw, [0.0] * n)
        pitch = [0.0] * n
        for b in beats:
            if b.get("speaker") == a: continue
            t0, t1 = float(b["start"]), float(b["start"]) + float(b["length"])
            if t1 - t0 < IDLE["min_listen"]: continue
            t = t0 + rnd.uniform(1.2, 2.2)
            while t + IDLE["glance_len"] < t1 - .4:
                if not any(x == a and t < e + .3 and t + IDLE["glance_len"] > s - .3 for s, e, x in busy):
                    for i in range(int(t * fps), min(n, int((t + IDLE["glance_len"]) * fps) + 1)):
                        u = (i / fps - t) / IDLE["glance_len"]
                        pitch[i] += IDLE["glance_deg"] * math.sin(math.pi * max(0.0, min(1.0, u)))
                t += rnd.uniform(*IDLE["glance_every"])
        out[(a, "head")] = ([0.0] * n, pitch)
    return out


# Hand to lap (roadmap M7, A9's last part, Dec 23): while someone else talks for a while, a seated goblin's hand leaves
# the desk for his lap (pulled back over the near edge of the counter, then down onto the thigh), rests there, and is back
# on the desk a second before his own next line. One hand, seeded per show and goblin; never over his emotes or the
# habit; at most LAP["most"] times a show each. Like the glances it is idle life, not a move on a word: it runs whether
# or not the camera is on him, so a room or two-shot simply finds him resting. Zip stands at the wall and keeps his
# hanging rest. Keys only. GOLDCANDLE_LAP=0 keeps both hands on the desk.
LAP = dict(min_listen=7.0, leave_after=1.2, back_before=1.0, travel=.65, min_hold=3.0, most=2)


def lap_on():
    return os.environ.get("GOLDCANDLE_LAP", "1") != "0"


def lap_plan(meta, anchors, busy=()):
    """[{anchor, side, start, down, up, end}] in show seconds: the hand leaves the desk at start, rests in the lap from
    down to up and is back on the desk at end, inside a stretch where others talk. busy: (start, end, anchor) windows of
    that goblin's own moves (emotes, the habit) the lap keeps clear of (plain Python, tested)."""
    if not lap_on(): return []
    beats = meta.get("timeline") or []
    if not beats: return []
    out = []
    for a in anchors:
        own = [(float(b.get("vstart", b["start"])), float(b["start"]) + float(b["length"])) for b in beats if b.get("speaker") == a]
        if not own: continue
        rnd = random.Random("lap|%s|%s" % (meta.get("seed", 7), a))
        n = 0
        # before his first line too, from the end of the open (the room shot where the team is shown first)
        open_end = next((float(b["start"]) + float(b["length"]) for b in beats if b.get("role") == "open"), 0.0)
        lead = [(open_end, open_end)] if open_end < own[0][0] else []
        for (s0, e0), (s1, e1) in zip(lead + own, own if lead else own[1:]):
            if n >= LAP["most"]: break
            if s1 - e0 < LAP["min_listen"]: continue
            start = e0 + LAP["leave_after"] + rnd.uniform(0, .9); down = start + LAP["travel"]   # out of step with the others
            end = s1 - LAP["back_before"]; up = end - LAP["travel"]
            if up - down < LAP["min_hold"]: continue
            if any(x == a and start - .3 < e and s < end + .3 for s, e, x in busy): continue
            out.append(dict(anchor=a, side=rnd.choice(("L", "R")), start=round(start, 3), down=round(down, 3),
                            up=round(up, 3), end=round(end, 3)))
            n += 1
    return sorted(out, key=lambda x: x["start"])


def _key_lap(scene, rig, H, lap):
    """Key one hand to the lap and back: over the near edge of the counter (wrist back and a little up), down onto the
    thigh, held, then the same way back to the resting pose that is keyed."""
    import show_habits as SH
    from mathutils import Vector
    s = lap["side"] if lap["side"] in H.shoulder else next(iter(H.shoulder))
    x = 1 if s == "L" else -1; A = H.arm[s]; W = H.rest_wrist[s]
    edge = H.pose({s: dict(target=W + Vector((x * .03 * A, .20 * A, .06 * A)), pole=Vector((x, .6, -.8)),
                           along=Vector((x * .1, -.8, -.3)), normal=Vector((0, 0, -1)), curl=(.25, .3, .35, .4), thumb=.15)})
    lap_pose = H.pose({s: dict(target=W + Vector((x * .05 * A, .30 * A, -.42 * A)), pole=Vector((x, .7, -.5)),
                               along=Vector((x * .1, -.65, -.55)), normal=Vector((x * .1, .1, -1)),
                               curl=(.35, .4, .45, .5), thumb=.2)})
    H.apply(H.rest)
    bones = [b for b in H.bones if b.endswith("." + s)]
    rest = {b: H.rest[b] for b in bones}
    fr = lambda t: 1 + round(t * FPS)
    win = SH._window(rig, bones, rest, fr(lap["start"]), fr(lap["end"]), scene.frame_end)
    if win is None: return dict(skipped="arm busy around the moment")
    f0, f1 = win
    SH._quiet(rig, bones, f0, f1)
    last = SH._start_signs(rig, bones, f0); sub = lambda p: {b: p[b] for b in bones}
    mid = (lap["start"] + lap["down"]) / 2; back = (lap["up"] + lap["end"]) / 2
    SH._key_pose(rig, sub(H.rest), max(f0, fr(lap["start"])), last)
    SH._key_pose(rig, sub(edge), fr(mid), last)
    SH._key_pose(rig, sub(lap_pose), fr(lap["down"]), last)
    SH._key_pose(rig, sub(lap_pose), fr(lap["up"]), last)
    SH._key_pose(rig, sub(edge), fr(back), last)
    SH._key_pose(rig, sub(H.rest), min(f1, fr(lap["end"])), last)
    return dict(side=s, frames=(f0, f1))


def _layer_curve(points, t):
    """Value of a layer's (time, pitch, lift) points at t, eased between them; 0 outside."""
    if t <= points[0][0] or t >= points[-1][0]: return 0.0, 0.0
    for (t0, p0, l0), (t1, p1, l1) in zip(points, points[1:]):
        if t0 <= t <= t1:
            u = (t - t0) / max(1e-6, t1 - t0); u = u * u * (3 - 2 * u)
            return p0 + (p1 - p0) * u, l0 + (l1 - l0) * u
    return 0.0, 0.0


def layer_arrays(events, total, fps=FPS):
    """{(anchor, bone): (pitch per frame, lift per frame)} for every layered emote (plain Python, tested)."""
    n = 1 + round(total * fps); out = {}
    for ev in events:
        for bone, pts in LAYER.get(ev["emote"], []):
            pitch, lift = out.setdefault((ev["anchor"], bone), ([0.0] * n, [0.0] * n))
            for i in range(max(0, int((ev["land"] + pts[0][0]) * fps)), min(n, int((ev["land"] + pts[-1][0]) * fps) + 2)):
                p, l = _layer_curve(pts, i / fps - ev["land"])
                pitch[i] += p; lift[i] += l
    return out


def _add_rotation(rig, bone, pitch, lift, n, side_w):
    """Add a pitch (about the anchor's left-right axis) to one bone's keys, frame by frame; for clavicles the lift turns
    each shoulder up (measured on the rig, like grix_motion._breathe)."""
    import show_gaze
    from mathutils import Vector
    if not any(pitch) and not any(lift): return False
    up = Vector((0, 0, 1))
    if any(pitch):
        return show_gaze._turn(rig, bone, [0.0] * n, pitch[:n], up, side_w, n)
    return False


def _clavicle_lift(rig, lift, n):
    """Shoulders up by `lift` degrees per frame (each clavicle about its own forward axis, sign measured on the rig)."""
    import bpy, show_gaze
    from mathutils import Vector, Quaternion
    done = []
    for s in ("L", "R"):
        pb = rig.pose.bones.get("clavicle.%s" % s)
        if pb is None: continue
        fcs = show_gaze._fcurves(rig, pb.name, pb)
        if any(f is None for f in fcs): continue
        w = rig.pose.bones.get("wrist.%s" % s)
        q0 = Quaternion([fc.evaluate(1) for fc in fcs])
        def wz(q):
            pb.rotation_quaternion = q; bpy.context.view_layer.update(); return pb.tail.z
        z0 = wz(q0); sign = 1.0 if wz(q0 @ Quaternion((0, 0, 1), math.radians(2))) > z0 else -1.0
        pb.rotation_quaternion = q0; bpy.context.view_layer.update()
        old = [[fc.evaluate(f) for f in range(1, n + 1)] for fc in fcs]
        new, prev = [], None
        for i in range(n):
            q = Quaternion((old[0][i], old[1][i], old[2][i], old[3][i]))
            if lift[i]: q = q @ Quaternion((0, 0, 1), math.radians(sign * lift[i]))
            if prev is not None and q.dot(prev) < 0: q.negate()
            new.append(q); prev = q
        for c, fc in enumerate(fcs):
            kp = fc.keyframe_points; kp.clear(); kp.add(n)
            co = []
            for i in range(n): co += [i + 1, new[i][c]]
            kp.foreach_set('co', co); kp.foreach_set('handle_left', co); kp.foreach_set('handle_right', co)
            for k in kp: k.interpolation = 'LINEAR'
            fc.update()
        done.append(pb.name)
    return done


def _key_seq(scene, rig, H, lib, ev, polished_lib, solved_rest=None, floor=1):
    import show_habits as SH
    import hand_polish as HP
    names = [p for _, p in SEQ.get(ev["emote"], [])]
    if not names: return dict(arms="none")
    pose_of = lambda p: lib.get(p) or polished_lib.get(p)
    if any(pose_of(p) is None for p in names): return dict(skipped="pose missing")
    ref = solved_rest or H.rest   # the rest the poses were solved from: a hand that stays there is not keyed
    sides = {b.rsplit(".", 1)[-1] for p in names if p != "rest" for b, q in pose_of(p).items()
             if b in ref and 1 - abs(q.dot(ref[b])) > 1e-4}
    # Both arms go quiet for the emote: the other hand rests instead of finishing a word gesture, so the move reads alone.
    bones = list(H.bones)
    rest = {b: H.rest[b] for b in bones}
    fr = lambda t: 1 + round(t * FPS)
    win = SH._window(rig, bones, rest, fr(ev["start"]), fr(ev["end"]), scene.frame_end)
    if win is None: return dict(skipped="arm busy around the moment")
    f0, f1 = win
    f0 = max(f0, floor)      # never reach back into this goblin's previous emote (its widened window ends there)
    SH._quiet(rig, bones, f0, f1)
    last = SH._start_signs(rig, bones, f0)
    sub = lambda p: {b: (pose_of(p)[b] if b.rsplit(".", 1)[-1] in sides else rest[b]) for b in bones}
    land = ev["land"]; before = SPAN[ev["emote"]][0]
    seq = SEQ[ev["emote"]]
    SH._key_pose(rig, sub("rest"), max(f0, 1, fr(land - before)), last)
    first = seq[0]
    # wind-up: the arm a third of the way there with the hand still relaxed, so nothing dips into the desk
    via = STAND_VIA.get(ev["emote"]) if ev.get("anchor") in STANDING else None
    via = via[1] if via and lib.get(via[1]) else None
    lift = lib.get("lift") if via else None
    aim = pose_of(via) if via else pose_of(first[1])
    if lift:   # standing: forward off the thigh first, then a third of the way on to the held-off pose
        prep = {b: lift[b].slerp(aim[b], .3) if not b.startswith(("finger", "metacarpal")) else rest[b] for b in bones}
        SH._key_pose(rig, sub("lift"), fr(land + first[0] - min(.3, before * .8)), last)
    else:
        prep = {b: rest[b].slerp(aim[b], .35) if not b.startswith(("finger", "metacarpal")) else rest[b] for b in bones}
    SH._key_pose(rig, prep, fr(land + first[0] - min(.22, before * .55)), last)
    over = HP.overshoot(rest, sub(first[1]), 1.05) if ev["emote"] not in ("clap", "think", "salute", "facepalm", "pound", "adjust", "bite", "tap") else sub(first[1])
    SH._key_pose(rig, over, fr(land + first[0]), last)
    for t, p in seq[1:]:
        SH._key_pose(rig, sub(p), fr(land + t), last)
    end = min(f1, fr(ev["end"]))
    home = max(end, fr(land + seq[-1][0]) + 6)
    if via:   # leave the body by the held-off pose and the lift, on the way home
        last_f = fr(land + seq[-1][0]); home = max(home, last_f + 12)
        SH._key_pose(rig, sub(via), last_f + (home - last_f) // 3, last)
        if lift: SH._key_pose(rig, sub("lift"), last_f + 2 * (home - last_f) // 3, last)
    SH._key_pose(rig, sub("rest"), home, last)
    return dict(side="".join(sorted(sides)), frames=(f0, max(f1, home)))


def apply_stage(scene, meta, rigs, cams=None, habits=None):
    """In show_stage.py, after the habits: key each line's emote on the goblin who says it. rigs: {id: (rig, face)};
    cams: {id: that goblin's close-up camera} (hands are kept inside it); habits: show_habits.apply_stage()'s report."""
    if not on():
        print('STAGE emotes: off (GOLDCANDLE_EMOTES=0)', flush=True); return dict(off=True)
    import grix_motion as GM, hand_polish as HP
    from mathutils import Vector
    avoid = []
    for c in (habits or {}).get("choices") or []:
        if c: avoid.append((c["start"], c["end"], c["anchor"]))
    try:      # and the seconds Grix's coin is up, whoever keyed it: a move over them leaves the coin flying alone (coin_check.py)
        import coin_check
        avoid += coin_check.windows(scene)
    except Exception as ex:
        print('STAGE emotes: coin not read: %r' % ex, flush=True)
    seated = tuple(a for a in SEATED + STANDING if a in rigs)
    events = keep_standing(plan(meta, list(rigs), seated, avoid))
    print('STAGE emotes: plan %s' % [(e["anchor"], e["emote"], e["land"], e["why"]) for e in events], flush=True)
    n = scene.frame_end; total = (n - 1) / FPS
    rep = dict(events=events, keyed=[])
    by = {}
    for e in events: by.setdefault(e["anchor"], []).append(e)
    for a, evs in by.items():
        rig = rigs[a][0]
        if rig is None or rig.type != 'ARMATURE': continue
        try:
            scene.frame_set(1)
            H = GM.Hands(rig)
            rest0 = H.rest                # the resting pose the show's own keys come back to
            cam = (cams or {}).get(a)
            # solved from the relaxed rest (hand_polish), as the show's gestures are; standing goblins keep their own rest
            pol = HP.library(H) if a not in STANDING else {"rest": rest0}
            lib = library(H, cam, standing=a in STANDING)
            # In the shared newsroom the desk is not the one the goblin was built at, so the emotes start from and come
            # home to the rest pose that is keyed, not one fitted again to a desk here.
            solved = pol["rest"]
            H.rest = rest0; lib["rest"] = rest0; pol = dict(pol, rest=rest0)
            floor = 1
            for e in evs:
                if not SPAN[e["emote"]][2]: rep["keyed"].append(dict(e, arms="none")); continue
                coin = None
                if e["emote"] == "bite":      # solved where his head is at that moment (more_gestures.py)
                    at = MG.quietest(MG.mouth_curve(rigs[a][1], n), e["land"]) - e["land"]   # in the breath, as his mouth moves
                    e.update({k: round(e[k] + at, 3) for k in ("start", "land", "end")})
                    poses, coin = MG.bite_poses(scene, rig, H, e["land"])
                    if poses is None: e["left_out"] = True; print('STAGE emote grix bite left out: %s' % coin, flush=True); continue
                    lib.update(poses)
                r = _key_seq(scene, rig, H, lib, e, pol, solved, floor)
                if coin is not None and "frames" in r: MG.bite_coin(scene, rig, e["land"], coin)
                if "frames" in r: floor = r["frames"][1] + 1
                rep["keyed"].append(dict(e, **r))
                print('STAGE emote %s %s at %.2f: %s' % (a, e["emote"], e["land"], r), flush=True)
            H.apply(H.rest)
        except Exception as ex:   # never lose a show over an emote
            import traceback; traceback.print_exc(); print('STAGE emotes %s skipped: %r' % (a, ex), flush=True)
    # faces (roadmap A6), on top of the lip sync and moods
    if os.environ.get("GOLDCANDLE_EMOTE_FACES", "1") != "0":
        import show_react
        per = {}
        faces = [e for e in events if not e.get("left_out")]
        for (a, k), arr in face_arrays(faces, total).items(): per.setdefault(a, {})[k] = arr[:n]
        for (a, k), arr in MG.teeth_arrays(faces, n).items():
            old = per.setdefault(a, {}).get(k); per[a][k] = [x + y for x, y in zip(old, arr)] if old else arr
        for a, offs in per.items():
            face = rigs[a][1] if a in rigs else None
            if face is None or not face.data.shape_keys: continue
            try:
                rep.setdefault("faces", {})[a] = show_react._add_face(face, offs, n)
            except Exception as ex:
                print('STAGE emotes face %s skipped: %r' % (a, ex), flush=True)
    # idle life (roadmap A9): weight shift and glances, on top of breathing and gaze
    if os.environ.get("GOLDCANDLE_IDLE", "1") != "0":
        import show_gaze
        from mathutils import Vector as V
        seated_here = [a for a in rigs if a in SEATED and rigs[a][0] is not None]
        idle = idle_arrays(meta, seated_here, total, busy=[(e["start"], e["end"], e["anchor"]) for e in events])
        for (a, bone), (yaw, pitch) in idle.items():
            rig = rigs[a][0]
            fwd = rig.matrix_world.to_3x3() @ V((0, -1, 0)); fwd.z = 0
            fwd = fwd.normalized() if fwd.length > 1e-6 else V((0, -1, 0))
            try:
                show_gaze._turn(rig, bone, yaw[:n], pitch[:n], V((0, 0, 1)), fwd.cross(V((0, 0, 1))).normalized(), n)
            except Exception as ex:
                print('STAGE emotes idle %s %s skipped: %r' % (a, bone, ex), flush=True)
    # hand to lap while others talk (roadmap M7), clear of this goblin's emotes and the habit
    if lap_on():
        taken = avoid + [(e["start"], e["end"], e["anchor"]) for e in events]
        laps = lap_plan(meta, [a for a in rigs if a in SEATED and rigs[a][0] is not None], taken)
        rep["laps"] = []
        for lp in laps:
            rig = rigs[lp["anchor"]][0]
            if rig.type != 'ARMATURE': continue
            try:
                scene.frame_set(1); H = GM.Hands(rig)
                r = _key_lap(scene, rig, H, lp); H.apply(H.rest)
                rep["laps"].append(dict(lp, **r))
                print('STAGE emote lap %s %s %.1f-%.1f s: %s' % (lp["anchor"], lp["side"], lp["start"], lp["end"], r), flush=True)
            except Exception as ex:
                print('STAGE emotes lap %s skipped: %r' % (lp["anchor"], ex), flush=True)
        scene.frame_set(1)
    # chest, head and shoulder layers on top of everything else
    arrays = layer_arrays(events, total)
    for (a, bone), (pitch, lift) in arrays.items():
        rig = rigs[a][0]
        fwd = rig.matrix_world.to_3x3() @ Vector((0, -1, 0)); fwd.z = 0   # the goblin's own forward, as show_react
        fwd = fwd.normalized() if fwd.length > 1e-6 else Vector((0, -1, 0))
        side = fwd.cross(Vector((0, 0, 1))).normalized()
        try:
            if bone == "clavicle": _clavicle_lift(rig, lift, n)
            else: _add_rotation(rig, bone, pitch, lift, n, side)
        except Exception as ex:
            print('STAGE emotes layer %s %s skipped: %r' % (a, bone, ex), flush=True)
    # Fenwick's slow head shake (roadmap M9): a turn about the world's up axis on top of the gaze
    import show_gaze
    for (a, bone), yaw in yaw_arrays(events, total).items():
        rig = rigs[a][0]
        fwd = rig.matrix_world.to_3x3() @ Vector((0, -1, 0)); fwd.z = 0
        fwd = fwd.normalized() if fwd.length > 1e-6 else Vector((0, -1, 0))
        try:
            show_gaze._turn(rig, bone, yaw[:n], [0.0] * n, Vector((0, 0, 1)), fwd.cross(Vector((0, 0, 1))).normalized(), n)
        except Exception as ex:
            print('STAGE emotes shake %s %s skipped: %r' % (a, bone, ex), flush=True)
    scene.frame_set(1)
    return rep
