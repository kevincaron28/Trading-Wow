"""GoldCandle in French: the weekly recap as its own Short, "Semaine en Or" (Kevin, Dec 23: "Start both" on "a French
weekly recap only, one render a week, posted to a French playlist on the same YouTube channel; no new social accounts").

What it is: the same verified week as the English Week in Gold (the recap file recap/113/weekly-<reset>.json, the same
rows, the same checks in media/produce.py), told in standard French that reads well in Quebec, with French captions and
French voices, posted on YouTube only, to a French playlist on the GoldCandle channel. TikTok, Instagram and Facebook skip it.

  * Switch: the file GOLDCANDLE_FRENCH_WEEKLY at the repository root (absent = off, the default). The environment variable
    of the same name, on or off, wins over the file (tests, a one-off run). While it is off nothing French is planned
    (studio3d/show_pick.py) or posted (media/publish.py).
  * Episode: `weekly_episode` builds the French scenes from the recap with produce.py's own helpers (valid_movers,
    index_row, best_flip ...), so every figure is the English weekly's figure; only the words around it change. Its key is
    the reset day plus "-fr" (goldcandle-113-weekly-2026-12-22-fr), so it never clashes with the English show.
  * Item names: Blizzard's French client name from items.json (row[1], the collector's fr_FR name); the English name only
    when the catalog has no French one. Coin suffixes stay g/s/c, as in the app (Kevin's rule: never po/pa/pc).
  * Queue: it renders only in its start windows (in_window), only after that week's English weekly is made, and only when nothing
    else is due (show_pick.french_ready), so it never holds up an English show.
  * Playlist: the YouTube playlist id comes from GOLDCANDLE_YT_FR_PLAYLIST (repository variable), else the file of that
    name at the repository root. Without one the video still posts, just outside a playlist (publish.py says so).

Rule 1 of AI_HANDOFF.md holds: no number here that the recap doesn't publish, no cause, no prediction. Grix's one call on the
week's lead item is the English show's rule in French words (studio3d/verdicts_fr.py, since Jan 1).
"""
from __future__ import annotations
import datetime as dt, math, os, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import release  # noqa: E402  which weeks are made for the Tuesday maintenance

ROOT = pathlib.Path(__file__).resolve().parent.parent
SWITCH = "GOLDCANDLE_FRENCH_WEEKLY"
PLAYLIST = "GOLDCANDLE_YT_FR_PLAYLIST"
SUFFIX = "-fr"
LANG = "fr"
# A French weekly may be made until this many hours after the reset (the English weekly: 30 h). The figures are the
# reset-to-reset week's and never change; the show says "cette semaine", so it stays true until the next reset.
MAX_AGE_H = 72
# When a French weekly may start, in UTC: 2:00 to 8:30 (9 PM to 3:30 AM Toronto in winter). After the evening's price
# alerts (4 to 8 PM Toronto), at least four hours before the daily starts (12:30 UTC), so even a slow render (the weekly's
# usual 3 hours, media/release.py MINUTES) is done before any English show is due. It goes public at 7 AM Toronto
# (media/release.py holds regular shows finished in the night).
WINDOW = ((2, 0), (8, 30))
# From Dec 29 it airs at noon Toronto on the reset day (Kevin, Dec 24: "tuesday noonish"; media/release.py), so it starts that
# day from release.WEEKLY_START_FR, 8:35 AM (Kevin, Dec 24: "Start weeklies later"), once the English one is made. Late or failed,
# it is still made (Kevin, Dec 24: "make sure shows are not skipped even if they dont start on time") any time but CLOSED, when
# raid prep, the faction show and the daily have the queue (media/live_day.py) and alerts may come, and posts when it is
# finished. It is made and posted once whatever the window (show_pick.already_made, publish.py's record).
CLOSED = ((13, 0), (20, 0))   # Toronto
NBSP = "\u00a0"

OFF = ("0", "off", "no", "false")
ON = ("1", "on", "yes", "true")


def on(env=None, root=ROOT):
    """True when the French weekly is switched on: GOLDCANDLE_FRENCH_WEEKLY=on/off in the environment, else the switch file."""
    v = str((env if env is not None else os.environ).get(SWITCH, "")).strip().lower()
    if v in OFF: return False
    if v in ON: return True
    return (pathlib.Path(root) / SWITCH).is_file()


def is_french(md_or_ep) -> bool:
    """A French episode or its publication.json (its id or file name ends in -fr, or it says lang fr)."""
    d = md_or_ep or {}
    if d.get("lang") == LANG or (d.get("youtube") or {}).get("language") == LANG: return True
    return str(d.get("episode_id") or d.get("filename") or "").endswith(SUFFIX)


