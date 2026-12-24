"""GoldCandle Weekly: the weekly podcast (media/ROADMAP.md item 28; Kevin, Dec 22: "start the weekly podcast in parallel").

An audio show built from the same verified weekly recap as the Tuesday Short (recap/113/weekly-<key>.json), with no video
render. Grix hosts, Zip reacts from the alert wall, Fenwick reads the market index from his ledger and Mags (he/him) the
flips, crafts and raid consumables from his workbench.

Rules, as for the Shorts:
* Every figure comes from the recap file through produce.py's checks and spoken helpers; no AI model writes any figure.
* Talk between figures comes from fixed lines (studio3d/line_bank.py and the lists below) that hold no numbers, prices,
  causes or advice. test_podcast.py checks both.
* Nothing is posted: the script, notes, MP3 and cover go to --out. Publishing waits for Kevin's yes (ROADMAP item 28 step 3).

GOLDCANDLE_PODCAST_ITEM=off: no item of the week (ROADMAP W12).
GOLDCANDLE_EVENTS=off: no in-game event segment (media/game_events.py, Kevin Dec 23).
Usage: python podcast.py --out podcast-out [--key 2026-12-22] [--manual] [--wait MINUTES] [--fixtures DIR] [--script-only]
Voice engine: GOLDCANDLE_PODCAST_VOICE = picked (default, Kevin's Dec 22 picks) | natural | now | chatterbox.
GOLDCANDLE_PODCAST_EAR=off: the Dec 22 stings instead of the harbour bed and ship's bells (ROADMAP W5).
"""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, os, pathlib, re, subprocess as sp, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(1, str(HERE.parent / "studio3d"))
import produce as P  # noqa: E402

SHOW = "GoldCandle Weekly"
LIMIT = 5                     # collector/weekly.ts keeps at most 5 of each list
BIG = 30                      # a move this size gets the bigger reaction
PAUSE_LINE, PAUSE_SEGMENT = 0.32, 0.8      # the Dec 22 pace; PACE below is the pace since Dec 24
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
TO_NEWS = ["Fenwick, what did Blizzard post this week?", "Over to the newsroom. Fenwick, any letters from Blizzard?",
           "Fenwick, you've had your nose in the forums all week."]
FENWICK_NEWS = ["Indeed. Let me read them properly.", "Several, yes. Spectacles on.", "Ah, yes. In my day we waited months for these."]
TO_GAP = ["Zip, how do the two sides compare right now?", "Zip, what's the gap between Horde and Alliance today?",
          "And the faction gap. Zip?"]
ZIP_GAP = ["Same goods, different prices, boss!", "Ooh, I love this part!", "Both houses are up on the wall!"]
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


def tight():
    """The tighter episode (Kevin, Dec 22: "little important information compared to all the filler talk or exchange"), on
    unless GOLDCANDLE_TIGHT is 0, as for the Shorts (studio3d/show_script.py): no warm-up line before a desk's first figure
    (Fenwick's spectacles, Mags's "Workbench report", Zip's "Green lights"), Zip's hello and her reaction after the first
    item of each list only. The hello, the crew, one Fenwick aside before the news and the sign-off stay."""
    return str(os.environ.get("GOLDCANDLE_TIGHT", "1")).strip().lower() not in ("0", "off", "no", "false")


def warm(who, slot, options, key, used):
    """A no-figure warm-up line, or nothing in the tight episode."""
    return [] if tight() else [line(who, pick(key, slot, options, used))]


