"""GoldCandle Live in French: the script of the French weekly Short, "Semaine en Or" (media/french.py; Kevin, Dec 23).

Same shape as the English Week in Gold Short (show_script.build, short and tight): Grix says the week's figure, hello, the
week's biggest move, the GoldCandle 100 when it fits, one goblin line when it fits, and the close. Pure Python, so the
planner (show3d.py) and the tests import it; show3d.plan uses it for an episode with lang "fr".

Rule 1 of media/AI_HANDOFF.md holds as in English:
  * the stories are the French scene lines media/french.py wrote from the verified recap, said as written; the line after
    the hook is cut from that scene's own words (after_hook), like show_script.after_hook;
  * every other line comes from the fixed French banks below, and every bank line passes vet(): no digits, no number words,
    no money words, no buy or sell call, no cause, no prediction, no later-expansion places or famous characters, only the
    names in VOCAB;
  * check() traces every number the show says back to its scenes, as show_script.check does.
Since Jan 1 (ROADMAP P30-5) Grix makes his call on the week's biggest move here too, by the English show's rule (verdicts_fr.py),
in place of the goblin line; the line is only said in a week whose lead has no call.
Since Jan 2 (ROADMAP P30j) the show says what the English one does, in its order: the lead and its call, the biggest move the
other way (other_line), the market with its two sectors (board_line), one money tip when there is room (tip_line), and the
in-game event last. GOLDCANDLE_FR_MORE=off gives back the show of before (the lead, its call, the index and the event).

  build(episodes, budget=None, timing=None, mode=None) -> show dict (same keys as show_script.build), lang "fr".
"""
from __future__ import annotations
import hashlib, os, re, sys, pathlib
from datetime import date as _date

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "media")); sys.path.insert(0, str(HERE))
import french as F  # noqa: E402
import show_lines as L  # noqa: E402
import show_script as S  # noqa: E402
import verdicts_fr as VF  # noqa: E402

LANG = "fr"
WPS = 3.0            # spoken words a second before the real clips are measured (Kokoro French measured 3.4 on Dec 23)
MAX_WORDS = 14

# ---------------------------------------------------------------- the French banks (parts; every joined line is vetted)
# Hello: a greeting (by the week's mood) and Grix's name. Standard French that reads naturally in Quebec ("le parquet": the
# trading floor; "l'hôtel des ventes": the game's own French name for the auction house).
GREET = {
    "up": ["Belle semaine sur le parquet.", "Ça bouge à l'hôtel des ventes.", "Les lanternes brillent cette semaine.",
           "Le parquet est en feu, les gobelins.", "Quelle semaine sur le parquet.", "Les coffres sourient cette semaine."],
    "down": ["Semaine agitée sur le parquet.", "Le marché a tangué cette semaine.", "Grosse semaine en rouge.",
             "Ça a secoué à l'hôtel des ventes.", "Les coffres ont tremblé cette semaine.", "Semaine mouvementée, les gobelins."],
    "gold": ["Bonjour, les gobelins.", "Bienvenue sur le parquet.", "Salut, les marchands.", "Bonsoir, l'hôtel des ventes.",
             "Les lanternes sont allumées.", "Le parquet est ouvert."],
}
IDENT = ["Ici Grix, sur GoldCandle.", "C'est Grix, en direct de GoldCandle.", "Je suis Grix. Voici la Semaine en Or.",
         "Grix au micro, pour la Semaine en Or.", "Ici Grix. Place à la Semaine en Or.", "C'est Grix, sur le parquet de GoldCandle."]
# One goblin line when the Short has room (the English show's aside or quip). WoW: Forever places only, by the French
# client's names (Booty Bay = Baie-du-Butin, Ratchet = Cabestan, Steamwheedle Cartel = Cartel Gentepression).
QUIP = ["À Baie-du-Butin, on recompte toujours ses pièces.", "Un bon gobelin garde sa bourse bien fermée.",
        "Au Cartel Gentepression, on aime les registres bien tenus.", "Le parquet ne dort jamais, les gobelins non plus.",
        "Gadgetzan salue les marchands du désert.", "Les bateaux de Cabestan arrivent, les caisses aussi.",
        "Mes lunettes dorées voient tout le marché.", "Un registre propre, un gobelin heureux.",
        "Ici, chaque pièce a sa place dans le coffre.", "Orgrimmar ou Hurlevent, l'or parle la même langue."]
