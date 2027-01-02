"""GoldCandle Live: plan and compose the feels-live news show with the whole news team (private R&D).

Kevin picked "Feels-live show" (Dec 18 2026): one rendered show where Grix hosts and hands off to Zip (alerts),
Fenwick (Blizzard news) and Mags (raid prep), with banter, an on-air bug, a data clock, breaking banners and
multi-camera cuts. It is not a real livestream, it is free, and it posts only with Kevin's tap (publishing is not
wired here at all). The script comes from show_script.py, whose stories are produce.py's verified scene lines.

Each anchor is built in its own newsroom by the existing news-team pipeline (build_newsroom.sh with GC_ANCHOR) and
performs the whole show: their own lines lip-synced, everyone else's beats as "listen" (no mouth, small brow and
head reactions). Each anchor renders only the frames where they are on screen (render_ranges.py), and compose cuts
between them: quad box (cold open, sign-off), two-shot split (handoffs, reactions), single (stories) and chart
(card with the speaker in a bubble).

  python studio3d/show3d.py plan --episodes DIR --out SHOW
      DIR holds <kind>/episode.json (produce.py --plan-only). Writes the master timeline and mix, and per anchor
      SHOW/anchors/<id>/ (episode.json, timeline.json, voice16k.wav, dialog.txt, cams.json, ranges.json).
  python studio3d/show3d.py compose --plan SHOW --frames FRAMES --out show.mp4
      FRAMES/<id>/frame-NNNNN.png (15 fps index + 1) and FRAMES/<id>/shots.json from the renders.
  python studio3d/show3d.py compose --plan SHOW --stills STILLS --out animatic.mp4
      Same show with one still picture per anchor (STILLS/<id>.png): a quick animatic without Blender.
"""
from __future__ import annotations
import argparse, bisect, datetime as dt, functools, hashlib, json, math, os, pathlib, re, subprocess as sp, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "media")); sys.path.insert(0, str(HERE))
import broadcast_v2 as v2, figure_stamp as FS, goblin_audio, shows  # noqa: E402
import episode3d as e3  # noqa: E402
import countdown as CD  # noqa: E402  the corner clock to the reset or an event's end (ROADMAP P30i)
import show_delivery as D  # noqa: E402
import show_script as S  # noqa: E402
import show_fr as SF  # noqa: E402  the French weekly's script (media/french.py)
import french as FR  # noqa: E402
import script_polish as AP  # noqa: E402
import title_frame as TF  # noqa: E402
import rife_frames as RF  # noqa: E402
import card_desk as DESK  # noqa: E402  the desk under a card (ROADMAP P28, the empty lower third)
import next_tease as NT  # noqa: E402  the "Next" line under the ticker (ROADMAP P30h)
import track_record as TR  # noqa: E402

W, H, FPS, SR = v2.W, v2.H, v2.FPS, v2.SR
ANCHOR_FPS = 15
CAP = 90.0            # hard limit. The old 59 s cut-off was YouTube's former 60 s Shorts cap; Shorts now take up to 3
                      # minutes, so the show aims for show_script.BUDGET (about 75 s) and never runs past 90 s.
SEGMENT_SHOTS = ("single", "chart")
# The sign-off is about 2 s of speech (show_script.CLOSE, ROADMAP item 36) and holds 2.6 s at least: room for a short look at
# the team, then Grix alone with the subscribe card and his coin flip (grix_motion needs 1.82 s after the cut for the flip).
TAIL = {"story": 0.42, "sign": 0.35}
MIN_LEN = {"story": 2.2, "sign": 2.6, "open": 1.6, "hook": 1.8, "callback": 2.2}

# ----------------------------------------------------------------------------- plan

def _gap(prev, b):
    """Air before a beat: tight between the two voices of a handoff, more before a new story."""
    if prev is None: return 0.12          # the news first: no name card to wait for
    if b["role"] in ("reply", "react", "link"): return 0.12
    if b["role"] == "story" and prev["role"] == "story": return 0.3
    return 0.2


def line_key(b):
    """Cache key of one spoken line: who, what, and how it is delivered (show_delivery.py)."""
    d = json.dumps(b.get("delivery") or {}, sort_keys=True) if lively() else ""
    return hashlib.sha1((b["speaker"] + "|" + b["voice"] + ("|" + d if d not in ("", "{}") else "")).encode()).hexdigest()[:12]


def lively():
    """Lively delivery (ROADMAP item 19) is on unless GOLDCANDLE_LIVELY=off."""
    import os
    return os.environ.get("GOLDCANDLE_LIVELY", "on").strip().lower() != "off"


def _speak_all(beats, out, cache, lang="en"):
    """lang "fr": the French weekly, spoken with the French voices (voices.py), never an English one."""
    from render import speak
    import voices
    engines = set()
    for i, b in enumerate(beats):
        h = line_key(b)
        wav = out / "lines" / f"{h}.wav"
        if h not in cache:
            wav.parent.mkdir(parents=True, exist_ok=True)
            info = voices.perform(b["voice"], wav, b["speaker"], b["delivery"], lang=lang) if lively() and b.get("delivery") else None
            if info:
                engines.add(info["engine"])
            else:
                txt = wav.with_suffix(".txt"); txt.write_text(b["voice"])
                engines.add(speak(txt, wav, anchor=b["speaker"], lang=lang) or "")
            x = v2.read_wav(wav); a, e = v2.speech_span(x)
            cache[h] = (str(wav), a, e, info, (b["speaker"], b["voice"]))
        b["wav"], b["vin"], b["vout"], b["performed"] = cache[h][:4]
        if b["performed"]: b["said"] = b["performed"]["said"]
        else: b.pop("said", None)
    return engines


def _time(beats):
    at, prev = 0.0, None
    for i, b in enumerate(beats):
        lead = _gap(prev, b); dur = b["vout"] - b["vin"]
        length = max(MIN_LEN.get(b["role"], 0.9), lead + dur + TAIL.get(b["role"], 0.22))
        info = b.get("performed")
        rel = D.word_times(b["voice"], info, b["vin"], v2.word_times) if info else v2.word_times(b["voice"], 0, dur)
        b.update(index=i, start=round(at, 3), length=round(length, 3), vstart=round(at + lead, 3),
                 words=[(at + lead + s0, at + lead + s1, w) for s0, s1, w in rel])
        at += length; prev = b
    return at


def _visible(b, anchors):
    if b["shot"] == "quad": return list(anchors)
    if b["shot"] == "two": return [b["speaker"], b["partner"]]
    return [b["speaker"]]


def _cams(beats, who):
    """Camera per beat for one anchor: close-ups in boxes; a wide establishing shot when their desk first takes the
    full screen, then close-up and three-quarter singles alternating so a long segment still cuts."""
    out, seen, k = [], False, 0
    for b in beats:
        cam = "CAM_02"
        if b["shot"] == "single" and b["speaker"] == who and b["role"] not in ("hook", "callback"):   # the hook is a plain close-up
            if not seen:
                out.append((b["start"], "CAM_01")); out.append((b["start"] + min(1.0, b["length"] * 0.3), "CAM_02"))
                seen = True; k += 1; continue
            cam = "CAM_03" if k % 2 else "CAM_02"; k += 1
        out.append((b["start"], cam))
        if b["role"] == "sign" and b["speaker"] == who: out.append((b["start"] + sign_split(b), "CAM_03"))
    # drop repeats
    clean = []
    for t, c in out:
        if not clean or clean[-1][1] != c: clean.append((round(t, 3), c))
    return clean


def lead_split(b, first):
    """The first story of each desk opens on the anchor (with the strap), then its chart takes the screen."""
    # 3.5 s (was 4.5): since the lead story no longer repeats the hook's figure (audit P7) it runs about 4 s, and it still
    # needs its chart, which Grix beside the chart (item 13) also uses.
    # Dec 28 (ROADMAP P29e): a line under 3.5 s got no chart at all (Loom, the Dec 27 daily's top item: 2.9 s), so there the
    # card is up from its first word; the hook just showed the anchor with the strap.
    if not first or b["role"] != "story" or b["shot"] != "single" or b["length"] < 2.2: return None
    return min(2.6, 0.4 * b["length"]) if b["length"] >= 3.5 else 0.0


def sign_split(b):
    """The sign-off opens on the whole team for a moment, then cuts to Grix alone with the subscribe card (show_stage.py makes
    the same cut in the shared newsroom). Was min(2.4, 0.45 * length) for the old 5 s close."""
    return min(0.6, 0.25 * b["length"])


def first_stories(beats):
    """The beat where each desk's first story opens on its anchor."""
    out = {}
    for k, b in enumerate(beats):
        if b["role"] == "story" and b["shot"] == "single": out.setdefault((b["kind"], b["speaker"]), k)
    return out


def shot_at(beats, firsts, now):
    """(beat index, shot on screen, chart start or None) at one moment. compose and chart_frames both ask this."""
    k = next(i for i, b in enumerate(beats) if now < b["start"] + b["length"] or i == len(beats) - 1)
    b = beats[k]; t = now - b["start"]; shot = b["shot"]
    ls = lead_split(b, firsts.get((b["kind"], b["speaker"])) == k)
    if ls is not None and t >= ls: shot = "chart"
    if b["role"] == "sign" and t >= sign_split(b): shot = "single"
    if shot == "chart" and in_react(b, now): shot = "single"   # the reaction cut on the figure (ROADMAP M10), and long-hold breaks
    return k, shot, ls

# ----------------------------------------------------------------------------- reaction cut on a chart (ROADMAP M10)
# While a chart fills the screen the speaker is only a 230 px circle. A news edit cuts back to the anchor for a beat as the
# figure lands, then returns to the graphic: REACT_LEN seconds of the speaker's own close-up (the stage camera is already on
# him during charts, show_stage.py), starting REACT_AFTER after the card's big figure is said (figure_time). Only when the
# chart has been up REACT_MIN_BEFORE and stays up REACT_MIN_AFTER after the cut, never on the chart shown beside the goblin
# (side_window, already sharp), at most one per chart beat. Worked out once in plan() and kept in the timeline as
# beat["react"] = [start, end], so compose and chart_frames read the same cut. The cut's frames render full size (about
# 15 frames a cut). Switch: GOLDCANDLE_CHART_REACT=off.
REACT_AFTER, REACT_LEN = 0.35, 1.0
REACT_MIN_BEFORE, REACT_MIN_AFTER = 1.5, 1.2


def chart_react_on():
    return os.environ.get("GOLDCANDLE_CHART_REACT", "on").strip().lower() not in ("off", "0", "false", "no")


