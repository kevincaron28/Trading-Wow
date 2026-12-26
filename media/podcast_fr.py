"""Semaine en Or, the podcast: GoldCandle's weekly show in Québécois French (Kevin, Dec 24: "we create podcast in french and
english two shows").

Its own show, not a translation of GoldCandle Weekly (media/podcast.py): two hosts, Grix and Mags (he/him, English names in
French too), who go through the same verified weekly recap (recap/113/weekly-<reset>.json) in their own running order and
their own words. What it shares with the English show: the recap's checks (produce.check_recap, valid_movers ...), the mix
(podcast.render: harbour, ship's bells, -16 LUFS), and the feed and publish code (podcast_feed.SHOWS["fr"],
podcast_publish --show fr).

Rules:
  * every figure comes from the recap, the snapshots behind the faction gap, the item's own tooltip or Blizzard's calendar
    dates; the spoken price is rounded the way people talk (dit), the notes carry it exact;
  * the talk between figures comes from the fixed lines below: no number, no cause, no advice, no prediction (the French
    gate, studio3d/show_fr.vet; test_podcast_fr.py checks every line);
  * item names are Blizzard's French client names; an item with no French name is left out rather than read in English.
    Dungeon, boss and raid names stay in English (Kevin, Dec 22);
  * Blizzard's posts are in English only: the show says what kind of post came out, on which day and where to read it,
    never a translation of its content.
  * voices: Grix's picked French voice and Mags's (media/assets/voices/fr/). Each line is heard back by a French speech
    recogniser and read again when words blur (Reader); what it heard is in heard.json.

Off until Kevin says yes: nothing is uploaded without the switch file GOLDCANDLE_PODCAST_FR_AUTOPOST (podcast_publish.py).

Usage: python podcast_fr.py --out podcast-fr-out [--key 2026-12-22] [--fixtures DIR] [--script-only]
The workflow does it in three steps, so three machines read at once and a failed mix never costs the reading (Dec 24: 62
lines took 90 minutes on one): --script-only, then --read 1/3 (2/3, 3/3) on the same --out, then --mix.
"""
from __future__ import annotations
import argparse, datetime as dt, json, os, pathlib, re, subprocess as sp, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(1, str(HERE.parent / "studio3d"))
import podcast as PC, produce as P, french as F  # noqa: E402
from podcast import line, pick, Used  # noqa: E402
import spoken_money as SM  # noqa: E402

SHOW = "Semaine en Or"
STEM = "goldcandle-semaine-en-or"
SPEED = 1.04          # Kevin, Dec 24: a bit quicker; these voices already read about 185 words a minute (podcast.SPEED for the pauses)
WHO = ("grix", "mags")
LIMIT = 5

# ---------------------------------------------------------------------------------------------- the talk, no numbers
SALUT = {"up": ["Salut tout le monde, ici Grix. Ça a brassé en masse cette semaine!",
                "Bonjour la gang, ici Grix. Toute une semaine sur le parquet!"],
         "down": ["Salut tout le monde, ici Grix. Ouf, ça a brassé cette semaine.",
                  "Bonjour la gang, ici Grix. Le marché a eu la vie dure."],
         "gold": ["Salut tout le monde, ici Grix. On est bien contents de vous retrouver.",
                  "Bonjour la gang, ici Grix. Installez-vous, on ouvre les registres."]}
BIENVENUE = ["Bienvenue à la Semaine en Or, on jase du marché de WoW Forever.",
             "Vous écoutez la Semaine en Or, le tour du marché de WoW Forever.",
             "C'est la Semaine en Or, on fait le tour de l'hôtel des ventes."]
A_MAGS = ["Et Mags est avec moi. Ça va, mon Mags?", "Mags est là aussi. Comment ça va, mon Mags?",
          "Je suis avec Mags, comme d'habitude. En forme, Mags?"]
MAGS_SALUT = ["Ça va bien, mon Grix. J'ai sorti mon calepin.", "En pleine forme! Mon calepin est plein.",
              "Pas pire, pas pire. Mon calepin déborde."]
MARCHE = ["On commence par le portrait d'ensemble.", "D'abord, le marché au grand complet.", "On ouvre le registre à la page du marché."]
MAGS_MARCHE = {"up": ["Bon, ça, c'est du beau vert.", "Ah ben, ça fait plaisir à voir."],
               "down": ["Ayoye. Ça pince.", "Ouch. C'est pas mal rouge, ça."],
               "gold": ["Tranquille, le marché. Ça repose.", "Rien pour écrire à sa mère, ça."]}
HAUSSES = ["Bon, qu'est-ce qui a monté, Mags?", "On passe au vert. Qui a grimpé, Mags?", "Allez, sors-nous ce qui a monté, Mags."]
REACTION_HAUSSE = ["Mets-en! Ça, c'est une belle montée.", "Eh ben! J'ai recompté pour être certain.", "Wow. Ça paraît sur le tableau, ça."]
BAISSES = ["Bon, l'autre côté de la médaille. Qu'est-ce qui a descendu?", "Et là, on tourne la page. Le rouge.",
           "On regarde ce qui a baissé, maintenant."]
REACTION_BAISSE = ["Ouin. Ça fait mal au coffre, ça.", "Méchante débarque!", "Aïe aïe aïe. Pauvre petit coffre."]
RECORDS = ["On sort le livre des records.", "Il y a des records à inscrire, aussi.", "Un petit tour du côté des records."]
OBJET = ["C'est l'heure de l'objet de la semaine. Mags?", "L'objet de la semaine, maintenant. À toi, Mags.",
         "Dis-nous donc l'objet de la semaine, Mags."]
ATELIER = ["Et à l'atelier, Mags, ça donne quoi?", "On fait un tour à l'atelier. Mags?", "Et ton établi, Mags, ça roule?"]
RAID = ["Et pour les soirs de raid?", "Et nos raideurs, eux autres?", "Et du côté des raids, ça ressemble à quoi?"]
EVENEMENT = ["Il y a une fête en ville, aussi.", "Un mot sur le calendrier du jeu.", "On regarde le calendrier, Mags?"]
NOUVELLES = ["Est-ce que Blizzard a écrit cette semaine?", "Et chez Blizzard, du nouveau?", "Du courrier de Blizzard, Mags?"]
ECART = ["Bon, on compare la Horde et l'Alliance.", "Horde contre Alliance : qui paie le moins cher?",
         "Horde et Alliance, on regarde ça côte à côte."]
