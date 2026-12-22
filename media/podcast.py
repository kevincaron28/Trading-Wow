"""GoldCandle Weekly: the weekly podcast (media/ROADMAP.md item 28; Kevin, Dec 22: "start the weekly podcast in parallel").

An audio show built from the same verified weekly recap as the Tuesday Short (recap/113/weekly-<key>.json), with no video
render. Grix hosts, Zip reacts from the alert wall, Fenwick reads the market index from his ledger and Mags (he/him) the
flips, crafts and raid consumables from his workbench.

Rules, as for the Shorts:
* Every figure comes from the recap file through produce.py's checks and spoken helpers; no AI model writes any figure.
* Talk between figures comes from fixed lines (studio3d/line_bank.py and the lists below) that hold no numbers, prices,
  causes or advice. test_podcast.py checks both.
* Nothing is posted: the script, notes, MP3 and cover go to --out. Publishing waits for Kevin's yes (ROADMAP item 28 step 3).

Usage: python podcast.py --out podcast-out [--key 2026-12-22] [--manual] [--fixtures DIR] [--script-only]
Voice engine: GOLDCANDLE_PODCAST_VOICE = now | natural | chatterbox (media/voice_compare.py), default natural.
"""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, os, pathlib, re, subprocess as sp, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(1, str(HERE.parent / "studio3d"))
import produce as P  # noqa: E402

SHOW = "GoldCandle Weekly"
LIMIT = 5                     # collector/weekly.ts keeps at most 5 of each list
BIG = 30                      # a move this size gets the bigger reaction
PAUSE_LINE, PAUSE_SEGMENT = 0.32, 0.8
WHO = ("grix", "zip", "fenwick", "mags")

# ---------------------------------------------------------------------------------------------- fixed talk, no numbers
INTRO = ["This is GoldCandle Weekly, the week on the World of Warcraft Forever auction house.",
         "Welcome to GoldCandle Weekly, the whole week of auction house prices, start to finish.",
         "You're listening to GoldCandle Weekly, where we go through the week on the auction house."]
CREW = ["With me as always: Zip on the alert wall, Fenwick at his ledger and Mags at the raid desk.",
        "The whole crew is in: Zip on the wall, Fenwick with his ledger, and Mags at the workbench.",
        "Zip, Fenwick and Mags are all at their desks, so let's get to it."]
ZIP_HELLO = ["Hi boss! Hi traders! The wall's been blinking all week!", "Zip here! So many lights to talk about!",
             "Hello hello! I've been waiting all week for this!", "Present, boss! The wall never sleeps!"]
TO_INDEX = ["Fenwick, how did the whole market do?", "Fenwick, what does the ledger say about the whole market?",
            "First, the big picture. Fenwick?"]
FENWICK_IN = ["Ah. Let me find the right page.", "One moment, the spectacles. Right.", "The ledger, yes. Here we are."]
TO_RISERS = ["Zip, what climbed this week?", "Zip, give me the climbers.", "Let's start with the winners. Zip, watch the wall."]
ZIP_RISERS = ["Green lights everywhere, boss!", "Oh, there's a lot of green!", "Climbers, coming right up!"]
TO_FALLERS = ["Now the other side. What slid?", "And the fallers, the shoppers' favourite part.", "Now, what got cheaper this week?"]
ZIP_FALLERS = ["Red lights, boss. Here we go.", "Shoppers, this part's for you!", "Some big slides on the wall!"]
TO_HIGHS = ["A few items set new records this week.", "Some items closed at their highest ever.", "Record book time."]
TO_MAGS = ["Mags, what did the workbench find?", "Mags, how did the flips and crafts do?", "Over to the workbench. Mags?"]
MAGS_IN = ["Right. Workbench report.", "Alright. Here's what paid off.", "Good. Let's count it up."]
TO_RAID = ["And for raid night?", "Mags, anything for the raiders?", "What about raid supplies?"]
OUTRO = ["That's the week on the floor.", "And that's the whole week at the auction house.", "That's everything on the board this week."]
CTA = "Search GoldCandle, free on Google Play, for the live prices. See you next week, goblins."


