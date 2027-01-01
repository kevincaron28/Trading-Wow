"""GoldCandle Weekly as a long YouTube video (Kevin, Dec 23: "Build both": the weekly recap as a 5 to 8 minute horizontal
video for YouTube, with a Short for TikTok and Instagram; long videos earn more per view and show up in YouTube search).

Cheap on purpose. A 30 s 3D Short takes about 1 to 1.5 hours of free GitHub machines, so an 8 minute 3D render would block
the show queue for a day. This video renders no 3D at all:

* Sound: the week's podcast episode (media/podcast.py: about 8 minutes from the same verified weekly recap, Grix, Zip,
  Fenwick and Mags). Nothing is re-voiced.
* Picture: a 1920x1080 2D broadcast drawn with Pillow in the goblin graphics kit (goblin_kit.py, ROADMAP V3): the speaking
  goblin's portrait in a brass frame (stills of our own 3D anchors, media/assets/anchors/), the crew row, the week's cards
  on the right, captions from the podcast's own words, a W2 segment name on every card, the market wire at the bottom.
* Cards: the weekly Short's own verified cards where the podcast reads the same story (broadcast_v2.card_static, the
  real price and index lines from produce.py's weekly plan); every other figure card is built from the podcast's spoken
  sentence, which podcast.py made from the verified recap, so every figure on screen is one that is said (rule 1). A mover
  or record card gets its weekly line only when the recap gives it and the line ends on the item's published price.
* Timing: podcast.py writes timeline.json (when each line is said). An older episode without one is timed from its
  pauses (align()).
* The opening is a title card (Kevin's Week in Gold art); YouTube's thumbnail is that card at 1280x720. The chapters in the
  description come from the segment times.

The Short: the 3D weekly Short already is the vertical cut of this week (made from the same recap), and it keeps posting
to TikTok, Instagram, Facebook and YouTube Shorts exactly as before. This video is YouTube only and changes no show.

Publishing: on since Jan 1, 2027 (Kevin's yes) while the empty switch file GOLDCANDLE_LONG_WEEKLY is at the repository root,
for weeks from 2027-01-05; the workflow posts it on YouTube with media/publish.py. Delete the file to stop posting. Repo variable
GOLDCANDLE_LONG_WEEKLY=off stops building it.

  python media/long_weekly.py build --episode EP_DIR --out OUT [--cards weekly-episode.json] [--recap recap.json --items
         items.json] [--short SHORT_DIR] [--start S --end E]
  python media/long_weekly.py stills --episode EP_DIR --out OUT [...] --at 0 30 60
EP_DIR holds the podcast's goldcandle-weekly-<key>.mp3, script.json or script.txt, and timeline.json when it has one.
"""
from __future__ import annotations
import argparse, datetime as dt, functools, hashlib, json, math, os, pathlib, re, subprocess as sp, sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import broadcast_v2 as v2   # noqa: E402
import shows                 # noqa: E402
import goblin_kit as K      # noqa: E402

W, H, FPS = 1920, 1080, 30
SWITCH = ROOT / "GOLDCANDLE_LONG_WEEKLY"
ANCHORS = HERE / "assets" / "anchors"
TITLE_ART = HERE / "title-art" / "week-in-gold.png"
TAIL = 10.0                   # seconds of end card after the last word (room for YouTube's end screen)
HARBOUR_LEAD = 2.2            # podcast.HARBOUR_LEAD: the harbour bed alone before the first word
WHO = ("grix", "zip", "fenwick", "mags")
NAME = dict(grix="GRIX", zip="ZIP", fenwick="FENWICK", mags="MAGS")
DESK = dict(grix="HOST", zip="THE ALERT WALL", fenwick="FENWICK'S LEDGER", mags="THE WORKBENCH")
TINT = dict(grix=(150, 92, 190), zip=(70, 110, 200), fenwick=(80, 150, 110), mags=(200, 80, 70))
# The podcast's segments, with their W2 in-world names (ROADMAP W2: "as the podcast's segment names") for the card tab and
# the chapter list. A segment this file doesn't know shows its own name.
SEGMENTS = {
    "cold open": ("THE BIG MOVE", "The biggest move of the week"),
    "hello": ("GOLDCANDLE WEEKLY", "Hello from the newsroom"),
    "market": ("FENWICK'S LEDGER", "Fenwick's Ledger: the whole market"),
    "risers": ("THE GADGETZAN WIRE", "The Gadgetzan Wire: what climbed"),
    "fallers": ("THE GADGETZAN WIRE", "The Gadgetzan Wire: what slid"),
    "record highs": ("THE RECORD BOOK", "The record book: new highs"),
    "item of the week": ("ITEM OF THE WEEK", "Item of the week"),
    "workbench": ("THE WORKBENCH", "The Workbench: flips and crafts"),
    "event calendar": ("EVENT CALENDAR", "The event calendar: what's on in the game"),
    "newsroom": ("FROM THE NEWSROOM", "Blizzard news of the week"),
    "faction gap": ("ACROSS THE COUNTER", "Across the Counter: Horde and Alliance"),
    "sign-off": ("SEE YOU NEXT WEEK", "Sign-off"),
}
CHAPTER_MIN = 10.0            # YouTube: at least 3 chapters, the first at 0:00, each at least 10 s
TAGS = ["WoW Forever", "World of Warcraft", "WoW Forever auction house", "Auction House", "WoW Gold", "GoldCandle",
        "GoldCandle Weekly", "WoW gold making", "WoW economy", "Horde auction house"]


def on() -> bool:
    """Building is on unless GOLDCANDLE_LONG_WEEKLY=off."""
    return os.environ.get("GOLDCANDLE_LONG_WEEKLY", "on").strip().lower() not in ("off", "0", "false", "no")


def posting_on() -> bool:
    """Posting needs the switch file (Kevin's yes after the first video)."""
    return SWITCH.exists()


# ============================================================================================ script and timing
def load_script(ep: pathlib.Path) -> list[dict]:
    """The episode's segments [{name, lines: [{who, text, fact}]}], from script.json, else script.txt."""
    j = ep / "script.json"
    if j.is_file():
        return [dict(name=s["name"], lines=[dict(who=l["who"], text=l["text"], fact=bool(l.get("fact"))) for l in s["lines"]])
                for s in json.loads(j.read_text())]
    segs = []
    for raw in (ep / "script.txt").read_text().splitlines():
        t = raw.strip()
        if not t: continue
        m = re.fullmatch(r"\[(.+)\]", t)
        if m: segs.append(dict(name=m.group(1), lines=[])); continue
        m = re.fullmatch(r"([A-Z]+): (.+)", t)
        if m and segs and m.group(1).lower() in WHO:
            # script.txt has no fact marks: a figure, a dated Blizzard post or the item of the week's own lines count as facts
            fact = bool(re.search(r"\d", m.group(2)) or re.match(r"From \w+day: ", m.group(2))
                        or (segs[-1]["name"] == "item of the week" and m.group(1) == "FENWICK"))
            segs[-1]["lines"].append(dict(who=m.group(1).lower(), text=m.group(2), fact=fact))
    return segs


def mp3_of(ep: pathlib.Path) -> pathlib.Path:
    hits = sorted(ep.glob("goldcandle-weekly-*.mp3"))
    if not hits: raise FileNotFoundError(f"no goldcandle-weekly-*.mp3 in {ep}")
    return hits[-1]


def key_of(ep: pathlib.Path) -> str:
    try: return json.loads((ep / "episode.json").read_text())["key"]
    except (OSError, ValueError, KeyError): return re.search(r"(\d{4}-\d{2}-\d{2})", mp3_of(ep).name).group(1)


def duration(path) -> float:
    return float(sp.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)]))


def silences(mp3, noise=-38, least=0.18) -> list[tuple[float, float]]:
    log = sp.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(mp3), "-af", f"silencedetect=noise={noise}dB:d={least}",
                  "-f", "null", "-"], capture_output=True, text=True, timeout=600).stderr
    st = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", log)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
    return [(max(0.0, a), b) for a, b in zip(st, en)]