MAGS_ECART = ["Même objet, pas le même prix. J'adore ça.", "Ah, ma partie préférée.", "Ça, ça m'étonne à chaque fois."]
FIN = ["Bon ben, c'est ce qui fait le tour.", "Voilà, le registre est fermé.", "C'est tout pour cette semaine, la gang."]
MAGS_FIN = ["Bonne semaine, tout le monde. Prenez soin de vos coffres.", "À la revoyure! Je range mon calepin.",
            "Bye tout le monde. Comptez bien vos pièces."]
CTA = "Pour voir les prix en direct, cherchez GoldCandle sur Google Play, c'est gratuit. À la semaine prochaine, les gobelins!"
BANKS = [*SALUT.values(), BIENVENUE, A_MAGS, MAGS_SALUT, MARCHE, *MAGS_MARCHE.values(), HAUSSES, REACTION_HAUSSE, BAISSES,
         REACTION_BAISSE, RECORDS, OBJET, ATELIER, RAID, EVENEMENT, NOUVELLES, ECART, MAGS_ECART, FIN, MAGS_FIN]


# ---------------------------------------------------------------------------------------------- figures, said
def dit(copper):
    """A price the way people say it (media/spoken_money.py's rule, in French): 10 gold and up to the gold, 2 to 10 gold to
    the half with 'presque' or 'un peu plus de', 1 to 2 gold exact to the silver, under 1 gold in silver."""
    c = round(copper)
    if c >= 100_000: return _or(int(c / 10000 + 0.5))
    if c >= 20_000:
        half = round(c / 5000) / 2; diff = c / 10000 - half
        words = _or(int(half)) + (" et demie" if half % 1 else "")
        return ("un peu plus de " if diff > 0.04 else "presque " if diff < -0.04 else "") + words
    s = round(c / 100)
    if s >= 100: return _or(1) + (f" et {s - 100} d'argent" if s > 100 else "") if s < 200 else _or(2)
    return f"{s} pièce{'s' if s > 1 else ''} d'argent" if s else f"{c} pièce{'s' if c > 1 else ''} de cuivre"


def exact(copper):
    """The same price to the silver: '14 pièces d'or et 35 d'argent' (under 1 gold: silver and copper)."""
    c = round(copper); g, r = divmod(c, 10_000)
    if not g: return f"{r // 100} pièces d'argent et {r % 100} de cuivre" if r >= 200 and r % 100 else dit(c)
    s = round(r / 100); g, s = (g + 1, 0) if s == 100 else (g, s)
    return _or(g) + (f" et {s} d'argent" if s else "")


def _valeur(copper):
    """What dit() stands for, in copper."""
    c = round(copper)
    return int(c / 10_000 + 0.5) * 10_000 if c >= 100_000 else round(c / 5000) * 5000 if c >= 20_000 else max(1, round(c / 100)) * 100 if c >= 100 else c


def dits(*prix):
    """Prices said side by side: rounded like dit(), but exactly when rounding would make two of them the same amount or
    change the step between them (spoken_money.muddled; Kevin, Dec 25)."""
    return [exact(a) if any(SM.muddled(a, b, _valeur(a), _valeur(b)) for b in prix) else dit(a) for a in prix]


def _or(n): return f"{F.group(n)} pièce{'s' if n > 1 else ''} d'or"


def de(price):
    """'de' before a spoken price or percentage, elided: 'd'un peu plus de ...', 'd'environ 4 pour cent'."""
    return "d'" + price if price.startswith(("un ", "environ")) else "de " + price


def passage(b, a):
    """'de 16 à 7 pièces d'or et demie': the coin said once when both prices are in gold."""
    x, y = dits(b, a)
    if x.endswith(" pièces d'or") and " d'argent" not in y and "pièces d'or" in y: x = x[:-len(" pièces d'or")]
    return f"{de(x)} à {y}"


def pct(c):
    """A spoken percentage, whole ('environ' when it was rounded from under 10): '81 pour cent', 'environ 4 pour cent'."""
    x = abs(c); n = max(1, round(x))
    return ("environ " if x < 10 and abs(x - n) >= 0.05 else "") + f"{n} pour cent"


def par_jour(sold):
    """'environ 210 par jour': sales are estimates, said to two figures from 100 up."""
    n = round(sold)
    if n >= 100: k = 10 ** (len(str(n)) - 2); n = int(n / k + 0.5) * k
    return f"environ {F.group(n)} par jour"


def nom(catalog, item):
    """Blizzard's French client name, or None when the catalog has none of its own (it would be read in English)."""
    row = catalog.get(str(item))
    if not (isinstance(row, list) and len(row) > 1 and isinstance(row[1], str) and row[1].strip()): return None
    fr = " ".join(row[1].replace("\u2019", "'").split())
    return None if fr == str(row[0]).strip() else fr


# The article a name takes in a sentence ("le saphir bleu", "la peau robuste traitée"), by its first word. A first word that
# isn't here (or is plural) keeps the bare name, as a product name: never a guessed gender.
MASC = set("""saphir rubis diamant cristal gangrecristal altérateur élixir kit sel lotus flacon air robot sac marteau bâton anneau
minerai lingot cuir tissu coffre parchemin philtre bandage grog vin lait ragoût poisson lait pain gâteau thé œuf œil cœur croc
sang venin fer cuivre bronze mithril thorium vrai-argent arcanite étain charbon bouclier heaume casque plastron manteau bijou
talisman collier médaillon gésier grimoire livre manuel sac-à-dos trophée tonneau baril bol bouillon sandwich fromage homard crabe saumon rouget fusil arc couteau poignard bois champignon chapeau feu souffle éclat prisme
globe orbe suinteux panier chat familier détonateur fragment jade péridot onyx topaze-soleil jasmin silverleaf
pavot sceau totem tambour ruban fil rouleau esprit os morceau poids contrepoids ressort tube noyau mécanisme condensateur
appareil pigeon écureuil dragonnet mouton brassard ceinturon pantalon gilet tabard habit filet gant""".split())
FEM = set("""peau terre potion essence barre étoffe commande carabine idole huile pierre poudre poussière plume perle fiole larme écaille
dent griffe racine fleur feuille herbe sauge gloire graine épine épée hache dague lance masse arme armure robe cape ceinture
couronne bague amulette émeraude aigue-marine citrine opale agate malachite viande cuisse soupe tarte eau bombe grenade dynamite
clé lunette cartouche flèche toile laine soie lin-mage mageweave barrette gemme améthyste topaze rune baguette lanterne
torche pioche canne bobine batterie botte chemise monture recette formule boîte bourse rose tige écorce mousse
menthe ronce baie feuillargent pacifique aveuglette sombrefeuille dragonnelle fleur-de-lune""".split())