def pick(key, slot, lst, used=None):
    """A line for this week's episode, fixed per week and slot, never the same line twice in one episode, and never
    opening with the same first sentence as the line picked just before it ("Whoa. ..." twice in a row)."""
    n = int(hashlib.sha256(f"{key}/{slot}".encode()).hexdigest(), 16)
    first = lambda t: t.split(". ")[0]
    for k in range(len(lst)):
        t = lst[(n + k) % len(lst)]
        if used is None or (t not in used and first(t) != getattr(used, "last", None)):
            if used is not None: used.add(t); used.last = first(t)
            return t
    return lst[n % len(lst)]


class Used(set):
    last = None


def bank(name, *a):
    """A walked line list from studio3d/line_bank.py, or None when it can't be imported (no studio3d)."""
    try:
        import line_bank
        return [t.replace("{with}", "") for t in getattr(line_bank, name)(*a)]
    except Exception as e:  # noqa: BLE001 - the podcast must still build
        print("line bank unavailable:", e); return None


def mood_of(c):
    return ("up_big" if c >= BIG else "up") if c > 0 else ("down_big" if c <= -BIG else "down") if c < 0 else "gold"


# ---------------------------------------------------------------------------------------------- the script
def line(who, text, fact=False): return dict(who=who, text=text, fact=fact)