def playlist_id(env=None, root=ROOT) -> str:
    """The French playlist's id, or "" when none is set. Only YouTube's own id characters are accepted."""
    v = str((env if env is not None else os.environ).get(PLAYLIST, "")).strip()
    if not v:
        f = pathlib.Path(root) / PLAYLIST
        v = f.read_text(encoding="utf-8").strip() if f.is_file() else ""
    return v if re.fullmatch(r"[A-Za-z0-9_-]{10,64}", v) else ""


def in_window(now, key="") -> bool:
    """key: the reset day plus -fr. A week made for the maintenance: from its start time on, but not in CLOSED."""
    if release.early_weekly(key):
        local = now.astimezone(release.TORONTO)
        return now >= release.weekly_start(key[:10] + SUFFIX) and not CLOSED[0] <= (local.hour, local.minute) < CLOSED[1]
    t = (now.hour, now.minute)
    return WINDOW[0] <= t < WINDOW[1]


# ---------------------------------------------------------------- numbers, the French way
def dec(text):
    """Decimal comma: '4.5' -> '4,5'."""
    return str(text).replace(".", ",")


def group(n):
    """Whole number with a no-break space between thousands: 1234567 -> '1 234 567'."""
    return f"{int(round(n)):,}".replace(",", NBSP)


def _pct_digits(x):
    if not (isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)): raise ValueError("nonfinite percent")
    return f"{abs(x):.0f}" if abs(x) >= 10 else f"{abs(x):.1f}"


def flat(x):
    """A move that shows as 0,0 % (like produce.flat): said "stable", with no sign, color or arrow."""
    return _pct_digits(x) == "0.0"


def pct(x, signed=True):
    """On screen: '+81 %', '−13 %', '4,5 %' (French puts a no-break space before the sign); a flat move is '0 %'."""
    if flat(x): return "0" + NBSP + "%"
    n = _pct_digits(x)
    return ("+" if x > 0 and signed else "−" if x < 0 and signed else "") + dec(n) + NBSP + "%"


def speech_pct(x):
    """Spoken: '81 pour cent', '4,5 pour cent' ('5.0' is said '5', like produce.speech_pct)."""
    n = _pct_digits(x)
    n = n[:-2] if n.endswith(".0") else n
    return dec(n) + " pour cent"


def gold(copper):
    """Screen price: '12g 39s 81c', '1 234g' (g/s/c in every language, as in the app)."""
    if not (isinstance(copper, (int, float)) and copper > 0): raise ValueError("invalid price")
    c = round(copper); g, r = divmod(c, 10000); s, c = divmod(r, 100)
    return " ".join(v for v in (f"{group(g)}g" if g else "", f"{s}s" if s else "", f"{c}c" if c else "") if v)


def short_gold(copper):
    """Screen price without the clutter: 268g, 4g 57s, 66s."""
    g = copper / 10000
    if g >= 100: return f"{group(g)}g"
    if g >= 1:
        silver = round(copper / 100); return f"{silver // 100}g {silver % 100}s" if silver % 100 else f"{silver // 100}g"
    return f"{max(1, round(copper / 100))}s"


def _coins(n, word):
    return f"{n} pièce{'s' if n > 1 else ''} {word}"


def speech_gold(copper):
    """Spoken price, rounded like produce.speech_gold (exact below 1 gold, to the silver below 100 gold, else whole gold):
    '12 pièces d'or et 40 d'argent', '268 pièces d'or', '57 pièces d'argent et 3 de cuivre'."""
    c = round(copper)
    if c < 10000:
        s, c = divmod(c, 100)
        if s and c: return _coins(s, "d'argent") + f" et {c} de cuivre"
        return _coins(s, "d'argent") if s else _coins(c, "de cuivre")
    if c >= 1_000_000: return _coins(round(c / 10000), "d'or")
    g, s = divmod(round(c / 100), 100)
    return _coins(g, "d'or") + f" et {s} d'argent" if s else _coins(g, "d'or")


def speech_amount(g):
    """A large gold amount, spoken: 'environ 735 mille', 'environ 1,05 million'."""
    if g >= 1_000_000:
        m = f"{g / 1e6:.2f}".rstrip("0").rstrip(".")
        return f"environ {dec(m)} million" + ("s" if g >= 2_000_000 else "")
    if g >= 10_000: return f"environ {round(g / 1000)} mille"
    return f"environ {round(g)}"


def short_amount(g):
    """The same amount on screen, whole: '735 000', '1 050 000' (no K or M: '735 kg' would read as kilograms)."""
    if g >= 10_000: return group(round(g / 1000) * 1000)
    return group(g)


def points(v):
    return f"{v:.2f}".replace(".", ",") + " pts"


MONTHS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]


