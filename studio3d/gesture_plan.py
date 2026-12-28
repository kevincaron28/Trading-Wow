"""Gestures on the word that matters (media/ROADMAP.md item 10, Dec 21 2026). Plain Python, no Blender.

Before this, grix_motion._plan put a gesture a fixed 0.35 s after a line's first word and stand_wall.py did the same for
Zip, whatever was being said; chart beats got a point or a rub while the body was a blurred circle behind the card
(roadmap finding 5). Now a gesture is timed to speech, the way presenters move:

* the stressed word of a line is found from its word times (timeline.json "words"): the first figure ("41", "379
  percent", "19 gold"), else the item the line is about (its verified scene title, "Pristine Scale"), else the longest
  word in the first part of the line;
* the hand leaves the desk a moment earlier in a short wind-up (PREP: the arm lifts part of the way, the hand stays as it
  is, so no fingertip dips into the desk), then the stroke lands on the word, a few hundredths of a second before it
  (STROKE), and holds through the phrase;
* a gesture is planned only while the body is on screen: a whole line in a single, two-shot or room shot, and the first
  part of a desk's lead story until it cuts to the chart (show3d.lead_split). Chart beats get none.

GOLDCANDLE_WORD_GESTURES=0 brings back the fixed offsets (grix_motion._plan, stand_wall.gestures).
"""
import os, re

FIGURE = re.compile(r"\d|percent", re.I)
LEAD = 0.05           # the stroke peaks this long before the word starts (gesture apex leads the stressed syllable)
EARLY = 0.3           # the wind-up may start this long before the line (the beat before it is air or someone else)
LATE = 0.25           # the stroke lands at least this long before the body leaves the screen
STOP = {"the", "and", "that", "this", "with", "from", "into", "your", "what", "it's", "there", "their", "about",
        "today", "hours", "grix", "zip", "mags", "fenwick", "goldcandle"}


def on():
    return os.environ.get("GOLDCANDLE_WORD_GESTURES", "1") != "0"


def _bare(w):
    return re.sub(r"[^a-z0-9']", "", str(w).lower()).strip("'")


def lead_split(b, first):
    """Same as show3d.lead_split (test_gesture_plan.py checks): the first story of each desk opens on the anchor, then
    its chart takes the screen. Kept here so Blender needs neither numpy nor PIL to plan a gesture."""
    if not first or b.get("role") != "story" or b.get("shot") != "single" or b["length"] < 2.2: return None
    return min(2.6, 0.4 * b["length"]) if b["length"] >= 3.5 else 0.0


def visible(timeline, master=None):
    """{timeline index: seconds after the line's start until its body leaves the screen} for this anchor's own lines.
    master: the show's beats (timeline.json "timeline"), linked by each entry's "index"; without it (an episode with
    one anchor) a line shows the body for all of an "anchor" shot and none of a "chart" shot."""
    by = {b.get("index", k): b for k, b in enumerate(master or [])}
    firsts = {}
    for k, b in enumerate(master or []):
        if b.get("role") == "story" and b.get("shot") == "single": firsts.setdefault((b.get("kind"), b["speaker"]), b.get("index", k))
    out = {}
    for i, sc in enumerate(timeline):
        if sc.get("shot") not in ("anchor",): continue
        b = by.get(sc.get("index")) if master else None
        if b is None:
            out[i] = sc["length"]; continue
        if b.get("shot") == "chart": continue
        ls = lead_split(b, firsts.get((b.get("kind"), b["speaker"])) == b.get("index"))
        out[i] = ls if ls is not None else sc["length"]
    return out


def stressed(sc, title=None):
    """Words a gesture can land on, best first: (start, end, word, why). why: figure, item or word."""
    ws = [(float(w0), float(w1), w) for w0, w1, w in sc.get("words") or []]
    if not ws: return []
    out = [(w0, w1, w, "figure") for w0, w1, w in ws if FIGURE.search(w)]
    # "41 percent": one stress, on the number
    out = [x for k, x in enumerate(out) if not (k and _bare(x[2]) == "percent" and x[0] - out[k - 1][1] < 0.15)]
    names = [_bare(t) for t in str(title or "").split() if len(_bare(t)) > 2]
    if names:
        out += [(w0, w1, w, "item") for w0, w1, w in ws if _bare(w) == names[0]]
    head = ws[: max(1, int(len(ws) * 0.7))]
    plain = sorted([x for x in head if _bare(x[2]) not in STOP and len(_bare(x[2])) >= 4], key=lambda x: (-len(_bare(x[2])), x[0]))
    out += [(w0, w1, w, "word") for w0, w1, w in plain[:2]]
    return out


def plan_line(sc, until, title=None, prep=0.35, stroke=0.3, settle=0.16, min_hold=0.5, max_hold=1.1, second=False):
    """Gestures for one of the anchor's own lines: [(arrive, hold, word, why)], at most two. until: seconds after the
    line's start that the body stays on screen. second: also a second gesture on a later stressed word (rising stories)."""
    t0 = float(sc["start"]); lo = t0 - EARLY + prep + stroke; hi = t0 + until - LATE
    # the first that fits, best first: the earliest figure, then the item, then the longest word
    pick = next(((w0 - LEAD, w0, w1, why) for w0, w1, w, why in stressed(sc, title) if lo <= w0 - LEAD <= hi), None)
    if pick is None: return []
    arrive, w0, w1, why = pick
    hold = max(min_hold, min(max_hold, (w1 - w0) + 0.45, float(sc["length"]) * 0.3))
    out = [(round(arrive, 3), round(hold, 3), sc_word(sc, w0), why)]
    if second:
        after = arrive + hold + settle + 0.45 + prep + stroke
        for x0, x1, w, why2 in sorted(stressed(sc, title), key=lambda x: x[0]):
            a2 = x0 - LEAD
            if a2 >= after and a2 <= hi:
                out.append((round(a2, 3), round(max(min_hold, min(max_hold, float(sc["length"]) * 0.22)), 3), w, why2)); break
    return out


def sc_word(sc, w0):
    return next((w for a, b, w in sc.get("words") or [] if abs(float(a) - w0) < 1e-6), "")


def titles(timeline, master=None):
    """{timeline index: item name the line is about}, from the master beat's verified scene."""
    by = {b.get("index", k): b for k, b in enumerate(master or [])}
    return {i: ((by.get(sc.get("index")) or {}).get("scene") or {}).get("title") for i, sc in enumerate(timeline)}


def master_beats(plan_dir):
    """The show's beats next to an anchor's plan folder (SHOW/anchors/<id>/ -> SHOW/timeline.json), or None."""
    import json, pathlib
    if plan_dir is None: return None
    f = pathlib.Path(plan_dir).resolve().parent.parent / "timeline.json"
    try:
        meta = json.loads(f.read_text())
        return meta.get("timeline") if isinstance(meta.get("timeline"), list) and meta.get("anchors") else None
    except Exception:
        return None
