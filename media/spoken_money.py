"""Prices said the way people talk (script research idea 3; Kevin, Dec 23: "Ideas 1, 2, 3 and 8").

A listener can't hold "19 gold, 75 silver; 1 gold, 20 silver; 18 gold, 85 silver", so the spoken line rounds a price and the
card keeps it exact. Pure Python, no imports beyond re, so the script (studio3d/show_script.py), its number check and the
card lights (broadcast_v2.card_cues) all round the same way:

  10 gold and up    -> the nearest gold: "19 gold, 75 silver" -> "about 20 gold"
  2 to 10 gold      -> to the half: "3 gold, 51 silver" -> "3 and a half gold", "8 gold, 82 silver" -> "almost 9 gold",
                       "3 gold, 13 silver" -> "just over 3 gold"
  1 to 2 gold       -> kept exact ("1 gold, 11 silver"): small flips need the silver
  under 1 gold      -> silver, copper dropped: "73 silver, 98 copper" -> "about 74 silver"
  a decimal percent -> the nearest whole one, "about" on the line's first only: "fell 9.3 percent" -> "fell about 9 percent",
                       then "herbs up 3.1" -> "herbs up 3"

A whole price ("25 gold") and a whole percent stay as they are. A word before the price that already hedges it ("near",
"about", "around") is folded in, so it never says "near about". GOLDCANDLE_SPOKEN_ROUND=off turns it all off.
"""
from __future__ import annotations
import os, re

MONEY = re.compile(r"(?:\b(near|about|around|nearly|roughly) )?\b(\d[\d,]*) gold(?:, (\d+) silver)?(?:, (\d+) copper)?\b"
                   r"|(?:\b(near|about|around|nearly|roughly) )?\b(\d+) silver(?:, (\d+) copper)?\b")
PCT = re.compile(r"(?:\b(about|around|nearly|roughly) )?\b(\d+\.\d+)(?= percent\b)"
                 r"|(?:(?<=\bup )|(?<=\bdown ))(\d+\.\d+)\b")


def on(value=None) -> bool:
    v = str(value if value is not None else os.environ.get("GOLDCANDLE_SPOKEN_ROUND", "on")).strip().lower()
    return v not in ("0", "off", "no", "false")


def round_copper(copper: int):
    """(value in copper the spoken words say, words) for a price in copper, or None to keep it exact."""
    g, s = divmod(int(copper), 10000); s //= 100
    if copper >= 100000:                       # 10 gold and up
        if not s: return None
        r = int(g + (1 if s >= 50 else 0)); return r * 10000, f"about {r:,} gold"
    if copper >= 20000:                        # 2 to 10 gold
        if not s: return None
        if s < 30: return g * 10000, f"just over {g} gold"
        if s <= 70: return g * 10000 + 5000, f"{g} and a half gold"
        return (g + 1) * 10000, f"almost {g + 1} gold"
    if copper >= 10000: return None            # 1 to 2 gold: exact
    c = int(copper) % 100
    if copper >= 100 and c:                    # under 1 gold, with copper
        r = int(copper // 100 + (1 if c >= 50 else 0)); return r * 100, f"about {r} silver"
    return None


def _money(m):
    if m.group(2) is not None:
        hedge, g, s, c = m.group(1), int(m.group(2).replace(",", "")), int(m.group(3) or 0), int(m.group(4) or 0)
        copper = g * 10000 + s * 100 + c
    else:
        hedge, s, c = m.group(5), int(m.group(6)), int(m.group(7) or 0)
        copper = s * 100 + c
    r = round_copper(copper)
    if not r: return m.group(0)
    words = r[1]
    if hedge and words[0].isdigit(): return f"{hedge} {words}"   # "near 8 and a half gold"
    if hedge == "near": return "at " + words if not words.startswith("about") else "near " + words[len("about "):]
    return words


def _pcts(text):
    first = [True]
    def one(m):
        x = int(float(m.group(2) if m.group(2) is not None else m.group(3)) + 0.5)
        hedge = first[0] or m.group(1); first[0] = False
        return f"about {x}" if hedge else str(x)
    return PCT.sub(one, text)


def say(text: str) -> str:
    """The line as spoken: prices and decimal percents rounded (see the module note). Off: the line unchanged."""
    if not on() or not text: return text
    t = MONEY.sub(_money, str(text))
    return _pcts(t)