QUIP_EMOTE = ["rub", "think", "nod", "laugh", "wave", "point", "point", "clap", "rub", "shrug"]
# The close: a goblin sign-off and the call to subscribe (media/french.CLOSE_CTA).
CLOSE_PRE = ["Lanternes éteintes.", "Pièces comptées.", "Grix, terminé.", "Registre fermé.", "Bonne route, les gobelins.",
             "C'est tout pour le parquet."]
CLOSE_CTA = F.CLOSE_CTA


# ---------------------------------------------------------------- the gate for French lines
NUMBER_WORDS = ("deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize vingt trente quarante "
                "cinquante soixante septante huitante nonante cent cents mille million millions milliard milliards douzaine "
                "dizaine centaine moitié double triple quart premier première dernier dernière").split()
BANNED = [r"\d", r"%", r"\b(%s)\b" % "|".join(NUMBER_WORDS), r"\bpour\s*cent\b", r"\bpourcentage",
          # money: the coin names (a figure would go with them) and real money
          r"\bpièces?\s+d'(or|argent)\b", r"\bargent\b", r"\bcuivre\b", r"\b(dollars?|euros?|piastres?|cash)\b", r"[$€]",
          r"\b(vrai|réel)\w*\s+argent\b", r"\bargent\s+réel\b",
          # advice: no buying, selling, investing or stocking up (the French show has no trader calls)
          r"\b(achet\w*|achat\w*|(re)?vend\w*|invest\w*|placement\w*|stock\w*|profit\w*|rentab\w*)\b",
          r"(?<!hôtel des )\b(re)?ventes?\b",   # "l'hôtel des ventes" is the auction house's own French name
          r"\bfaites le plein\b", r"\bfaut (acheter|vendre)\b",
          # causes
          r"\b(parce que|à cause|grâce à|en raison|puisque|car|dû à|due à|à la suite)\b",
          # predictions and the future
          r"\b(demain|semaine prochaine|bientôt|prédi\w*|prévi\w*|prévoi\w*|garanti\w*|sans risque|sûr gagnant)\b",
          r"\b(va|vont|ira|iront)\b", r"\b\w{3,}(?:erai|eras|era|erons|erez|eront|irai|iras|ira|irons|irez|iront)\b",
          # later expansions (WoW: Forever is before The Burning Crusade), in French and English, and famous characters
          r"\b(kézan|kezan|outreterre|outland|norfendre|northrend|pandarie|pandaria|draenor|ombreterre|shadowlands|"
          r"îles aux dragons|shattrath|argus|zandalar|kul tiras|îles perdues|lost isles|bilgewater|baille-fonds|undermine)\b",
          r"\b(thrall|jaina|sylvanas|gallywix|gazlowe|arthas|illidan|ragnaros|nefarian|kel'thuzad|vol'jin|anduin|varian|"
          r"cairne|garrosh|tyrande|malfurion|khadgar|medivh|chromie|rexxar|magni|deathwing|aile-de-mort)\b",
          r"le temps,? c'est de l'argent"]
_BAN = [re.compile(p, re.I) for p in BANNED]
# Names a French line may use: the team, the show, the game, the factions, WoW: Forever's goblin towns and capitals (French
# client names), and the show's own words.
VOCAB = {"Grix", "Zip", "Mags", "Fenwick", "GoldCandle", "Blizzard", "WoW", "Forever", "Horde", "Alliance", "Semaine", "Or",
         "Baie-du-Butin", "Gadgetzan", "Cabestan", "Cartel", "Gentepression", "Orgrimmar", "Hurlevent", "Forgefer", "Tanaris",
         "Azeroth", "Kalimdor", "Place", "C'est", "Ici", "Je"}