def nomme(catalog, item):
    """The name with its article, ready for the middle of a sentence: 'le saphir bleu', 'l'élixir des clercs'."""
    n = nom(catalog, item)
    if not n: return None
    head = re.split(r"[ ']", n.lower())[0].replace("etoffe", "étoffe").replace("elixir", "élixir").replace("eclat", "éclat").replace("epée", "épée")
    if head not in MASC and head not in FEM: return n
    low = n[0].lower() + n[1:]
    low = head + low[len(head):] if len(head) == len(low.split(" ")[0]) else low
    return ("l'" if head[0] in "aeiouyéèêœhâ" and head != "hache" else "le " if head in MASC else "la ") + low


def phrase(t):
    """A capital at the start of every sentence (a name's article opens some of them)."""
    return re.sub(r"(^|(?<=[.!?] ))([a-zà-ÿœ])", lambda m: m.group(2).upper(), t)


MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
SECTEURS = {"herbs": "des herbes", "ores": "du minerai", "cloth": "du tissu", "leather": "du cuir",
            "enchanting": "des matériaux d'enchantement", "elemental": "des matériaux élémentaires",
            "consumables": "des consommables"}


def jour_mois(d): return f"{'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]}"


# ---------------------------------------------------------------------------------------------- the script
def monte(n, b, a, c, k, sales):
    """One riser, in the shape of its place in the list."""
    if c > 100: fait = "a plus que triplé de prix" if c > 200 else "a plus que doublé de prix"
    else: fait = f"a pris {pct(c)}"
    t = [f"{n} {fait}. On est passé {passage(b, a)}.",
         f"Ensuite, {n}, qui {fait}. C'est rendu à {dit(a)}.",
         f"{n}, de son côté, {fait}. Ça se vendait {dits(b, a)[0]}, et là, on parle de {dits(b, a)[1]}.",
         f"Il y a {n}, aussi, qui {fait}, pour finir à {dit(a)}.",
         f"Et on complète avec {n}, qui {fait}. C'est rendu à {dit(a)}."][k]
    return t + ventes(sales, k)


def ventes(sales, k):
    """The estimated sales a day, on the first and the middle item of a list only (every item said it: too much)."""
    return "" if not sales or k not in (0, 2) else f" Il s'en vend {par_jour(sales)}." if k == 0 else f" Et ça roule : {par_jour(sales)}."


def descend(n, b, a, c, k, sales):
    t = [f"{n} a mangé la plus grosse claque : {pct(c)} de moins. Ça se vendait {dits(b, a)[0]}, et là, c'est tombé à {dits(b, a)[1]}.",
         f"Juste derrière, {n}, avec {pct(c)} de moins. C'est rendu à {dit(a)}.",
         f"{n} a fondu {de(pct(c))}. On est passé {passage(b, a)}.",
         f"{n}, même histoire : {pct(c)} de moins, à {dit(a)}.",
         f"Et {n} ferme la marche, avec {pct(c)} de moins. Le prix est descendu {passage(b, a)}."][k]
    return t + ventes(sales, k)