def build(r, catalog, key, now, manual=False, news=None, gap=None, tips=None, event=None):
    """The episode script: a list of segments, each a list of lines {who, text, fact}. None when the week has no
    verified market or movers (the same rule as the weekly Short).
    news: [(day name, [Fenwick's lines])] from the week's Blizzard posts (news_week); gap: Zip's faction gap lines (gap_now).
    Both come from their own verified Short builders (news.py, faction_gap.py), so their figures are checked there.
    tips: item id -> its tooltip entry from tip/<id % 64>.json (or None), for the item of the week (item_week).
    event(pick) -> the in-game event segment or None (game_events.podcast_segment, through event_week); pick(slot, lines)
    picks its talk lines with this episode's key, never a line already said."""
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
        line("grix", pick(key, "crew", CREW, used))] + warm("zip", "zip-hello", ZIP_HELLO, key, used)))

    # 3. The whole market (Fenwick's ledger).
    voice = f"The GoldCandle one hundred index {P.direction(market[3])} {P.speech_pct(market[3])} this week."
    lines = [line("grix", pick(key, "to-index", TO_INDEX, used))] + warm("fenwick", "fenwick-in", FENWICK_IN, key, used) + [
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
        lines = [line("grix", pick(key, f"to-{side}", to, used))] + warm("zip", f"zip-{side}", zin, key, used)
        for k, row in enumerate(rows):
            lines.append(line("grix", mover(row, f"{side}{k}", first=k == 0), True))
            react = bank("reacts", mood_of(row[3])) if k == 0 or not tight() else None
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

    # 6b. Item of the week (ROADMAP W12): the busiest item read this week, told with its own tooltip text.
    iw = item_week(risers + fallers, catalog, tips, sales, key, used)
    if iw: segs.append(iw)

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
        segs.append(dict(name="workbench", sting="turn", lines=[line("grix", pick(key, "to-mags", TO_MAGS, used))]
                         + warm("mags", "mags-in", MAGS_IN, key, used) + lines))

    # 8. From the newsroom: the week's Blizzard posts (Fenwick), then the faction gap now (Zip).
    if news:
        lines = [line("grix", pick(key, "to-news", TO_NEWS, used)), line("fenwick", pick(key, "fenwick-news", FENWICK_NEWS, used))]
        for day, said in news:
            for k, t in enumerate(said): lines.append(line("fenwick", f"From {day}: {t}" if k == 0 else t, True))
        segs.append(dict(name="newsroom", sting="turn", lines=lines))
    # 8b. The in-game calendar (Kevin, Dec 23): an event on this week or starting within seven days, its Blizzard dates and
    # highlights, the thing not to miss before it ends, and its basket's seven-day moves from our prices.
    if event:
        try: ev = event(lambda slot, lst: pick(key, slot, lst, used))
        except Exception as e: print("no event segment:", type(e).__name__, e); ev = None  # noqa: BLE001 - never no episode
        if ev: segs.append(ev)
    if gap:
        segs.append(dict(name="faction gap", sting="coins", lines=[line("grix", pick(key, "to-gap", TO_GAP, used))]
                         + warm("zip", "zip-gap", ZIP_GAP, key, used) + [line("zip", t, True) for t in gap]))

    # 9. Sign-off.
    segs.append(dict(name="sign-off", sting="closing", lines=[line("grix", pick(key, "outro", OUTRO, used)), line("grix", CTA)]))
    return segs


# ---------------------------------------------------------------------------------------------- item of the week (W12)
# One item a week, told with the game's own tooltip text (tip/<id % 64>.json, Blizzard's item API, the same text the app
# shows) and its kind from items.json: nothing about where it drops, no advice, every figure copied from those files or
# the recap. The item is the busiest of the week's risers and fallers the episode reads (most estimated sales a day; the
# biggest move when the week has no sales figures) that has tooltip text of its own; no such item, no segment.
TO_ITEM = ["Time for the item of the week. Fenwick?", "Now, the item of the week. Fenwick?",
           "Fenwick, read us the item of the week."]
ITEM_LINES = 3               # tooltip lines read at most (on use or equip, requirement, reagent, flavour text)
ITEM_WORDS = 30              # a tooltip line longer than this is cut to its first sentence, or skipped
# Words of the game's own tooltips a line may use besides show_lines.VOCAB: stats, schools, resources, creature types,
# professions. Any other capitalised word (a place, a person) drops that tooltip line.
GAME_WORDS = set("""Strength Agility Stamina Intellect Spirit Armor Health Mana Rage Energy Fire Frost Nature Shadow Arcane Holy
Physical Resistance Resistances Attack Power Spell Spells Damage Healing Defense Critical Strike Hit Dodge Parry Block Ranged
Melee Undead Demon Demons Beast Beasts Elemental Elementals Dragonkin Giant Giants Humanoid Humanoids Mechanical Critter
Use Equip Chance Requires Level Crafting Reagent Engineering Alchemy Blacksmithing Enchanting Leatherworking Tailoring
Mining Herbalism Skinning Cooking Fishing First Aid Well Fed""".split())
NOT_FROM_TOOLTIP = re.compile(r"\b(drops?|dropped|found|loot\w*|zones?|located|vendors?|sold|buy|sell)\b", re.I)
COOLDOWN = re.compile(r"\s*\((\d+(?:\.\d+)?) (Secs?|Mins?|Hours?|Hrs?|Days?) Cooldown\)\s*$", re.I)
ANY_COOLDOWN = re.compile(r"\s*\([^)]*Cooldown\)\s*$", re.I)   # "(1 Hour, 30 Min Cooldown)": left out, not read
UNITS = dict(sec="second", secs="second", min="minute", mins="minute", hour="hour", hours="hour", hr="hour", hrs="hour",
             day="day", days="day")
ON = (("Use: ", "on use"), ("Equip: ", "when equipped"), ("Chance on hit: ", "chance on hit"))


def item_week_on():
    return str(os.environ.get("GOLDCANDLE_PODCAST_ITEM", "on")).strip().lower() not in ("0", "off", "no", "false")


def _bans():
    """show_lines' own refusals for later-expansion places and people, buy/sell advice and real money (the same patterns
    vet() uses on every banter line), found by what they refuse so a new pattern there is picked up here too."""
    import show_lines as SL
    return [p for p in SL._BAN if any(p.search(w) for w in ("kezan", "thrall", "buy", "cash"))]


def _spoken(text):
    """The tooltip's short units in words ("2 hrs" -> "2 hours", "30 sec." -> "30 seconds"); nothing else changes."""
    def unit(m):
        n, u = m.group(1), UNITS[m.group(2).lower()]
        return f"{n} {u}" + ("" if n == "1" else "s")
    return re.sub(r"\b(\d+(?:\.\d+)?) (secs?|mins?|hrs?|hours?|days?)\b\.?(?=\s|$|[,;])", unit, text, flags=re.I)


def tooltip_ok(text, item_name):
    """True when a tooltip-made sentence may air: no later-expansion name, advice or money (show_lines' bans), nothing
    about drops, zones or vendors, and no capitalised name outside show_lines.VOCAB, the game's tooltip words and the
    item's own name."""
    import show_lines as SL
    if any(p.search(text) for p in _bans()) or NOT_FROM_TOOLTIP.search(text): return False
    ok = SL.VOCAB | GAME_WORDS | set(re.findall(r"[A-Za-z][\w'&-]*", item_name or ""))
    return all(n in ok or re.sub(r"'s$", "", n) in ok for n in SL.proper_names(text))


def tooltip_facts(row, tip, name):
    """Fenwick's sentences from one item's tooltip entry, in the tooltip's own order: what it does on use or equip (the
    game's words, with its cooldown), its level requirement, the crafting reagent mark and its flavour text, then the
    vendor price; at most ITEM_LINES tooltip lines. Each sentence passes tooltip_ok or is left out."""
    lines = [" ".join(l[0].split()) for l in (tip or {}).get("en") or [] if isinstance(l, list) and l and isinstance(l[0], str)]
    out = []
    def add(t):
        if len(out) < ITEM_LINES and tooltip_ok(t, name): out.append(t)
    for text in lines:
        for lead, said in ON:
            if text.startswith(lead):
                body = text[len(lead):].strip(); cd = COOLDOWN.search(body); body = ANY_COOLDOWN.sub("", body).strip()
                if len(body.split()) > ITEM_WORDS: body = re.split(r"(?<=[a-z0-9])\.\s", body + " ", maxsplit=1)[0].strip()
                if not body or len(body.split()) > ITEM_WORDS: break
                t = f"Its tooltip says, {said}: {_spoken(body.rstrip('.'))}."
                if cd: n = cd.group(1); t += f" The cooldown is {n} {UNITS[cd.group(2).lower()]}{'' if n == '1' else 's'}."
                add(t)
                break
    for text in lines:
        m = re.fullmatch(r"Requires Level (\d+)", text)
        if m: add(f"It requires level {m.group(1)}.")
        elif text == "Crafting Reagent": add("The game marks it as a crafting reagent.")
        elif len(text) > 2 and text[0] == text[-1] == '"' and len(text.split()) <= ITEM_WORDS:
            inner = text[1:-1].strip()
            if inner: add(f"And its flavour text reads: {inner}" + ("" if re.search(r"[.!?]$", inner) else "."))
    vendor = (tip or {}).get("s")
    facts = list(out)
    if out and P.positive(vendor): facts.append(f"A vendor pays {P.speech_gold(vendor)} for one.")
    return facts


def item_week(movers, catalog, tips, sales, key, used):
    """The item of the week segment, or None (switch off, no tooltips given, or no mover with tooltip text of its own)."""
    if not item_week_on() or not tips or not movers: return None
    from item_info import KIND
    order = sorted(movers, key=lambda x: (-x[4], -abs(x[3]), x[0])) if sales else sorted(movers, key=lambda x: (-abs(x[3]), x[0]))
    for rank, row in enumerate(order):
        item = row[0]; name = P.name(catalog, item)
        try: facts = tooltip_facts(catalog.get(str(item)), tips(item), name)
        except Exception as e: print("no tooltip for", name, type(e).__name__, e); continue  # noqa: BLE001 - no segment, never no episode
        if not facts: continue
        crow = catalog.get(str(item))
        kind = KIND.get((crow[3], crow[4])) if isinstance(crow, list) and len(crow) >= 5 else None
        if sales:
            who = "the busiest of this week's risers and fallers" if rank == 0 else "one of the busiest of this week's risers and fallers"
            intro = f"This week it's {name}, {who}, with about {round(row[4]):,} sold a day."
        else:
            intro = f"This week it's {name}, one of the week's movers."
        lines = [line("grix", pick(key, "to-item", TO_ITEM, used)), line("fenwick", intro, True)]
        if kind: lines.append(line("fenwick", f"The game files it under {kind.replace('&', 'and')}.", True))
        lines += [line("fenwick", t, True) for t in facts]
        return dict(name="item of the week", sting="turn", item=item, lines=lines)
    return None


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
                      *[f"Item of the week: the game's own tooltip text (Blizzard's item data), {P.BASE}tip/{int(s['item']) % 64}.json"
                        for s in segs if s.get("item") is not None],
                      *[f"In-game event: dates and highlights from Blizzard's own post, {s['source']}"
                        + (f"; its basket's prices: {P.BASE}latest/{P.HOUSE}.json and {P.BASE}h64/{P.HOUSE}/" if s.get("basket") else "")
                        for s in segs if s.get("event")],
                      "Prices are auction house estimates in game gold, not advice. Grix, Zip, Fenwick and Mags are AI anchors with AI voices.",
                      f"GoldCandle on Google Play: {P.PLAY}"])