def date(d):
    """'22 déc. 2026' (a date or datetime)."""
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def clock(t):
    """Eastern time as Quebec writes it: '10 h 00 HE'."""
    return f"{t.hour} h {t.minute:02d} HE"


# ---------------------------------------------------------------- words on screen
SHOW_NAME = "Semaine en Or"
STRAP = "SEMAINE EN OR"
DESK_LABEL = {"grix": "CHEF D'ANTENNE", "zip": "FIL DE GADGETZAN", "mags": "BUREAU DU RAID", "fenwick": "NOUVELLES DE BLIZZARD"}
AI_LABEL = "Animateurs et voix IA"
HOUSE = "É.-U. • JcJ • HORDE"
RULESETS = {"PvP": "JcJ", "RP-PvP": "JdR-JcJ", "RP": "JdR", "Normal": "Normal", "Hardcore": "Hardcore"}
LABELS = {"TOP GAINER": "PLUS FORTE HAUSSE", "TOP FALLER": "PLUS FORTE BAISSE", "MARKET INDEX": "INDICE DU MARCHÉ",
          "INDEX BOARD": "TABLEAU DES INDICES",
          "FLIP SCORECARD": "BILAN DES REVENTES", "GOLD TRADED": "OR ÉCHANGÉ", "RECORD HIGH": "NOUVEAU SOMMET",
          "TOP CRAFT": "MEILLEUR ARTISANAT", "RAID MARKET": "MARCHÉ DU RAID", "IN-GAME EVENT": "CALENDRIER DU JEU"}
SECTORS = {"herbs": "Herbes", "ores": "Minerai", "cloth": "Tissu", "leather": "Cuir", "enchanting": "Matériaux d'enchantement",
           "elemental": "Matériaux élémentaires", "consumables": "Consommables", "raidprep": "Préparation de raid"}
# Fixed words the renderers draw themselves (broadcast_v2 bars, market_chart and line_chart labels). They pass through
# tr(), which only changes them while a French show is being composed (show3d.compose sets ACTIVE).
SCREEN = {"START OF WEEK": "DÉBUT DE SEMAINE", "END OF WEEK": "FIN DE SEMAINE", "START OF DAY": "DÉBUT DE JOURNÉE",
          "END OF DAY": "FIN DE JOURNÉE", "BEFORE": "AVANT", "NOW": "MAINTENANT", "7-DAY AVERAGE": "MOYENNE SUR 7 JOURS",
          "SUBSCRIBE": "ABONNEZ-VOUS", "Free app": "Appli gratuite", "on Google Play": "sur Google Play",
          "AI anchors & voices": AI_LABEL, "AI anchors & AI voices": AI_LABEL, "LIVE FROM THE TRADING FLOOR": "EN DIRECT DU PARQUET",
          "BREAKING NEWS": "DERNIÈRE HEURE", "START": "DÉBUT", "END PRICE": "PRIX FINAL",
          "END OF WEEK PRICE": "PRIX DE FIN DE SEMAINE", "END OF DAY PRICE": "PRIX DE FIN DE JOURNÉE",
          "ON AIR": "EN ONDES", "MARKET WIRE": "FIL DU MARCHÉ", "IN 7 DAYS": "EN 7 JOURS", "IN 24 HOURS": "EN 24 HEURES", "VS A DAY AGO": "VS HIER",
          "VS 7-DAY AVERAGE": "VS MOYENNE 7 JOURS", "start": "début", "end": "fin"}
ACTIVE = False


def tr(text):
    """The French for one of the renderers' fixed words while a French show is composed; the text itself otherwise."""
    return SCREEN.get(text, text) if ACTIVE else text


def chart_time(t, every_day):
    """A chart's time mark in French: '22 déc.' at midnight, else '18 h'."""
    return f"{t.day} {MONTHS[t.month - 1]}" if t.hour == 0 else f"{t.hour} h"


# A sector in the middle of a French sentence, with its article, and whether it is plural (studio3d/show_fr.board_line).
SECTORS_SAID = {"herbs": ("les herbes", True), "ores": ("le minerai", False), "cloth": ("le tissu", False), "leather": ("le cuir", False),
                "enchanting": ("les matériaux d'enchantement", True), "elemental": ("les matériaux élémentaires", True),
                "consumables": ("les consommables", True), "raidprep": ("la préparation de raid", False)}


def untranslated(catalog, item):
    """True when Blizzard's French client still shows an English name ("Grovekeeper Spaulders"): a French voice reads it badly,
    so the Short picks no money tip that needs it. One word the same in both languages (Torbernite) is fine."""
    row = catalog.get(str(item)) or [""]
    return len(row) < 2 or not row[1] or (row[1] == row[0] and " " in str(row[0]).strip())