def build(r, catalog, key, now, manual=False, news=None, gap=None, tips=None, event=None):
    """The French episode: segments of lines, like podcast.build, or None when the week has no verified market or movers."""
    P.check_recap(r, "weekly", key, now, manual)
    market = P.index_row(r, "gl100")
    good = lambda rows, way: [x for x in P.valid_movers(rows, catalog, way) if nom(catalog, x[0])][:LIMIT]
    up, down = good(r.get("risers"), 1), good(r.get("fallers"), -1)
    if not market or not (up or down): return None
    N = lambda i: nomme(catalog, i)
    sales = r.get("salesKnown") is not False
    used = Used(); segs = []; said = set()
    pk = lambda slot, lst: pick(key, "fr-" + slot, lst, used)
    g = lambda t, fact=False: line("grix", phrase(t), fact)
    m = lambda t, fact=False: line("mags", phrase(t), fact)
    mood = lambda c: "up" if c >= 1 else "down" if c <= -1 else "gold"
    sold = lambda x: x[4] if sales and P.number(x[4]) and x[4] >= 10 else None
    seg = lambda name, titre, sting, lines, **kw: segs.append(dict(name=name, titre=titre, sting=sting, lines=lines, **kw))

    # 1. The week's biggest move we can name, then hello.
    top = max(up[:1] + down[:1], key=lambda x: abs(x[3])); c = top[3]
    change = ("plus que triplé" if c > 200 else "plus que doublé") if c > 100 else ""
    lead = (f"{N(top[0])} a {change} de prix cette semaine, pour finir à {dit(top[2])}!" if change else
            f"{pct(c).capitalize()} de {'plus' if c > 0 else 'moins'} en une semaine! {N(top[0])} finit à {dit(top[2])}.")
    seg("cold open", "Ouverture", None, [g(lead, True)])
    seg("hello", "Bonjour", "opening", [g(pk("salut", SALUT[mood(market[3])])), g(pk("bienvenue", BIENVENUE)),
                                        g(pk("a-mags", A_MAGS)), m(pk("mags-salut", MAGS_SALUT))])

    # 2. The market: the index, the two sectors that moved most, gold traded.
    c = market[3]
    way = "n'a presque pas bougé" if abs(c) < 0.5 else f"a {'monté' if c > 0 else 'baissé'} {de(pct(c))}"
    lines = [g(pk("marche", MARCHE)),
             g(f"L'indice GoldCandle 100, c'est les 100 objets les plus échangés. Cette semaine, il {way}.", True),
             m(pk("mags-marche", MAGS_MARCHE[mood(c)]))]
    sect = sorted([x for x in r.get("indexes") or [] if isinstance(x, list) and len(x) >= 4 and x[0] in SECTEURS and P.number(x[3])
                   and abs(x[3]) >= 5], key=lambda x: -abs(x[3]))[:2]
    if sect:
        pm = lambda x: "plus" if x > 0 else "moins"
        t = f"C'est du côté {SECTEURS[sect[0][0]]} que ça a le plus bougé, avec {pct(sect[0][3])} de {pm(sect[0][3])}."
        if len(sect) > 1: t += f" Du côté {SECTEURS[sect[1][0]]}, c'est {pct(sect[1][3])} de {pm(sect[1][3])}."
        lines.append(m(t, True))
    vol = r.get("volume") or {}
    if sales and P.positive(vol.get("perDay")):
        t = f"En tout, il s'est échangé {F.speech_amount(vol['perDay'] / 10000)} {'de ' if vol['perDay'] >= 1e10 else ''}pièces d'or par jour"
        v = vol.get("change")
        t += "." if not P.number(v) else ", à peu près comme la semaine passée." if abs(v) < 1 else \
            f". C'est {pct(v)} de {'plus' if v > 0 else 'moins'} que la semaine passée."
        lines.append(g(t, True))
    seg("market", "Le marché", "turn", lines)

    # 3. Risers (Mags reads, Grix reacts), then fallers (Grix reads, Mags reacts).
    for name, titre, rows, to, tell, react, a, b in (("risers", "Les hausses", up, HAUSSES, monte, REACTION_HAUSSE, g, m),
                                                     ("fallers", "Les baisses", down, BAISSES, descend, REACTION_BAISSE, m, g)):
        if not rows: continue
        lines = [a(pk(name, to))]
        for k, x in enumerate(rows):
            shape = k if k < len(rows) - 1 or len(rows) == 1 else 4
            t = tell(N(x[0]), x[1], x[2], x[3], shape, sold(x))
            if name == "fallers" and k == 0 and x[0] != (r["fallers"][0] or [None])[0]:   # an unnamed item fell more
                t = tell(N(x[0]), x[1], x[2], x[3], 2, sold(x))
            lines.append(b(t, True)); said.add(x[0])
            if k == 0: lines.append(a(pk("react-" + name, react)))
        seg(name, titre, "coins", lines)

    # 4. Record highs: the new names first, the ones already told in a few words.
    highs = [x for x in r.get("highs") or [] if isinstance(x, list) and len(x) >= 6 and N(x[0]) and P.positive(x[1])
             and P.positive(x[3]) and x[1] > x[3]][:LIMIT]
    if highs:
        lines = [g(pk("records", RECORDS))]
        fresh = [x for x in highs if x[0] not in said][:3]; again = [x for x in highs if x[0] in said][:2]
        shapes = [lambda x: f"{N(x[0])} a fermé une journée à {dits(x[1], x[3])[0]}. Le vieux record était à {dits(x[1], x[3])[1]}.",
                  lambda x: f"{N(x[0])} aussi a battu le sien, à {dit(x[1])}.",
                  lambda x: f"Même chose pour {N(x[0])}, à {dit(x[1])}."]
        lines += [g(shapes[k](x), True) for k, x in enumerate(fresh)]
        if len(again) == 2:
            lines.append(m(f"{N(again[0][0])} et {N(again[1][0])}, on en a parlé tantôt, ont fait leur record eux autres aussi, à {dits(again[0][1], again[1][1])[0]} et à {dits(again[0][1], again[1][1])[1]}.", True))
        elif again:
            lines.append(m(f"Et {N(again[0][0])}, on en a parlé tantôt, a fait son record à {dit(again[0][1])}.", True))
        seg("record highs", "Les records", "coins", lines)

    # 5. The item of the week, with its own French tooltip.
    iw = objet(up + down, catalog, tips, sales, pk, r)
    if iw: segs.append(iw)

    # 6. The workbench: flips and crafts; then raid night.
    lines = []; flips = r.get("flips") or {}
    if P.positive(flips.get("found")) and P.number(flips.get("reached")) and flips["reached"] <= flips["found"]:
        lines.append(m(f"GoldCandle a repéré {flips['found']} reventes cette semaine, et {flips['reached']} ont atteint leur cible.", True))
        f = P.best_flip(flips, catalog)
        if f and N(f[0]): lines.append(m(f"La plus payante : {N(f[0])}, avec {dit(f[4])} de profit chaque fois.", True))
    crafts = [x for x in crafts_of(r, catalog) if N(x[0])][:2]
    for k, x in enumerate(crafts):
        lines.append(m(f"Côté artisanat, {N(x[0])} laissait {dit(x[4])} de profit à la fin de la semaine, une fois la commission de l'hôtel des ventes enlevée." if k == 0
                       else f"On peut ajouter {N(x[0])}, avec {dit(x[4])} de profit.", True))
    if lines: seg("workbench", "L'atelier", "turn", [g(pk("atelier", ATELIER))] + lines)
    raid = r.get("raid") or {}
    if sales and P.number(raid.get("change")):
        v = raid["change"]
        lines = [g(pk("raid", RAID)), m("Les ventes de consommables de raid " + ("sont restées stables." if abs(v) < 1 else
                 f"ont {'monté' if v > 0 else 'baissé'} {de(pct(v))} par rapport à la semaine passée."), True)]
        rows = [x for x in raid.get("rows") or [] if isinstance(x, list) and len(x) >= 4 and N(x[0]) and x[0] not in said
                and P.positive(x[2]) and P.number(x[3]) and abs(x[3]) >= 5][:3]
        for k, x in enumerate(rows):
            lines.append((g if k == 1 else m)([f"{N(x[0])} : {pct(x[3])} de {'plus' if x[3] > 0 else 'moins'}, à {dit(x[2])}.",
                            f"{N(x[0])}, c'est {pct(x[3])} de {'plus' if x[3] > 0 else 'moins'}. Ça se vend {dit(x[2])}.",
                            f"Et {N(x[0])} se tient à {dit(x[2])}, soit {pct(x[3])} de {'plus' if x[3] > 0 else 'moins'}."][k], True))
            said.add(x[0])
        seg("raid", "Les soirs de raid", "turn", lines)

    # 7. Blizzard's post of the week, the in-game calendar, the two factions.
    if news: seg("newsroom", "Du courrier de Blizzard", "turn", [g(pk("nouvelles", NOUVELLES))] + [m(t, True) for t in news])
    if event:
        try: ev = event(pk)
        except Exception as e: print("no event segment:", type(e).__name__, e); ev = None  # noqa: BLE001 - never no episode
        if ev: segs.append(ev)
    if gap:
        lines = [g(pk("ecart", ECART)), m(pk("mags-ecart", MAGS_ECART))]
        lines += [(g if k % 2 == 0 else m)(t, True) for k, t in enumerate(gap)]
        seg("faction gap", "Horde et Alliance", "coins", lines)

    seg("sign-off", "Au revoir", "closing", [g(pk("fin", FIN)), m(pk("mags-fin", MAGS_FIN)), g(CTA)])
    return segs


def crafts_of(r, catalog):
    return sorted([x for x in (r.get("crafts") or {}).get("rows") or [] if isinstance(x, list) and len(x) >= 6
                   and P.positive(x[4]) and P.number(x[5]) and x[5] > 0], key=lambda x: -x[4])