# ---------------------------------------------------------------------------------------------- newsroom sources
NEWS_DAYS, NEWS_LINES = 3, 6     # at most the 3 latest days with Blizzard posts, 6 lines in all


def news_week(r, catalog, key, tracker, post_loader, prices):
    """[(weekday, [lines])] for the week's days with WoW Forever staff posts, newest last. Each day is news.py's own
    verified news episode for that day (the same one the news Short reads), voiced without the Short's "just"."""
    import news
    end = dt.datetime.fromtimestamp(r["end"], P.UTC); out = []
    for back in range(6, -1, -1):
        day = (end - dt.timedelta(days=back)).date()
        at = min(end, dt.datetime.combine(day, dt.time(23, 59), P.UTC))
        ep = news.blizzard_episode(tracker, post_loader, catalog, prices, day.isoformat(), at, P.base_episode, P.gold, P.speech_gold, P.shape)
        if ep and ep.get("scenes"):
            said = [re.sub(r"\bjust posted\b", "posted", s["voice"]) for s in ep["scenes"] if s.get("voice")]
            out.append((f"{day:%A}", said))
    out = out[-NEWS_DAYS:]
    while sum(len(s) for _, s in out) > NEWS_LINES and any(len(s) > 1 for _, s in out):
        d, s = max(out, key=lambda x: len(x[1])); s.pop()
    return out