def build(r, catalog, key, now, manual=False):
    """The episode script: a list of segments, each a list of lines {who, text, fact}. None when the week has no
    verified market or movers (the same rule as the weekly Short)."""
    P.check_recap(r, "weekly", key, now, manual)
    market = P.index_row(r, "gl100")
    risers = P.valid_movers(r.get("risers"), catalog, 1)[:LIMIT]
    fallers = P.valid_movers(r.get("fallers"), catalog, -1)[:LIMIT]
    if not market or not (risers or fallers): return None
    sales = r.get("salesKnown") is not False
    sparks = r.get("sparks") or {}
    used = Used(); segs = []
    name = lambda i: P.name(catalog, i)

    def mover(row, slot, first=False):
        item, b, a, c, sold = row[:5]
        if row is top:   # the cold open already named it
            t = f"Back to {name(item)}: it {P.move_phrase(c)}, from {P.speech_gold(b)} to {P.speech_gold(a)}."
        else:
            t = [f"{name(item)} {P.move_phrase(c)} this week, from {P.speech_gold(b)} to {P.speech_gold(a)}.",
                 f"{name(item)}: {P.move_phrase(c)}. It started the week at {P.speech_gold(b)} and ends at {P.speech_gold(a)}.",
                 f"Then {name(item)}. It {P.move_phrase(c)}, and sits at {P.speech_gold(a)}, from {P.speech_gold(b)}."][P.shape(key, slot, 2 if first else 3)]
        if P.spark_extreme(sparks.get(str(item)), a): t += f" That's its weekly {P.spark_extreme(sparks.get(str(item)), a)}."
        if sales and sold >= 10: t += f" About {round(sold):,} sold a day."
        return t

    # 1. Cold open: the week's biggest verified move, payoff first.
    top = max(risers[:1] + fallers[:1], key=lambda x: abs(x[3]))
    lead = [f"{name(top[0])} {P.move_phrase(top[3])} this week, to {P.speech_gold(top[2])}.",
            f"The biggest move of the week: {name(top[0])}. It {P.move_phrase(top[3])}, to {P.speech_gold(top[2])}."][P.shape(key, "lead", 2)]
    segs.append(dict(name="cold open", sting=None, lines=[line("grix", lead, True)]))

    # 2. Hello.
    hello = bank("opens", mood_of(top[3])) or ["Good day, goblins. I'm Grix."]
    segs.append(dict(name="hello", sting="opening", lines=[
        line("grix", pick(key, "hello", hello, used)), line("grix", pick(key, "intro", INTRO, used)),
        line("grix", pick(key, "crew", CREW, used)), line("zip", pick(key, "zip-hello", ZIP_HELLO, used))]))

    # 3. The whole market (Fenwick's ledger).
    voice = f"The GoldCandle one hundred index {P.direction(market[3])} {P.speech_pct(market[3])} this week."
    lines = [line("grix", pick(key, "to-index", TO_INDEX, used)), line("fenwick", pick(key, "fenwick-in", FENWICK_IN, used)),
             line("fenwick", voice, True)]
    sector = P.biggest_sector(r, exclude=("raidprep",))
    if sector and abs(sector[3]) >= 5:
        lines.append(line("fenwick", f"{P.SECTORS[sector[0]]} moved the most of the sector indexes: {'up' if sector[3] > 0 else 'down'} {P.speech_pct(sector[3])}.", True))
    vol = r.get("volume") or {}
    if sales and P.positive(vol.get("perDay")):
        c = vol.get("change")
        t = f"Players traded {P.speech_amount(vol['perDay'] / 10000)} gold a day this week"
        t += (f", {'up' if c > 0 else 'down'} {P.speech_pct(c)} on last week." if P.number(c) and abs(c) >= 1 else
              ", about the same as last week." if P.number(c) else ".")
        lines.append(line("fenwick", t, True))
    segs.append(dict(name="market", sting="turn", lines=lines))

    # 4 and 5. Risers, then fallers: Grix reads, Zip reacts after each.
    for side, rows, to, zin in (("risers", risers, TO_RISERS, ZIP_RISERS), ("fallers", fallers, TO_FALLERS, ZIP_FALLERS)):
        if not rows: continue
        lines = [line("grix", pick(key, f"to-{side}", to, used)), line("zip", pick(key, f"zip-{side}", zin, used))]
        for k, row in enumerate(rows):
            lines.append(line("grix", mover(row, f"{side}{k}", first=k == 0), True))
            react = bank("reacts", mood_of(row[3]))
            if react: lines.append(line("zip", pick(key, f"react-{side}{k}", react, used)))
        segs.append(dict(name=side, sting="coins", lines=lines))

    # 6. Record highs.
    highs = [x for x in r.get("highs") or [] if isinstance(x, list) and len(x) >= 6 and name(x[0]) and P.positive(x[1])
             and P.positive(x[3]) and x[1] > x[3]][:LIMIT]
    if highs:
        lines = [line("grix", pick(key, "to-highs", TO_HIGHS, used))]
        for k, h in enumerate(highs):
            days = f", the highest in {h[4]} days of data" if P.positive(h[4]) else ""
            lines.append(line("grix", [f"{name(h[0])} closed at {P.speech_gold(h[1])}{days}. The old record was {P.speech_gold(h[3])}.",
                                       f"{name(h[0])} set a record, closing at {P.speech_gold(h[1])}, past its old best of {P.speech_gold(h[3])}."][P.shape(key, f"high{k}", 2)], True))
        segs.append(dict(name="record highs", sting="coins", lines=lines))

    # 7. Mags's workbench: the flip scorecard and the best crafts.
    lines = []
    flips = r.get("flips") or {}
    if P.positive(flips.get("found")) and P.number(flips.get("reached")) and flips["reached"] <= flips["found"]:
        lines.append(line("mags", f"GoldCandle flagged {flips['found']} flips this week, and {flips['reached']} hit their target.", True))
        f = P.best_flip(flips, catalog)
        if f: lines.append(line("mags", f"The best one was {name(f[0])}, about {P.speech_gold(f[4])} profit each.", True))
    crafts = sorted([x for x in (r.get("crafts") or {}).get("rows") or [] if isinstance(x, list) and len(x) >= 6 and name(x[0])
                     and P.positive(x[4]) and P.number(x[5]) and x[5] > 0], key=lambda x: -x[4])[:3]
    for k, c in enumerate(crafts):
        lines.append(line("mags", (f"Best craft at the end of the week: {name(c[0])}, about {P.speech_gold(c[4])} profit each, a {P.speech_pct(c[5])} margin after the auction house cut." if k == 0 else
                                   f"Then {name(c[0])}, about {P.speech_gold(c[4])} each."), True))
    raid = r.get("raid") or {}
    if sales and P.number(raid.get("change")):
        lines += [line("grix", pick(key, "to-raid", TO_RAID, used)),
                  line("mags", f"Raid consumable sales {P.direction(raid['change'])} {P.speech_pct(raid['change'])} from last week.", True)]
    if lines:
        segs.append(dict(name="workbench", sting="turn", lines=[line("grix", pick(key, "to-mags", TO_MAGS, used)),
                                                                 line("mags", pick(key, "mags-in", MAGS_IN, used))] + lines))

    # 8. Sign-off.
    segs.append(dict(name="sign-off", sting="closing", lines=[line("grix", pick(key, "outro", OUTRO, used)), line("grix", CTA)]))
    return segs