# ---------------------------------------------------------------------------------------------- item of the week
SORTE = {"Potion": "une potion", "Elixir": "un élixir", "Flask": "un flacon", "Food & Drink": "de la nourriture", "Herb": "une herbe",
         "Metal & Stone": "du métal ou de la pierre", "Cloth": "du tissu", "Leather": "du cuir", "Elemental": "un matériau élémentaire",
         "Enchanting": "un matériau d'enchantement", "Bandage": "un bandage", "Explosives": "un explosif", "Devices": "un appareil",
         "Parts": "une pièce d'ingénieur", "Meat": "de la viande", "Scroll": "un parchemin", "Item enhancement": "une amélioration d'objet"}
MOTS = 34
PAS_DIT = re.compile(r"\b(butin\w*|trouv\w+|obten\w+|vend\w*|achet\w*|zones?|laissé\w*)\b", re.I)
ANGLAIS = re.compile(r"\b(the|your|you|and|of|with|for|increases?|restores?|damage|chance to)\b", re.I)
DELAI = re.compile(r"\s*\([^)]*(?:recharge|cooldown)[^)]*\)\s*$", re.I)
ABBR = [(r"\bsec\b\.?", "secondes"), (r"\bmin\b\.?", "minutes"), (r"\bh\b", "heures"), (r"\bhrs?\b\.?", "heures"), (r"\bPV\b", "points de vie"),
        (r"\bpts?\b\.?", "points")]


def clair(t):
    """A tooltip sentence as it is said: units in words, nothing else changed."""
    for a, b in ABBR: t = re.sub(r"(?<=\d)\s*" + a, " " + b, t)
    t = re.sub(r"\b1 (seconde|minute|heure|point)s\b", r"1 \1", t)
    return " ".join(t.split())


def permis(t, name):
    """True when a French tooltip sentence may air: French, no later-expansion name (show_fr's and show_lines' refusals),
    nothing about where it drops or who sells it."""
    import show_fr as SF
    bans = [p for p in SF._BAN if any(p.search(w) for w in ("kézan", "thrall", "shattrath"))] + PC._bans()
    rest = t.replace(name, "")
    return not (ANGLAIS.search(rest) or PAS_DIT.search(rest) or any(p.search(rest) for p in bans))


def infobulle(tip, name):
    """Mags's sentences from the item's own French tooltip: what it does, its level, its flavour text."""
    if not tip or not tip.get("fr") or tip.get("fr") == tip.get("en"): return []
    rows = [" ".join(l[0].split()) for l in tip["fr"] if isinstance(l, list) and l and isinstance(l[0], str)]; out = []
    for t in rows:
        x = re.match(r"(Utilis\w+|[EÉ]quip\w+|Chances? quand vous touchez)\s*:\s*(.+)$", t)
        if not x: continue
        body = clair(DELAI.sub("", x.group(2)).strip())
        if len(body.split()) > MOTS: body = re.split(r"(?<=[a-zà-ÿ0-9])\.\s", body + " ", maxsplit=1)[0]
        if len(body.split()) <= MOTS:
            lead = "Son infobulle dit" + ("" if x.group(1).startswith("Util") else ", quand on l'équipe" if x.group(1)[1:5] == "quip" else ", quand vous touchez")
            out.append(f"{lead} : {body.rstrip('.')}.")
        break
    for t in rows:
        x = re.fullmatch(r"Niveau (\d+) requis|Requiert (?:le )?niveau (\d+)", t)
        if x: out.append(f"Il faut être niveau {x.group(1) or x.group(2)} pour s'en servir."); break
    for t in rows:
        if len(t) > 4 and t[0] in "\"«" and t[-1] in "\"»" and len(t.split()) <= MOTS:
            out.append(f"Et le petit mot en bas : {clair(t[1:-1].strip().rstrip('.'))}."); break
    return [t for t in out if permis(t, name)]


def objet(movers, catalog, tips, sales, pk, r):
    if not PC.item_week_on() or not tips or not movers: return None
    from item_info import KIND
    for rank, x in enumerate(sorted(movers, key=lambda x: (-(x[4] or 0), x[0])) if sales else movers):
        n = nomme(catalog, x[0]); row = catalog.get(str(x[0]))
        try: facts = infobulle(tips(x[0]), nom(catalog, x[0]))
        except Exception as e: print("no tooltip for", n, type(e).__name__, e); continue  # noqa: BLE001
        if not facts: continue
        kind = SORTE.get(KIND.get((row[3], row[4]))) if len(row) >= 5 else None
        if kind and kind.split()[-1] in n.lower(): kind = None      # "l'élixir de la chouette, un élixir" says it twice
        t = f"Cette semaine, c'est {n}" + (f", {kind}." if kind else ".")
        if sales: t += f" Il s'en vend {par_jour(x[4])}" + (", plus que tout ce qu'on a nommé jusqu'ici." if rank == 0 and x[4] >= max(
            [y[4] for y in movers]) else ".")
        return dict(name="item of the week", titre="L'objet de la semaine", sting="turn", item=x[0],
                    lines=[line("grix", pk("objet", OBJET)), line("mags", t, True)] + [line("mags", f, True) for f in facts])
    return None


# ---------------------------------------------------------------------------------------------- Blizzard, events, factions
CLASSES = {"warrior": "guerriers", "paladin": "paladins", "hunter": "chasseurs", "rogue": "voleurs", "priest": "prêtres", "shaman": "chamans",
           "mage": "mages", "warlock": "démonistes", "druid": "druides"}
GENRE = {"HOTFIXES": "des correctifs", "PATCH NOTES": "des notes de mise à jour", "CLASS TUNING": "des ajustements de classes",
         "SERVER NEWS": "des nouvelles des serveurs", "BLUE POST": "un message à la communauté"}


def nouvelles(r, tracker, post_loader, catalog, prices):
    """What Blizzard's staff posted this week, day by day: the kind of post, the class it names, how many changes it lists.
    The posts are in English, so their content is never translated here."""
    import news
    end = dt.datetime.fromtimestamp(r["end"], P.UTC); rows = []
    for back in range(6, -1, -1):
        day = (end - dt.timedelta(days=back)).date()
        at = min(end, dt.datetime.combine(day, dt.time(23, 59), P.UTC))
        ep = news.blizzard_episode(tracker, post_loader, catalog, prices, day.isoformat(), at, P.base_episode, P.gold, P.speech_gold, P.shape)
        if ep and ep.get("scenes"): rows.append((day, ep["scenes"][0]))
    return dire_nouvelles(rows)