def align(segs, sil, total) -> list[dict]:
    """align_once() three times at most: the speaking rate it times the lines with is measured again from its own result
    (the stings and tunes make a first guess from the whole length too slow)."""
    rate, out = None, []
    for _ in range(3):
        out, used = align_once(segs, sil, total, rate)
        lines = [l for s in segs for l in s["lines"]]
        inner = [(len(lines[k]["text"].split()), o["end"] - o["start"]) for k, o in enumerate(out) if 0 < k < len(out) - 1
                 and out[k]["seg"] == out[k - 1]["seg"]]
        if len(inner) < 3: break
        new = sum(w for w, _ in inner) / max(0.1, sum(d for _, d in inner))
        if abs(new - used) / used < 0.04: break
        rate = new
    return out


def align_once(segs, sil, total, rate=None):
    """Line times for an episode made before podcast.py wrote timeline.json, from the pauses in its sound. The lines are
    said in order with a pause between them (podcast.PAUSE_LINE), so each line ends where a detected silence starts. One
    silence per gap is picked (dynamic programming) so every line's length best fits its word count, longer silences
    preferred. Before a segment's first line comes its sound (a bell, or a sting) between two silences: that line may start
    after the second one."""
    lines = [(si, li, len(l["text"].split())) for si, s in enumerate(segs) for li, l in enumerate(s["lines"])]
    n = len(lines)
    if n == 0: return [], 1.0
    first = sil[0][1] if sil and sil[0][0] < 0.3 and sil[0][1] < 4 else 0.0
    # The harbour bed plays alone before the cold open (podcast W5, on since Dec 22) and isn't silent.
    if segs[0]["name"] == "cold open": first = max(first, HARBOUR_LEAD)
    cand = [s for s in sil if first + 0.5 < s[0] < total - 0.3]
    M = len(cand); INF = float("inf"); STING = 2.0
    words = sum(w for *_, w in lines)
    seg_first = [k > 0 and lines[k][0] != lines[k - 1][0] for k in range(n)]
    # words a second: sound that isn't silence, less the stings between segments and the opening and closing tunes
    loud = total - first - sum(b - a for a, b in sil if a >= first)
    rate = rate or words / max(1.0, loud - sum(seg_first) * 1.7 - 5.0)
    speech = [w / rate for *_, w in lines]
    def cost(k, a, b, gap, skipped):
        e = speech[k] + (STING if seg_first[k] and not skipped else 0.0)
        return (b - a - e) ** 2 / max(e, 1.0) - 0.8 * min(gap, 1.5)
    def starts(k, i):
        """(start, skipped, candidates used) for line k after the silence cand[i]."""
        out = [(cand[i][1], False, 1, 0.0)]
        if seg_first[k] and i + 1 < M and 0.3 <= cand[i + 1][0] - cand[i][1] <= 3.2: out.append((cand[i + 1][1], True, 2, min(1.5, cand[i + 1][1] - cand[i + 1][0])))
        return out
    # dp[k][j]: best cost with line k ending where cand[j] starts. The last line may end at any silence (a closing tune can
    # follow it) or at the end of the file (a virtual silence there).
    cand = cand + [(total, total)]; M = len(cand)
    dp = [[INF] * M for _ in range(n)]; back = [[None] * M for _ in range(n)]
    for j in range(M): dp[0][j] = cost(0, first, cand[j][0], cand[j][1] - cand[j][0], False)
    for k in range(1, n):
        for j in range(M):
            best, arg = INF, None
            for i in range(j):
                if dp[k - 1][i] == INF: continue
                for st, sk, used, extra in starts(k, i):
                    if i + used > j: continue
                    c = dp[k - 1][i] + cost(k, st, cand[j][0], cand[j][1] - cand[j][0], sk) - 0.8 * extra
                    if c < best: best, arg = c, (i, st)
            dp[k][j], back[k][j] = best, arg
    last = min(range(M), key=lambda j: dp[n - 1][j])
    if dp[n - 1][last] == INF: raise ValueError("no timing found")
    ends, begins = [None] * n, [first] + [None] * (n - 1)
    ends[n - 1] = last
    for k in range(n - 1, 0, -1):
        i, st = back[k][ends[k]]; ends[k - 1], begins[k] = i, st
    out = []
    for k, (si, li, _) in enumerate(lines):
        start = begins[k]; end = cand[ends[k]][0]
        if end - start > 1.35 * speech[k] + 0.8: end = start + 1.15 * speech[k]   # a tune after the line (opening, closing)
        out.append(dict(seg=si, line=li, start=round(start, 3), end=round(end, 3)))
    return out, rate


def timed_segments(ep: pathlib.Path, segs, mp3) -> list[dict]:
    """The segments with times: {name, start, end, lines: [{who, text, fact, start, end}]}. From the podcast's own
    timeline.json when its lines are this script's lines, else align()."""
    tl = ep / "timeline.json"
    if tl.is_file():
        try:
            t = json.loads(tl.read_text())
            same = [[l["text"] for l in s["lines"]] for s in t["segments"]] == [[l["text"] for l in s["lines"]] for s in segs]
            if same:
                return [dict(name=s["name"], start=s["start"], end=s["end"],
                             lines=[dict(who=l["who"], text=l["text"], fact=bool(l.get("fact")), start=l["start"], end=l["end"])
                                    for l in s["lines"]]) for s in t["segments"]]
            print("timeline.json is for another script; timing from the pauses")
        except (ValueError, KeyError, TypeError) as e:
            print("timeline.json unreadable; timing from the pauses:", e)
    total = duration(mp3)
    times = align(segs, silences(mp3), total)
    out = [dict(name=s["name"], lines=[]) for s in segs]
    for t in times:
        l = segs[t["seg"]]["lines"][t["line"]]
        out[t["seg"]]["lines"].append(dict(l, start=t["start"], end=t["end"]))
    for k, s in enumerate(out):
        s["start"] = 0.0 if k == 0 else round(out[k - 1]["lines"][-1]["end"] + 0.05, 3) if out[k - 1]["lines"] else 0.0
    for k, s in enumerate(out):
        s["end"] = out[k + 1]["start"] if k + 1 < len(out) else round(total, 3)
    return out


# ============================================================================================ figures from the words
GOLD_RX = re.compile(r"(?:(?P<g>\d[\d,]*) gold)(?:, (?P<s>\d+) silver)?(?:, (?P<c>\d+) copper)?"
                     r"|(?P<s2>\d+) silver(?:, (?P<c2>\d+) copper)?|(?P<c3>\d+) copper")
PCT_RX = re.compile(r"(\d+(?:\.\d+)?) percent")


def money(text) -> list[int]:
    """Every spoken price in the sentence, in copper, in order ("12 gold, 40 silver" -> 124000)."""
    out = []
    for m in GOLD_RX.finditer(text):
        g = int((m.group("g") or "0").replace(",", "")); s = int(m.group("s") or m.group("s2") or 0)
        c = int(m.group("c") or m.group("c2") or m.group("c3") or 0)
        out.append(g * 10000 + s * 100 + c)
    return out


def gold(copper) -> str:
    c = round(copper); g, r = divmod(c, 10000); s, c = divmod(r, 100)
    return " ".join(v for v in (f"{g:,}g" if g else "", f"{s}s" if s else "", f"{c}c" if c else "") if v) or "0c"


def pct_text(text):
    """(the card's big figure, tone) from the sentence's move words: "+81%" up, "−56%" down."""
    for words in ("more than tripled", "more than doubled", "doubled"):   # said without a figure: the card says the same words
        if re.search(rf"\b{words}\b", text): return words.upper(), "up"
    if re.search(r"\bbarely moved\b", text): return "0%", "gold"   # produce.moved: a move that shows as 0%
    m = re.search(r"\b(jumped|rose|up|dropped|fell|down) (\d+(?:\.\d+)?) percent", text)
    if not m: return None, "gold"
    down = m.group(1) in ("dropped", "fell", "down")
    return ("−" if down else "+") + m.group(2) + "%", "down" if down else "up"


def mover_name(text):
    for rx in (r"^Back to (?P<n>.+?): it ", r"^Then (?P<n>.+?)\. It ", r"^The biggest move of the week: (?P<n>.+?)\. It ",
               r"^(?P<n>.+?): (?:jumped|rose|dropped|fell|lost|barely moved|more than|doubled)",
               r"^(?P<n>.+?) (?:jumped|rose|dropped|fell|lost more|barely moved|more than|doubled)"):
        m = re.search(rx, text)
        if m: return m.group("n").strip()
    return None