def name(catalog, item):
    """Blizzard's French client name (items.json row[1]); the English name when the catalog has no French one."""
    row = catalog.get(str(item))
    if not (isinstance(row, list) and row): return None
    for v in (row[1] if len(row) > 1 else None, row[0]):
        if isinstance(v, str) and v.strip(): return v.strip()
    return None


# ---------------------------------------------------------------- the episode
def move_phrase(c):
    """What a percentage did, with avoir so it agrees with any item (no causes): 'a bondi de 81 pour cent'."""
    if flat(c): return "n'a presque pas bougé"
    if c > 200: return "a plus que triplé"
    if c > 100: return "a plus que doublé"
    if c == 100: return "a doublé"
    if c < -50: return f"a perdu plus de la moitié de sa valeur, en baisse de {speech_pct(c)}"
    return f"{'a bondi' if c >= 25 else 'a monté' if c > 0 else 'a chuté' if c <= -25 else 'a baissé'} de {speech_pct(c)}"


def direction(c):
    """The index's move: 'a monté de 4,5 pour cent', 'est resté stable'."""
    return "est resté stable" if flat(c) else f"{'a monté' if c > 0 else 'a baissé'} de {speech_pct(c)}"


# Blizzard's highlights (src/data/events.json) in French, by their exact English text: a highlight that changes there, or
# isn't here, is left out rather than guessed.
FAITS = {"Holiday quests start in Orgrimmar and Ironforge.": "Les quêtes de la fête commencent à Orgrimmar et à Forgefer.",
         "Greatfather Winter is in the Valley of Strength in Orgrimmar, and in the Commons in Ironforge.":
             "Le Grandpère Hiver vous attend à Orgrimmar, dans la vallée de la Force, et à Forgefer, dans la salle commune.",
         "Ice Cold Milk comes from any innkeeper.": "Pour le lait glacé, n'importe quel aubergiste fait l'affaire.",
         "On December twenty-fifth, Greatfather Winter leaves presents under the tree.":
             "Le 25 décembre, le Grandpère Hiver laisse des cadeaux sous l'arbre."}
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def event_scene(start, events=None):
    """The in-game event of the week that opens on `start` (the reset day), in French, or None: the same event, dates and
    Blizzard source as the English weekly's IN-GAME EVENT card (media/game_events.py). Its French name comes from the
    calendar and its one thing to do from FAITS, so an event with no French name says nothing."""
    import game_events as GE
    if not GE.on(): return None
    for ev in GE.calendar() if events is None else events:
        m = GE.week_moment(ev, start); nom = (ev.get("name") or {}).get("fr")
        if not m or not nom: continue
        kind, a, b = m
        la = f"la {nom}" if nom.startswith(("Fête", "Foire", "Semaine")) else nom
        def jour(d): return f"{JOURS[d.weekday()]} {'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]}"
        def court(d): return f"{'1er' if d.day == 1 else d.day} {MONTHS[d.month - 1]}"
        quand = {"starts": f"commence {jour(a)}", "both": f"commence {jour(a)} et finit {jour(b)}",
                 "ends": f"finit {jour(b)}", "runs": f"dure toute la semaine, jusqu'au {jour(b).split(' ', 1)[1]}"}[kind]
        lead = f"Dans le jeu, {la} {quand}, d'après Blizzard."
        # A dated moment of this week first (Dec 25's presents), else one thing to do: only what FAITS has in French.
        last = min(b, start + dt.timedelta(days=6))
        dated = [h for h in GE.highlights(ev, max(start, a), ("date",)) if dt.date.fromisoformat(h["day"]) <= last]
        said = [FAITS[h["text"]] for h in dated + GE.highlights(ev, start, ("do",)) if h["text"] in FAITS][:1]
        metric = {"starts": f"DÈS {JOURS[a.weekday()]}", "both": f"{court(a)} AU {court(b)}", "ends": f"FINIT {JOURS[b.weekday()]}",
                  "runs": "TOUTE LA SEMAINE"}[kind].upper()
        return dict(label=LABELS["IN-GAME EVENT"], key_label="IN-GAME EVENT", title=nom, metric=metric, tone="gold", event=ev["id"],
                    voice=" ".join([lead] + said), note=f"Dates de Blizzard : {court(a)} au {court(b)}")
    return None