def dire_nouvelles(rows):
    out = []; last = None
    for k, (day, s) in enumerate(rows[-3:]):
        what = GENRE.get(s.get("label"), GENRE["BLUE POST"])
        cls = [v for w, v in CLASSES.items() if re.search(rf"\b{w}s?\b", str(s.get("title")), re.I)]
        if s.get("label") == "CLASS TUNING" and len(cls) == 1: what = f"des ajustements pour les {cls[0]}"
        n = int(s["metric"]) if str(s.get("metric", "")).isdigit() else 0
        j = JOURS[day.weekday()]
        same = what == last; last = what
        t = (f"{j.capitalize()}, Blizzard a publié {what}" if k == 0 else f"{j.capitalize()}, " +
             (("un autre message" if s.get("label") not in GENRE or s["label"] == "BLUE POST" else "encore " + what) if same else "c'était " + what))
        out.append(t + (f", avec {n} changements dans la liste." if n >= 2 else "."))
    if out: out[-1] += " Les textes complets sont sur les forums de Blizzard, en anglais."
    return out


# Blizzard's highlights (src/data/events.json) in French, by their exact English text: a highlight that changes there, or
# isn't here, is left out rather than guessed.
FAITS = {"Holiday quests start in Orgrimmar and Ironforge.": "Les quêtes de la fête commencent à Orgrimmar et à Forgefer.",
         "Greatfather Winter is in the Valley of Strength in Orgrimmar, and in the Commons in Ironforge.":
             "Le Grandpère Hiver vous attend à Orgrimmar, dans la vallée de la Force, et à Forgefer, dans la salle commune.",
         "Ice Cold Milk comes from any innkeeper.": "Pour le lait glacé, n'importe quel aubergiste fait l'affaire.",
         "On December twenty-fifth, Greatfather Winter leaves presents under the tree.":
             "Le 25 décembre, le Grandpère Hiver laisse des cadeaux sous l'arbre."}


def evenement(get, catalog, key, now):
    """The in-game event segment (media/game_events.py's checked calendar and prices), told in French, or None."""
    import game_events as GE
    if not GE.on(): return None
    start = dt.date.fromisoformat(key); today = max(start, now.astimezone(P.ET).date()); shards = {}
    def history(item):
        at = int(item) % 64
        if at not in shards: shards[at] = get(f"h64/{P.HOUSE}/{at}.json")
        return (shards[at].get("items") or {}).get(str(item), {}).get("h", [])
    def make(pk):
        for ev in GE.calendar():
            m = GE.week_moment(ev, start); later = None if m else GE.soon(ev, start)
            name = (ev.get("name") or {}).get("fr")
            if not name or not (m or later): continue
            a, b = m[1:] if m else later
            if b < today: continue
            la = f"La {name}" if name.startswith(("Fête", "Foire", "Semaine")) else name
            t = (f"{la} est en cours dans WoW Forever. D'après les dates de Blizzard, ça finit le {jour_mois(b)}." if a <= today else
                 f"{la} commence le {jour_mois(a)} et finit le {jour_mois(b)}, d'après les dates de Blizzard.")
            lines = [line("grix", pk("evenement", EVENEMENT)), line("mags", t, True)]
            facts = [FAITS[h["text"]] for kinds in (("do",), ("date",)) for h in GE.highlights(ev, today, kinds) if h["text"] in FAITS]
            if facts: lines.append(line("mags", " ".join(facts[:1] + facts[-1:] if len(facts) > 1 else facts), True))
            try: mv = GE.movers(get(f"latest/{P.HOUSE}.json"), history, catalog, GE.basket(ev), now, nom, 7 * 24)
            except Exception as e: print("no event basket moves:", type(e).__name__, e); mv = []  # noqa: BLE001
            mv = [x for x in mv if nomme(catalog, x[1])]
            for k, x in enumerate([x for x in mv if x[4] > 0][:1] + [x for x in mv if x[4] < 0][:1]):
                move = "le prix a plus que doublé" if x[4] > 1 else f"{pct(x[4] * 100)} de {'plus' if x[4] > 0 else 'moins'}"
                lines.append(line("grix", f"{'Dans les objets de la fête' if k == 0 else 'Et de l’autre bord'}, {nomme(catalog, x[1])} : {move} en 7 jours. C'est rendu à {dit(x[3])}.".replace("’", "'"), True))
            return dict(name="event calendar", titre="Au calendrier", sting="turn", event=ev["id"], lines=lines,
                        source=next(s for x, y, s in GE.spans(ev) if x == a and y == b))
        return None
    return make


COTE = {"alliance": "côté Alliance", "horde": "côté Horde"}


def ecart(ep, catalog):
    """The faction gap from faction_gap.episode's verified scenes, in French."""
    out = []; black = 0
    for s in (ep or {}).get("scenes") or []:
        n = nomme(catalog, s.get("icon_item")) if s.get("icon_item") else None
        lab = str(s.get("label", ""))
        if lab.startswith("CHEAPER ON") and n:
            side = lab.split()[-1].lower(); far = "horde" if side == "alliance" else "alliance"
            less = round((1 - s["before"] / s["after"]) * 100)
            out.append(f"{n} : {dits(s['before'], s['after'])[0]} {COTE[side]}, {dits(s['before'], s['after'])[1]} {COTE[far]}. C'est {less} pour cent de moins {COTE[side]}.")
        elif lab == "THROUGH BLACKWATER" and n:
            side = str(s["before_key"]).split()[0].lower(); left = round((s["after"] - s["before"]) / 100) * 100; black += 1
            if left <= 0: continue
            out.append((f"Chez les Flots noirs, l'hôtel des ventes neutre, {n}, au prix de {dit(s['before'])} {COTE[side]}, laisse {dit(left)} de profit une fois la commission enlevée. Si ça se vend, bien sûr."
                        if black == 1 else f"{n}, même calcul : {dit(left)} de profit."))
        elif lab == "WHO'S CHEAPER":
            na, nh = int(s["before"]), int(s["after"])   # counts, not prices
            out.append(f"Au total, sur {na + nh} objets qui se vendent bien des deux bords, {na} coûtent moins cher côté Alliance, et {nh} côté Horde.")
    return [phrase(t) for t in out]


# ---------------------------------------------------------------------------------------------- numbers in words, for the voice
UNITS = "zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize dix-sept dix-huit dix-neuf".split()
TENS = {2: "vingt", 3: "trente", 4: "quarante", 5: "cinquante", 6: "soixante", 8: "quatre-vingt"}