def sold_note(text):
    bits = []
    m = re.search(r"That's its weekly (high|low)\.", text)
    if m: bits.append(f"Weekly {m.group(1)}")
    m = re.search(r"About ([\d,]+) sold a day", text)
    if m: bits.append(f"About {m.group(1)} sold a day")
    return " • ".join(bits)


def event_card(text, tab, ctx):
    """An event-calendar line's card: the event's name and last day from the dates line (said in words, shown as "JAN 2"),
    then Blizzard's highlights as words under the event's name, then its goods' seven-day moves. None: not such a line."""
    import game_events as GE
    said = [(GE.MONTHS.index(m) + 1, GE.ORDINAL.index(d) + 1) for m, d in
            re.findall(rf"\b({'|'.join(GE.MONTHS)}) ({'|'.join(sorted(GE.ORDINAL, key=len, reverse=True))})\b", text)]
    m = re.match(r"The (?P<n>.+?) (?:is on in WoW Forever\.|starts )", text)
    if m and len(said) >= 2:
        ctx["event"] = m.group("n"); ctx["said"] = []
        (am, ad), (bm, bd) = said[0], said[1]; soon = " starts " in text
        return dict(label="IN-GAME EVENT", title=ctx["event"], tone="gold", tab=tab,
                    metric=f"{'FROM' if soon else 'UNTIL'} {GE.MONTHS[(am if soon else bm) - 1][:3].upper()} {ad if soon else bd}",
                    note=f"Blizzard's dates: {GE.MONTHS[am - 1]} {ad} to {GE.MONTHS[bm - 1]} {bd}")
    name = ctx.get("event")
    if not name: return None
    if text.startswith(f"In the {name} basket: "):
        moves = [x[:1].upper() + x[1:] for x in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text.split(": ", 1)[1]) if x]
        return dict(text=moves, label="EVENT GOODS", title=name, tab=tab)
    ctx.setdefault("said", []).append(re.sub(r"^From Blizzard's post: ", "", text))
    return dict(text=list(ctx["said"]), label="IN-GAME EVENT", title=name, tab=tab)


def parse_card(seg: str, text: str, k: int, ctx: dict) -> dict | None:
    """A card scene (broadcast_v2.card_static's shape) or a text card {"text": ...} for one fact line, from its words only.
    k: the fact's number inside its segment (0 = first). ctx: kept between the lines of a segment (item of the week, news)."""
    seg_tab = SEGMENTS.get(seg, (seg.upper(), seg))[0]
    p = money(text); metric, tone = pct_text(text)
    if seg in ("risers", "fallers", "cold open"):
        name = mover_name(text)
        if name and metric and len(p) >= 1:
            before, after = (p[1], p[0]) if " sits at " in text else (p[0], p[-1]) if len(p) >= 2 else (None, p[0])
            label = ("TOP GAINER" if seg == "risers" else "TOP FALLER") if k == 0 else ("RISER" if seg == "risers" else "FALLER")
            s = dict(label=label, title=name, metric=metric, tone=tone, note=sold_note(text), tab=seg_tab)
            if before:
                s.update(before=before, after=after, before_key="START", after_key="END", before_label=gold(before), after_label=gold(after))
            return s
    if seg == "record highs":
        m = re.search(r"^(?P<n>.+?) (?:set a record|closed at)", text)
        days = re.search(r"the highest in (\d+) days of data", text)
        if m and len(p) >= 2:
            return dict(label="RECORD HIGH", title=m.group("n"), metric=gold(p[0]), tone="gold", tab=seg_tab,
                        before=p[1], after=p[0], before_key="OLD RECORD", after_key="NEW RECORD",
                        before_label=gold(p[1]), after_label=gold(p[0]),
                        note=f"Highest daily close in {days.group(1)} days of data" if days else "New highest daily close")
    if seg == "market":
        if "GoldCandle one hundred index" in text and metric:
            return dict(label="MARKET INDEX", title="GoldCandle 100", metric=metric, tone=tone, tab=seg_tab, note="100 most-traded items, this week")
        m = re.search(r"^(?P<n>.+?) moved the most of the sector indexes", text)
        if m and metric:
            return dict(label="SECTOR INDEX", title=f"{m.group('n')} index", metric=metric, tone=tone, tab=seg_tab, note="The sector index that moved most this week")
        m = re.search(r"traded (?:about )?(?P<n>[\d.,]+)(?: (?P<u>thousand|million))? gold a day", text)
        if m:
            short = m.group("n") + {"thousand": "K", "million": "M", None: ""}[m.group("u")]
            vs = re.search(r", (up|down) (\d+(?:\.\d+)?) percent on last week", text)
            same = "about the same as last week" in text
            note = (f"{'Up' if vs.group(1) == 'up' else 'Down'} {vs.group(2)}% on last week" if vs else "About the same as last week" if same else "")
            return dict(label="GOLD TRADED", title="Gold traded a day", metric=f"{short} gold", tone="up" if vs and vs.group(1) == "up" else "down" if vs else "gold", tab=seg_tab, note=note)
    if seg == "workbench":
        m = re.search(r"flagged (\d+) flips this week, and (\d+) hit their target", text)
        if m: return dict(label="FLIP SCORECARD", title="Flips that hit their target", metric=f"{m.group(2)}/{m.group(1)}", tone="gold", tab=seg_tab, note="Flips GoldCandle flagged this week")
        m = re.search(r"^The best one was (?P<n>.+?), about .+ profit each", text)
        if m and p: return dict(label="DOCKSIDE FLIP", title=m.group("n"), metric=gold(p[0]), tone="gold", tab=seg_tab, note="The week's best flip, profit each")
        m = re.search(r"^Best craft at the end of the week: (?P<n>.+?), about .+ profit each(?:, a (?P<m>[\d.]+) percent margin)?", text)
        if m and p: return dict(label="TOP CRAFT", title=m.group("n"), metric=gold(p[0]), tone="gold", tab=seg_tab,
                                note="Profit each" + (f" • {m.group('m')}% margin after the auction house cut" if m.group("m") else ""))
        m = re.search(r"^Then (?P<n>.+?), about .+ each\.$", text)
        if m and p: return dict(label="CRAFT", title=m.group("n"), metric=gold(p[0]), tone="gold", tab=seg_tab, note="Profit each")
        if text.startswith("Raid consumable sales") and metric:
            return dict(label="RAID SUPPLIES", title="Raid consumable sales", metric=metric, tone=tone, tab="GUILD BANK HOUR", note="Compared with last week")
    if seg == "faction gap":
        m = re.search(r"^(?:And the other way\. |Now Blackwater, the neutral house\. |Also at Blackwater\. )?(?P<n>[^:]+): ", text)
        sides = re.findall(r"(?:on (Alliance|Horde)|at (Blackwater))", text)
        if m and len(p) >= 2 and len(sides) >= 2:
            a, b = (x[0] or x[1] for x in sides[:2])
            s = dict(label="FACTION GAP", title=m.group("n").strip(), tab=seg_tab, before=p[0], after=p[1],
                     before_key=a.upper(), after_key=b.upper(), before_label=gold(p[0]), after_label=gold(p[1]))
            less = re.search(r"That's (\d+(?:\.\d+)?) percent less (?:on|at) (\w+)", text)
            left = re.search(r"leaves (.+?) each, if it sells", text)
            if less: s.update(metric=f"{less.group(1)}% less", tone="gold", note=f"Cheaper on {less.group(2)} right now")
            elif left and len(p) >= 3: s.update(metric=gold(p[2]), tone="gold", note="Left each after the 15% Blackwater cut, if it sells")
            else: s.update(metric=gold(min(p[0], p[1])), tone="gold", note="Prices right now")
            return s
        m = re.search(r"Out of (\d+) items that sell well on both sides, (\d+) are cheaper on Alliance and (\d+) on Horde", text)
        if m: return dict(label="FACTION GAP", title=f"Cheaper side, {m.group(1)} items", metric=f"{m.group(2)} vs {m.group(3)}", tone="gold", tab=seg_tab,
                          note="Items cheaper on Alliance vs cheaper on Horde")
    if seg == "item of the week":
        m = re.search(r"^This week it's (?P<n>.+?), ", text)
        if m: ctx["item"] = m.group("n"); ctx["said"] = []
        ctx.setdefault("said", []).append(text)
        return dict(text=list(ctx["said"]), label="ITEM OF THE WEEK", title=ctx.get("item") or "Item of the week", tab=seg_tab)
    if seg == "event calendar":   # media/game_events.podcast_segment's lines: the dates, Blizzard's highlights, the basket
        card = event_card(text, seg_tab, ctx)
        if card: return card
    if seg == "newsroom":
        m = re.match(r"From (\w+day): (.+)", text)
        if m: ctx["day"] = m.group(1); ctx["said"] = [m.group(2)]
        else: ctx.setdefault("said", []).append(text)
        return dict(text=list(ctx["said"]), label="BLIZZARD NEWS", title=f"From {ctx['day']}" if ctx.get("day") else "This week", tab=seg_tab)
    return dict(text=[text], label=seg_tab, title=SEGMENTS.get(seg, (seg, seg.capitalize()))[1], tab=seg_tab)