def event_week(get, catalog, key, now):
    """The event segment's builder for the week that opens on `key` (media/game_events.py), or None when the switch is off.
    The snapshot and the item histories are read only when an event is on that week or starts within seven days."""
    import game_events as GE
    if not GE.on(): return None
    start = dt.date.fromisoformat(key); shards = {}
    def history(item):
        at = int(item) % 64
        if at not in shards: shards[at] = get(f"h64/{P.HOUSE}/{at}.json")
        return (shards[at].get("items") or {}).get(str(item), {}).get("h", [])
    fmt = dict(name=P.name, gold=P.gold, speech_gold=P.speech_gold)
    return lambda pk: GE.podcast_segment(start, now, lambda: get(f"latest/{P.HOUSE}.json"), history, catalog, fmt, pk)


def gap_now(get, catalog, now):
    """Zip's lines from gap_episode."""
    ep = gap_episode(get, catalog, now)
    return [s["voice"] for s in ep["scenes"]] if ep else []


def gap_episode(get, catalog, now):
    """faction_gap.py's verified episode on the latest Horde, Alliance and Blackwater snapshots, or None."""
    import faction_gap as fg
    houses = {s: fg.HOUSES["pvp"][s] for s in ("alliance", "horde", "blackwater")}
    snaps = {s: get(f"latest/{h}.json") for s, h in houses.items()}; shards = {}
    def in_snapshot(side, item, row):   # the same re-read produce.py does before a faction gap Short
        at = (houses[side], int(item) % 64)
        if at not in shards: shards[at] = get(f"h64/{at[0]}/{at[1]}.json")
        hours = (shards[at].get("items", {}).get(str(item)) or {}).get("h", [])
        return bool(hours) and hours[-1][0] == int(snaps[side]["t"]) // 3600 and hours[-1][2] == row[1]
    return fg.episode(snaps, catalog, now.date().isoformat(), now, P.base_episode,
                      dict(name=P.name, gold=P.gold, short_gold=P.short_gold, speech_gold=P.speech_gold), in_snapshot=in_snapshot)