def proper_names(text):
    """Capitalised words that don't start a sentence (the names a line uses)."""
    out = []
    for sent in re.split(r"(?<=[.!?:])\s+", str(text).strip()):
        ws = re.findall(r"[A-Za-zÀ-ÿ][\wÀ-ÿ'’-]*", sent)
        out += [w for w in ws[1:] if w[0].isupper()]
    return out


def vet(text):
    """Reasons a French line can't air ([] means it may): the French twin of show_lines.vet()."""
    t = str(text or "").strip(); why = []
    if not t: return ["empty"]
    if len(t.split()) > MAX_WORDS: why.append(f"over {MAX_WORDS} words")
    for p in _BAN + L._BAN:   # the English gate too (its words, its later-expansion names, its banned quote)
        m = p.search(t)
        if m: why.append(f"has {m.group(0)!r}")
    if not re.search(r"[.!?]$", t): why.append("no end punctuation")
    for n in proper_names(t):
        if n not in VOCAB: why.append(f"names {n!r}")
    return why


def _echo(a, b):
    """True when the two parts share a content word (the English bank's echo filter: no word said twice in a line)."""
    words = lambda s: {w.lower() for w in re.findall(r"[\wÀ-ÿ']{5,}", s)} - {"gobelins", "semaine", "goldcandle", "parquet"}
    return bool(words(a) & words(b))


def bank(slot, mood="gold"):
    """Every line of a slot, in a fixed order: the parts joined, then vetted, with lines that say a word twice dropped."""
    if slot == "open": pairs = [(g, i) for g in GREET[mood] for i in IDENT]
    elif slot == "sign": pairs = [(p, c) for p in CLOSE_PRE for c in CLOSE_CTA]
    elif slot == "quip": return [q for q in QUIP if not vet(q)]
    else: raise ValueError(slot)
    return [f"{a} {b}" for a, b in pairs if not _echo(a, b) and not vet(f"{a} {b}")]


EPOCH = _date(2026, 1, 6)   # a Tuesday: one step a week, from the reset


def pick(key, slot, options):
    """The line for this week: one step a week through the bank from a place fixed per slot, so a slot repeats no line
    until the bank has gone round (a bank of N lines: N weeks)."""
    try: week = (_date.fromisoformat(str(key)[:10]) - EPOCH).days // 7
    except ValueError: week = int(hashlib.sha256(str(key).encode()).hexdigest()[:8], 16)
    start = int(hashlib.sha256(slot.encode()).hexdigest()[:8], 16)
    return options[(start + week) % len(options)]


# ---------------------------------------------------------------- the show
def seconds(text):
    return len(str(text).split()) / WPS + S.GAP


def hook(ep):
    """(spoken line, card): the lead's figure and name, from the scene's own metric and title."""
    s = ep["scenes"][0]; name = str(s.get("title", "")).strip(); p = F.parse_pct(s.get("metric"))
    card = dict(s, strap_title=f"{name}, cette semaine")
    if p is None: return f"Cette semaine : {name}.", card
    size = re.search(r"(\d+(?:,\d+)?)", str(s["metric"])).group(1)
    return f"{'Hausse' if p > 0 else 'Baisse'} de {size} pour cent cette semaine : {name}.", card


PRICE = re.compile(r"\bà ((?:\d+ pièces? d'or(?: et \d+ d'argent)?)|(?:\d+ pièces? d'argent(?: et \d+ de cuivre)?)|(?:\d+ pièces? de cuivre))")
EXTREME = re.compile(r"(C'est son plus (?:haut|bas) de la semaine\.)")


def after_hook(s):
    """The lead story's line once the hook said its figure and name: where the price is now (and its high or low), in words
    cut from the scene's own voice. None keeps the scene's line."""
    v = str(s.get("voice", "")); key = s.get("key_label")
    if key not in ("TOP GAINER", "TOP FALLER"): return None
    m = PRICE.search(v)
    if not m: return None
    t = EXTREME.search(v)
    return f"La plus forte {'hausse' if key == 'TOP GAINER' else 'baisse'} de la semaine, maintenant à {m.group(1)}." + (" " + t.group(1) if t else "")