def text_of(segs):
    return "\n\n".join(f"[{s['name']}]\n" + "\n".join(f"{l['who'].upper()}: {l['text']}" for l in s["lines"]) for s in segs)


def notes(segs, r, key):
    """Episode notes: every spoken figure with the data time and source, and the AI voices disclosure."""
    end = dt.datetime.fromtimestamp(r["end"], P.UTC)
    facts = [l["text"] for s in segs for l in s["lines"] if l["fact"]]
    return "\n".join([f"{SHOW}: the week of {end:%B %d, %Y} on the World of Warcraft Forever auction house (US, PvP, Horde).",
                      "", "This week's figures:", *[f"- {f}" for f in facts], "",
                      f"Data: GoldCandle weekly recap, US weekly reset to reset, ending {end:%Y-%m-%d %H:%M} UTC. "
                      f"Source: {P.BASE}recap/{P.HOUSE}/weekly-{key}.json",
                      "Prices are auction house estimates in game gold, not advice. Grix, Zip, Fenwick and Mags are AI anchors with AI voices.",
                      f"GoldCandle on Google Play: {P.PLAY}"])


# ---------------------------------------------------------------------------------------------- audio
def speak(text, wav, who, engine, refs):
    import voice_compare as V
    if engine == "now": V.make_now(text, wav, who)
    elif engine == "chatterbox": V.make_chatterbox(text, wav, who, refs)
    else: V.make_natural(text, wav, who)


def stings(seed):
    import numpy as np, goblin_audio as G
    return {"opening": G.opening(G.key_of(seed), seed), "closing": G.closing(G.key_of(seed), seed),
            "coins": 0.55 * G.coins(seed, 4), "turn": 0.7 * G.turn(seed)}, G.SR