# ---------------------------------------------------------------------------------------------- audio
def speak(text, wav, who, engine, refs):
    """picked (default): Kevin's Dec 22 picks, the locked Qwen voices for Grix, Mags and Fenwick (media/voices.py) and
    Zip's natural Kokoro voice read phrase by phrase; a Qwen line that fails falls back to that goblin's Kokoro voice."""
    import voice_compare as V, voices
    if engine == "picked":
        if voices.qwen_available(who):
            dry = wav.with_suffix(".dry.wav")
            try:
                voices.qwen_say(text, dry, who); voices.apply_effects(dry, wav, who, plain=True); dry.unlink(missing_ok=True); return
            except Exception as e: print(f"Qwen voice failed for {who} ({e}); using Kokoro")  # noqa: BLE001
        return V.make_natural(text, wav, who)
    if engine == "now": V.make_now(text, wav, who)
    elif engine == "chatterbox": V.make_chatterbox(text, wav, who, refs)
    else: V.make_natural(text, wav, who)


def stings(seed):
    import numpy as np, goblin_audio as G
    return {"opening": G.opening(G.key_of(seed), seed), "closing": G.closing(G.key_of(seed), seed),
            "coins": 0.55 * G.coins(seed, 4), "turn": 0.7 * G.turn(seed),
            "bell": BELL * G.ship_bell(seed), "bell_low": BELL_LOW * G.ship_bell(seed, low=True)}, G.SR


# ---------------------------------------------------------------------------------------------- by ear (ROADMAP W5)
# A harbour bed (waves, gulls, a creaking dock) under the cold open only, one padded ship's bell at each segment change in
# place of the steam/coins sting, and a lower bell before the sign-off, with the closing tune moved after the last word.
# All from goblin_audio.py's own synths. GOLDCANDLE_PODCAST_EAR=off brings back the Dec 22 stings exactly.
HARBOUR_LEAD = 2.2            # seconds of harbour alone before the first word
HARBOUR_TAIL = 1.6            # it fades out over this, as the opening tune comes in
HARBOUR_GAP, HARBOUR_UNDER = 0.5, 0.11   # its level in the lead, and under the voice (a line peaks at 0.9)
BELL, BELL_LOW = 0.5, 0.55


def by_ear():
    return str(os.environ.get("GOLDCANDLE_PODCAST_EAR", "on")).strip().lower() not in ("0", "off", "no", "false")


def cues(segs, ear=None):
    """(the sound before each segment, the sound after the last line). With W5 off: each segment's own sting, nothing after."""
    if not (by_ear() if ear is None else ear): return [s.get("sting") for s in segs], None
    before = [None if s["name"] == "cold open" else "bell_low" if s["name"] == "sign-off" else
              "opening" if s.get("sting") == "opening" else "bell" for s in segs]
    return before, "closing"


def add_harbour(mix, cold_end, seed, sr):
    """The harbour bed from the start to cold_end (samples), ducked under the voice, then faded out over HARBOUR_TAIL.
    Nothing after that is touched."""
    import numpy as np, goblin_audio as G
    n = min(len(mix), cold_end + int(HARBOUR_TAIL * sr))
    if n <= 0: return mix
    bed = G.harbour((n + 2) / sr, seed)[:n]   # n / sr seconds can round down to one sample short
    g = HARBOUR_GAP * G.duck(mix[:n], HARBOUR_UNDER / HARBOUR_GAP)
    t = np.arange(n); g *= np.clip((n - t) / max(1, n - cold_end), 0, 1) ** 1.5
    out = mix.copy(); out[:n] += bed * g
    return out