def mood(scene):
    p = F.parse_pct((scene or {}).get("metric"))
    if p is None or abs(p) < 1: return "gold"
    return "up" if p > 0 else "down"


def more():
    """ROADMAP P30j's stories (the biggest move the other way, the sectors, a money tip). GOLDCANDLE_FR_MORE=off: the show of
    before. They come with the English show's (GOLDCANDLE_MORE_INFO), whose length they need."""
    return os.environ.get("GOLDCANDLE_FR_MORE", "on").strip().lower() not in F.OFF and S.more_info()


# The biggest move the other way, the way people say it in Quebec. The name stands after a colon, so no line guesses its article
# or gender. {ext}: ", son plus bas de la semaine", when the scene says so.
OTHER = {"down": ["La plus forte baisse : {name}, {n} pour cent de moins. C'est rendu à {price}{ext}.",
                  "De l'autre bord : {name}, en baisse de {n} pour cent, à {price}{ext}.",
                  "Dans le rouge : {name}, qui perd {n} pour cent. C'est rendu à {price}{ext}."],
         "up": ["La plus forte hausse : {name}, {n} pour cent de plus. C'est rendu à {price}{ext}.",
                "De l'autre bord : {name}, en hausse de {n} pour cent, à {price}{ext}.",
                "Dans le vert : {name}, qui gagne {n} pour cent. C'est rendu à {price}{ext}."]}


def other_line(s, pick, extreme=True):
    """The biggest move the other way, said once: its name, its percent and its price, each the scene's own. (The scene's line
    says a fall over half twice, "a perdu plus de la moitié de sa valeur, en baisse de 56 pour cent".)"""
    p = F.parse_pct(s.get("metric")); t = extreme and EXTREME.search(str(s.get("voice", "")))
    if p is None or not isinstance(s.get("after"), (int, float)): return s["voice"]
    ext = ", " + t.group(1)[len("C'est "):-1] if t else ""
    return pick(OTHER["up" if p > 0 else "down"]).format(name=s["title"], n=F.speech_pct(p)[:-len(" pour cent")], price=F.speech_gold(s["after"]), ext=ext)


def board_line(s, sectors=True):
    """The market and two sectors, as the English board says them (produce.sector_board): the biggest move, then the biggest one
    the other way, else the next. "Le marché a baissé de 13 pour cent. Les herbes ont perdu 44 pour cent, et les consommables, 41."
    The card keeps every row. sectors=False: the market alone."""
    market = re.split(r"(?<=\.)\s+", s["voice"])[0].replace("Le GoldCandle 100", "Le marché").replace(" cette semaine", "")
    ids = {v: k for k, v in F.SECTORS.items()}; rows = [r for r in s["rows"][1:] if r["key"] in ids]
    if not sectors or len(rows) < 2: return market
    a = rows[0]; b = next((r for r in rows[1:] if r["tone"] != a["tone"]), rows[1])
    def did(r): return f"{'ont' if F.SECTORS_SAID[ids[r['key']]][1] else 'a'} {'gagné' if r['tone'] == 'up' else 'perdu'}"
    who = lambda r: F.SECTORS_SAID[ids[r["key"]]][0]
    first = f"{who(a)} {did(a)} {F.speech_pct(a['value'])}"; n = F.speech_pct(b["value"])[:-len(" pour cent")]
    second = f", et {who(b)}, {n}." if a["tone"] == b["tone"] else f", et {who(b)} {did(b)} {n}."
    return f"{market} {first[0].upper() + first[1:]}{second}"


def tip(ep):
    """The week's one money tip: the first the English show would take (show_script.TIP) that a French voice can read."""
    return next((s for s in ep["scenes"][1:] if s.get("key_label") in S.TIP and not (s["key_label"] == "TOP CRAFT" and s.get("untranslated"))), None)