def react_cuts(beats, side=None):
    """Sets beat["react"] = [start, end, ...] on each chart moment that gets a reaction cut or long-hold breaks; returns how many."""
    firsts = first_stories(beats); n = 0
    for k, b in enumerate(beats):
        b.pop("react", None)
        if not chart_react_on() or b.get("role") != "story": continue
        ls = lead_split(b, firsts.get((b["kind"], b["speaker"])) == k)
        if b["shot"] == "chart": c0 = b["start"]
        elif ls is not None: c0 = b["start"] + ls
        else: continue
        if side and side[0] == k: continue
        fig = figure_time(b); end = b["start"] + b["length"]; cuts = []
        # Dec 26 (Kevin: "alot of transitions"): a card that hands straight to the speaker's next card already changes the
        # picture; a 1 s cut between them made the price alert's three cards flicker. Long-hold breaks still apply.
        nxt = beats[k + 1] if k + 1 < len(beats) else None
        if nxt is not None and nxt["shot"] == "chart" and nxt["speaker"] == b["speaker"]: fig = None
        if fig is not None:
            a = fig + REACT_AFTER; e = a + REACT_LEN
            if b.get("words"):   # after the figure, once nothing the card shows is being said (quiet_gaps below)
                a, e = next(((x, min(y, x + REACT_LEN)) for x, y in quiet_gaps(b, c0, end) if fig <= x <= fig + REACT_WAIT), (end, end))
            if a - c0 >= REACT_MIN_BEFORE and end - e >= REACT_MIN_AFTER: cuts.append((a, e))
        cuts = hold_breaks(b, c0, end, cuts)
        if cuts: b["react"] = [round(x, 3) for c in cuts for x in c]; n += 1
    return n


# Dec 26 (Kevin's polish pick): the daily's index board held about 10 s and raid prep's shopping list about 9 s with no
# cut. A card up longer than LONG_HOLD gets a short cut back to the speaker at a pause in what he says, near the middle
# of the longest stretch, so no graphic holds much past LONG_HOLD.
LONG_HOLD, BREAK_LEN, BREAK_MAX = 7.0, 1.4, 3


def in_react(b, now):
    """Whether this second is one of the beat's cuts back to the speaker (beat["react"]: start, end pairs)."""
    r = b.get("react") or []
    return any(r[i] <= now < r[i + 1] for i in range(0, len(r) - 1, 2))


# Jan 1 (ROADMAP P30-2): both kinds of cut landed on whatever was being said, so the card left as its own number or item was
# read (daily Dec 29 0:38, Dec 30 0:31, Dec 31 0:27, raid prep and weekly Dec 29). The cuts stay; they go where Grix says nothing
# the card shows. A card with no such moment keeps the screen.
QUIET_MIN, REACT_WAIT = .85, 3.0      # the shortest cut worth making; how long after its figure a reaction may still come
UNITS = {"percent", "gold", "silver", "copper", "pour", "cent", "or", "argent", "cuivre"}


def on_card(scene, word):
    """Whether a spoken word is something the card shows: a figure, its unit, or a word of the item's or a row's name."""
    w = re.sub(r"[^\w']", "", str(word)).lower()
    if not w: return False
    names = " ".join([str((scene or {}).get("title", ""))] + [str(r.get("key", "")) for r in (scene or {}).get("rows") or []]).lower()
    return bool(re.search(r"\d", w)) or w in UNITS or (len(w) > 2 and w not in ("the", "and", "for", "les", "des") and w in re.findall(r"[\w']+", names))


def quiet_gaps(b, c0, end):
    """[(from, to)] inside the card's time when nothing it shows is being said, each at least QUIET_MIN long and clear of the
    card's first REACT_MIN_BEFORE and last REACT_MIN_AFTER seconds."""
    lo, hi = c0 + REACT_MIN_BEFORE, end - REACT_MIN_AFTER; out = []; at = lo
    for w0, w1, w in sorted(tuple(w) for w in b.get("words") or []):
        if not on_card(b.get("scene"), w): continue
        if w0 - .05 - at >= QUIET_MIN: out.append((at, w0 - .05))
        at = max(at, w1 + .05)
    if hi - at >= QUIET_MIN: out.append((at, hi))
    return [(x, y) for x, y in ((max(x, lo), min(y, hi)) for x, y in out) if y - x >= QUIET_MIN]


def hold_breaks(b, c0, end, cuts):
    """The cuts plus breaks in any card stretch over LONG_HOLD, each where nothing the card shows is being said (quiet_gaps),
    nearest the stretch's middle. Returns the cuts sorted."""
    cuts = sorted(cuts); gaps = quiet_gaps(b, c0, end)
    for _ in range(BREAK_MAX):
        edges = [c0] + [x for c in cuts for x in c] + [end]
        spans = [(edges[i], edges[i + 1]) for i in range(0, len(edges) - 1, 2)]
        s0, s1 = max(spans, key=lambda p: p[1] - p[0])
        if s1 - s0 <= LONG_HOLD: break
        mid = (s0 + s1) / 2
        if b.get("words"):
            fits = []
            for x, y in gaps:
                x, y = max(x, s0 + REACT_MIN_BEFORE), min(y, s1 - REACT_MIN_AFTER)
                if y - x < QUIET_MIN: continue
                n = min(BREAK_LEN, y - x); a = min(max(x, mid - n / 2), y - n)   # as near the middle as the quiet allows
                fits.append((abs(a + n / 2 - mid) - min(n, BREAK_LEN), a, a + n))
            if not fits: break
            best = min(fits)
        else:   # no words to time it by: the middle
            a = mid - BREAK_LEN / 2; best = (0, a, a + BREAK_LEN)
            if a - s0 < REACT_MIN_BEFORE: break
        cuts = sorted(cuts + [(best[1], best[2])])
    return cuts


def chart_frames(beats, total, side=None):
    """Rendered frames only ever seen behind a chart card: blurred from a sixth of the size, plus the face in a 230 px
    circle cut from 734 px. Half size is still more than the screen shows (render_ranges.py). side: the chart moment shown
    with the goblin beside the card (side_window()), whose frames are seen sharp and stay full size."""
    firsts = first_stories(beats); chart, full = set(), set()
    for f in range(math.ceil(total * FPS)):
        now = f / FPS
        sharp = side is not None and side[1] <= now < side[2]
        (chart if shot_at(beats, firsts, now)[1] == "chart" and not sharp else full).add(int(now * ANCHOR_FPS))
    return sorted(chart - full)

# ----------------------------------------------------------------------------- goblin beside the chart (ROADMAP item 13)
# One chart moment per show (the lead story's chart) shows the anchor sharp, waist up, on the left, beside a narrower card,
# instead of the blurred room and the 230 px face circle. The anchor points at the card as its figure is said (grix_motion.py
# "point", timed by point_at in the anchor's timeline), and a gold marker on the card's edge points at the part lit by the
# voice. Those frames render at full size instead of half (chart_frames), so it costs render time: one story per show first.
# Switch: GOLDCANDLE_SIDE_CHART=on. The show workflow sets it on since Dec 22 (audit P2); off when unset; read when the show is planned.
SIDE_CARD = (360, v2.CARD[1], v2.SAFE_R, v2.CARD[3])   # the narrow card: text stays inside the phone-safe area (64 to 880)
SIDE_SCALE = 0.46         # the rendered close-up at 46 percent: both ears, head, chest and hands fit left of the card (0.6 cut the left ear, Dec 22)
SIDE_HEAD = (252, 640)    # where the speaker's head lands: ear tips about 518 px from the head centre at full size, so 0.46 x 518 + 14 = 252
SECONDS_FULL, SECONDS_HALF = 112.0, 36.0   # GitHub seconds a final frame (render_quality.py bench); half size is a guess (~a third)


TITLE_TURN = 0.45   # seconds before the cut that the title-to-show whoosh starts (it was 0.18, peaking on the first word)


def side_chart_on():
    import os
    return os.environ.get("GOLDCANDLE_SIDE_CHART", "").strip().lower() in ("on", "1", "true", "lead")


def side_window(beats):
    """(beat index, start, end) of the show's first chart moment: the lead story's chart after its opening on the anchor,
    else the first chart beat. None when the show has no chart."""
    firsts = first_stories(beats)
    for k, b in enumerate(beats):
        ls = lead_split(b, firsts.get((b["kind"], b["speaker"])) == k)
        if ls is not None: return (k, round(b["start"] + ls, 3), round(b["start"] + b["length"], 3))
        if b["shot"] == "chart" and b.get("scene"): return (k, b["start"], round(b["start"] + b["length"], 3))
    return None


def side_points(b, side):
    """Show seconds inside the side window when the card's figures are said (headline first): where the anchor points."""
    if not side or not b.get("scene"): return []
    cues = v2.card_cues(b["scene"], [tuple(w) for w in b["words"]])
    at = [t for t, p in cues if p in ("metric", "after", "before") and side[1] + 0.3 <= t < side[2] - 0.9]
    return sorted(set(round(t, 3) for t in at))[:2]


def side_cost(beats, side):
    """(frames that render full size instead of half, estimated extra GitHub runner minutes)."""
    if not side: return 0, 0.0
    n = len(set(range(int(side[1] * ANCHOR_FPS), math.ceil(side[2] * ANCHOR_FPS))))
    return n, round(n * (SECONDS_FULL - SECONDS_HALF) / 60, 1)


# Yesterday's card (ROADMAP P30e, Jan 2, 2027; Kevin: "do the show"; CNBC's guest and chart side by side): while Grix opens the
# daily on yesterday's call, its card (media/track_record.py card) stands beside him from the first frame, in the place of the
# strap, in the same layout as above. The line, its length and his moves stay as they were, and his frames were full size
# already, so it costs neither seconds nor render time. Today's hook comes right after, full screen with its strap.
def call_card(beats):
    """The beat index of the follow-up when it has a card to show, else None. Switch: GOLDCANDLE_CALL_CARD=off (track_record.py)."""
    if not (side_chart_on() and TR.card_on()): return None
    return next((k for k, b in enumerate(beats) if b["role"] == "callback" and b["shot"] == "single" and (b.get("scene") or {}).get("card")), None)


def call_scene(b):
    """What that card shows: the follow-up's own, with his running score as its small print when the strap would have had it
    (ROADMAP P30f, scene["score"])."""
    s = b["scene"]; head, colon, count = str((s.get("score") or {}).get("text") or "").partition(": ")
    return dict(s["card"], note=head + colon + count.replace(" ", "\u00a0")) if count else s["card"]   # (the count stays on one line)