# ---------------------------------------------------------------------------------------------- the pace
# Kevin, Dec 24: "the podcast seem pretty slow [with] breaks between words bells etc". Measured on the first private episodes:
# 3.2 s between two segments (12 times), 0.3 s of silence at the start of an English line, breaths up to 1 s inside a line.
# Now the next host starts while the bell still rings (softly, under the voice), each line is cut to its first and last word,
# a long breath inside a line is shortened (a short one, and so the rhythm of the words, is left alone), and the voices are
# read a touch faster at the same pitch. GOLDCANDLE_PODCAST_PACE=slow brings the Dec 22 pace back exactly.
PACE = dict(line=0.16, segment=0.12)      # seconds after a line, and on top of it before the next segment's sound
ENTER = dict(opening=2.0, bell=0.7, bell_low=0.95, turn=0.6, coins=0.6)   # seconds into a sound when the voice comes in
UNDER = 0.35                               # the rest of that sound's level, under the voice
BREATH, BREATH_KEEP = 0.20, 0.3            # a pause inside a line keeps its first 0.20 s and 0.3 of the rest
SPEED = 1.07                               # the English voices read about 155 words a minute; French: podcast_fr.SPEED


def brisk():
    return str(os.environ.get("GOLDCANDLE_PODCAST_PACE", "brisk")).strip().lower() not in ("slow", "off", "0", "no", "false")


def tighten(x, sr, least=0.12):
    """A spoken line cut to its first and last word, its long breaths shortened. Only silence is removed: 10 ms steps under
    1.5% of the line's loudest step (36 dB down), with at least 60 ms kept after a word and 40 ms before one so no soft consonant is cut."""
    import numpy as np
    h = int(0.01 * sr); n = len(x) // h
    if n < 20: return x
    e = np.sqrt((x[:n * h].reshape(n, h) ** 2).mean(1)); on = np.flatnonzero(e > max(float(e.max()) * 0.015, 1e-4))
    if not len(on): return x
    a, b = max(0, on[0] - 4) * h, min(n, on[-1] + 1 + 8) * h
    cuts = []
    for i, j in zip(on[:-1], on[1:]):
        g = (j - i - 1) * 0.01
        if g < least or g <= BREATH: continue
        drop = int((g - BREATH) * (1 - BREATH_KEEP) * sr); lo, hi = (i + 1 + 6) * h, (j - 4) * h
        drop = min(drop, hi - lo - h)
        if drop > 0: m = (lo + hi) // 2; cuts.append((m - drop // 2, m - drop // 2 + drop))
    f = int(0.004 * sr); ramp = np.linspace(0, 1, f, dtype=np.float32); out = x[a:b][:0]; at = a
    for lo, hi in cuts + [(b, b)]:       # 4 ms crossfade at each cut, so nothing clicks
        piece = x[at:lo].copy()
        if len(out) >= f and len(piece) >= f and at != a:
            piece[:f] = piece[:f] * ramp + out[-f:] * (1 - ramp); out = out[:-f]
        out = np.concatenate([out, piece]); at = hi
    return out