def short_card(seg, text, cards) -> dict | None:
    """The weekly Short's own card (produce.py's verified scene, with its real price or index line) for the same story."""
    if not cards: return None
    scenes = cards.get("scenes") or []
    if seg in ("risers", "fallers"):
        name = mover_name(text)
        for s in scenes:
            if s.get("label") in ("TOP GAINER", "TOP FALLER") and s.get("title") == name: return s
    if seg == "market" and "GoldCandle one hundred index" in text:
        return next((s for s in scenes if s.get("label") == "MARKET INDEX"), None)
    if seg == "market" and re.search(r"traded .* gold a day", text):
        return next((s for s in scenes if s.get("label") == "GOLD TRADED"), None)
    if seg == "workbench" and re.search(r"flagged \d+ flips", text):
        return next((s for s in scenes if s.get("label") == "FLIP SCORECARD"), None)
    return None


def add_sparks(scene, recap, catalog):
    """The item's weekly line from the recap (sparks), only when its last point is the price the recap published for that
    item and that price rounds to the spoken one; also its id (for its icon)."""
    if not (recap and catalog) or "text" in scene or scene.get("spark"): return scene
    ids = [k for k, row in catalog.items() if isinstance(row, list) and row and isinstance(row[0], str) and row[0].strip() == scene.get("title")]
    if len(ids) != 1: return scene
    item = ids[0]; scene["item_id"] = int(item)
    rows = [r for key in ("risers", "fallers") for r in recap.get(key) or [] if isinstance(r, list) and str(r[0]) == item]
    highs = [r for r in recap.get("highs") or [] if isinstance(r, list) and str(r[0]) == item]
    spark = (recap.get("sparks") or {}).get(item)
    vals = [v for v in spark or [] if isinstance(v, (int, float)) and v > 0]
    if len(vals) < 4: return scene
    published = rows[0][2] if rows and scene.get("label") != "RECORD HIGH" else highs[0][1] if highs and scene.get("label") == "RECORD HIGH" else None
    if published is None or abs(vals[-1] - published) > published * 0.001: return scene
    if scene.get("after") is not None and abs(round(published) - scene["after"]) > max(50, published * 0.006): return scene
    scene["spark"] = spark
    return scene


# ============================================================================================ the plan
def plan(timed, cards=None, recap=None, catalog=None, key=""):
    """Everything the frames need, in show time: per line its speaker and card, the segment cards, captions, chapters."""
    beats, ticker, ctxs = [], [], {}
    for si, s in enumerate(timed):
        k = 0; current = None
        for li, l in enumerate(s["lines"]):
            card = None
            if l["fact"] and s["name"] not in ("cold open",):
                ctx = ctxs.setdefault(si, {})
                card = short_card(s["name"], l["text"], cards)
                if card is not None: card = dict(card, tab=SEGMENTS.get(s["name"], (s["name"].upper(),))[0], short=True)
                else: card = parse_card(s["name"], l["text"], k, ctx)
                if card is not None: card = add_sparks(card, recap, catalog)
                k += 1
            if card is not None: current = card
            beats.append(dict(seg=si, who=l["who"], text=l["text"], start=l["start"], end=l["end"], card=current,
                              card_id=f"{si}-{id(current)}" if current is not None else f"{si}-title"))
            if card is not None and "text" not in card and card.get("metric") and s["name"] in ("risers", "fallers", "record highs"):
                ticker.append((f"{card['title'].upper()} {card['metric']}" if s["name"] != "record highs" else f"{card['title'].upper()} RECORD {card['metric']}",
                               card.get("tone", "gold")))
    # the cold open's figure, for the title card, the YouTube title and the thumbnail
    cold = next((l["text"] for s in timed if s["name"] == "cold open" for l in s["lines"]), "")
    head = dict(name=mover_name(cold), metric=pct_text(cold)[0], tone=pct_text(cold)[1], price=gold(money(cold)[-1]) if money(cold) else None)
    return dict(key=key, segments=[dict(name=s["name"], start=s["start"], end=s["end"]) for s in timed], beats=beats,
                ticker=ticker, head=head, end=max([b["end"] for b in beats] + [timed[-1]["end"] if timed else 0]),
                cards_ep=cards)


def chapters(segments, total) -> list[tuple[float, str]]:
    """(start, title) for the description: the first at 0:00, each at least CHAPTER_MIN long (a shorter one is folded
    into the one before it), at least 3, else none."""
    out = []
    for s in segments:
        title = SEGMENTS.get(s["name"], (None, s["name"].capitalize()))[1]
        if not out: out.append([0.0, title]); continue
        if s["start"] - out[-1][0] < CHAPTER_MIN: continue
        out.append([s["start"], title])
    while len(out) > 1 and total - out[-1][0] < CHAPTER_MIN: out.pop()
    return [(round(a, 1), t) for a, t in out] if len(out) >= 3 else []


def stamp(sec) -> str:
    sec = int(sec); h, r = divmod(sec, 3600); m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def nice_date(key):
    return dt.date.fromisoformat(key).strftime("%B %-d, %Y")


def title_text(head, key) -> str:
    """The YouTube title: the week's biggest move, the game, the week. Under 100 characters; every figure is the cold open's."""
    short = dt.date.fromisoformat(key).strftime("%b %-d")
    tail = f"WoW Forever Auction House, Week of {short} | GoldCandle Weekly"
    if head.get("name") and head.get("metric"):
        for t in (f"{head['name']} {head['metric']} | {tail}", f"{head['name']} {head['metric']} | WoW Forever AH, Week of {short}"):
            if len(t) <= 100: return t
    return tail[:100]