def _side_mask(cache={}):
    if "m" not in cache:
        x0 = SIDE_CARD[0] - 10; x1 = SIDE_CARD[0] + 70
        xs = Image.new("L", (W, 1)); xs.putdata([255 if x < x0 else 0 if x > x1 else int(255 * (x1 - x) / (x1 - x0)) for x in range(W)])
        ys = Image.new("L", (1, H)); ys.putdata([0 if y < 330 else 255 if y > 450 else int(255 * (y - 330) / 120) for y in range(H)])
        from PIL import ImageChops
        cache["m"] = ImageChops.multiply(xs.resize((W, H)), ys.resize((W, H)))
    return cache["m"]


def side_picture(main, uv, idx, hdr):
    """The room blurred behind, and the anchor sharp on the left, head at SIDE_HEAD, fading out under the card's edge."""
    im = e3.set_backdrop(main, idx, hdr)
    w, h = main.size; sc = SIDE_SCALE * W / w
    pic = main.resize((round(w * sc), round(h * sc)), Image.Resampling.LANCZOS)
    ox, oy = round(SIDE_HEAD[0] - uv[0] * w * sc), round(SIDE_HEAD[1] - (1 - uv[1]) * h * sc)
    mask = _side_mask().crop((ox, oy, ox + pic.width, oy + pic.height))
    fade = Image.new("L", (1, pic.height)); fade.putdata([min(255, int(255 * (pic.height - y) / 60)) for y in range(pic.height)])
    from PIL import ImageChops
    im.paste(pic, (ox, oy), ImageChops.multiply(mask, fade.resize(pic.size)))   # the picture's own bottom edge fades too
    im.paste(hdr, (0, 0), hdr)
    return im


def side_shot(main, uv, now, hdr, card, scene, t0, cues, slides=True):
    """The whole side picture at show second now: the speaker on the left, the card (card_static's pair) that came in at t0 on
    the right, and the marker at the part being said. cues: card_cues in show seconds. slides=False: the card is simply there."""
    im = side_picture(main, uv, int(now * ANCHOR_FPS), hdr); tc = now - t0; cues = [(at - t0, p) for at, p in cues]
    pic = v2.draw_card_dynamic(card[0], card[1], scene, tc, False, cues)
    slide, e = card_move(tc) if slides else (0, 1.0); pic = fade(pic, e)
    im.paste(pic, (SIDE_CARD[0] + slide, SIDE_CARD[1]), pic)
    mk = side_marker(card[1], cues, tc)
    if mk and e >= 1 and slide == 0 and tc >= 0.3: draw_marker(im, *mk)
    return im


def side_marker(geo, cues, tc):
    """(y on screen, strength) of the gold marker on the card's left edge, at the part the voice lights now; None between."""
    best = None
    for at, part in cues:
        a = v2.light_at(tc - at)
        if a <= 0: continue
        if part == "metric": box = (0, geo["metric_y"], 0, geo["metric_y"] + int(geo["metric_size"] * 1.02))
        else: box = geo["boxes"].get(part)
        if box and (best is None or a >= best[1]): best = (SIDE_CARD[1] + (box[1] + box[3]) / 2, a)
    return best


def draw_marker(im, y, a):
    """A gold arrow in a dark disc on the card's left edge, pointing at the part being said."""
    cx, r = SIDE_CARD[0] - 4, 30; y = int(y)
    layer = Image.new("RGBA", (2 * r + 8, 2 * r + 8), (0, 0, 0, 0)); d = ImageDraw.Draw(layer); c = r + 4
    d.ellipse((4, 4, 4 + 2 * r, 4 + 2 * r), fill=(*v2.INK, int(240 * a)), outline=(*v2.GOLD, int(255 * a)), width=4)
    d.polygon([(c - 10, c - 16), (c + 14, c), (c - 10, c + 16)], fill=(*v2.GOLD, int(255 * a)))
    im.paste(layer, (cx - c, y - c), layer)


def _anchor_shot(b, who):
    if b["speaker"] != who: return "listen"
    if b["role"] == "sign": return "cta"
    if b["shot"] == "chart": return "chart"
    return "anchor"


def beat_sounds(b, prev, ls):
    """Sound cues for one beat: (goblin_audio name, show second). ls: when a desk's lead story cuts to its chart."""
    out = []
    if prev and (prev["shot"] != b["shot"] or b["role"] == "toss"): out.append(("turn", b["start"] - 0.18))
    if b["shot"] == "chart" or ls is not None:
        out.append(({"up": "up", "down": "down"}.get(b["tone"], "flat"), b["start"] + (ls or 0.0) + 0.7))
        if ls: out.append(("turn", b["start"] + ls - 0.18))
    if b["kind"] == "alert" and b["role"] == "story" and not (prev and prev["kind"] == "alert" and prev["role"] == "story"):
        out.append(("alarm", b["start"] + 0.05))
    # A desk's own sound tag as its strap comes up (ROADMAP W8; goblin_audio.DESK_TAGS), once per strap, not on the hook.
    tag = goblin_audio.DESK_TAGS.get(b.get("strap") or "") if goblin_audio.desk_tags_on() and b["role"] != "hook" else None
    if tag and not (prev and prev.get("strap") == b.get("strap")):
        out.append((tag, b["start"] - (0.45 if tag == "whistle" else 0.1)))   # the whistle ends before the alarm starts
    return out


