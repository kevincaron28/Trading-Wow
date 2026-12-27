"""Prices said the way people talk (script research idea 3; Kevin, Dec 23: "Ideas 1, 2, 3 and 8").

A listener can't hold "19 gold, 75 silver; 1 gold, 20 silver; 18 gold, 85 silver", so the spoken line rounds a price and the
card keeps it exact. Pure Python, no imports beyond re, so the script (studio3d/show_script.py), its number check and the
card lights (broadcast_v2.card_cues) all round the same way:

  10 gold and up    -> the nearest gold: "19 gold, 75 silver" -> "about 20 gold"
  2 to 10 gold      -> to the half: "3 gold, 51 silver" -> "3 and a half gold", "8 gold, 82 silver" -> "almost 9 gold",
                       "3 gold, 13 silver" -> "just over 3 gold"
  1 to 2 gold       -> kept exact ("1 gold, 11 silver"): small flips need the silver
  under 1 gold      -> silver, copper dropped: "73 silver, 98 copper" -> "about 74 silver"
  a decimal percent -> kept under 5 ("up 3.5"); from 5 the nearest whole one, "about" on the line's first only: "fell 9.3 percent" -> "fell about 9 percent",
                       then "herbs up 9.1" -> "herbs up 9"

A whole price ("25 gold") and a whole percent stay as they are. A word before the price that already hedges it ("near",
"about", "around") is folded in, so it never says "near about". GOLDCANDLE_SPOKEN_ROUND=off turns it all off.

Rounding never hides or changes a move (Kevin, Dec 25: "some times it moves a couple silver but anchors says twice a gold
because of rounding"). Prices are compared with the others in the same line, and with the same story's other lines
(`beside`): when two of them would come out as the same amount ("about 14 gold; ... about 14 gold"), or the step between
them would sound clearly bigger or smaller than it is (muddled), those are said exactly, silver included. The rest stay
rounded. A percent that would round to nothing keeps its decimal ("rose 0.3 percent").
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


def _read(m):
    """(hedge word, copper) of one MONEY match."""
    if m.group(2) is not None:
        return m.group(1), int(m.group(2).replace(",", "")) * 10000 + int(m.group(3) or 0) * 100 + int(m.group(4) or 0)
    return m.group(5), int(m.group(6)) * 100 + int(m.group(7) or 0)


def prices(text) -> list:
    """Every price a line says, in copper."""
    return [_read(m)[1] for m in MONEY.finditer(str(text or ""))]


SKEW, SKEW_SHARE = 0.05, 0.25   # the step between two prices may sound this much off: 5 points, or a quarter of the step


def muddled(a, b, said_a, said_b) -> bool:
    """True when two different prices would be said as the same amount, or the step between them would sound clearly
    different from what it is. All in copper; said_*: the value the rounded words stand for."""
    if a == b or min(a, b, said_a, said_b) <= 0: return False
    if said_a == said_b: return True
    if a > b: a, b, said_a, said_b = b, a, said_b, said_a
    step, heard = b / a - 1, said_b / said_a - 1
    return heard < 0 or abs(heard - step) > max(SKEW, SKEW_SHARE * step)


def _value(copper):
    r = round_copper(copper)
    return r[0] if r else copper


def _money(m, others=()):
    hedge, copper = _read(m)
    r = round_copper(copper)
    if not r or any(muddled(copper, o, r[0], _value(o)) for o in others): return m.group(0)
    words = r[1]
    if hedge and words[0].isdigit(): return f"{hedge} {words}"   # "near 8 and a half gold"
    if hedge == "near": return "at " + words if not words.startswith("about") else "near " + words[len("about "):]
    return words


PCT_EXACT = 5   # under this a decimal percent is said as it is


def round_pct(x) -> float:
    """A decimal percent as the voice says it. Under PCT_EXACT it keeps its decimal: Dec 26 the index board showed +1.3% and
    +3.5% while Grix said "about 1 percent" and "up 4", which is a quarter off and lit nothing on the card."""
    x = float(x); return x if abs(x) < PCT_EXACT else float(int(abs(x) + 0.5)) * (1 if x >= 0 else -1)


def _pcts(text):
    first = [True]
    def one(m):
        raw = float(m.group(2) if m.group(2) is not None else m.group(3))
        if raw < PCT_EXACT: return m.group(0)
        x = int(round_pct(raw))
        hedge = first[0] or m.group(1); first[0] = False
        return f"about {x}" if hedge else str(x)
    return PCT.sub(one, text)


def say(text: str, beside=()) -> str:
    """The line as spoken: prices and decimal percents rounded (see the module note), except prices that rounding would
    make sound alike or further apart. beside: prices (copper) the same story says in other lines. Off: the line unchanged."""
    if not on() or not text: return text
    others = prices(text) + list(beside)
    return _pcts(MONEY.sub(lambda m: _money(m, others), str(text)))


def rounded(text: str) -> str:
    """Every price rounded on its own, for tracing a spoken figure back to its exact one (show_script.check)."""
    return _pcts(MONEY.sub(_money, str(text))) if on() and text else text