def metadata(p, key, notes_text=None, total=None) -> dict:
    """publication.json for media/publish.py (YouTube only)."""
    ch = chapters(p["segments"], total or p["end"])
    facts = [b["text"] for b in p["beats"] if b["card"] is not None and re.search(r"\d", b["text"])]
    if notes_text:
        m = re.search(r"This week's figures:\n(.*?)\n\n", notes_text, re.S)
        if m: facts = [x[2:] for x in m.group(1).splitlines() if x.startswith("- ")]
    desc = [f"The whole week on the World of Warcraft Forever auction house (US, PvP, Horde), from the US weekly reset of "
            f"{nice_date(key)}: the biggest climbers and slides, the GoldCandle 100 market index, record highs, flips, crafts, "
            "Blizzard's news and the Horde and Alliance price gap. Grix hosts, with Zip, Fenwick and Mags.", ""]
    if ch: desc += ["Chapters:"] + [f"{stamp(a)} {t}" for a, t in ch] + [""]
    seen = set(); body = []
    for f in facts:
        if f not in seen: seen.add(f); body.append(f"- {f}")
    desc += ["This week's figures:"] + body + [""]
    desc += [f"Data: GoldCandle weekly recap, US weekly reset to reset, {key}. Source: https://data.kcaron.top/recap/113/weekly-{key}.json",
             "Prices are auction house estimates in game gold, not advice.",
             "Grix, Zip, Fenwick and Mags are AI anchors with AI voices.",
             "Live prices: search GoldCandle, free on Google Play: https://play.google.com/store/apps/details?id=top.kcaron.goldline",
             f"This week as a podcast, GoldCandle Weekly on Spotify: {shows.PODCAST}",
             "The 30-second version of this week is on the channel's Shorts: https://www.youtube.com/@GrixGoldCandle"]
    text = "\n".join(desc).replace("<", "").replace(">", "")
    if len(text) > 5000:       # the figures list goes first, never the chapters or the disclosures
        keep = text.split("This week's figures:")[0]; tail = text[text.index("Data: "):]
        figs = [b for b in body]; room = 5000 - len(keep) - len(tail) - 40
        cut = []
        for b in figs:
            if sum(len(x) + 1 for x in cut) + len(b) + 1 > room: break
            cut.append(b)
        text = keep + "This week's figures:\n" + "\n".join(cut) + "\n\n" + tail
    snap = dt.datetime.combine(dt.date.fromisoformat(key), dt.time(15), dt.timezone.utc)
    return {"episode_id": f"goldcandle-long-weekly-{key}", "format": "long-weekly",
            "source": f"https://data.kcaron.top/recap/113/weekly-{key}.json", "data_timestamp_utc": snap.isoformat(),
            "youtube": {"title": title_text(p["head"], key), "description": text, "tags": TAGS, "language": "en", "made_for_kids": False},
            "chapters": [dict(start=a, title=t) for a, t in ch], "approval_required": True, "publication_status": "awaiting_review"}


def captions_timeline(p) -> dict:
    """The words with times, in the show-timeline shape media/captions.py reads (YouTube captions file)."""
    return {"title": 0.0, "timeline": [dict(words=[[round(a, 3), round(b, 3), w] for a, b, w in v2.word_times(b_["text"], b_["start"], b_["end"])])
                                       for b_ in p["beats"]]}


# ============================================================================================ drawing
NAVY_BG = ((14, 22, 38), (6, 10, 18))


@functools.lru_cache(maxsize=1)
def background() -> Image.Image:
    """Dark navy with a warm glow behind the card, a faint ledger grid and a vignette."""
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None]; x = np.linspace(0, 1, W, dtype=np.float32)[None, :]
    top, bot = np.array(NAVY_BG[0], np.float32), np.array(NAVY_BG[1], np.float32)
    base = top * (1 - y[..., None]) + bot * y[..., None] + np.zeros((1, W, 1), np.float32)
    glow = np.exp(-(((x - 0.66) ** 2) / 0.09 + ((y - 0.45) ** 2) / 0.12))[..., None]
    base = base + glow * np.array([38, 28, 10], np.float32)
    vig = 1 - 0.45 * np.clip(((x - .5) ** 2 + (y - .5) ** 2) * 2.2, 0, 1)[..., None]
    im = Image.fromarray(np.clip(base * vig, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im)
    for gx in range(0, W, 80): d.line((gx, 96, gx, 1010), fill=(22, 32, 50))
    for gy in range(96, 1010, 80): d.line((0, gy, W, gy), fill=(22, 32, 50))
    return im


@functools.lru_cache(maxsize=8)
def portrait(who: str, size: int) -> Image.Image:
    """The goblin's still (our own 3D render), square, RGB; a brass medallion with the name's letter when it is missing."""
    p = ANCHORS / f"{who}.jpg"
    if p.is_file():
        im = Image.open(p).convert("RGB")
        s = min(im.size); im = im.crop(((im.width - s) // 2, (im.height - s) // 2, (im.width + s) // 2, (im.height + s) // 2))
        return im.resize((size, size), Image.LANCZOS)
    im = Image.new("RGB", (size, size), TINT.get(who, (90, 90, 90))); d = ImageDraw.Draw(im)
    d.text((size / 2, size / 2), NAME.get(who, who.upper())[:1], font=K.display(int(size * .6)), fill=K.BRASS_HI, anchor="mm")
    return im


def circle(im: Image.Image, ring=4) -> Image.Image:
    s = im.width; out = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    m = Image.new("L", (s * 2, s * 2), 0); ImageDraw.Draw(m).ellipse((0, 0, s * 2 - 1, s * 2 - 1), fill=255); m = m.resize((s, s), Image.LANCZOS)
    out.paste(im, (0, 0), m); d = ImageDraw.Draw(out)
    d.ellipse((1, 1, s - 2, s - 2), outline=K.BRASS, width=ring); d.ellipse((ring + 1, ring + 1, s - ring - 2, s - ring - 2), outline=K.BRASS_DK, width=1)
    return out


@functools.lru_cache(maxsize=8)
def medallion(who: str, size: int, lit: bool) -> Image.Image:
    im = portrait(who, size)
    if not lit:
        g = im.convert("L").convert("RGB"); im = Image.blend(im, g, .6).point(lambda v: int(v * .55))
    return circle(im, 4 if lit else 3)


@functools.lru_cache(maxsize=8)
def portrait_panel(who: str) -> Image.Image:
    """The big framed portrait of the speaker, with the name tab under it."""
    pl = K.plate(520, 520, 12, 22, True, "navy", 255).copy()
    pic = portrait(who, 488)
    m = Image.new("L", (488, 488), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, 487, 487), 14, fill=255)
    pl.paste(pic, (16, 16), m)
    return pl


@functools.lru_cache(maxsize=8)
def name_tab(who: str) -> Image.Image:
    im = Image.new("RGBA", (520, 64), (0, 0, 0, 0))
    t = K.tab(NAME.get(who, who.upper()), 32, 56); im.alpha_composite(t, (0, 4))
    d = ImageDraw.Draw(im); d.text((t.width + 16, 32), DESK.get(who, ""), font=v2.fit(d, DESK.get(who, ""), 28, 520 - t.width - 20, "Bold"), fill=v2.MUTED, anchor="lm")
    return im


CARD_BOX = (624, 124, 1856, 884)
CW, CH = CARD_BOX[2] - CARD_BOX[0], CARD_BOX[3] - CARD_BOX[1]


def wrap(d, text, f, maxw) -> list[str]:
    out, cur = [], ""
    for w in str(text).split():
        t = (cur + " " + w).strip()
        if cur and d.textlength(t, font=f) > maxw: out.append(cur); cur = w
        else: cur = t
    return out + ([cur] if cur else [])


def text_card(card) -> Image.Image:
    """A card of words: the tab, a title and the sentences said so far (news, the item of the week); the newest sentence is
    white, the earlier ones muted, oldest dropped first when they don't fit."""
    im = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); K.card_frame(im, v2.GOLD); d = ImageDraw.Draw(im)
    right = K.label_badge(d, 32, 36, card["label"], v2.GOLD, v2.SMALL)
    tab = card.get("tab")
    if tab and tab != card["label"]: d.text((CW - 34, 63), tab, font=K.display(28), fill=K.BRASS_HI, anchor="rm")
    tf = v2.fit(d, card["title"], 60, CW - 80, "ExtraBold", 36); d.text((40, 104), card["title"], font=tf, fill=v2.WHITE)
    top = 196; bottom = CH - 40; paras = card["text"]
    for size in (44, 40, 36, 33, 30):
        f = v2.font(size, "SemiBold"); blocks = [wrap(d, t, f, CW - 110) for t in paras]
        while len(blocks) > 1 and sum(len(b) for b in blocks) * (size + 12) + (len(blocks) - 1) * 18 > bottom - top: blocks.pop(0)
        if sum(len(b) for b in blocks) * (size + 12) + (len(blocks) - 1) * 18 <= bottom - top: break
    y = top
    for bi, b in enumerate(blocks):
        last = bi == len(blocks) - 1
        if not last: d.rectangle((40, y + 6, 45, y + len(b) * (size + 12) - 10), fill=K.BRASS_LO)
        for ln in b:
            if y + size > bottom: break
            d.text((40 if last else 60, y), ln, font=f, fill=v2.WHITE if last else v2.MUTED); y += size + 12
        y += 18
    return im


def segment_card(name: str, who: str, key: str) -> Image.Image:
    """A segment's title card before its first figure: the in-world name big, what it covers, who has it."""
    tab, chapter = SEGMENTS.get(name, (name.upper(), name.capitalize()))
    im = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); K.card_frame(im, v2.GOLD); d = ImageDraw.Draw(im)
    K.gear(d, CW / 2, 190, 62, 10); d.ellipse((CW / 2 - 18, 172, CW / 2 + 18, 208), fill=v2.GOLD)
    f = K.fit_display(d, tab, 96, CW - 120, 40)
    d.text((CW / 2, 330), tab, font=f, fill=v2.GOLD, anchor="mm", stroke_width=3, stroke_fill=K.EDGE)
    sub = chapter.split(": ", 1)[-1] if ": " in chapter else chapter
    if sub.upper() != tab: d.text((CW / 2, 420), sub, font=v2.fit(d, sub, 50, CW - 120, "SemiBold"), fill=v2.WHITE, anchor="mm")
    line = f"Week of {nice_date(key)}  •  WoW Forever  •  US PvP Horde" if key else "WoW Forever  •  US PvP Horde"
    d.text((CW / 2, CH - 90), line, font=v2.fit(d, line, 32, CW - 120, "Medium"), fill=v2.MUTED, anchor="mm")
    return im