def render(segs, out, key, engine, say=None, stem="goldcandle-weekly", show=None, speed=None):
    """The episode's MP3. say, stem, show, speed: another show's voices, file name, title and pace (media/podcast_fr.py)."""
    say = say or speak; quick = brisk(); speed = (SPEED if speed is None else speed) if quick else 1.0
    pause_line, pause_segment = (PACE["line"], PACE["segment"]) if quick else (PAUSE_LINE, PAUSE_SEGMENT)
    import numpy as np
    out = pathlib.Path(out); tmp = out / "lines"; tmp.mkdir(parents=True, exist_ok=True)
    seed = int(hashlib.sha256(key.encode()).hexdigest(), 16) % 1000
    sfx, sr = stings(seed)
    if engine == "chatterbox":   # clone references in today's voice (media/voice_compare.py)
        import voice_compare as V
        (out / "wav").mkdir(exist_ok=True)
        for a in WHO: V.make_now(V.REFERENCE[a], V.clip(out, a, "reference"), a)
    def read(wav):
        faster = ["-af", f"atempo={speed:.3f}"] if speed != 1.0 else []      # same pitch
        raw = sp.check_output(["ffmpeg", "-v", "error", "-i", str(wav), *faster, "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"])
        x = np.frombuffer(raw, np.float32)
        return tighten(x, sr) if quick else x
    parts, made, ringing = [], [], []       # ringing: (sample, the end of a sound that goes on under the voice)
    sil = lambda s: np.zeros(int(s * sr), np.float32)
    before, after = cues(segs); harbour = after is not None and bool(segs) and segs[0]["name"] == "cold open"
    if harbour: parts.append(sil(HARBOUR_LEAD))
    cold_end = 0; at = lambda: sum(len(p) for p in parts) / sr; timed = []
    for si, s in enumerate(segs):
        seg = dict(name=s["name"], start=round(at(), 3), lines=[])
        if before[si] and quick:
            x = sfx[before[si]]; n = int(ENTER.get(before[si], 9) * sr); parts.append(x[:n])
            if len(x) > n:
                f = min(int(0.25 * sr), len(x) - n); g = np.full(len(x) - n, UNDER, np.float32); g[:f] = np.linspace(1, UNDER, f)
                ringing.append((sum(len(p) for p in parts), x[n:] * g))
        elif before[si]: parts += [sfx[before[si]], sil(0.25)]
        for li, l in enumerate(s["lines"]):
            w = tmp / f"{si:02d}-{li:02d}-{l['who']}.wav"
            if not (w.exists() and os.environ.get("GOLDCANDLE_PODCAST_REUSE")): say(l["text"], w, l["who"], engine, out)
            x = read(w); peak = float(np.abs(x).max()) if len(x) else 0
            t0 = at(); parts += [x / peak * 0.9 if peak > 0 else x]
            seg["lines"].append(dict(who=l["who"], text=l["text"], fact=bool(l.get("fact")), start=round(t0, 3), end=round(at(), 3)))
            parts.append(sil(pause_line)); made.append(w)
        parts.append(sil(pause_segment)); seg["end"] = round(at(), 3); timed.append(seg)
        if si == 0: cold_end = sum(len(p) for p in parts)
    if after: parts += [sfx[after], sil(0.6)]
    mix = np.concatenate(parts)
    for i, x in ringing: n = min(len(x), len(mix) - i); mix[i:i + n] += x[:n]
    # When each line is said, on the MP3's clock (loudness changes no timing): the long YouTube weekly (media/long_weekly.py)
    # times its pictures and captions from it.
    (out / "timeline.json").write_text(json.dumps(dict(key=key, seconds=round(len(mix) / sr, 3), segments=timed), indent=1))
    if harbour: mix = add_harbour(mix, cold_end, seed, sr)
    raw = out / "mix.f32"; mix.astype("<f4").tofile(raw)
    mp3 = out / f"{stem}-{key}.mp3"
    # Podcast loudness: -16 LUFS integrated, true peak at most -1 dBTP (Apple's spec); 44.1 kHz mono 128 kbps MP3.
    # Two passes: measure, then normalise with the measured values (one pass lands a dB or two low on speech).
    src = ["-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", str(raw)]
    target = "I=-16:TP=-1.5:LRA=11"
    log = sp.run(["ffmpeg", "-hide_banner", "-nostats", *src, "-af", f"loudnorm={target}:print_format=json", "-f", "null", "-"],
                 capture_output=True, text=True, timeout=600).stderr
    m = json.loads(log[log.rindex("{"):log.rindex("}") + 1])
    af = (f"loudnorm={target}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    enc = lambda chain: sp.run(["ffmpeg", "-y", "-v", "error", *src, "-af", chain, "-ar", "44100", "-ac", "1", "-b:a", "128k",
                                "-metadata", f"title={show or SHOW} {key}", "-metadata", "artist=GoldCandle", str(mp3)], check=True, timeout=600)
    enc(af)
    # loudnorm's linear mode never lifts the level past the true-peak ceiling, so a peaky week can land up to a dB low
    # (Dec 22 sample: -16.7 LUFS). Lift the rest of the way under a limiter that keeps the peaks 2 dB under full scale.
    i, tp = measure(mp3)
    if i < -16.4:
        enc(f"{af},volume={-16 - i:.2f}dB,alimiter=limit=0.79:level=disabled:attack=2:release=60")
        i2, tp2 = measure(mp3)
        if abs(i2 + 16) > abs(i + 16) or tp2 > -1.0: enc(af)   # never worse than the plain two-pass result
    raw.unlink(missing_ok=True)
    return mp3