def en_mots(n, fem=False):
    """A whole number in French words (0 to 999 999 999), 'une' for a feminine noun."""
    n = int(n)
    if n < 0: raise ValueError(n)
    if n < 20: return "une" if n == 1 and fem else UNITS[n]
    if n < 100:
        t, u = divmod(n, 10)
        if t in (7, 9): t -= 1; u += 10
        base = TENS[t]
        if u == 0: return base + ("s" if t == 8 else "")
        if u in (1, 11) and t != 8: return f"{base} et {en_mots(u, fem)}"
        return f"{base}-{en_mots(u, fem)}"
    if n < 1000:
        h, u = divmod(n, 100); head = "cent" if h == 1 else UNITS[h] + " cent" + ("s" if not u else "")
        return head + (" " + en_mots(u, fem) if u else "")
    if n < 1_000_000:
        k, u = divmod(n, 1000); head = "mille" if k == 1 else re.sub(r"(cent|vingt)s$", r"\1", en_mots(k)) + " mille"
        return head + (" " + en_mots(u, fem) if u else "")
    k, u = divmod(n, 1_000_000)
    return f"{en_mots(k)} million{'s' if k > 1 else ''}" + (" " + en_mots(u, fem) if u else "")


FEMININ = r"(?=\s+(?:pièces?|reventes?|minutes?|heures?|secondes?))"
ROMAINS = dict(II=2, III=3, IV=4, VI=6, VII=7, VIII=8, IX=9, XI=11, XII=12, XIII=13, XIV=14, XV=15, XVI=16, XVII=17, XVIII=18)
DIRE = [(r"\bMod\.\s*", "modèle "), (r"\bhausses\b", "ôsses")]   # "hausse" alone: voices.SAY_FR


def pour_la_voix(text):
    """The words the voice is given: numbers in words (so none is read in English), a few names spelled as they sound.
    The script, the notes and captions keep the real text."""
    t = text.replace("\u00a0", " ").replace("\u202f", " ")
    for a, b in DIRE: t = re.sub(a, b, t)
    t = re.sub(r"\b1er\b", "premier", t)
    t = re.sub(r"\b(" + "|".join(sorted(ROMAINS, key=len, reverse=True)) + r")\b", lambda m: str(ROMAINS[m.group(1)]), t)
    t = re.sub(r"(?<=\d) (?=\d{3}\b)", "", t)
    t = re.sub(r"(\d+),(\d+)", lambda m: f"{m.group(1)} virgule {m.group(2)}", t)
    t = t.replace("%", " pour cent")
    t = re.sub(r"(\d+)([A-Z])\b", r"\1 \2", t)
    t = re.sub(r"\d+" + FEMININ, lambda m: en_mots(m.group(0), True), t)
    t = re.sub(r"\d+", lambda m: en_mots(m.group(0)), t)
    return " ".join(t.split())


def mots(t):
    """Words to compare what was said with what was heard: numbers in words, accents and case folded."""
    from voice_options_fr import words
    t = re.sub(r"(?<=\d)[.\u202f ](?=\d{3}\b)", "", str(t).replace("\u00a0", " "))
    return words(pour_la_voix(t).replace("-", " "))


def erreur(said, heard):
    """Share of the line's words the recogniser got wrong (0 = every word clear)."""
    a, b = mots(said), mots(heard); d = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(b) + 1): prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (a[i - 1] != b[j - 1]))
    return d[len(b)] / max(1, len(a))


# ---------------------------------------------------------------------------------------------- voices
class Reader:
    """Speaks a line in its host's Québécois voice, hears it back with a French recogniser (faster-whisper, when installed)
    and reads it again, up to TAKES times, while more than GOOD of its words are heard wrong; the clearest take is kept.
    No picked French voice, or no engine: the run stops. The French show never falls back to another accent."""
    TAKES = int(os.environ.get("GOLDCANDLE_FR_TAKES", "3")); GOOD = 0.12

    def __init__(self, listen=True):
        self.log = []; self.asr = None
        if not listen: return
        try:
            from faster_whisper import WhisperModel
            m = WhisperModel(os.environ.get("ASR_MODEL", "small"), device="cpu", compute_type="int8")
            self.asr = lambda w: " ".join(x.text for x in m.transcribe(str(w), language="fr")[0]).strip()
        except Exception as e: print("no speech check:", type(e).__name__, e)  # noqa: BLE001

    def __call__(self, text, wav, who, engine=None, refs=None):
        import voices
        if not voices.french_ref(who) or not voices.qwen_available(who, "fr"):
            raise RuntimeError(f"no Québécois voice for {who} (media/assets/voices/fr/{who}.mp3 and the Qwen engine)")
        best = None; words = pour_la_voix(text)
        for k in range(self.TAKES):
            dry = wav.with_suffix(f".take{k}.wav")
            try: voices.qwen_say(words, dry, who, lang="fr", take=k)
            except RuntimeError as e:
                print(f"take {k + 1} refused: {e}"); dry.unlink(missing_ok=True); continue
            heard = self.asr(dry) if self.asr else ""; e = erreur(text, heard) if self.asr else 0.0
            if best is None or e < best[0]:
                if best: best[1].unlink(missing_ok=True)
                best = (e, dry, heard, k + 1)
            else: dry.unlink(missing_ok=True)
            if e <= self.GOOD: break
        if best is None: raise RuntimeError(f"no usable take for {who}: {text}")
        voices.apply_effects(best[1], wav, who, plain=True); best[1].unlink(missing_ok=True)
        self.log.append(dict(who=who, text=text, heard=best[2], error=round(best[0], 3), take=best[3], tries=k + 1))
        print(f"{best[0]:4.0%} {who}: {text}" + (f"\n      heard: {best[2]}" if best[0] > self.GOOD else ""), flush=True)

    def report(self):
        n = [len(mots(x["text"])) for x in self.log]
        return dict(checked=bool(self.asr), lines=len(self.log), word_error=round(sum(x["error"] * w for x, w in zip(self.log, n)) / max(1, sum(n)), 3),
                    unclear=[x for x in self.log if x["error"] > 0.25], all=self.log)


# ---------------------------------------------------------------------------------------------- text files
def text_of(segs):
    return "\n\n".join(f"[{s['titre']}]\n" + "\n".join(f"{l['who'].upper()} : {l['text']}" for l in s["lines"]) for s in segs)