def kit_card(card, ep, t=99.0) -> Image.Image:
    """A figure card in the Short's own look (broadcast_v2.card_static + draw_card_dynamic) at scene time t."""
    s = {k: v for k, v in card.items() if k not in ("tab", "short", "item_id")}
    if card.get("item_id") and not s.get("item"): s["icon_item"] = card["item_id"]
    c, geo = v2.card_static(ep, s, (CW, CH))
    out = v2.draw_card_dynamic(c, geo, s, t, False)
    tab = card.get("tab")
    if tab:
        d = ImageDraw.Draw(out); f = K.display(26)
        tw = d.textlength(tab, font=f); x0 = CW - 34 - tw - 24
        d.rounded_rectangle((x0, CH - 58, CW - 22, CH - 18), 8, fill=(8, 14, 24, 230), outline=K.BRASS_LO)
        d.text((CW - 34, CH - 38), tab, font=f, fill=K.BRASS_HI, anchor="rm")
    return out


def frame_ep(p) -> dict:
    """The episode fields the cards read (period words, prices-as-of): the Short's plan when given, else the week's reset."""
    if p.get("cards_ep"): return p["cards_ep"]
    snap = dt.datetime.combine(dt.date.fromisoformat(p["key"]), dt.time(15), dt.timezone.utc).timestamp() if p.get("key") else None
    return {"kind": "weekly", "snapshot": snap}


class Card:
    """Cached card pictures by beat card id: the finished card, and the first 1.7 s of a card with a line (it draws in)."""
    def __init__(self, p):
        self.p, self.ep, self.done, self.intro = p, frame_ep(p), {}, {}

    def get(self, beat, since):
        cid, card = beat["card_id"], beat["card"]
        if card is None:
            k = ("seg", beat["seg"], beat["who"])
            if k not in self.done: self.done[k] = segment_card(self.p["segments"][beat["seg"]]["name"], beat["who"], self.p["key"])
            return self.done[k]
        if "text" in card:
            k = ("text", cid, len(card["text"]))
            if k not in self.done: self.done[k] = text_card(card)
            return self.done[k]
        line = card.get("price_line") or card.get("candles") or card.get("index_chart") or card.get("spark")
        if line and since < 1.7:
            step = int(since * 15)
            k = (cid, step)
            if k not in self.intro:
                if len(self.intro) > 64: self.intro.clear()
                self.intro[k] = kit_card(card, self.ep, step / 15)
            return self.intro[k]
        if cid not in self.done: self.done[cid] = kit_card(card, self.ep)
        return self.done[cid]


def caption_groups(p):
    """Per beat: caption groups of words (start, end, word) up to 8 words / 52 characters, broken after punctuation."""
    out = []
    for b in p["beats"]:
        words = v2.display_words(v2.word_times(b["text"], b["start"], b["end"]))
        groups, cur = [], []
        for w in words:
            if cur and (len(cur) >= 8 or len(" ".join(x[2] for x in cur + [w])) > 52): groups.append(cur); cur = []
            cur.append(w)
            if w[2][-1] in ".!?;:" and len(cur) >= 3: groups.append(cur); cur = []
        if cur: groups.append(cur)
        out.append(groups)
    return out


FIG = re.compile(r"^[+\-−]?[\d.,]+%?$|^(gold|silver|copper|percent)[.,;:!?]?$", re.I)


def caption_layer(group, now) -> Image.Image:
    lit = next((i for i, (a, b, _) in enumerate(group) if a <= now < b + 0.05), -1)
    return _caption_layer(tuple(tuple(g) for g in group), lit)