def weekly_episode(r, catalog, key, now, manual=False):
    """The French weekly from the recap file `r` (the same file and checks as produce.recap_episode's weekly), or None.
    Same picks, same order and the same optional scenes as the English weekly; only its words are French."""
    import produce as P
    end = P.recap_end(r, key)
    if not manual and now.timestamp() - end > MAX_AGE_H * 3600: raise ValueError("future or stale recap")
    P.check_recap(r, "weekly", key, now, manual=True)   # identity and period exactly as English; age is checked above
    if end > now.timestamp(): raise ValueError("future or stale recap")
    en = P.recap_episode(r, catalog, "weekly", key, now, manual=True)
    if not en: return None
    kept = [s["label"] for s in en["scenes"]]
    ep = P.base_episode("weekly", key, r["end"]); early = r.get("early") is True   # the week made for the maintenance
    ep.update(key=key + SUFFIX, filename=ep["filename"] + SUFFIX, lang=LANG, type="SEMAINE EN OR", house_fr=HOUSE,
              date=date(dt.datetime.fromtimestamp(end, dt.timezone.utc)).upper(),
              period=f"7 J • JUSQU'À {dt.datetime.fromtimestamp(end, dt.timezone.utc).hour} H UTC" if early else "7 J • D'UNE RÉINITIALISATION À L'AUTRE, 15 H UTC")
    if early: ep["source"] = P.EARLY_SOURCE
    market = P.index_row(r, "gl100")
    risers = P.valid_movers(r.get("risers"), catalog, 1); fallers = P.valid_movers(r.get("fallers"), catalog, -1)
    sparks = r.get("sparks") or {}

    def mover(row, tag, lead=False):
        item, b, a, c, sold = row[:5]; title = name(catalog, item); spark = sparks.get(str(item))
        phrase = move_phrase(c); price = speech_gold(a); up = c > 0
        if lead:
            voice = [f"{title} {phrase} cette semaine, à {price}.",
                     f"Plus forte {'hausse' if up else 'baisse'} de la semaine : {title}. Le prix {phrase}, à {price}.",
                     f"{title} est en {'hausse' if up else 'baisse'} de {speech_pct(c)} cette semaine, à {price} maintenant."][P.shape(key, "lead", 3)]
        else:
            voice = [f"{title} {phrase}, à {price}.", f"Côté {title}, le prix {phrase}, à {price}.",
                     f"{title} {phrase}. Maintenant, {price}."][P.shape(key, tag, 3)]
        ext = P.spark_extreme(spark, a)
        if ext: voice += f" C'est son plus {'haut' if ext == 'high' else 'bas'} de la semaine."
        return dict(label=LABELS[tag], key_label=tag, title=title, metric=pct(c), tone=P.tone(c), before=b, after=a,
                    before_label=gold(b), after_label=gold(a), voice=voice, note=f"Ventes estimées par jour : {group(sold)}",
                    spark=spark, item=item)

    scenes = {}
    top = sorted(risers[:1] + fallers[:1], key=lambda x: -abs(x[3]))
    lead_tag = "TOP GAINER" if top[0][3] > 0 else "TOP FALLER"
    scenes[lead_tag] = mover(top[0], lead_tag, lead=True)
    c = market[3]
    voice = [f"L'indice GoldCandle 100 {direction(c)} cette semaine.",
             f"Sur l'ensemble du marché, le GoldCandle 100 {direction(c)} cette semaine.",
             f"Cette semaine, l'indice GoldCandle 100 {direction(c)}."][P.shape(key, "index", 3)]
    sector = P.biggest_sector(r, exclude=("raidprep",))
    board = P.sector_board(r, "this week", market) if P.more_info() else None
    if board:   # the English weekly's index board (Kevin, Dec 23): the index line keeps to the GoldCandle 100 there too
        sector = None
        rows = P.sector_rows(r)
        said = ", ".join(f"{SECTORS[x[0]].lower()} en {'hausse' if x[3] > 0 else 'baisse'} de " +
                         (speech_pct(x[3]) if not i else speech_pct(x[3]).replace(" pour cent", "")) for i, x in enumerate(rows))
        scenes["INDEX BOARD"] = dict(label=LABELS["INDEX BOARD"], key_label="INDEX BOARD", title="Indices GoldCandle", metric=pct(c),
                                     tone=P.tone(c), note="Indices GoldCandle, 7 jours • plus forts mouvements par secteur",
                                     rows=[dict(key="GoldCandle 100", label=pct(c), value=abs(c), tone=P.tone(c), best=True)] +
                                          [dict(key=SECTORS[x[0]], label=pct(x[3]), value=abs(x[3]), tone=P.tone(x[3]), bare=i > 0)
                                           for i, x in enumerate(rows)],
                                     voice=f"Le GoldCandle 100 {direction(c)} cette semaine. Secteurs : {said}.")
    if sector and abs(sector[3]) >= 5 and abs(sector[3]) > abs(c):
        voice += f" Le secteur qui a le plus bougé : {SECTORS[sector[0]]}, en {'hausse' if sector[3] > 0 else 'baisse'} de {speech_pct(sector[3])}."
    scenes["MARKET INDEX"] = dict(label=LABELS["MARKET INDEX"], key_label="MARKET INDEX", title="GoldCandle 100", metric=pct(c),
                                  tone=P.tone(c), before=market[1], after=market[2], before_label=points(market[1]),
                                  after_label=points(market[2]), voice=voice, index_id="gl100",
                                  note="Les 100 objets les plus échangés" + (f" • {SECTORS[sector[0]]} {pct(sector[3])}" if sector else ""))
    if len(top) > 1:
        tag = "TOP GAINER" if top[1][3] > 0 else "TOP FALLER"
        scenes[tag] = mover(top[1], tag)
    flips = r.get("flips") or {}; flip = P.best_flip(flips, catalog)
    if "FLIP SCORECARD" in kept:
        f, h = flips["found"], flips["reached"]
        voice = [f"GoldCandle a repéré {f} reventes cette semaine, et {h} ont atteint leur cible.",
                 f"{h} des {f} reventes repérées par GoldCandle cette semaine ont atteint leur cible."][P.shape(key, "scorecard", 2)]
        if flip: voice += f" La meilleure : {name(catalog, flip[0])}, environ {speech_gold(flip[4])} de profit chacune."
        scenes["FLIP SCORECARD"] = dict(label=LABELS["FLIP SCORECARD"], key_label="FLIP SCORECARD", title="Reventes qui ont atteint leur cible",
                                        metric=f"{h}/{f}", tone="up", voice=voice,
                                        note=f"Meilleure : {name(catalog, flip[0])} +{short_gold(flip[4])} chacune" if flip else "Détecteur de reventes GoldCandle, rejoué sur les prix de la semaine")
        if flip and untranslated(catalog, flip[0]): scenes["FLIP SCORECARD"]["untranslated"] = True
    craft = P.best_craft(r.get("crafts"), catalog)
    if "TOP CRAFT" in kept and craft:
        t = name(catalog, craft[0])
        scenes["TOP CRAFT"] = dict(label=LABELS["TOP CRAFT"], key_label="TOP CRAFT", title=t, metric=f"+{short_gold(craft[4])}", tone="up",
                                   icon_item=craft[0], note=f"Profit par fabrication aux prix actuels, après la commission de l'HV • marge de {pct(craft[5], False)}",
                                   voice=[f"Meilleur artisanat en ce moment : {t}, environ {speech_gold(craft[4])} de profit chacun.",
                                          f"L'artisanat le plus payant : {t}, environ {speech_gold(craft[4])} de profit chacun."][P.shape(key, "craft", 2)])
        if untranslated(catalog, craft[0]): scenes["TOP CRAFT"]["untranslated"] = True
    vol = r.get("volume") or {}
    if "GOLD TRADED" in kept:
        g = vol["perDay"] / 10000; c = vol.get("change")
        voice = [f"Les joueurs ont échangé {speech_amount(g)} pièces d'or par jour cette semaine",
                 f"{speech_amount(g)[:1].upper() + speech_amount(g)[1:]} pièces d'or ont changé de mains chaque jour cette semaine"][P.shape(key, "volume", 2)]
        moved = P.number(c) and abs(c) >= 1
        voice += (f", en {'hausse' if c > 0 else 'baisse'} de {speech_pct(c)} par rapport à la semaine dernière." if moved
                  else ", à peu près comme la semaine dernière." if P.number(c) else ".")
        sc = dict(label=LABELS["GOLD TRADED"], key_label="GOLD TRADED", title="Dans tout l'hôtel des ventes", metric=f"{short_amount(g)}g",
                  tone=P.tone(c) if moved else "gold", voice=voice,
                  note="Or échangé par jour" + (f" • {pct(c)} par rapport à la semaine dernière" if P.number(c) else ""))
        if P.consistent(vol.get("prevPerDay"), vol["perDay"], c):
            sc.update(before=vol["prevPerDay"], after=vol["perDay"], before_label=f"{short_amount(vol['prevPerDay'] / 10000)}g/j",
                      after_label=f"{short_amount(g)}g/j", before_key="SEMAINE DERNIÈRE", after_key="CETTE SEMAINE")
        scenes["GOLD TRADED"] = sc
    highs = [x for x in r.get("highs") or [] if isinstance(x, list) and len(x) >= 6 and name(catalog, x[0]) and P.positive(x[1]) and P.positive(x[3]) and x[1] > x[3]]
    if "RECORD HIGH" in kept and highs:
        h = highs[0]; t = name(catalog, h[0])
        scenes["RECORD HIGH"] = dict(label=LABELS["RECORD HIGH"], key_label="RECORD HIGH", title=t, metric=short_gold(h[1]), tone="up",
                                     before=h[3], after=h[1], before_label=gold(h[3]), after_label=gold(h[1]), before_key="ANCIEN RECORD",
                                     after_key="NOUVEAU RECORD", note=f"Plus haute clôture quotidienne en {h[4]} jours de données",
                                     spark=sparks.get(str(h[0])),
                                     voice=[f"{t} a atteint un record, avec une clôture à {speech_gold(h[1])}.",
                                            f"Nouveau record : {t} a clôturé à {speech_gold(h[1])}.",
                                            f"{t} a clôturé à {speech_gold(h[1])}, un nouveau record."][P.shape(key, "high", 3)])
    raid = r.get("raid") or {}
    if "RAID MARKET" in kept:
        c = raid["change"]
        way = "sont restées stables" if flat(c) else f"{'ont monté' if c > 0 else 'ont baissé'} de {speech_pct(c)}"
        sc = dict(label=LABELS["RAID MARKET"], key_label="RAID MARKET", title="Consommables de raid vendus", metric=pct(c), tone=P.tone(c),
                  note="Flacons, élixirs et potions par rapport à la semaine dernière",
                  voice=f"Les ventes de consommables de raid {way} par rapport à la semaine dernière.")
        bars = P.raid_bars(raid)
        if bars:
            sc.update(bars, before_label=f"{group(bars['before'])}/j", after_label=f"{group(bars['after'])}/j",
                      before_key="PÉRIODE PRÉCÉDENTE", after_key="CETTE PÉRIODE")
        scenes["RAID MARKET"] = sc
    # Same scenes in the same order as the English weekly kept after its trim (its word budget decided which).
    for label in kept:
        if label in scenes: ep["scenes"].append(scenes[label])
        else: print("French weekly: no French scene for", label)
    if len(ep["scenes"]) < 2: return None
    event = event_scene(dt.date.fromisoformat(key[:10]))   # last, as in the English weekly: never instead of a story
    if event: ep["scenes"].append(event)
    ticker = [(f"{name(catalog, x[0]).upper()} {pct(x[3])}", P.tone(x[3])) for x in risers[1:5] + fallers[1:5]]
    ep["ticker"] = ticker[:8]
    ep["anchor"] = "grix"; ep["cta"] = CLOSE_CTA[0]
    ep["english"] = {"filename": en["filename"], "figures": figures(en)}
    return ep