def tip_line(s, best=True):
    """The money tip's line. The flip scorecard's best flip is the part that goes first when time is short."""
    if s["key_label"] == "TOP CRAFT":
        m = re.search(r"environ .+? de profit", s["voice"])
        return f"Ce qui rapporte le plus à fabriquer : {s['title']}, {m.group(0)}." if m else s["voice"]
    return s["voice"] if best and not s.get("untranslated") else re.split(r"(?<=\.)\s+(?=La meilleure)", s["voice"])[0]


def build(episodes, budget=None, max_extra=3, timing=None, mode=None, extras=True):
    """The French weekly Short. episodes: {"weekly": the French episode}. Same signature as show_script.build."""
    ep = episodes.get("weekly")
    if not ep or ep.get("lang") != LANG: raise ValueError("the French show needs the French weekly episode")
    budget = S.target(["weekly"], "short") if budget is None else budget
    timing = timing or (lambda b: seconds(b["voice"]))
    called = VF.call(ep["scenes"][0], lambda o: o[0]) is not None
    quips = (True, False) if extras and not called else (False,)
    event = next((s for s in ep["scenes"][1:] if s.get("key_label") == "IN-GAME EVENT"), None)
    for flags in _more_tries(ep, quips, event) if more() else _tries(ep, quips, event):
        show = _assemble(ep, flags)
        est = sum(timing(b) for b in show["beats"]); show["estimate"] = round(est, 1)
        if est <= budget: return show
    return show


def _tries(ep, quips, event):
    """The show without P30j, the fullest first. Most news first, the goblin line last (Kevin, Dec 22: facts before filler): the
    index with its sector, then the index's first sentence alone, then no index; at each, the goblin line if it still fits. In a
    week with an in-game event (french.event_scene) its line comes before the goblin line and the index's sector, first with
    the thing to do, then its dates alone."""
    more = len(ep["scenes"]) > 1
    tries = [(i, q, e) for i in (("full", "short") if more else ()) for q in quips for e in ("full", "short")] if event else []
    tries += [(i, q, None) for i in (("full", "short", None) if more else (None,)) for q in quips]
    return [dict(index=i, quip=q, event=e and event, event_full=e == "full") for i, q, e in tries]


def _more_tries(ep, quips, event):
    """P30j's show, the fullest first, then one thing less each time, the least important first: the goblin line, the tip's best
    flip, the tip, the other move's weekly low or high, the event's thing to do, the sectors, the move the other way, the event, the market."""
    lead = ep["scenes"][0]; rest = ep["scenes"][1:]
    other = next((s for s in rest if s.get("key_label") in ("TOP GAINER", "TOP FALLER")), None)
    flags = dict(more=True, quip=quips[0], tip=tip(ep), best=True, event=event, event_full=True, index="full" if rest else None, other=other, extreme=True)
    out = [dict(flags)]
    for cut in (dict(quip=False), dict(best=False), dict(tip=None), dict(extreme=False), dict(event_full=False), dict(index=flags["index"] and "short"), dict(other=None), dict(event=None), dict(index=None)):
        flags.update(cut)
        if flags != out[-1]: out.append(dict(flags))
    return out