@functools.lru_cache(maxsize=64)
def _caption_layer(group, lit) -> Image.Image:
    im = Image.new("RGBA", (1792, 84), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    f = v2.font(46, "Bold"); gap = 14
    ws = [w for _, _, w in group]; widths = [d.textlength(w, font=f) for w in ws]
    total = sum(widths) + gap * (len(ws) - 1); x = (1792 - total) / 2
    for i, ((a, b, w), wd) in enumerate(zip(group, widths)):
        if i == lit: d.rounded_rectangle((x - 8, 12, x + wd + 8, 74), 12, fill=(84, 116, 160, 235))
        col = v2.GOLD if FIG.match(w.strip(".,;:!?")) or FIG.match(w) else v2.WHITE
        d.text((x, 43), w, font=f, fill=col, anchor="lm", stroke_width=3, stroke_fill=(6, 10, 16)); x += wd + gap
    return im


@functools.lru_cache(maxsize=1)
def caption_plate():
    return K.plate(1792, 84, 4, 10, False, "navy", 215)


def levels(mp3, total) -> np.ndarray:
    """The voice's loudness per video frame, 0..1."""
    raw = sp.check_output(["ffmpeg", "-v", "error", "-i", str(mp3), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"])
    x = np.frombuffer(raw, np.float32); hop = 16000 // FPS
    n = int(total * FPS) + 2; out = np.zeros(n, np.float32)
    for i in range(min(n, len(x) // hop)):
        seg = x[i * hop:(i + 1) * hop]; out[i] = float(np.sqrt(np.mean(seg * seg)))
    ref = np.percentile(out[out > 0], 95) if np.any(out > 0) else 1
    return np.clip(out / max(ref, 1e-6), 0, 1)


def meter(level, t) -> Image.Image:
    im = Image.new("RGBA", (520, 30), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for k in range(20):
        x = k * 26; shape = 0.55 + 0.45 * math.sin(k * 1.7 + t * 9)
        h = 4 + int(24 * level * shape)
        col = v2.GOLD if level > 0.08 else K.BRASS_LO
        d.rounded_rectangle((x, 28 - h, x + 18, 28), 3, fill=col)
    return im


def chapter_rail(p, now, total) -> Image.Image:
    im = Image.new("RGBA", (1792, 14), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 4, 1791, 10), 3, fill=(30, 42, 62))
    x = 1792 * min(1, now / max(total, 1)); d.rounded_rectangle((0, 4, max(6, x), 10), 3, fill=K.BRASS)
    for s in p["segments"][1:]:
        sx = 1792 * s["start"] / max(total, 1); d.rectangle((sx - 1, 0, sx + 1, 14), fill=K.BRASS_HI)
    return im


@functools.lru_cache(maxsize=1)
def strip():
    return K.top_strip(W, 0, 92, v2.logo, "GOLDCANDLE", "WEEKLY")


@functools.lru_cache(maxsize=2)
def art_panel(w, h):
    """Kevin's Week in Gold title art, cut to w x h around Grix and the coins, faded into the navy on its left edge."""
    if not TITLE_ART.is_file(): return None
    art = Image.open(TITLE_ART).convert("RGB")
    s = w / h; ch = int(art.width / s) if art.width / art.height > s else art.height
    cw = int(ch * s); cw = min(cw, art.width); ch = int(cw / s)
    y0 = int(min(art.height - ch, max(0, art.height * 0.5 - ch * 0.5)))
    art = art.crop((0, y0, cw, y0 + ch)).resize((w, h), Image.LANCZOS).convert("RGBA")
    a = np.clip(np.linspace(0, 1.6, w), 0, 1) ** 1.2
    art.putalpha(Image.fromarray((np.tile(a, (h, 1)) * 255).astype(np.uint8), "L"))
    return art


def title_card(p) -> Image.Image:
    """The opening card (and the thumbnail): the show, the week, the biggest move with its figure, Kevin's title art."""
    im = background().convert("RGBA")
    art = art_panel(1000, 1080 - 96)
    if art is not None: im.alpha_composite(art, (W - 1000, 96))
    im.alpha_composite(strip(), (0, 0)); d = ImageDraw.Draw(im)
    x = 96
    d.text((x, 160), "GOLDCANDLE WEEKLY", font=K.display(78), fill=v2.GOLD, stroke_width=3, stroke_fill=K.EDGE)
    d.text((x, 258), "THE WEEK ON THE WOW FOREVER AUCTION HOUSE", font=v2.font(34, "Bold"), fill=v2.WHITE)
    d.text((x, 306), f"Week of {nice_date(p['key'])}  •  US PvP Horde", font=v2.font(34, "SemiBold"), fill=v2.MUTED)
    h = p["head"]
    if h.get("name") and h.get("metric"):
        t = K.tab("BIGGEST MOVE OF THE WEEK", 26, 48); im.alpha_composite(t, (x, 392)); d = ImageDraw.Draw(im)
        d.text((x, 458), h["name"], font=v2.fit(d, h["name"], 96, 860, "ExtraBold", 48), fill=v2.WHITE, stroke_width=2, stroke_fill=K.EDGE)
        col = v2.TONE.get(h["tone"], v2.GOLD)
        mf = v2.fit(d, h["metric"], 210, 820, "Black", 80)
        d.text((x, 570), h["metric"], font=mf, fill=col, stroke_width=4, stroke_fill=K.EDGE)
        if h.get("price"):
            d.text((x, 818), f"Now {h['price']}  •  Reset to reset", font=v2.font(40, "Bold"), fill=v2.WHITE, stroke_width=2, stroke_fill=K.EDGE)
    return im


def end_card(p, short_frame=None) -> Image.Image:
    """The sign-off: the crew, the app, the AI disclosure; the right side stays calm for YouTube's end screen."""
    im = background().convert("RGBA")
    art = art_panel(820, 1080 - 96)
    if art is not None: im.alpha_composite(K.fade(art, .55), (W - 820, 96))
    im.alpha_composite(strip(), (0, 0)); d = ImageDraw.Draw(im)
    x = 96
    d.text((x, 170), "SEE YOU NEXT WEEK, GOBLINS", font=K.display(70), fill=v2.GOLD, stroke_width=3, stroke_fill=K.EDGE)
    for i, who in enumerate(WHO):
        im.alpha_composite(medallion(who, 170, True), (x + i * 205, 300))
        d.text((x + i * 205 + 85, 490), NAME[who], font=K.display(30), fill=K.BRASS_HI, anchor="mm")
    d.text((x, 570), "Live prices: search GoldCandle", font=v2.font(50, "ExtraBold"), fill=v2.WHITE)
    d.text((x, 636), "Free on Google Play", font=v2.font(42, "Bold"), fill=v2.GOLD)
    for k, ln in enumerate(("Prices are auction house estimates in game gold, not advice.",
                            "Grix, Zip, Fenwick and Mags are AI anchors with AI voices.")):
        d.text((x, 740 + k * 46), ln, font=v2.font(32, "Medium"), fill=v2.MUTED)
    if short_frame is not None:
        sf = short_frame.convert("RGB").resize((360, 640), Image.LANCZOS)
        pl = K.plate(384, 664, 12, 18, True, "navy", 255).copy(); pl.paste(sf, (12, 12))
        im.alpha_composite(pl, (W - 520, 118)); d = ImageDraw.Draw(im)
        d.text((W - 328, 812), "THIS WEEK IN 30 SECONDS", font=K.display(26), fill=K.BRASS_HI, anchor="mm", stroke_width=2, stroke_fill=K.EDGE)
        d.text((W - 328, 852), "on our Shorts", font=v2.font(28, "SemiBold"), fill=v2.WHITE, anchor="mm", stroke_width=2, stroke_fill=K.EDGE)
    return im


@functools.lru_cache(maxsize=8)
def glow(step) -> Image.Image:
    g = Image.new("RGBA", (580, 580), (0, 0, 0, 0))
    ImageDraw.Draw(g).rounded_rectangle((20, 20, 560, 560), 30, outline=v2.GOLD + (int(150 * (step + 1) / 8),), width=12)
    return g.filter(ImageFilter.GaussianBlur(10))


class Wire:
    """The market wire (goblin_kit.ticker's look), its text drawn once on a long strip and moved: same picture, a frame in
    a fraction of the time."""
    H_, LABEL, SPEED = 56, 260, 120

    def __init__(self, items):
        base = K._ticker_base(W, self.H_, self.LABEL)
        probe = ImageDraw.Draw(Image.new("RGB", (4, 4))); f = v2.font(29, "Bold")
        seq = items or [("GOLDCANDLE WEEKLY", "gold")]
        widths = [int(probe.textlength(txt, font=f)) + 70 for txt, _ in seq]; self.loop = max(1, sum(widths))
        reps = math.ceil((W + self.loop) / self.loop) + 1
        strip_ = Image.new("RGBA", (self.loop * reps, self.H_), (0, 0, 0, 0)); d = ImageDraw.Draw(strip_); x = 0
        for _ in range(reps):
            for (txt, tn), wd in zip(seq, widths):
                d.text((x, self.H_ // 2 + 1), txt, font=f, fill=v2.TONE.get(tn, v2.WHITE), anchor="lm")
                cx, cy = x + wd - 37, self.H_ // 2 + 1
                d.polygon([(cx, cy - 7), (cx + 6, cy), (cx, cy + 7), (cx - 6, cy)], fill=K.BRASS, outline=K.BRASS_DK); x += wd
        self.strip, self.base = strip_, base.convert("RGBA")
        self.label = K.ticker_label(self.H_, self.LABEL - 14, "MARKET WIRE")

    def at(self, t) -> Image.Image:
        off = int((t * self.SPEED) % self.loop)
        im = self.base.copy(); im.alpha_composite(self.strip.crop((off, 0, off + W - self.LABEL, self.H_)), (self.LABEL, 0))
        im.alpha_composite(self.label, (0, 0))
        return im


class Frames:
    """Draws the frame at any time t (seconds)."""
    def __init__(self, p, mp3, total, short_frame=None):
        self.p, self.total = p, total
        self.cards = Card(p); self.groups = caption_groups(p)
        self.lv = levels(mp3, total) if mp3 else np.zeros(int(total * FPS) + 2, np.float32)
        self.title = title_card(p); self.endc = end_card(p, short_frame)
        segs = p["segments"]
        # the title card stays up through the cold open and the opening tune, until the hello's first word
        self.cold_end = next((b["start"] for b in p["beats"] if b["seg"] != 0), segs[0]["end"]) if segs and segs[0]["name"] == "cold open" else 0.0
        self.sign = next((s["start"] for s in segs if s["name"] == "sign-off"), p["end"])
        self.base = background().convert("RGBA"); self.base.alpha_composite(strip(), (0, 0)); self.still = (None, None)
        self.wire = Wire(p["ticker"])

    def beat_at(self, t):
        bs = self.p["beats"]; k = 0
        for i, b in enumerate(bs):
            if b["start"] <= t + 0.05: k = i
            else: break
        return k

    def speaker_at(self, t):
        bs = self.p["beats"]; k = self.beat_at(t); b = bs[k]
        return b["who"], (t - b["start"]) if b["start"] <= t else 9

    def card_start(self, k):
        bs = self.p["beats"]; cid = bs[k]["card_id"]; j = k
        while j > 0 and bs[j - 1]["card_id"] == cid: j -= 1
        return bs[j]["start"]

    def captions(self, im, t):
        k = self.beat_at(t); b = self.p["beats"][k]
        if not (b["start"] - 0.05 <= t <= b["end"] + 0.25): return
        grp = next((g for g in self.groups[k] if g[0][0] - 0.05 <= t <= g[-1][1] + 0.25), None)
        if grp is None: return
        im.alpha_composite(caption_plate(), (64, 900)); im.alpha_composite(caption_layer(grp, t), (64, 900))

    def ticker(self, im, t):
        im.paste(self.wire.at(t), (0, 1018))

    def frame(self, t) -> Image.Image:
        fi = min(len(self.lv) - 1, int(t * FPS))
        if t < self.cold_end:
            im = self.title.copy(); self.captions(im, t)
            im.alpha_composite(K.on_air(t, "AI ANCHORS  •  AI VOICES"), (W - 394, 22)); self.ticker(im, t)
            return im.convert("RGB")
        if t >= self.sign:
            im = self.endc.copy(); self.captions(im, t)
            im.alpha_composite(K.on_air(t, "AI ANCHORS  •  AI VOICES"), (W - 394, 22)); self.ticker(im, t)
            return im.convert("RGB")
        who, since = self.speaker_at(t)
        bs = self.p["beats"]; k = self.beat_at(t)
        prev = bs[k - 1]["who"] if k else who
        lvl = float(self.lv[fi]) if bs[k]["start"] <= t <= bs[k]["end"] else 0.0
        cstart = self.card_start(k); since_card = t - cstart
        card = self.cards.get(bs[k], since_card)
        dx, a = K.slide(since_card, 90)
        settled = since_card >= K.MOVE_S and not (prev != who and since < 0.25)
        skey = (who, id(card))
        if settled and self.still[0] == skey: im = self.still[1].copy()
        else:
            im = self.base.copy()
            pan = portrait_panel(who)
            if prev != who and since < 0.25: pan = Image.blend(portrait_panel(prev), pan, max(0.0, since / 0.25))
            im.alpha_composite(pan, (64, 124)); im.alpha_composite(name_tab(who), (64, 652))
            for i, w in enumerate(WHO): im.alpha_composite(medallion(w, 96, w == who), (64 + i * 141, 776))
            im.alpha_composite(K.fade(card, a) if a < 1 else card, (CARD_BOX[0] + dx, CARD_BOX[1]))
            if settled: self.still = (skey, im.copy())
        if lvl > 0.05: im.alpha_composite(glow(min(7, int(lvl * 8))), (34, 94))   # a gold glow round the frame while the goblin talks
        im.alpha_composite(K.on_air(t, "AI ANCHORS  •  AI VOICES"), (W - 394, 22))
        im.alpha_composite(meter(lvl, t), (64, 728))
        self.captions(im, t)
        im.alpha_composite(chapter_rail(self.p, t, self.total), (64, 994))
        self.ticker(im, t)
        return im.convert("RGB")


# ============================================================================================ output
def audio_with_tail(mp3, out_wav, tail, seed):
    """The podcast's sound, then `tail` seconds of the show's own synthesized bed, faded (no samples)."""
    raw = sp.check_output(["ffmpeg", "-v", "error", "-i", str(mp3), "-f", "f32le", "-ac", "2", "-ar", str(v2.SR), "-"])
    x = np.frombuffer(raw, np.float32).reshape(-1, 2)
    bed = v2.synth_music(tail, seed)[: int(tail * v2.SR)]
    env = np.minimum(1, np.arange(len(bed)) / (0.6 * v2.SR)) * np.clip((len(bed) - np.arange(len(bed))) / (3 * v2.SR), 0, 1)
    bed = (0.18 * bed * env).astype(np.float32)
    y = np.concatenate([x, np.stack([bed, bed], 1)])
    sp.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(v2.SR), "-ac", "2", "-i", "-", str(out_wav)], input=y.tobytes(), check=True)


def render(fr: Frames, audio, out_mp4, start=0.0, end=None):
    end = fr.total if end is None else min(end, fr.total)
    n = int(round((end - start) * FPS))
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}", "-i", str(audio),
           "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", os.environ.get("GOLDCANDLE_LONG_PRESET", "veryfast"),
           "-crf", "21", "-pix_fmt", "yuv420p", "-g", "60", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", str(out_mp4)]
    proc = sp.Popen(cmd, stdin=sp.PIPE)
    try:
        for i in range(n): proc.stdin.write(fr.frame(start + i / FPS).tobytes())
    finally:
        proc.stdin.close()
    if proc.wait() != 0: raise RuntimeError("ffmpeg failed")


def thumbnail(fr: Frames, path):
    im = fr.title.convert("RGB").resize((1280, 720), Image.LANCZOS)
    q = 92
    while True:
        im.save(path, quality=q)
        if path.stat().st_size <= 2_000_000 or q < 60: break
        q -= 8


def same_top(short_pub, name) -> bool:
    """True when the Short's own title names this episode's top item."""
    return bool(name) and str(name).lower() in str(((short_pub or {}).get("youtube") or {}).get("title") or "").lower()


def load_inputs(a):
    ep = pathlib.Path(a.episode); mp3 = mp3_of(ep); key = key_of(ep)
    segs = load_script(ep); timed = timed_segments(ep, segs, mp3)
    read = lambda f: json.loads(pathlib.Path(f).read_text()) if f and pathlib.Path(f).is_file() else None
    cards = read(a.cards)
    if cards and cards.get("key") not in (None, key): print("Short cards are for", cards.get("key"), "not", key, "- left out"); cards = None
    recap, catalog = read(a.recap), read(a.items)
    if recap and isinstance(recap.get("key"), str) and recap["key"] != key: recap = None
    p = plan(timed, cards, recap, catalog, key)
    short_frame = None
    if a.short:
        sd = pathlib.Path(a.short); tf = sd / "title-frame.jpg"
        same = (sd / "commit.txt").is_file() and key in (sd / "commit.txt").read_text()
        # The Short closes its week at 6 AM, hours before the reset this episode ends on, so its top item can be another one (Dec 29:
        # Unsanctified Grenade +113% there, EZ-Thro Shell +76% here). Two "biggest moves" on one screen read as a mistake.
        if tf.is_file() and same and same_top(read(sd / "publication.json"), p["head"]["name"]): short_frame = Image.open(tf)
    notes = (ep / "notes.txt").read_text() if (ep / "notes.txt").is_file() else None
    return ep, mp3, key, timed, p, short_frame, notes


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["build", "stills", "plan"])
    ap.add_argument("--episode", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--cards"); ap.add_argument("--recap"); ap.add_argument("--items"); ap.add_argument("--short")
    ap.add_argument("--start", type=float, default=0.0); ap.add_argument("--end", type=float)
    ap.add_argument("--at", type=float, nargs="*", default=[])
    a = ap.parse_args()
    if not on(): print("GOLDCANDLE_LONG_WEEKLY=off: no long weekly"); return
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    ep, mp3, key, timed, p, short_frame, notes = load_inputs(a)
    total = duration(mp3) + TAIL
    md = metadata(p, key, notes, total)
    (out / "plan.json").write_text(json.dumps(dict(segments=p["segments"], beats=[{k: v for k, v in b.items() if k != "card"} | {"card": (b["card"] or {}).get("label")} for b in p["beats"]]), indent=1))
    (out / "timeline.json").write_text(json.dumps(captions_timeline(p), indent=1))
    if a.cmd == "plan": print(json.dumps(md, indent=1)); return
    fr = Frames(p, mp3, total, short_frame)
    if a.cmd == "stills":
        for t in a.at: fr.frame(t).save(out / f"still-{t:g}.png"); print("still", t)
        thumbnail(fr, out / "thumbnail.jpg"); return
    wav = out / "audio.wav"; audio_with_tail(mp3, wav, TAIL, int(hashlib.sha256(key.encode()).hexdigest(), 16) % 1000)
    video = out / (md["episode_id"] + ".mp4")
    render(fr, wav, video, a.start, a.end); wav.unlink(missing_ok=True)
    thumbnail(fr, out / "thumbnail.jpg")
    md["sha256"] = hashlib.sha256(video.read_bytes()).hexdigest(); md["seconds"] = round(duration(video), 1)
    (out / "publication.json").write_text(json.dumps(md, indent=2, ensure_ascii=False))
    print(f"{video.name}: {md['seconds']} s, {video.stat().st_size / 1e6:.1f} MB; chapters {len(md['chapters'])}; title: {md['youtube']['title']}")


if __name__ == "__main__":
    main()