def figures(ep):
    """The verified figures of an episode's scenes, by label (English labels): for the test that French == English."""
    out = {}
    for s in ep["scenes"]:
        k = s.get("key_label") or s["label"]
        if k == "IN-GAME EVENT": continue   # dates only, no market figure
        out[k] = {f: s.get(f) for f in ("before", "after", "item", "icon_item", "index_id") if s.get(f) is not None}
    return out


# ---------------------------------------------------------------- posting text
CLOSE_CTA = ["Abonnez-vous pour la Semaine en Or.", "Abonnez-vous, chaque semaine sur WoW Forever.",
             "Pour la prochaine Semaine en Or, abonnez-vous.", "Abonnez-vous pour l'or de WoW Forever."]
TAGS = ["Semaine en Or", "WoW Forever en français", "WoW en français", "Hôtel des ventes", "Récap hebdomadaire",
        "Or WoW", "Faire de l'or WoW", "Réinitialisation hebdomadaire"]
HASHTAGS = ["#WoWForever", "#SemaineEnOr", "#HotelDesVentes", "#WoWFrancais", "#OrWoW", "#GoldCandle", "#Shorts"]
ABOUT = ("Semaine en Or est le récap hebdomadaire de GoldCandle pour l'hôtel des ventes de WoW Forever : les sept derniers "
         "jours sur É.-U. JcJ Horde, en français.")