def plan(ep_dir: pathlib.Path, out: pathlib.Path, kinds=None):
    """kinds: only these episodes (a posted episode is one kind's show: Grix opens and tosses to that desk)."""
    episodes = {}
    for f in sorted(ep_dir.glob("*/episode.json")):
        ep = json.loads(f.read_text()); k = ep.get("kind", f.parent.name)
        if kinds and k not in kinds: continue
        e3.check_episode(ep); episodes[k] = ep
    out.mkdir(parents=True, exist_ok=True)
    # Length (show_script.length(): GOLDCANDLE_LENGTH, short by default): a short show aims for its budget and plans again with
    # the real line lengths, a little tighter each time, until it is within its hard maximum (35 s). The title frame
    # (title_frame.TITLE_SECONDS, before the hook) counts inside both, so the posted video never runs past the maximum.
    title = TF.TITLE_SECONDS
    # The French weekly (media/french.py) has its own script (show_fr.py) and French voices; it is always a Short.
    lang = "fr" if any(e.get("lang") == "fr" for e in episodes.values()) else "en"
    SB = SF if lang == "fr" else S
    mode = "short" if lang == "fr" else S.length(); pick = S.short_pick(episodes) if mode == "short" else episodes
    budget, cap = S.target(pick, mode) - title, S.hard_max(mode, pick) - title
    cache, engines = {}, set()
    polished = None   # the free AI pass's kept rewordings (script_polish.py, GOLDCANDLE_AI_POLISH): asked once, on try 1

    def timing(b):  # real spoken length once a line has been voiced, plus its air; the word estimate before that
        # (show_script asks before show_delivery has planned the line's delivery, so the longest voiced take of the same
        # words stands in: with or without a goblin sound or a pause). A line the AI pass reworded is timed as it is said.
        said = (polished or {}).get((b["speaker"], b["voice"]), b["voice"])
        takes = [v for k, v in cache.items() if v[4:] == ((b["speaker"], said),)]
        if not takes: return SB.seconds(said)
        _, a, e, _, _ = max(takes, key=lambda v: v[2] - v[1])
        return max(MIN_LEN.get(b["role"], 0.9), (e - a) + (0.72 if b["role"] == "story" else 0.4))

    for attempt in range(5):
        aim = (budget - 1.5 * attempt) if mode == "short" else budget if attempt == 0 else min(CAP - title - 0.6, S.BUDGET + 4 - title)
        show = SB.build(episodes, budget=aim, timing=timing, mode=mode); SB.check(show, episodes)
        if polished is None:   # before any line is voiced, so the model's memory is free again before the voices load
            polished = AP.polish(show, episodes, out) if lang == "en" else {}   # the AI pass is English only
        if polished:
            original = [dict(b) for b in show["beats"]]
            AP.apply(show["beats"], polished)
            try:
                SB.check(show, episodes)
            except ValueError as e:   # never a failed show: the original wording
                print(f"POLISH dropped for this try: {e}", flush=True); show["beats"] = original
        beats = show["beats"]; D.assign(beats, show["key"], mode); engines |= _speak_all(beats, out, cache, lang)
        total = _time(beats)
        print(f"PLAN try {attempt + 1} ({mode}): budget {aim:.1f}s, estimate {show['estimate']}s, real {total:.2f}s + {title:.1f}s title, {len(beats)} beats", flush=True)
        if total <= cap: break
        if mode == "short" and attempt == 4 and total + title <= CAP:   # one story can't be cut further: post it rather than nothing
            print(f"PLAN warning: short show runs {total + title:.1f}s, over {cap + title:.0f}s", flush=True); break
    else:
        raise ValueError(f"show too long: {total + title:.1f}s (limit {cap + title:.0f}s)")
    seed = int(hashlib.sha1(show["key"].encode()).hexdigest()[:8], 16)
    anchors = [a for a in ("grix", "zip", "fenwick", "mags") if any(b["speaker"] == a for b in beats)]
    side = side_window(beats) if side_chart_on() else None
    call = call_card(beats)
    if call is not None: print(f"CALL card: beat {call}, {beats[call]['scene']['card']['title']} beside Grix, {beats[call]['start']:.2f}-{beats[call]['start'] + beats[call]['length']:.2f}s", flush=True)
    reacts = react_cuts(beats, side)
    if reacts: print(f"REACT cuts on charts: {reacts} ({', '.join('%.2f-%.2fs' % (r[i], r[i + 1]) for b in beats for r in [b.get('react') or []] for i in range(0, len(r) - 1, 2))})", flush=True)
    if side:
        n, extra = side_cost(beats, side)
        print(f"SIDE chart: beat {side[0]} ({beats[side[0]]['speaker']}), {side[1]:.2f}-{side[2]:.2f}s, {n} frames full size instead of half, about +{extra} GitHub runner minutes", flush=True)

    # ---- master mix: the voices, then goblin_audio's bell-and-horn opening, steam-and-gear turns on each layout change,
    # coins or a slump on card reveals, the alarm bell on breaking news, a tavern bed and the trading hall behind
    n = int(total * SR) + SR
    voice = np.zeros(n, np.float32); events = []
    firsts = {}
    for k, b in enumerate(beats):
        if b["role"] == "story" and b["shot"] == "single": firsts.setdefault((b["kind"], b["speaker"]), k)
    per = {a: np.zeros(n, np.float32) for a in anchors}
    for k, b in enumerate(beats):
        x = v2.read_wav(b["wav"])[int(b["vin"] * SR): int(b["vout"] * SR)]
        v2.place(voice, x, b["vstart"]); v2.place(per[b["speaker"]], x, b["vstart"])
        events += beat_sounds(b, beats[k - 1] if k else None, lead_split(b, firsts.get((b["kind"], b["speaker"])) == k))
    events += figure_dings(beats, events)
    g = 0.9 / max(1e-6, np.abs(voice).max()); voice *= g
    e3.write_wav(out / "voice.wav", voice[: int(total * SR)])
    # mix.wav runs on the video's clock: the title frame first, under the opening bell and horn call alone (no voice: the
    # card has to read, and the hook figure is said with the strap showing it), a steam whoosh into the cut, then the show.
    lead = np.zeros(int(round(title * SR)), np.float32)
    # The whoosh into the cut peaks 0.25 s in: start it TITLE_TURN before the cut so it has died away by the first word
    # (Kevin, Dec 22: Grix's first word was lost under it and the opening).
    shifted = [(name, at + title) for name, at in events] + ([("turn", title - TITLE_TURN)] if title else [])
    e3.write_wav(out / "mix.wav", goblin_audio.mix(np.concatenate([lead, voice]), shifted, total + title, seed)[: int((total + title) * SR)])

    # ---- one plan folder per anchor, in the shape perform_grix.py reads (master times, own voice only)
    for a in anchors:
        d = out / "anchors" / a; d.mkdir(parents=True, exist_ok=True)
        e3.write_wav(d / "voice.wav", np.clip(per[a] * g, -1, 1)[: int(total * SR)])
        sp.run(["ffmpeg", "-y", "-v", "error", "-i", str(d / "voice.wav"), "-ar", "16000", "-ac", "1", str(d / "voice16k.wav")], check=True)
        tl = []
        for b in beats:
            own = b["speaker"] == a
            tl.append(dict(index=b["index"], shot=_anchor_shot(b, a), start=b["start"], length=b["length"],
                           vstart=b["vstart"], cut=sign_split(b) if b["role"] == "sign" else 0.0, tone=b["tone"], voice=b["voice"] if own else "", words=b["words"] if own else []))
            if own and side and side[0] == b["index"]: tl[-1]["point_at"] = side_points(b, side)
        a_seed = int(hashlib.sha1((show["key"] + a).encode()).hexdigest()[:8], 16)
        (d / "timeline.json").write_text(json.dumps(dict(total=total, fps=FPS, anchor_fps=ANCHOR_FPS, seed=a_seed,
                                                        frames_30=math.ceil(total * FPS), timeline=tl), indent=1))
        # grix_face reads the on-screen metric per timeline index for the mood (the scene each beat is about)
        (d / "episode.json").write_text(json.dumps(dict(kind="show", scenes=[dict(metric=(b["scene"] or {}).get("metric"), tone=b["tone"]) for b in beats]), indent=1))
        # Rhubarb's hint text: what is really said, goblin sounds included (b["said"], from voices.perform)
        (d / "dialog.txt").write_text(" ".join(b.get("said", b["voice"]) for b in beats if b["speaker"] == a), encoding="utf-8")
        (d / "cams.json").write_text(json.dumps(_cams(beats, a)))
        frames = set()
        for b in beats:
            if a in _visible(b, anchors):
                lo = max(0, int(b["start"] * ANCHOR_FPS) - 1); hi = min(math.ceil(total * ANCHOR_FPS), math.ceil((b["start"] + b["length"]) * ANCHOR_FPS) + 1)
                frames.update(range(lo, hi))
        (d / "ranges.json").write_text(json.dumps(sorted(frames)))
        # the newsroom wall shows this anchor's own verified headline
        # Grix has no desk of his own when the show is one desk's episode: he shows that episode's headline
        kind = next((k for k, v in S.DESK.items() if v == a and k in episodes), next(iter(episodes)))
        (d / "desk-episode.json").write_text(json.dumps(episodes[kind], indent=1, ensure_ascii=False))
        print(f"ANCHOR {a}: {sum(1 for b in beats if b['speaker'] == a)} lines, {len(frames)} frames on screen", flush=True)

    for b in beats: b.pop("wav", None); b.pop("performed", None)
    # total: the show's own clock (anchors, frames, timeline); title: seconds of title frame before it; video: the posted length
    meta = dict(total=total, title=title, video=round(total + title, 3), fps=FPS, anchor_fps=ANCHOR_FPS, seed=seed, anchors=anchors, voice_engine=",".join(sorted(engines)), side=list(side) if side else None, **({} if call is None else {"call": call}),
                frames_30=math.ceil(total * FPS), show={k: v for k, v in show.items() if k != "beats"}, timeline=beats)
    (out / "timeline.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False))
    (out / "light.json").write_text(json.dumps(chart_frames(beats, total, side)))
    (out / "episodes.json").write_text(json.dumps(episodes, indent=1, ensure_ascii=False))
    (out / "script.txt").write_text("\n".join(f"{b['start']:5.1f}  {b['speaker']:8s} {b['shot']:6s} {b['voice']}" for b in beats), encoding="utf-8")
    print(f"PLAN {len(beats)} beats, {total:.2f}s + {title:.1f}s title = {total + title:.2f}s video, anchors {anchors}, voice {meta['voice_engine']}", flush=True)
    return meta

# ----------------------------------------------------------------------------- compose: graphics

def data_moment(show):
    """When the show's numbers were taken, in Eastern time: the host episode's snapshot (recap end, alert snapshot or
    Blizzard post time), else its key day plus the period line's UTC time."""
    from zoneinfo import ZoneInfo
    et = ZoneInfo("America/New_York")
    snap = show.get("snapshot")
    if isinstance(snap, (int, float)) and not isinstance(snap, bool) and math.isfinite(snap) and snap > 0:
        return dt.datetime.fromtimestamp(snap, dt.timezone.utc).astimezone(et)
    m = re.search(r"(\d{1,2}):(\d{2})\s*UTC", show.get("period", ""))
    if not m: raise ValueError("no data time")
    d = dt.date.fromisoformat(show["key"][:10])   # a Wowhead news key carries -w<id> after the day
    return dt.datetime(d.year, d.month, d.day, int(m.group(1)), int(m.group(2)), tzinfo=dt.timezone.utc).astimezone(et)


def data_clock(show):
    """The moment the data is from, in Eastern time ("8:00 AM ET"; the French weekly: "10 h 00 HE").
    The bug never shows a running clock: the show is rendered, so it shows when its numbers were taken."""
    try:
        if show.get("lang") == "fr": return FR.clock(data_moment(show))
        return data_moment(show).strftime("%-I:%M %p ET").upper()
    except Exception:
        return ""


def header_date(show):
    """The date line in Eastern time, the same day as the bug's ET clock. Dec 19: a Blizzard post from 01:26 UTC showed
    "DEC 19" (the UTC day) beside "DATA 8:26 PM ET", which read as a time later that day; it was Dec 18 in ET."""
    try:
        if show.get("lang") == "fr": return FR.date(data_moment(show)).upper()
        return data_moment(show).strftime("%b %d, %Y").upper()
    except Exception:
        return show.get("date", "")


def show_name(show):
    """The posted episode's show ("RAID PREP"), or "" for a plan made before the show knew its host kind."""
    host = show.get("host")
    if show.get("lang") == "fr": return FR.SHOW_NAME.upper()
    return shows.name(shows.kind_of(dict(show, kind="show"))).upper() if host in shows.SHOWS else ""


def slim_band():
    """The clean top band (media/ROADMAP.md Phase 10, V1; Kevin, Dec 22): logo, show name, ON AIR and the AI label on one
    dark strip, with date, data time and realm in a tag for the first seconds. GOLDCANDLE_TOP_BAND=classic brings back
    the Dec 21 header (three lines of text over the picture)."""
    return os.environ.get("GOLDCANDLE_TOP_BAND", "slim").strip().lower() != "classic"


STRIP = (236, 318)   # the dark strip's top and bottom, then a 3 px gold rule
TOP_DARK = 238       # how dark the band above the strip is (of 255): the wall's words must not read through
DATE_TAG_S = 3.2     # how long the date tag shows at the start of the show


def header(show) -> Image.Image:
    im = Image.new("RGBA", (W, 420), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if slim_band() and v2.kit():   # the goblin graphics kit (media/goblin_kit.py, ROADMAP V3): brass rails, iron band, Cinzel
        im.alpha_composite(v2.kit().top_strip(W, STRIP[0], STRIP[1], v2.logo, "GOLDCANDLE", show_name(show)))
        return im
    if slim_band():
        # Kevin, Dec 22: the band was hard to read over the graded picture, so it sits on a solid strip.
        d.rectangle((0, STRIP[0], W, STRIP[1]), fill=(*v2.INK, 232)); d.rectangle((0, STRIP[1], W, STRIP[1] + 3), fill=v2.GOLD)
        v2.logo(d, v2.SAFE_L, 254, 0.9); f = v2.font(46, "Black"); d.text((v2.SAFE_L + 62, 250), "GOLDCANDLE", font=f, fill=v2.GOLD)
        name = show_name(show)
        if name:
            x = v2.SAFE_L + 62 + d.textlength("GOLDCANDLE", font=f) + 18; fp = v2.font(24, "Black"); nw = d.textlength(name, font=fp)
            d.rounded_rectangle((x, 262, x + nw + 24, 296), 8, fill=v2.GOLD); d.text((x + 12, 265), name, font=fp, fill=v2.INK)
        return im
    v2.logo(d, v2.SAFE_L, 254, 0.9)
    d.text((v2.SAFE_L + 62, 250), "GOLDCANDLE", font=v2.font(46, "Black"), fill=v2.GOLD)
    name = show_name(show)   # Dec 21: the show's name stays on screen the whole time, next to the channel's
    if name:
        f = v2.font(24, "Black"); nw = d.textlength(name, font=f)
        d.rounded_rectangle((v2.SAFE_L + 62, 300, v2.SAFE_L + 62 + nw + 24, 334), 8, fill=v2.GOLD)
        d.text((v2.SAFE_L + 74, 303), name, font=f, fill=v2.INK)
        d.text((v2.SAFE_L + 62 + nw + 38, 304), FR.tr("LIVE FROM THE TRADING FLOOR"), font=v2.font(22, "SemiBold"), fill=v2.WHITE)
    else:
        d.text((v2.SAFE_L + 64, 302), FR.tr("LIVE FROM THE TRADING FLOOR"), font=v2.font(22, "SemiBold"), fill=v2.WHITE)
    sub = f"{header_date(show)}  •  {house_line(show)}  •  {FR.tr('AI anchors & AI voices')}"
    d.text((v2.SAFE_L, 364), sub, font=v2.fit(d, sub, 25, v2.SAFE_R - v2.SAFE_L, "SemiBold"), fill=v2.MUTED)
    return im


def house_line(show):
    """The realm line on screen: "US • PVP HORDE", or the French weekly's "É.-U. • JcJ • HORDE"."""
    return show.get("house_fr", FR.HOUSE) if show.get("lang") == "fr" else show.get("house", "")


def date_tag(show, now) -> Image.Image | None:
    """Slim band only: the day, the data time and the realm under the strip for the show's first seconds, then a fade."""
    if not slim_band() or now >= DATE_TAG_S:
        return None
    kit = v2.kit()
    if kit:   # slides in with the kit's move and slides out at the end, instead of fading
        t = "  •  ".join(x for x in (header_date(show), show.get("day_tag"), data_clock(show), house_line(show)) if x)
        tag = kit.small_tag(t, v2.SAFE_R - v2.SAFE_L)
        dx, a = kit.slide(now, tag.width + v2.SAFE_L)
        if now > DATE_TAG_S - kit.OUT_S: dx, a = kit.slide_out(DATE_TAG_S - now, tag.width + v2.SAFE_L)
        im = Image.new("RGBA", (W, 56), (0, 0, 0, 0)); tag = kit.fade(tag, a); x = v2.SAFE_L + dx
        if x < 0: tag = tag.crop((-x, 0, tag.width, tag.height)); x = 0
        im.alpha_composite(tag, (x, 5))
        return im
    a = 1.0 if now < DATE_TAG_S - 0.4 else max(0.0, (DATE_TAG_S - now) / 0.4)
    clock = data_clock(show)
    t = "  •  ".join(x for x in (header_date(show), show.get("day_tag"), clock, house_line(show)) if x)
    im = Image.new("RGBA", (W, 56), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    f = v2.fit(d, t, 24, v2.SAFE_R - v2.SAFE_L - 28, "SemiBold"); w = d.textlength(t, font=f)
    d.rounded_rectangle((v2.SAFE_L, 6, v2.SAFE_L + w + 28, 46), 9, fill=(*v2.INK, int(220 * a)))
    d.text((v2.SAFE_L + 14, 12), t, font=f, fill=(*v2.WHITE, int(255 * a)))
    return im


_slim_shade = {}
def shade():
    """The darkening mask under the graphics. The slim band needs only a short fade behind its strip; the bottom keeps
    episode3d's shade for the captions and ticker."""
    if not slim_band():
        return e3.SHADE
    if "m" not in _slim_shade:
        a = np.asarray(e3.SHADE).copy(); a[:H // 2] = 0; y = np.arange(380)
        a[:380, :] = np.maximum(a[:380, :], (150 * (1 - y / 380) ** 1.6)[:, None].astype(np.uint8))
        # Dec 26 (Kevin's polish pick): the screen wall read through above the strip ("ignia", "dexes BIGGEST SECTOR
        # MOVES"), so the band above it is near-solid dark, easing out over 60 px under the strip's gold rule
        a[:STRIP[0], :] = np.maximum(a[:STRIP[0], :], TOP_DARK)
        z = np.arange(STRIP[0], STRIP[1] + 64)
        a[z, :] = np.maximum(a[z, :], (TOP_DARK * np.clip((STRIP[1] + 64 - z) / 64, 0, 1))[:, None].astype(np.uint8))
        _slim_shade["m"] = Image.fromarray(a)
    return _slim_shade["m"]


COVER_NAME = "title-frame.jpg"   # frame 0 as a picture, next to the composed video


def title_card(show, beats=None):
    """The title frame (title_frame.py) for a planned show: its host show, its hook beat's story and figure, and the day
    the numbers are from. (picture, report). It replaced the show card of PR 221 on the first frames (Kevin, Dec 21)."""
    return TF.draw(TF.facts(dict(show, beats=beats if beats is not None else show["beats"]), header_date(show)))


def on_air_bug(now, clock) -> Image.Image:
    """Top-right bug: pulsing red dot + ON AIR, and the time the numbers were taken under it."""
    if slim_band() and v2.kit(): return v2.kit().on_air(now, FR.tr("AI anchors & voices"))
    im = Image.new("RGBA", (330, 110), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if slim_band():   # on the strip: ON AIR and the AI label (YouTube's rules), the data time moves to date_tag
        f = v2.font(28, "Black"); onair = FR.tr("ON AIR"); tw = d.textlength(onair, font=f); x1 = 326; x0 = x1 - tw - 72
        d.rounded_rectangle((x0, 0, x1, 44), 10, fill=(200, 30, 40))
        a = 0.55 + 0.45 * (0.5 + 0.5 * math.sin(now * 2 * math.pi / 1.1))
        d.ellipse((x0 + 16, 12, x0 + 36, 32), fill=(255, 255, 255, int(255 * a))); d.text((x0 + 48, 5), onair, font=f, fill=v2.WHITE)
        f2 = v2.font(18, "SemiBold"); t = FR.tr("AI anchors & voices"); d.text((x1 - d.textlength(t, font=f2), 52), t, font=f2, fill=v2.WHITE)
        return im
    f = v2.font(30, "Black"); txt = FR.tr("ON AIR"); tw = d.textlength(txt, font=f)
    x1 = 326; x0 = x1 - tw - 72
    d.rounded_rectangle((x0, 0, x1, 50), 10, fill=(200, 30, 40))
    a = 0.55 + 0.45 * (0.5 + 0.5 * math.sin(now * 2 * math.pi / 1.1))
    d.ellipse((x0 + 16, 15, x0 + 36, 35), fill=(255, 255, 255, int(255 * a)))
    d.text((x0 + 48, 8), txt, font=f, fill=v2.WHITE)
    if clock:
        f2 = v2.font(22, "SemiBold"); c = "DATA " + clock; cw = d.textlength(c, font=f2)
        d.rounded_rectangle((x1 - cw - 24, 58, x1, 92), 8, fill=(*v2.INK, 225))
        d.text((x1 - cw - 12, 63), c, font=f2, fill=v2.GOLD)
    return im


def strap(b, t, first, stamp=None) -> Image.Image:
    """Story strap: desk pill (BREAKING in red for alerts) with the anchor's name, the metric, the title. Slides in,
    holds, then folds to a slim bar over the ticker like episode3d.lower_third. stamp: seconds since the metric was said
    (figure_stamps), for media/figure_stamp.py's punch on the word (ROADMAP V5); None draws it plain."""
    s = b["scene"]; kind = b["kind"]
    tag = b.get("strap") or S.STRAP.get(kind, "TOP STORY")
    # In a segment of Grix's show (Fenwick's Ledger, Mags's Workbench) the story's own label stands in for the desk's.
    # The French weekly's beats carry their desk line in French (show_fr.py: "CHEF D'ANTENNE").
    desk = b.get("desk") or (S.DESK_LABEL[b["speaker"]] if b["role"] in ("hook", "callback") else s["label"] if b.get("strap") in S.SEGMENT_STRAP.values() else S.KIND_LABEL.get(kind) or S.DESK_LABEL[b["speaker"]])
    who = f"{S.NAMES[b['speaker']].upper()}  •  {desk}"
    kit = v2.kit()
    if kit:   # the goblin graphics kit (ROADMAP V3): slides in with the kit's move, slides out, then the slim bar slides in
        tone = v2.TONE.get(s.get("tone"), v2.GOLD); red = kind == "alert"; tf = t - e3.STRAP_FULL
        score = s.get("score") if b["role"] == "callback" else None   # his running score (track_record.py): up for the whole line, no fold
        if score: tf = min(tf, 0)
        name = s.get("strap_title") or s["title"]
        if tf < kit.OUT_S:
            dx, a = kit.slide(t, W) if first else (0, 1.0)
            if tf > 0: dx, a = kit.slide_out(kit.OUT_S - tf, W)
            x0 = v2.SAFE_L + dx; full = kit.strap_full(W, x0, v2.SAFE_R + dx, 0, tag, who, s["metric"], name, tone, red, stamp)
            if score: kit.strap_score(full, x0, v2.SAFE_R + dx, 0, s["metric"], score)
            return kit.fade(full, a)
        dx, a = kit.slide(tf - kit.OUT_S, 420)
        return kit.fade(kit.strap_slim(W, v2.SAFE_L + dx, v2.SAFE_R + dx, tag, s["metric"], tone, red, stamp, name, s.get("title")), a)
    im = Image.new("RGBA", (W, 330), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    e = v2.ease(min(1, t / 0.35)) if first else 1.0; x0 = int(-W * (1 - e)) + v2.SAFE_L
    tone = v2.TONE.get(s.get("tone"), v2.GOLD); pill = v2.RED if kind == "alert" else v2.GOLD
    fold = max(0.0, min(1.0, (t - e3.STRAP_FULL) / 0.5)); right = v2.SAFE_R + x0 - v2.SAFE_L
    if fold < .5:
        a = 1 - v2.ease(fold * 2); dy = int(60 * (1 - a))
        f_tag = v2.font(34); tw = d.textlength(tag, font=f_tag)
        d.rounded_rectangle((x0, dy, x0 + tw + 44, 58 + dy), 10, fill=(*pill, int(255 * a)))
        d.text((x0 + 22, 9 + dy), tag, font=f_tag, fill=(*v2.INK, int(255 * a)))
        f_w = v2.fit(d, who, 26, right - (x0 + tw + 64), "SemiBold", minsize=18)
        d.text((x0 + tw + 60, 17 + dy), who, font=f_w, fill=(*v2.WHITE, int(255 * a)), stroke_width=3, stroke_fill=(6, 10, 16))
        d.rounded_rectangle((x0, 68 + dy, right, 252), 18, fill=(*v2.INK, int(236 * a)), outline=(*tone, int(255 * a)), width=4)
        f_m = v2.fit(d, s["metric"], 80, v2.SAFE_R - x0 - 60)
        FS.draw(im, (x0 + 28, 80 + dy), s["metric"], f_m, (*tone, int(255 * a)), stamp, v2.SAFE_R - x0 - 60)
        name = s.get("strap_title") or s["title"]   # the faction gap strap says which side
        f_t = v2.fit(d, name, 42, v2.SAFE_R - x0 - 60, minsize=26)
        d.text((x0 + 28, 186 + dy), name, font=f_t, fill=(*v2.WHITE, int(255 * a)))
    if fold > .5:
        a = v2.ease(fold * 2 - 1); y0 = 186
        d.rounded_rectangle((x0, y0, right, 252), 12, fill=(*v2.INK, int(232 * a)), outline=(*tone, int(255 * a)), width=3)
        f_tag = v2.font(26); tw = d.textlength(tag, font=f_tag)
        d.rounded_rectangle((x0 + 10, y0 + 10, x0 + tw + 38, 242), 8, fill=(*pill, int(255 * a)))
        d.text((x0 + 24, y0 + 15), tag, font=f_tag, fill=(*v2.INK, int(255 * a)))
        mx = x0 + tw + 56
        f_m = v2.fit(d, s["metric"], 40, right - mx - 20, minsize=24)
        FS.draw(im, (mx, y0 + 11), s["metric"], f_m, (*tone, int(255 * a)), stamp, right - mx - 20)
    return im


def breaking_banner(t) -> Image.Image | None:
    """Red BREAKING NEWS bar that wipes across under the header as Zip's alert story starts (1.8 s)."""
    if not 0 <= t < 1.8: return None
    a = min(1, t / 0.12) * min(1, (1.8 - t) / 0.25)
    im = Image.new("RGBA", (W, 96), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    x1 = int(W * v2.ease(min(1, t / 0.3)))
    d.rectangle((0, 8, x1, 88), fill=(200, 30, 40, int(240 * a)))
    d.rectangle((0, 8, x1, 13), fill=(*v2.GOLD, int(255 * a))); d.rectangle((0, 83, x1, 88), fill=(*v2.GOLD, int(255 * a)))
    f = v2.font(52, "Black"); txt = FR.tr("BREAKING NEWS")
    if x1 > 200: d.text((v2.SAFE_L, 18), txt, font=f, fill=(255, 255, 255, int(255 * a)))
    return im


APP_ICON = ROOT / "public" / "icon-192.png"   # the icon the store page shows
APP_ICON_PX = 116
APP_LINES = ("Free app", "on Google Play")   # plain words, no Google badge or logo (Google's rules allow neither redrawn)


@functools.lru_cache(maxsize=2)
def app_icon(size) -> Image.Image:
    """The app's own icon with rounded corners; the header's candles if the file is missing."""
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    try: pic = Image.open(APP_ICON).convert("RGBA").resize((size, size), Image.LANCZOS)
    except OSError: v2.logo(ImageDraw.Draw(im), size * 0.24, size * 0.12, size / 88); return im
    mask = Image.new("L", (size * 4, size * 4), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size * 4 - 1, size * 4 - 1), size * 0.9, fill=255)
    im.paste(pic, (0, 0), mask.resize((size, size), Image.LANCZOS)); return im


SUB_BOX = (v2.SAFE_L, v2.TICKER[3] + 14, v2.SAFE_R, v2.TICKER[3] + 184)   # under the ticker, off Grix's chin (Dec 26)


def subscribe_card(t, box=SUB_BOX) -> Image.Image:
    """The sign-off card, one row under the ticker: the app's icon, "GoldCandle / Free app on Google Play", and the big
    SUBSCRIBE button. Dec 26 (Kevin's polish pick): the tall card sat over Grix's chin and mouth as he signed off; under
    the ticker it covers only the desk. Slides up in 0.3 s."""
    w, h = box[2] - box[0], box[3] - box[1]
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im); e = v2.ease(min(1, max(0, t) / 0.3)); dy = int(40 * (1 - e))
    d.rounded_rectangle((0, dy, w - 1, h - 1), 18, fill=(*v2.INK, 240), outline=v2.GOLD, width=4)
    ip = h - 40; icon = app_icon(ip); im.alpha_composite(icon, (20, dy + 20))
    txt = FR.tr("SUBSCRIBE"); bw = 330; pulse = int(3 * math.sin(t * 6)); bx = w - bw - 20
    d.rounded_rectangle((bx - pulse, dy + 28 - pulse, w - 20 + pulse, h - 28 + pulse), 14, fill=v2.GOLD)
    d.text((bx + bw / 2, dy + (h + 0) / 2), txt, font=v2.fit(d, txt, 50, bw - 30, "Black"), fill=v2.INK, anchor="mm")
    x = 20 + ip + 18; room = bx - x - 16
    d.text((x, dy + 14), "GoldCandle", font=v2.fit(d, "GoldCandle", 36, room, "Black"), fill=v2.WHITE)
    for i, line in enumerate(APP_LINES):
        line = FR.tr(line); d.text((x, dy + 62 + i * 46), line, font=v2.fit(d, line, 40, room, "Black"), fill=v2.GOLD)
    if e < 1: im.putalpha(im.getchannel("A").point(lambda q: int(q * e)))
    return im


def fade(im, a):
    """The layer with its alpha scaled by a (0..1)."""
    if a >= 1: return im
    im = im.copy(); im.putalpha(im.getchannel("A").point(lambda q: int(q * max(0.0, a)))); return im


def card_move(tc):
    """(x offset, alpha) of a chart card tc seconds after it comes in from the right. With the graphics kit it uses the kit's
    shared move (small overshoot, then settle); without it, the Dec 21 slide (90 px in 0.32 s, fading in)."""
    kit = v2.kit()
    if kit:
        dx, a = kit.slide(tc, 90, over=10); return -dx, a
    e = v2.ease(tc / 0.32); return int(90 * (1 - e)), e


WIPE_GAP = 4.0   # seconds between two brass shutters at least


def wipe_cuts(beats):
    """Where the brass shutter plays. Dec 26 (Kevin on the Dec 25 price alert: "alot of transitions"): it played on every
    change of shot, six times in 36 s, twice 0.6 s apart at the sign-off. Now only where another anchor takes over, at
    most one every WIPE_GAP seconds; the other changes are straight cuts, as a news edit does it."""
    out = []
    for k, b in enumerate(beats):
        if not k or b["speaker"] == beats[k - 1]["speaker"]: continue
        if out and b["start"] - out[-1] < WIPE_GAP: continue
        out.append(b["start"])
    return out


def wipe(im, t):
    """The transition over a cut (t is time from the cut): the kit's brass shutter (goblin_kit.shutter, audit P4), or, with the
    kit off (GOLDCANDLE_GRAPHICS_KIT=off), the old gold diagonal band that sweeps across in 0.24 s."""
    if v2.kit(): v2.kit().shutter(im, t); return
    if not -0.12 <= t < 0.12: return
    p = (t + 0.12) / 0.24; x = int(-500 + p * (W + 1000))
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    d.polygon([(x - 160, 0), (x + 40, 0), (x - 260, H), (x - 460, H)], fill=(*v2.GOLD, 235))
    d.polygon([(x + 70, 0), (x + 110, 0), (x - 190, H), (x - 230, H)], fill=(*v2.INK, 200))
    im.paste(ov, (0, 0), ov)

# ----------------------------------------------------------------------------- compose: camera life

# ROADMAP item 14: the camera is never quite still. A 2D move on the rendered picture, so it costs no render time:
# a slow push in on the anchor when the story's big figure is said, and a slight drift on the team shots. Captions,
# straps, cards and the ticker stay where they are. GOLDCANDLE_CAMERA_LIFE=off turns it off.
PUSH_MAX = 1.07        # at most 7 percent closer, about the head, so the mouth stays above the strap (test_camera_life.py)
PUSH_SECONDS = 1.6     # the push takes this long, starting a little before the figure is said, then holds
CREEP = 1.02           # a single with no figure creeps this much over its length
DRIFT_ZOOM, DRIFT_X, DRIFT_Y, DRIFT_PERIOD = 1.035, 0.012, 0.005, 9.0   # team shots: a slow sway of about 13 px


# Caption bands (media/ROADMAP.md V6, broadcast_v2.CAPTION_BANDS): one per kind of shot. Singles and the room use the upper
# band, so a cut between them keeps the words in place; chart and box shots use the lower band under the card. In the room
# a head that sits in the upper band (a camera framed higher than ESTABLISH or STAGE_WIDE) moves the words to the lower band.
CAPTION_SHOT_BAND = {"single": "upper", "room": "upper", "chart": "lower", "side": "lower", "boxes": "lower"}
HEAD_CLEAR = 40   # px between a band and a head point (the head point is about at the eyes; test_faces.py)


def caption_band(where, heads_y=()):
    """The band ("upper" or "lower") for this kind of shot. heads_y: screen rows of the heads in the room's camera."""
    band = CAPTION_SHOT_BAND.get(where, "lower")
    if where == "room":
        def clear(b):
            y0, y1 = v2.CAPTION_BANDS[b]
            return all(not (y0 - HEAD_CLEAR < y < y1 + HEAD_CLEAR) for y in heads_y)
        if not clear(band): band = next((b for b in ("upper", "lower") if clear(b)), band)
    return band


def room_heads_y(fr, now):
    """Rows of the heads in the frame of the shared newsroom's live camera (show_stage.py head_uv), those in the picture."""
    if not fr.stage: return ()
    uv = fr.stage.get("head_uv", {}).get(fr.stage_cam(now), {})
    return tuple((1 - v) * H for u, v in uv.values() if 0.0 < u < 1.0 and 0.0 < v < 1.0)


def camera_life_on():
    import os
    return os.environ.get("GOLDCANDLE_CAMERA_LIFE", "on").strip().lower() not in ("off", "0", "false", "no")


def figure_time(b):
    """Show second when the beat's big figure (the card's headline, else its first price) is first said, or None."""
    if not b.get("scene") or not b.get("words"): return None
    cues = v2.card_cues(b["scene"], [tuple(w) for w in b["words"]])
    for want in ("metric", "after", "before"):
        at = next((t for t, p in cues if p == want), None)
        if at is not None: return at
    return None


def figure_stamps(beats):
    """Per beat, the show second when its headline (the strap's or card's metric) is said, for the stamp (ROADMAP V5,
    media/figure_stamp.py), or None. Only beats that show the figure (hook and story singles, charts). A story single that
    follows the same story's single, whose strap is still up and already stamped, gets none: one stamp per strap."""
    out = []
    for k, b in enumerate(beats):
        at = None
        if b.get("role") in ("callback", "hook", "story") and b.get("shot") in ("single", "chart") and b.get("scene") and b.get("words"):
            at = next((t for t, p in v2.card_cues(b["scene"], [tuple(w) for w in b["words"]]) if p == "metric"), None)
        prev = beats[k - 1] if k else None
        if at is not None and b["shot"] == "single" and prev and prev.get("shot") == "single" and out[-1] is not None \
                and (prev.get("scene") or {}).get("metric") == b["scene"].get("metric") and (prev.get("scene") or {}).get("title") == b["scene"].get("title"):
            at = None
        out.append(at)
    return out


def figure_dings(beats, events):
    """("ding", second) cues for goblin_audio: one quiet coin on each stamp, skipped within FS.DING_GAP of another coin,
    slump or reveal sound so the mix never stacks two. None when GOLDCANDLE_FIGURE_STAMP=off."""
    if not FS.on(): return []
    busy = [at for name, at in events if name != "turn"]; out = []
    for at in figure_stamps(beats):
        if at is None or any(abs(at - x) < FS.DING_GAP for x in busy): continue
        out.append(("ding", at)); busy.append(at)
    return out


def camera_move(shot, b, now, fig_at=None, seed=0):
    """(zoom, dx, dy) for the full-frame picture at show second now: dx and dy are fractions of the frame."""
    if b["role"] == "sign": return (1.0, 0.0, 0.0)     # the sign-off card sits under the chin: keep the face where it was
    if shot == "single":
        if fig_at is not None:
            p = v2.ease(min(1.0, max(0.0, (now - fig_at + 0.3) / PUSH_SECONDS)))
            return (1 + (PUSH_MAX - 1) * p, 0.0, 0.0)
        p = min(1.0, max(0.0, (now - b["start"]) / max(1.0, b["length"])))
        return (1 + (CREEP - 1) * p, 0.0, 0.0)
    if shot in ("quad", "two"):
        ph = (seed % 628) / 100
        return (DRIFT_ZOOM, DRIFT_X * math.sin(2 * math.pi * now / DRIFT_PERIOD + ph),
                DRIFT_Y * math.sin(2 * math.pi * now / (DRIFT_PERIOD * 1.37) + ph))
    return (1.0, 0.0, 0.0)


def camera_box(size, zoom, cx, cy, dx=0.0, dy=0.0):
    """Source box (x0, y0, x1, y1) shown full frame: the point (cx, cy) lands (dx, dy) of the frame from where it was."""
    w, h = size; zw, zh = w / zoom, h / zoom
    x0 = min(max(0.0, cx - (cx + dx * w) / zoom), w - zw); y0 = min(max(0.0, cy - (cy + dy * h) / zoom), h - zh)
    return (x0, y0, x0 + zw, y0 + zh)


def camera_apply(img, move, head=None):
    """The picture with the move applied. head: (u, v) of the speaker in this camera; the push is about the head."""
    zoom, dx, dy = move
    if zoom <= 1.0005 and not dx and not dy: return img
    w, h = img.size
    cx, cy = (head[0] * w, (1 - head[1]) * h) if head and zoom > 1 and not (dx or dy) else (w / 2, h / 2)
    x0, y0, x1, y1 = camera_box((w, h), zoom, cx, cy, dx, dy)
    return img.transform((w, h), Image.Transform.AFFINE, ((x1 - x0) / w, 0, x0, 0, (y1 - y0) / h, y0), resample=Image.Resampling.BICUBIC)

# ----------------------------------------------------------------------------- compose: pictures

class Frames:
    """Rendered frames of each anchor at 15 fps (only the frames where they are on screen), or one still each."""
    def __init__(self, frames=None, stills=None):
        self.files, self.idx, self.uv, self.cache = {}, {}, {}, {}
        self.stage = None   # shared newsroom (show_stage.py): one camera-cut picture for everyone
        self.mids = {}      # RIFE's halfway pictures (rife_frames.py, ROADMAP item 15), only with GOLDCANDLE_RIFE=on
        if stills:
            for p in pathlib.Path(stills).glob("*.png"):
                self.files[p.stem] = [p]; self.idx[p.stem] = [0]
                uv = json.loads(p.with_suffix(".json").read_text()) if p.with_suffix(".json").exists() else [0.5, 0.58]
                self.uv[p.stem] = {"CAM_01": uv, "CAM_02": uv, "CAM_03": uv}
            self.cams = {}
        else:
            for d in pathlib.Path(frames).iterdir():
                if not d.is_dir(): continue
                fl = sorted(d.glob("frame-*.png")); self.files[d.name] = fl
                self.idx[d.name] = [int(f.stem.split("-")[1]) - 1 for f in fl]
                sh = json.loads((d / "shots.json").read_text()) if (d / "shots.json").exists() else {}
                self.uv[d.name] = sh.get("head_uv") or {c: sh.get("pip_head_uv", [0.5, 0.58]) for c in ("CAM_01", "CAM_02", "CAM_03")}
                if sh.get("stage"): self.stage = sh
                if RF.enabled():
                    self.mids[d.name] = RF.find_mids(d)
                    if self.mids[d.name]: print(f"SMOOTH {d.name}: {len(self.mids[d.name])} halfway pictures (RIFE)", flush=True)
            self.cams = {}

    def set_cams(self, plan_dir):
        for a in self.files:
            f = plan_dir / "anchors" / a / "cams.json"
            self.cams[a] = json.loads(f.read_text()) if f.exists() else [[0, "CAM_02"]]

    def cam(self, a, now):
        c = "CAM_02"
        for t0, name in self.cams.get(a, []):
            if t0 <= now + 1e-6: c = name
        return c

    def stage_cam(self, now):
        c = self.stage["cameras"][0]["camera"]
        for x in self.stage["cameras"]:
            if x["start"] <= now + 1e-6: c = x["camera"]
        return c

    def pip_uv(self, a, now):
        if self.stage: return self.stage["head_uv"].get(self.stage_cam(now), {}).get(a, [0.5, 0.42])
        return self.uv[a]["CAM_02"]

    def get(self, a, now):
        if self.stage: a = "stage"
        idx = self.idx.get(a)
        if not idx: return None
        if self.mids.get(a):   # 30 pictures a second: the halfway picture on the frame that used to repeat
            kind, i = RF.pick(now, idx, self.mids[a])
            f = self.mids[a][i] if kind == "mid" else self.files[a][idx.index(i)]
        else:
            i = int(now * ANCHOR_FPS); k = bisect.bisect_right(idx, i) - 1
            k = max(0, min(len(idx) - 1, k)); f = self.files[a][k]
        if self.cache.get(a, (None,))[0] != f:
            self.cache[a] = (f, Image.open(f).convert("RGB"))
        return self.cache[a][1]


def crop_head(img, uv, bw, bh, zoom=1.0, up=0.38):
    """Crop a box of aspect bw:bh around the head (head at `up` of the box height), then scale to bw x bh."""
    w, h = img.size; u, v = uv; cx, cy = u * w, (1 - v) * h
    ch = min(h, h * 0.36 / zoom * max(1.0, bh / bw)); cw = ch * bw / bh
    if cw > w: cw = w; ch = cw * bh / bw
    x0 = min(max(0, cx - cw / 2), w - cw); y0 = min(max(0, cy - ch * up), h - ch)
    return img.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((bw, bh), Image.Resampling.LANCZOS)


def box(img, uv, bw, bh, name, speaking, zoom=1.0):
    pic = crop_head(img, uv, bw, bh, zoom)
    if not speaking: pic = ImageEnhance.Brightness(pic).enhance(0.82)
    out = Image.new("RGBA", (bw + 12, bh + 12), (0, 0, 0, 0)); d = ImageDraw.Draw(out)
    d.rounded_rectangle((0, 0, bw + 11, bh + 11), 18, fill=v2.GOLD if speaking else v2.LINE)
    m = Image.new("L", (bw, bh), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, bw - 1, bh - 1), 14, fill=255)
    out.paste(pic, (6, 6), m)
    f = v2.font(28 if bw > 420 else 24, "Black"); tw = d.textlength(name, font=f)
    d.rounded_rectangle((16, bh - 46, 16 + tw + 28, bh - 4), 10, fill=(*v2.INK, 230))
    d.text((30, bh - 41), name, font=f, fill=v2.GOLD if speaking else v2.WHITE)
    if speaking:  # small red on-air dot by the name
        d.ellipse((16 + tw + 36, bh - 34, 16 + tw + 54, bh - 16), fill=(220, 40, 50))
    return out


def backdrop(img, seed, cache={}):
    key = id(img)
    if cache.get("k") != key:
        small = img.resize((W // 6, H // 6), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(6))
        im = small.resize((W, H), Image.Resampling.BICUBIC)
        cache["im"] = Image.blend(im, Image.new("RGB", (W, H), (10, 12, 18)), 0.62); cache["k"] = key
    return cache["im"].copy()


TOP, BOTTOM = 440, 1120   # box area between the header and the caption line


def layout(im, fr, b, now, anchors):
    vis = _visible(b, anchors); spk = b["speaker"]
    imgs = {a: fr.get(a, now) for a in vis}
    if any(v is None for v in imgs.values()): return
    n = len(vis)
    if b["shot"] == "two" or n == 2:
        order = [b["speaker"], b["partner"]] if b["shot"] == "two" else vis
        if order[0] != "grix" and "grix" in order: order = order[::-1]   # host always on the left
        bw, bh = 492, BOTTOM - TOP
        for i, a in enumerate(order):
            pic = box(imgs[a], fr.uv[a][fr.cam(a, now)], bw, bh, S.NAMES[a], a == spk, zoom=0.75)
            im.paste(pic, (34 + i * (bw + 28), TOP), pic)
    else:
        rows = [vis[:2], vis[2:]] if n > 2 else [vis]
        rh = (BOTTOM - TOP - 20) // len(rows)
        for r, row in enumerate(rows):
            bw = 492 if len(row) == 2 else 620
            x0 = (W - (len(row) * (bw + 12) + (len(row) - 1) * 16)) // 2
            for i, a in enumerate(row):
                pic = box(imgs[a], fr.uv[a][fr.cam(a, now)], bw, rh - 12, S.NAMES[a], a == spk, zoom=1.0)
                im.paste(pic, (x0 + i * (bw + 28), TOP + r * (rh + 20)), pic)


def tease_words(b):
    """The timed words of the question at the end of the hook ("Holding any? Here's my call."), or [] without one. The strap
    shows the hook's figure and item, so only these words get captions: most people watch with the sound off, and until Dec 27
    the one line that asks them to stay was never on screen."""
    said = str(b.get("tease") or "").split(); words = [tuple(w) for w in b.get("words") or []]
    return words[-len(said):] if said and [w[2] for w in words[-len(said):]] == said else []


def compose(plan_dir: pathlib.Path, out: pathlib.Path, frames=None, stills=None, start=0.0, end=None):
    meta = json.loads((plan_dir / "timeline.json").read_text()); episodes = json.loads((plan_dir / "episodes.json").read_text())
    beats, total, anchors, show = meta["timeline"], meta["total"], meta["anchors"], meta["show"]
    FR.ACTIVE = show.get("lang") == "fr"   # the renderers' fixed words and the card cues in French (media/french.py)
    fr = Frames(frames, stills); fr.set_cams(plan_dir)
    styled = v2.caption_style_on(); print("CAPTIONS:", "styled (V6)" if styled else "classic", flush=True)
    for b in beats:
        words = tease_words(b) if b["role"] == "hook" else [tuple(w) for w in b["words"]]; b["groups"] = v2.chunks(v2.display_words(words))
        if styled:
            dw = v2.display_words(words)
            b["sgroups"] = v2.chunks_styled(dw, v2.gold_marks(dw, b["scene"] if b["scene"] and b["kind"] != "news" else None))
        b["cues"] = v2.card_cues(b["scene"], words) if b["role"] == "story" and b["scene"] else []
    hdr = header(show); clock = data_clock(show)
    first_story = first_stories(beats)
    # the shared newsroom's cameras move in 3D now (show_shots.tv_moves): the 2D push and sway would stack on them
    life = camera_life_on() and not (fr.stage and fr.stage.get("moves3d")); figs = [figure_time(b) for b in beats]; stamps = figure_stamps(beats) if FS.on() else [None] * len(beats)
    statics = {}
    for k, b in enumerate(beats):
        if b["shot"] == "chart" or lead_split(b, first_story.get((b["kind"], b["speaker"])) == k) is not None:
            statics[k] = v2.card_static(episodes[b["kind"]], b["scene"])
    side = meta.get("side")
    if side:
        b = beats[side[0]]; side_card = v2.card_static(episodes[b["kind"]], b["scene"], (SIDE_CARD[2] - SIDE_CARD[0], SIDE_CARD[3] - SIDE_CARD[1]))
    corner = CD.plan(show, data_moment, beats, DATE_TAG_S) if slim_band() else None   # the classic header has no free row
    call = meta.get("call")
    if call is not None:
        b = beats[call]; call_is = call_scene(b); call_cues = v2.card_cues(call_is, [tuple(w) for w in b["words"]])
        call_pic = v2.card_static(episodes[b["kind"]], call_is, (SIDE_CARD[2] - SIDE_CARD[0], SIDE_CARD[3] - SIDE_CARD[1]))
    alert_start = next((b["start"] for b in beats if b["kind"] == "alert" and b["role"] == "story"), None)
    cuts = wipe_cuts(beats); teases = NT.spans(beats, "fr" if FR.ACTIVE else "en")
    end = total if end is None else min(total, end)
    # The title frame opens the video (frame 0, held meta["title"] seconds, then the hook). mix.wav runs on the video's
    # clock. A plan from before the title frame has no "title" and composes as it did. A part starting later has no title.
    title = float(meta.get("title", 0.0)); lead = title if start <= 0 else 0.0
    card_im = title_card(show, beats)[0] if lead else None
    card = card_im.tobytes() if lead else b""
    if card_im is not None:   # the same picture as frame 0, kept for the YouTube cover (media/thumbnail.py, Kevin Dec 23)
        card_im.save(out.parent / COVER_NAME, quality=92)
    args = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{W}x{H}", "-framerate", str(FPS), "-i", "-",
            "-ss", f"{start + title - lead:.3f}", "-i", str(plan_dir / "mix.wav"), "-af", e3.loud_filter(plan_dir / "mix.wav"), "-ac", "2", "-t", f"{lead + end - start:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-threads", "2",
            "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-movflags", "+faststart", str(out)]
    proc = sp.Popen(args, stdin=sp.PIPE)
    try:
        for f in range(math.ceil((lead + end - start) * FPS - 1e-6)):
            if f < round(lead * FPS):
                proc.stdin.write(card); continue
            now = start + (f - round(lead * FPS)) / FPS
            k, shot, ls = shot_at(beats, first_story, now)
            b = beats[k]; t = now - b["start"]; spk = b["speaker"]
            reacting = in_react(b, now)   # M10: captions keep the chart's band
            main = fr.get(spk, now)
            if fr.stage and shot in ("quad", "two") and main is not None:
                # Shared newsroom: the room and two-shots are real camera shots, no boxes.
                where = "room"; im = e3.full_anchor(main)
                if life: im = camera_apply(im, camera_move(shot, b, now, None, meta["seed"]))
                im.paste(e3.SHADE_RGB, (0, 0, W, H), shade()); im.paste(hdr, (0, 0), hdr)
            elif call is not None and call == k and shot == "single" and main is not None:   # yesterday's card beside Grix
                where = "side"; im = side_shot(main, fr.pip_uv(spk, now) if fr.stage else fr.uv[spk][fr.cam(spk, now)], now, hdr, call_pic, call_is, b["start"], call_cues, k > 0)
            elif shot == "single" and main is not None:
                where = "single"; im = e3.full_anchor(main)
                if life: im = camera_apply(im, camera_move(shot, b, now, figs[k]), fr.pip_uv(spk, now) if fr.stage else fr.uv[spk][fr.cam(spk, now)])
                im.paste(e3.SHADE_RGB, (0, 0, W, H), shade()); im.paste(hdr, (0, 0), hdr)
                stamp = None if stamps[k] is None else now - stamps[k]
                if b["role"] in ("hook", "callback"):   # the lead figure from the very first frame, under his face
                    st = strap(b, t, k > 0, stamp); im.paste(st, (0, 1070), st)   # after the track record, today's slides in
                elif reacting: pass   # a reaction cut (M10): no strap, the card comes straight back
                elif b["role"] == "story":
                    k0 = first_story.get((b["kind"], spk), k)
                    st = strap(b, now - beats[k0]["start"], k == k0, stamp); im.paste(st, (0, 1070), st)
                elif b["role"] == "sign":
                    c = subscribe_card(t - sign_split(b)); im.paste(c, SUB_BOX[:2], c)
            elif shot == "chart" and main is not None and side and side[0] == k and side[1] <= now < side[2]:
                where = "side"; im = side_shot(main, fr.pip_uv(spk, now) if fr.stage else fr.uv[spk][fr.cam(spk, now)], now, hdr, side_card, b["scene"], side[1], b["cues"])
            elif shot == "chart" and main is not None:
                where = "chart"; im = e3.set_backdrop(main, int(now * ANCHOR_FPS), hdr)
                tc = t - (ls or 0.0)
                card = v2.draw_card_dynamic(statics[k][0], statics[k][1], b["scene"], tc, False, [(at - b["start"] - (ls or 0.0), p) for at, p in b["cues"]])
                slide, e = card_move(tc); card = fade(card, e)
                im.paste(card, (v2.CARD[0] + slide, v2.CARD[1]), card)
                p = e3.pip(main, fr.pip_uv(spk, now)); im.paste(p, (v2.SAFE_L - 6, v2.CAPTION_Y - 40), p)
            else:
                where = "boxes"; im = backdrop(main if main is not None else Image.new("RGB", (W, H), v2.INK), meta["seed"])
                im.paste(e3.SHADE_RGB, (0, 0, W, H), shade()); im.paste(hdr, (0, 0), hdr)
                layout(im, fr, b, now, anchors)
            if where in ("side", "chart"): DESK.draw(im, show.get("host"), now)
            bug = on_air_bug(now, clock); im.paste(bug, (v2.SAFE_R + 150 - bug.width, 246), bug)
            tag = date_tag(show, now)
            if tag: im.paste(tag, (0, STRIP[1] + 12), tag)
            CD.draw(im, corner, now)
            if alert_start is not None:
                bb = breaking_banner(now - alert_start)
                if bb: im.paste(bb, (0, 960), bb)
            im.paste(v2.ticker_strip(show.get("ticker") or [], now), (0, v2.TICKER[1]))
            NT.draw(im, teases, now, "fr" if FR.ACTIVE else "en")
            group = next((g for g in b.get("sgroups" if styled else "groups", []) if g[0][0] - 0.05 <= now < g[-1][1] + 0.25), None)
            if styled:
                if group:   # the hook's groups are only its question (tease_words): the strap already shows the rest
                    cw = "chart" if reacting else where
                    band = caption_band(cw, room_heads_y(fr, now) if cw == "room" else ())
                    v2.caption_styled(im, group, now, band, cw == "chart")
            elif group and shot == "chart": v2.caption(im, group, now, not (side and side[0] == k and side[1] <= now < side[2]))
            elif b["role"] == "hook": pass   # the strap already shows what he says
            elif group and shot == "single" and where != "side":
                ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); v2.caption(ov, group, now, False)
                ov = ov.crop((0, v2.CAPTION_Y - 20, W, v2.CAPTION_Y + 200)); im.paste(ov, (0, e3.CAPTION_TOP), ov)
            elif group: v2.caption(im, group, now, False)
            for c in cuts: wipe(im, now - c)
            proc.stdin.write(im.convert("RGB").tobytes())
    finally:
        proc.stdin.close(); rc = proc.wait()
    if rc: raise sp.CalledProcessError(rc, args)
    print("COMPOSED", out, f"{lead + end - start:.2f}s ({lead:.1f}s title + {end - start:.2f}s of {total:.2f}s)", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(); sub = p.add_subparsers(dest="cmd", required=True)
    a1 = sub.add_parser("plan"); a1.add_argument("--episodes", type=pathlib.Path, required=True); a1.add_argument("--out", type=pathlib.Path, required=True)
    a1.add_argument("--kinds", nargs="*", help="only these episode kinds (default: every episode found)")
    a2 = sub.add_parser("compose"); a2.add_argument("--plan", type=pathlib.Path, required=True); a2.add_argument("--out", type=pathlib.Path, required=True)
    g = a2.add_mutually_exclusive_group(required=True); g.add_argument("--frames", type=pathlib.Path); g.add_argument("--stills", type=pathlib.Path)
    a2.add_argument("--start", type=float, default=0.0); a2.add_argument("--end", type=float)
    a = p.parse_args()
    if a.cmd == "plan": plan(a.episodes, a.out, a.kinds)
    else: compose(a.plan, a.out, a.frames, a.stills, a.start, a.end)