def _assemble(ep, flags):
    key = ep.get("key", ""); beats = []
    def beat(voice, shot, role, scene=None, strap=None, emote=None):
        b = dict(speaker="grix", voice=voice.strip(), shot=shot, role=role, kind="weekly", partner=None, scene=scene,
                 tone=(scene or {}).get("tone", "gold"), strap=strap, desk=F.DESK_LABEL["grix"], lang=LANG)
        if emote: b["emote"] = emote
        beats.append(b)
    line, card = hook(ep)
    beat(line, "single", "hook", scene=card, strap=F.STRAP, emote="point")
    lead = ep["scenes"][0]
    if not S.price_first():   # Jan 1 (ROADMAP P30b): no hello, as in the English shows; GOLDCANDLE_HELLO=on brings it back
        beat(pick(key, "open-" + mood(lead), bank("open", mood(lead))), "quad", "open", scene=lead, emote="wave")
    v = VF.call(lead, lambda options: pick(key, "verdict", options)); said = after_hook(lead) or lead["voice"]
    if flags.get("more") and v and v.rule in VF.SAYS_EXTREME: said = EXTREME.sub("", said).strip()   # his call opens on it: not twice
    beat(said, "single", "story", scene=lead, strap=F.STRAP)
    if v: beat(v.line, "single", "verdict", scene=lead); beats[-1]["verdict"] = v.action
    if flags.get("other"): beat(other_line(flags["other"], lambda options: pick(key, "other", options), flags["extreme"]), "chart", "story", scene=flags["other"])
    board = next((s for s in ep["scenes"][1:] if s.get("key_label") == "INDEX BOARD" and s.get("rows")), None) if flags.get("more") else None
    if flags["index"] and board: beat(board_line(board, flags["index"] == "full"), "chart", "story", scene=board)
    elif flags["index"]:
        idx = next((s for s in ep["scenes"][1:] if s.get("key_label") == "MARKET INDEX"), ep["scenes"][1])
        v = idx["voice"] if flags["index"] == "full" else re.split(r"(?<=\.)\s+", idx["voice"])[0]   # its own first sentence
        beat(v, "chart", "story", scene=idx)
    if flags.get("tip"): beat(tip_line(flags["tip"], flags["best"]), "chart", "story", scene=flags["tip"])
    if flags["event"]:
        ev = flags["event"]; first, _, rest = ev["voice"].partition("d'après Blizzard. ")
        beat(ev["voice"] if flags["event_full"] or not rest else first + "d'après Blizzard.", "single", "story", scene=ev, strap=F.LABELS["IN-GAME EVENT"])
    if flags["quip"]:
        q = pick(key, "quip", bank("quip")); beat(q, "single", "aside", emote=QUIP_EMOTE[QUIP.index(q)])
    beat(pick(key, "sign", bank("sign")), "quad", "sign", emote="wave")
    spoken = {str((b["scene"] or {}).get("title", "")).upper() for b in beats if b["role"] == "story" and b["scene"]}
    ticker = [t for t in (ep.get("ticker") or []) if not any(n and str(t[0]).startswith(n + " ") for n in spoken)]
    return dict(kind="show", host="weekly", lang=LANG, length="short", key=key, date=ep.get("date"), period=ep.get("period"),
                house=ep.get("house"), house_fr=ep.get("house_fr", F.HOUSE), snapshot=ep.get("snapshot"), source=ep.get("source"),
                type="GOLDCANDLE EN DIRECT", desks=["weekly"], anchors=["grix"], ticker=ticker[:12], beats=beats,
                sources={"weekly": ep.get("source")})


def check(show, episodes):
    """Rule 1 for the French show: every number it says is in its scenes; every line that isn't a story is a vetted bank
    line with no digits; and the show is French (its episode says lang fr)."""
    ep = episodes["weekly"]
    if ep.get("lang") != LANG or show.get("lang") != LANG: raise ValueError("not a French show")
    corpus = " ".join(f"{s.get('voice', '')} {s.get('metric', '')} {s.get('title', '')} {s.get('note', '')}" for s in ep["scenes"])
    have = set(S.numbers(corpus))
    bad = [(b["role"], n, b["voice"]) for b in show["beats"] for n in S.numbers(b["voice"]) if n not in have]
    if bad: raise ValueError(f"French show says numbers its sources don't: {bad}")
    for b in show["beats"]:
        if b["role"] in ("open", "aside", "sign"):
            why = vet(b["voice"])
            if why: raise ValueError(f"French {b['role']} line refused: {b['voice']!r} {why}")
        if b["role"] == "verdict" and not VF.known(b["voice"], b["scene"]): raise ValueError(f"French call not from its rule: {b['voice']!r}")
    return True


if __name__ == "__main__":
    import json
    e = json.loads(pathlib.Path(sys.argv[1]).read_text())
    s = build({"weekly": e}); check(s, {"weekly": e})
    for b in s["beats"]: print(f"{b['speaker']:8} {b['shot']:6} {b['role']:6} {b['voice']}")
    print("estimate", s["estimate"], "s")