TITLE_MAX = 100


def verb(p):
    """As strong as the number and no stronger (thumbnail.verb in French)."""
    if p > 100: return "fait plus que doubler"
    if p >= 30: return "bondit de"
    if p > 0: return "monte de"
    return "chute de" if p <= -30 else "recule de"


def parse_pct(text):
    """+81 % / −4,5 % -> 81.0 / -4.5 (the decimal comma read correctly)."""
    m = re.search(r"([+\-−]?\d+(?:[.,]\d+)?)\s*%", str(text or ""))
    return float(m.group(1).replace("−", "-").replace(",", ".")) if m else None


def whole(p):
    return (f"{abs(p):.0f}" if abs(p) >= 1 else dec(f"{abs(p):.1f}")) + NBSP + "%"


def headline(ep):
    s = ep["scenes"][0]; p = parse_pct(s.get("metric"))
    if p is None: return f"{s['title']} cette semaine"
    return f"{s['title']} {verb(p)}" + ("" if p > 100 else f" {whole(p)}") + " cette semaine"


def title(ep):
    """'Semaine en Or | Saphir bleu bondit de 81 % cette semaine | WoW Forever, 22 déc.'"""
    day = dt.date.fromisoformat(ep["key"][:10]); head = headline(ep); head = head[:1].upper() + head[1:]
    show = SHOW_NAME + " | "
    for tail in (f" | WoW Forever, {day.day} {MONTHS[day.month - 1]}", " | WoW Forever", ""):
        if len(show) + len(head) + len(tail) <= TITLE_MAX: return show + head + tail
    cut = head[:TITLE_MAX - len(show) - 1]
    return show + cut[:cut.rfind(" ")].rstrip(" ,:;-") + "…"


