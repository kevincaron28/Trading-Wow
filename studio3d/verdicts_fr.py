"""Grix's call in the French weekly (Jan 1, ROADMAP P30-5, Kevin: "Build both"): until then "Semaine en Or" told the week's biggest
move and never said what to do with it, and filled the spot with a goblin line.

The rule is the English show's own (show_verdicts.rule over the same verified figures, so both shows always say the same thing);
only the words are French, the way people talk in Quebec. In-game auction house gold only. An item's gender isn't in our data,
so no line agrees with it. A figure comes only through {sold}, the card's own sales a day.
"""
from __future__ import annotations
import re
from collections import namedtuple

import french as F
import show_verdicts as V

Call = namedtuple("Call", "action rule line")
MAX_WORDS = 16

PHRASES = {
    "sell_high_thin": ["Au plus haut de la semaine, environ {sold} ventes par jour : c'est le temps de vendre.",
                       "C'est son sommet de la semaine, et il s'en vend peu : vendez maintenant."],
    "sell_high": ["C'est son sommet de la semaine : si vous en avez, c'est le temps de vendre.",
                  "Au plus haut de la semaine : vendeurs, allez-y. Acheteurs, patience."],
    "sell_thin": ["Il s'en vend environ {sold} par jour : vendez-en un peu à la fois.",
                  "Petit marché, environ {sold} par jour : vendez-en un peu, pas toute la pile."],
    "sell_up": ["Si vous en avez, c'est le temps de vendre. Acheteurs, patience.",
                "Bonne semaine pour vendre. Acheteurs, attendez un peu."],
    "sell_record": ["Nouveau record : si vous en avez, c'est le temps de vendre.",
                    "C'est un record : vendeurs, allez-y. Acheteurs, patience."],
    "buy_low": ["Au plus bas de la semaine, et ça se vend bien : c'est le temps d'acheter.",
                "C'est son creux de la semaine : acheteurs, allez-y."],
    "buy_low_thin": ["Au plus bas de la semaine : prenez juste ce qu'il vous faut.",
                     "C'est son creux de la semaine : achetez selon vos besoins, pas plus."],
    "wait_down": ["Gardez ce que vous avez, ne vendez pas dans la baisse.",
                  "Patience : gardez ce que vous avez pour l'instant."],
}

SAYS_EXTREME = ("sell_high_thin", "sell_high", "buy_low", "buy_low_thin")   # calls that say the week's high or low themselves


def english(s):
    """The scene as the English rule table reads it: the same figures under the English labels."""
    p = F.parse_pct(s.get("metric")); sold = re.search(r"Ventes estimées par jour : ([\d\s\u00a0]+)", str(s.get("note", "")))
    n = re.sub(r"\D", "", sold.group(1)) if sold else ""
    way = re.search(r"C'est son plus (haut|bas) de la semaine", str(s.get("voice", "")))
    return dict(s, label=s.get("key_label") or s.get("label", ""), metric="" if p is None else f"{p:+g}%", note=f"Estimated sales/day: {int(n):,}" if n else "",
                voice=f"That is its weekly {'high' if way.group(1) == 'haut' else 'low'}." if way else ""), (F.group(int(n)) if n else "")


def call(scene, pick):
    """Grix's call on the week's lead item, or None. pick(options) -> this week's phrasing."""
    en, sold = english(scene); r = V.rule("weekly", en)
    if not r or r[0] not in PHRASES: return None
    options = [p for p in PHRASES[r[0]] if "{sold}" not in p or sold]
    return Call(V.ACTION[r[0]], r[0], pick(options).format(sold=sold))


def known(line, scene):
    """Whether a line is one of this scene's own calls, word for word (show_fr.check)."""
    en, sold = english(scene); r = V.rule("weekly", en)
    return bool(r) and line in [p.format(sold=sold) for p in PHRASES.get(r[0], [])]