def render(segs, out, key, engine):
    import numpy as np
    out = pathlib.Path(out); tmp = out / "lines"; tmp.mkdir(parents=True, exist_ok=True)
    seed = int(hashlib.sha256(key.encode()).hexdigest(), 16) % 1000
    sfx, sr = stings(seed)
    if engine == "chatterbox":   # clone references in today's voice (media/voice_compare.py)
        import voice_compare as V
        (out / "wav").mkdir(exist_ok=True)
        for a in WHO: V.make_now(V.REFERENCE[a], V.clip(out, a, "reference"), a)
    def read(wav):
        raw = sp.check_output(["ffmpeg", "-v", "error", "-i", str(wav), "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"])
        return np.frombuffer(raw, np.float32)
    parts, made = [], []
    sil = lambda s: np.zeros(int(s * sr), np.float32)
    for si, s in enumerate(segs):
        if s.get("sting"): parts += [sfx[s["sting"]], sil(0.25)]
        for li, l in enumerate(s["lines"]):
            w = tmp / f"{si:02d}-{li:02d}-{l['who']}.wav"
            if not (w.exists() and os.environ.get("GOLDCANDLE_PODCAST_REUSE")): speak(l["text"], w, l["who"], engine, out)
            x = read(w); peak = float(np.abs(x).max()) if len(x) else 0
            parts += [x / peak * 0.9 if peak > 0 else x, sil(PAUSE_LINE)]; made.append(w)
        parts.append(sil(PAUSE_SEGMENT))
    mix = np.concatenate(parts)
    raw = out / "mix.f32"; mix.astype("<f4").tofile(raw)
    mp3 = out / f"goldcandle-weekly-{key}.mp3"
    # Podcast loudness: -16 LUFS integrated, true peak at most -1 dBTP (Apple's spec); 44.1 kHz mono 128 kbps MP3.
    # Two passes: measure, then normalise with the measured values (one pass lands a dB or two low on speech).
    src = ["-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", str(raw)]
    target = "I=-16:TP=-1.5:LRA=11"
    log = sp.run(["ffmpeg", "-hide_banner", "-nostats", *src, "-af", f"loudnorm={target}:print_format=json", "-f", "null", "-"],
                 capture_output=True, text=True, timeout=600).stderr
    m = json.loads(log[log.rindex("{"):log.rindex("}") + 1])
    af = (f"loudnorm={target}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    sp.run(["ffmpeg", "-y", "-v", "error", *src, "-af", af, "-ar", "44100", "-ac", "1", "-b:a", "128k",
            "-metadata", f"title={SHOW} {key}", "-metadata", "artist=GoldCandle", str(mp3)], check=True, timeout=600)
    raw.unlink(missing_ok=True)
    return mp3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=pathlib.Path, default=pathlib.Path("podcast-out")); ap.add_argument("--key"); ap.add_argument("--now")
    ap.add_argument("--manual", action="store_true"); ap.add_argument("--fixtures", type=pathlib.Path); ap.add_argument("--script-only", action="store_true")
    a = ap.parse_args()
    now = dt.datetime.fromisoformat(a.now).astimezone(P.UTC) if a.now else dt.datetime.now(P.UTC)
    key = a.key or P.key_for("weekly", now)
    if dt.date.fromisoformat(key).isoformat() != key: raise ValueError("invalid key")
    get = (lambda f: json.loads((a.fixtures / f).read_text())) if a.fixtures else P.fetch
    try: r = get(f"recap/{P.HOUSE}/weekly-{key}.json")
    except (OSError, ValueError) as e:
        if a.key: raise
        # No week asked for and this week's recap isn't out yet (it follows the US reset): use the newest one out.
        for back in range(1, 9):
            key = (dt.date.fromisoformat(key) - dt.timedelta(days=1)).isoformat()
            try: r = get(f"recap/{P.HOUSE}/weekly-{key}.json"); a.manual = True; print("Latest recap not out yet; using", key, e); break
            except (OSError, ValueError): continue
        else: raise
    catalog = get("items.json")
    segs = build(r, catalog, key, now, a.manual)
    if not segs: print("No verified market this week; no episode"); return
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "script.txt").write_text(text_of(segs)); (a.out / "script.json").write_text(json.dumps(segs, indent=1))
    (a.out / "notes.txt").write_text(notes(segs, r, key))
    print(text_of(segs))
    if a.script_only: return
    engine = os.environ.get("GOLDCANDLE_PODCAST_VOICE", "natural")
    mp3 = render(segs, a.out, key, engine)
    secs = float(sp.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)]))
    meta = dict(show=SHOW, key=key, file=mp3.name, seconds=round(secs, 1), bytes=mp3.stat().st_size, voice=engine,
                words=sum(len(l["text"].split()) for s in segs for l in s["lines"]), posted=False)
    (a.out / "episode.json").write_text(json.dumps(meta, indent=1)); print(meta)


if __name__ == "__main__":
    main()