def notes(segs, r, catalog, key):
    """The episode notes in French, with the week's exact figures (the hosts round them) and the AI voices disclosure."""
    end = dt.datetime.fromtimestamp(r["end"], P.UTC); N = lambda i: nom(catalog, i); said = " ".join(l["text"] for s in segs for l in s["lines"]).lower()
    told = lambda i: bool(N(i)) and (nomme(catalog, i) or "").lower() in said
    rows = []
    x = P.index_row(r, "gl100"); rows.append(f"Indice GoldCandle 100 : {F.pct(x[3])}")
    for lst in ("risers", "fallers"):
        rows += [f"{N(x[0])} : {F.pct(x[3])}, de {F.gold(x[1])} à {F.gold(x[2])}" for x in r.get(lst) or [] if told(x[0])][:LIMIT]
    rows += [f"{N(x[0])} : record à {F.gold(x[1])}, ancien record {F.gold(x[3])}" for x in r.get("highs") or [] if told(x[0])]
    rows += [f"{N(x[0])} : {F.pct(x[3])}, à {F.gold(x[2])}" for x in (r.get("raid") or {}).get("rows") or [] if told(x[0]) and P.number(x[3])
             and x[0] not in {y[0] for k in ("risers", "fallers") for y in r.get(k) or []}]
    return "\n".join([f"La semaine du {jour_mois(end)} {end.year} à l'hôtel des ventes de World of Warcraft Forever (US, JcJ, Horde), avec Grix et Mags.", "",
                      "Les chiffres exacts de la semaine :", *[f"- {t}" for t in rows], "",
                      f"Données : récap hebdomadaire de GoldCandle, d'une réinitialisation à l'autre, jusqu'au {end:%Y-%m-%d %H:%M} UTC. Source : {P.BASE}recap/{P.HOUSE}/weekly-{key}.json",
                      *[f"Au calendrier : dates et détails tirés du message de Blizzard, {s['source']}" for s in segs if s.get("event")],
                      "Les prix sont des estimations en or du jeu, pas des conseils. Grix et Mags sont des animateurs IA avec des voix IA.",
                      "Projet de fans indépendant. GoldCandle sur Google Play : " + P.PLAY])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=pathlib.Path, default=pathlib.Path("podcast-fr-out")); ap.add_argument("--key"); ap.add_argument("--now")
    ap.add_argument("--fixtures", type=pathlib.Path); ap.add_argument("--script-only", action="store_true")
    ap.add_argument("--read", metavar="K/N", help="read this share of script.json's lines"); ap.add_argument("--mix", action="store_true")
    a = ap.parse_args()
    if a.read: k, n = map(int, a.read.split("/")); return read(a.out, k, n)
    if a.mix: return mix(a.out)
    now = dt.datetime.fromisoformat(a.now).astimezone(P.UTC) if a.now else dt.datetime.now(P.UTC)
    key = a.key or P.key_for("weekly", now)
    get = (lambda f: json.loads((a.fixtures / f).read_text())) if a.fixtures else P.fetch
    r = get(f"recap/{P.HOUSE}/weekly-{key}.json"); catalog = get("items.json"); news = gap = None
    try:
        import news as NW
        prices = get(f"latest/{P.HOUSE}.json").get("items", {})
        news = nouvelles(r, NW.fetch(NW.TRACKER), lambda pid: NW.load_post(pid, NW.fetch), catalog, prices)
    except Exception as e: print("No Blizzard segment:", type(e).__name__, e)  # noqa: BLE001
    try: gap = ecart(PC.gap_episode(get, catalog, now), catalog)
    except Exception as e: print("No faction gap segment:", type(e).__name__, e)  # noqa: BLE001
    shards = {}
    def tips(item):
        at = int(item) % 64
        if at not in shards:
            try: shards[at] = get(f"tip/{at}.json")
            except (OSError, ValueError) as e: print("No tooltips in shard", at, type(e).__name__, e); shards[at] = {}
        return (shards[at].get("items") or {}).get(str(item))
    segs = build(r, catalog, key, now, True, news=news, gap=gap, tips=tips, event=evenement(get, catalog, key, now))
    if not segs: print("No verified market this week; no episode"); return
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "script.txt").write_text(text_of(segs), encoding="utf-8")
    (a.out / "script.json").write_text(json.dumps(segs, indent=1, ensure_ascii=False), encoding="utf-8")
    (a.out / "notes.txt").write_text(notes(segs, r, catalog, key), encoding="utf-8")
    (a.out / "key.txt").write_text(key)
    print(text_of(segs))
    if a.script_only: return
    read(a.out, 1, 1); mix(a.out)


def clip(si, li, who): return f"{si:02d}-{li:02d}-{who}.wav"    # the name podcast.render reads a line from


def read(out, k, n):
    """Share k of n of the script's lines, spoken and checked, into OUT/lines, with OUT/heard-<k>.json."""
    segs = json.loads((out / "script.json").read_text(encoding="utf-8")); (out / "lines").mkdir(exist_ok=True); say = Reader()
    every = [(si, li, l) for si, s in enumerate(segs) for li, l in enumerate(s["lines"])]
    for si, li, l in every[k - 1::n]: say(l["text"], out / "lines" / clip(si, li, l["who"]), l["who"])
    (out / f"heard-{k}.json").write_text(json.dumps(say.report(), indent=1, ensure_ascii=False), encoding="utf-8")


def mix(out):
    """The episode from the lines already read; a missing line stops it."""
    segs = json.loads((out / "script.json").read_text(encoding="utf-8")); key = (out / "key.txt").read_text().strip()
    def missing(text, wav, *a): raise RuntimeError(f"not read: {wav.name} {text}")
    with_lines = {"GOLDCANDLE_PODCAST_REUSE": "1"}; old = os.environ.get("GOLDCANDLE_PODCAST_REUSE"); os.environ.update(with_lines)
    try: mp3 = PC.render(segs, out, key, "picked", say=missing, stem=STEM, show=SHOW, speed=SPEED)
    finally: os.environ.pop("GOLDCANDLE_PODCAST_REUSE") if old is None else None
    say = Reader(listen=False); say.asr = True
    order = {l["text"]: i for i, l in enumerate(l for s in segs for l in s["lines"])}
    for f in sorted(out.glob("heard-*.json")):
        d = json.loads(f.read_text(encoding="utf-8")); say.log += d["all"]; say.asr = say.asr and d["checked"]
    say.log.sort(key=lambda x: order.get(x["text"], 0)); heard = say.report()
    (out / "heard.json").write_text(json.dumps(heard, indent=1, ensure_ascii=False), encoding="utf-8")
    secs = float(sp.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)]))
    meta = dict(show=SHOW, lang="fr", key=key, file=mp3.name, seconds=round(secs, 1), bytes=mp3.stat().st_size, voice="picked",
                words=sum(len(l["text"].split()) for s in segs for l in s["lines"]), word_error=heard["word_error"], posted=False)
    (out / "episode.json").write_text(json.dumps(meta, indent=1)); print(meta)


if __name__ == "__main__":
    main()