def screen_text(s):
    """Written copy shows figures as the screen does: '81 pour cent' -> '81 %'."""
    return re.sub(r"(\d[\d,]*) pour cent", lambda m: m.group(1) + NBSP + "%", s)


def tags(item=()):
    import shows
    out, seen, used = [], set(), 0
    for t in TAGS + list(item) + shows.COMMON_TAGS:
        t = " ".join(str(t).replace("<", "").replace(">", "").replace(",", " ").split())[:100]
        if not t or t.lower() in seen: continue
        cost = len(t) + (2 if " " in t else 0) + 1
        if used + cost > shows.TAG_CHARS: continue
        out.append(t); seen.add(t.lower()); used += cost
    return out


def description_detail(ep):
    """The stories in written French for the YouTube description: each scene's words with figures as the screen shows them,
    the index board as its own rows with a % on every sector (the spoken line says "pour cent" once), and no sentence twice
    (the index line and the index board both open on the GoldCandle 100)."""
    parts = []
    for sc in ep["scenes"]:
        if sc.get("key_label") == "INDEX BOARD" and sc.get("rows"):
            parts.append("Secteurs : " + ", ".join(f"{str(r['key']).lower()} {r['label']}" for r in sc["rows"][1:]) + ".")
        else:
            parts.append(screen_text(sc["voice"]))
    out, seen = [], set()
    for sent in re.split(r"(?<=[.!?])\s+", " ".join(parts)):
        k = sent.strip().lower()
        if k and k not in seen: seen.add(k); out.append(sent.strip())
    return " ".join(out)


def metadata(ep):
    """publication.json for the French weekly: French title, description and tags; YouTube only (lang fr)."""
    import produce as P, shows
    head = headline(ep); hook = head[:1].upper() + head[1:] + "."
    first = f"Semaine en Or • É.-U. JcJ Horde • {ep['date']} ({ep['period']})."
    detail = description_detail(ep)
    desc = (f"{SHOW_NAME} | {hook}\n{ABOUT}\n\n{first}\n{detail}\nValeurs du marché et ventes estimées ; les prix varient d'un hôtel "
            f"des ventes à l'autre.\n\nSuivez les prix, les graphiques et les alertes avec GoldCandle sur Android : {P.PLAY}\n"
            f"Récaps : {P.RECAP}\nToutes les émissions GoldCandle : {shows.CHANNEL}\nSemaine en Or en balado, sur Spotify : {shows.PODCAST_FR}\nAnimateur gobelin et narration générés par IA. "
            f"Projet de fan indépendant.\n\n{' '.join(HASHTAGS)}")
    story = ep["scenes"][0]
    local = dt.datetime.combine(dt.date.fromisoformat(ep["key"][:10]) + dt.timedelta(days=1), dt.time(7), P.ET)
    if ep["source"] == P.EARLY_SOURCE: local = release.weekly_public(ep["key"]).astimezone(P.ET)
    return {"episode_id": ep["filename"], "lang": LANG, "platforms": ["youtube"], "source": ep["source"],
            "data_timestamp_utc": dt.datetime.fromtimestamp(ep["snapshot"], dt.timezone.utc).isoformat(),
            "proposed_publish_at": local.isoformat(),
            "youtube": {"title": title(ep), "description": desc, "tags": tags([story.get("title", "")]), "language": LANG,
                        "made_for_kids": False, "playlist": "french"},
            # Never posted (publish.py sends French episodes to YouTube only); kept so readers of publication.json find
            # the fields they expect.
            "tiktok": {"caption": f"{SHOW_NAME} : {story['title']} {story['metric']}. #WoWForever #GoldCandle", "language": LANG,
                       "own_brand": True, "synthetic_narration": True, "ai_generated_content_label": True},
            "thumbnail": {"headline": head, "kicker": "CETTE SEMAINE", "big": story.get("metric", ""), "name": story.get("title", ""), "art": "weekly-up"},
            "alert_item": None, "approval_required": True, "publication_status": "awaiting_review", "play_store": P.PLAY}