def measure(mp3):
    """(integrated LUFS, true peak dBTP) of a finished file, by ffmpeg's ebur128."""
    log = sp.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(mp3), "-af", "ebur128=peak=true", "-f", "null", "-"],
                 capture_output=True, text=True, timeout=600).stderr
    tail = log[log.rindex("Summary:"):]
    return (float(re.search(r"I:\s+(-?[\d.]+) LUFS", tail).group(1)), float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail).group(1)))


def wait_for(read, minutes, every=300, sleep=None, clock=None):
    """read(), tried again every `every` seconds for up to `minutes` while it fails. The Tuesday run waits for the US reset
    recap this way (Dec 22 it was out about 16:15 UTC), so a late recap delays the episode instead of airing last week's."""
    import time
    sleep, clock = sleep or time.sleep, clock or time.monotonic
    end = clock() + minutes * 60
    while True:
        try: return read()
        except (OSError, ValueError) as e:
            if clock() + every > end: raise
            print(f"This week's recap is not out yet ({type(e).__name__}); trying again in {every // 60} minutes", flush=True)
            sleep(every)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=pathlib.Path, default=pathlib.Path("podcast-out")); ap.add_argument("--key"); ap.add_argument("--now")
    ap.add_argument("--manual", action="store_true"); ap.add_argument("--fixtures", type=pathlib.Path); ap.add_argument("--script-only", action="store_true")
    ap.add_argument("--wait", type=float, default=0, help="minutes to wait for this week's recap before using last week's")
    a = ap.parse_args()
    now = dt.datetime.fromisoformat(a.now).astimezone(P.UTC) if a.now else dt.datetime.now(P.UTC)
    key = a.key or P.key_for("weekly", now)
    if dt.date.fromisoformat(key).isoformat() != key: raise ValueError("invalid key")
    get = (lambda f: json.loads((a.fixtures / f).read_text())) if a.fixtures else P.fetch
    try: r = wait_for(lambda: get(f"recap/{P.HOUSE}/weekly-{key}.json"), 0 if a.key else a.wait)
    except (OSError, ValueError) as e:
        if a.key: raise
        # No week asked for and this week's recap isn't out yet (it follows the US reset): use the newest one out.
        for back in range(1, 9):
            key = (dt.date.fromisoformat(key) - dt.timedelta(days=1)).isoformat()
            try: r = get(f"recap/{P.HOUSE}/weekly-{key}.json"); a.manual = True; print("Latest recap not out yet; using", key, e); break
            except (OSError, ValueError): continue
        else: raise
    catalog = get("items.json")
    news_lines = gap_lines = None
    try:
        import news
        forum = (lambda f: json.loads((a.fixtures / ("forum-" + f.replace("/", "_"))).read_text())) if a.fixtures else news.fetch
        prices = get(f"latest/{P.HOUSE}.json").get("items", {})
        news_lines = news_week(r, catalog, key, forum(news.TRACKER), lambda pid: news.load_post(pid, forum), prices)
    except Exception as e: print("SOURCE DOWN: blizzard-forum, no newsroom segment:", type(e).__name__, e)  # noqa: BLE001
    try: gap_lines = gap_now(get, catalog, now)
    except Exception as e: print("No faction gap segment:", type(e).__name__, e)  # noqa: BLE001
    shards = {}
    def tips(item):   # the item's tooltip entry, one shard file per 64 items, read once
        at = int(item) % 64
        if at not in shards:
            try: shards[at] = get(f"tip/{at}.json")
            except (OSError, ValueError) as e: print("No tooltips in shard", at, type(e).__name__, e); shards[at] = {}
        return (shards[at].get("items") or {}).get(str(item))
    segs = build(r, catalog, key, now, a.manual, news=news_lines, gap=gap_lines, tips=tips, event=event_week(get, catalog, key, now))
    if not segs: print("No verified market this week; no episode"); return
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "script.txt").write_text(text_of(segs)); (a.out / "script.json").write_text(json.dumps(segs, indent=1))
    (a.out / "notes.txt").write_text(notes(segs, r, key))
    print(text_of(segs))
    if a.script_only: return
    engine = os.environ.get("GOLDCANDLE_PODCAST_VOICE", "picked")
    mp3 = render(segs, a.out, key, engine)
    secs = float(sp.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)]))
    meta = dict(show=SHOW, key=key, file=mp3.name, seconds=round(secs, 1), bytes=mp3.stat().st_size, voice=engine,
                words=sum(len(l["text"].split()) for s in segs for l in s["lines"]), posted=False)
    (a.out / "episode.json").write_text(json.dumps(meta, indent=1)); print(meta)


if __name__ == "__main__":
    main()
