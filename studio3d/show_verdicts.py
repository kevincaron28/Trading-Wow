"""Grix's trader verdicts for GoldCandle Live (Kevin, Dec 21 2026: "we can include trading advice"; media/ROADMAP.md item 35).

An item story ends with Grix's call: one short line with an action and its reason, for example
"At its daily high, only about 40 sell a day: list now." It is WoW Forever auction house advice about in-game gold only,
never about real money, and it is a fixed rule table, not an opinion model:

  * The rule is picked from the verified scene produce.py wrote (RULES below, first match wins, nothing random).
  * The reason is a fact from that scene: its move, whether it closed at the period's high or low (the scene's own
    "That is its daily low" line, or its own price chart ending on its highest or lowest point), its estimated sales a day,
    what is listed against what sold, the cheaper faction, the flip's spotted price, the craft's margin.
  * A number a verdict says is copied from the scene's own voice, metric or note, so show_script.check() traces it like every
    other spoken figure. verdict() also checks it and stays silent rather than say a number it cannot trace.
  * The words around the reason vary (three phrasings per rule and a short lead-in, walked by show_script.Picker like the
    banter), and those words carry no figures of their own.
  * The call never runs against the data: no "sell" on a falling item (or at its low), no "buy" on a rising one, and the
    raid desk speaks from the raider's side, who buys.

RULES (scene label -> rule -> action). THIN = 100 sold a day, BW_THIN = 50 a day, FLIP_THIN = 15% spotted-to-target,
CRAFT_THIN = 10% margin, RAID_MOVE = 5% (10% until Dec 27).

  TOP GAINER (up)        only back to its usual price this week, or
                         still under it (market_chart.add_week)         up_usual        wait: no rush to sell
                         at its daily/weekly high and under THIN a day   sell_high_thin  sell
                         at its daily/weekly high                       sell_high       sell
                         under THIN a day                               sell_thin       sell, a few at a time
                         otherwise                                      sell_up         sell; buyers wait
  RECORD HIGH            always                                         sell_record     sell
  TOP FALLER (down)      only back to its usual price, or still over it down_usual      wait: no bargain yet
                         at its daily/weekly low, THIN a day or more    buy_low         buy
                         at its daily/weekly low                        buy_low_thin    buy only what you need
                         otherwise                                      wait_down       wait: hold, don't sell into the drop
  PRICE WATCH (alert, vs its 7-day average; with MARKET ACTIVITY on air the call waits for that scene)
                         above, fewer listed than sold in 24 h          alert_scarce    sell now
                         above                                          alert_sell      sell; buyers wait
                         below                                          alert_buy       buy
  CHEAPER ON <side>      always                                         gap_buy         buy on that side
  CHEAPER ON, both ways  the second deal, for the pair                  gap_both        buy each on its side
  THROUGH BLACKWATER     under BW_THIN a day                            bw_skip         skip
                         otherwise                                      bw_flip         buy on the cheap side, sell at Blackwater
  FLIP OF THE DAY        target under FLIP_THIN above the spotted price flip_skip       skip
                         otherwise                                      flip_go         flip it again near the spotted price
  TOP CRAFT              margin under CRAFT_THIN                        craft_skip      skip
                         otherwise                                      craft_go        craft
  SHOPPING LIST (raid prep, raider's side)
                         at its daily low                               raid_low        buy now
                         down RAID_MOVE or more                         raid_down       stock up
                         up RAID_MOVE or more                           raid_up         wait: buy only what tonight needs
                         otherwise                                      raid_steady     buy what you need, no rush
  Index cards, totals (gold traded, raid sales, who's cheaper, flip scorecard), ALL RULESETS, HARDCORE WEEK, EUROPE, NEW THIS WEEK, AFTER THE PATCH and Blizzard news: no verdict.

Pure Python (no bpy). Tests: studio3d/test_show_script.py (test_verdict_*).
"""
from __future__ import annotations
import re
from collections import namedtuple

# RAID_MOVE was 10: on Dec 25 the show opened on "Down 9.7 percent in a day" and Grix's call was "Steady price".
THIN, BW_THIN, FLIP_THIN, CRAFT_THIN, RAID_MOVE = 100, 50, 0.15, 10.0, 5.0
MAX_WORDS = 14

Verdict = namedtuple("Verdict", "action rule line scene")

# What each rule tells the viewer to do (the tests check the direction against the data).
ACTION = {"up_usual": "wait", "down_usual": "wait", "sell_high_thin": "sell", "sell_high": "sell", "sell_thin": "sell", "sell_up": "sell", "sell_record": "sell",
          "buy_low": "buy", "buy_low_thin": "buy", "wait_down": "wait",
          "alert_scarce": "sell", "alert_sell": "sell", "alert_buy": "buy",
          "gap_buy": "buy", "gap_both": "buy", "bw_flip": "flip", "bw_skip": "skip", "flip_go": "flip", "flip_skip": "skip",
          "craft_go": "craft", "craft_skip": "skip",
          "raid_low": "buy", "raid_down": "buy", "raid_up": "wait", "raid_steady": "buy"}

# Phrasings: words only, the figures come in through the {fields} (copied from the scene). {span} is "daily" or "weekly".
PHRASES = {
    "up_usual": ["That's a normal price, not a peak: no rush to sell.",
                 "Back to normal, no more: hold yours, no rush to sell.",
                 "A normal price again: sellers, no rush. Buyers, wait."],
    "down_usual": ["That's a normal price, not a bargain: buyers, wait.",
                   "Back to normal, no more: hold yours. Buyers, no rush.",
                   "A normal price again, no bargain yet: buyers, wait."],
    "sell_high_thin": ["At its {span} high, only about {sold} sell a day: list now.",
                       "It's at its {span} high and only about {sold} sell a day. List now.",
                       "Top of its {span} range, about {sold} sold a day: sell yours now."],
    "sell_high": ["It's at its {span} high: if you have some, list now.",
                  "Top of its {span} range: sellers, list now; buyers, wait.",
                  "That's its {span} high. Sell what you have now."],
    "sell_thin": ["Only about {sold} sell a day: list a few, don't flood it.",
                  "About {sold} sell a day, so sell slowly, a few at a time.",
                  "Thin market, about {sold} a day: sell a few, not a stack."],
    "sell_up": ["Up {pct} percent: a good day to sell; buyers, wait.",
                "Up big, with about {sold} selling a day: sellers, list now.",
                "About {sold} sell a day at this price: sell yours now. Buyers, wait.",
                "A good day to sell: about {sold} go a day. Buyers, wait."],
    "sell_record": ["A new record: if you have some, list now.",
                    "Record high: sellers, this is your moment. Buyers, wait.",
                    "New record close: sell what you have, don't buy."],
    "buy_low": ["At its {span} low, about {sold} sell a day: buyers, stock up now.",
                "Bottom of its {span} range, about {sold} sold a day: buy now.",
                "It's at its {span} low with steady sales: buy now, don't sell."],
    "buy_low_thin": ["At its {span} low, only about {sold} a day: buy just what you need.",
                     "At its {span} low: buy what you need, no more.",
                     "Cheap at its {span} low: buy what you need, don't sell."],
    "wait_down": ["Down {pct} percent: hold what you have, don't sell into the drop.",
                  "About {sold} still sell a day: hold yours, don't dump it.",
                  "Sellers, hold: it's down {pct} percent. Buyers, wait for its low."],
    "alert_scarce": ["Only {listed} listed against {sold} sold: sellers, list now.",
                     "{listed} listed, {sold} sold in a day: if you have some, sell now.",
                     "More sold than listed, {sold} to {listed}: list yours now.",
                     # Dec 23 (Kevin: an alert repeating its figures): for when the line before just said both counts
                     "Fewer listed than sold in a day: if you have some, sell now.",
                     "More sold than listed: list yours now.",
                     "Listings can't keep up with sales: sellers, list now."],
    "alert_sell": ["Way over its average: if you have some, sell now; buyers, wait.",
                   "{pct} percent over its average: sellers, list now. Buyers, wait.",
                   "That's far above normal: sell what you have, don't buy."],
    "alert_buy": ["{pct} percent under its average: buyers, stock up now.",
                  "Well below normal: a good time to buy, not to sell.",
                  "Under its average by {pct} percent: buy now, hold off selling.",
                  "Under its average: buyers, stock up now."],
    "gap_buy": ["Buy on {side}: it's {pct} percent less there.",
                "Shopping for it? Buy on {side}.",
                "{side} is cheaper by {pct} percent: buy there.",
                "Buy it on {side}: it's cheaper there.",
                "Shop on {side} for this one."],
    # Dec 28: the two deals of the faction show, one each way, get one call after the second.
    "gap_both": ["Buy the first on {side}, the second on {other}.",
                 "{side} for the first one, {other} for the second.",
                 "Shop on {side} for the first, on {other} for the second.",
                 "First one, buy on {side}. Second one, on {other}."],
    "bw_flip": ["Buy on {side}, sell at Blackwater: {gain} each after the cut.",
                "Worth the trip: {gain} each after the cut, if it sells.",
                "{side} to Blackwater pays {gain} each: worth a try."],
    "bw_skip": ["Only about {sold} a day sell at Blackwater: skip it.",
                "Too slow at Blackwater, about {sold} a day: skip.",
                "Skip it: only about {sold} sell a day at Blackwater."],
    "flip_go": ["See it near {buy} again? Flip it.",
                "If it's back near {buy}, buy and relist.",
                "It hit its target. Near {buy} again? Flip it."],
    "flip_skip": ["The margin is thin after the cut: skip this one.",
                  "Too thin after the cut: skip it unless you flip a lot.",
                  "Skip it: the margin after the cut is small."],
    "craft_go": ["Worth crafting: a {margin} percent margin after the cut.",
                 "Craft it today: {margin} percent margin at today's prices.",
                 "If you have the recipe, craft it: {margin} percent margin."],
    "craft_skip": ["Only a {margin} percent margin: skip it unless you're levelling.",
                   "Skip it: just {margin} percent after the cut.",
                   "A {margin} percent margin isn't worth the mats: skip."],
    "raid_low": ["At its daily low: raiders, buy tonight's supply now.",
                 "Daily low: stock up for raid night now.",
                 "Raiders, it's at its daily low. Buy now."],
    "raid_down": ["Down {pct} percent: raiders, stock up before raid night.",
                  "Raiders, it's down {pct} percent: buy now.",
                  "Down {pct} percent: a good night to fill the guild bank.",
                  "Cheaper tonight: raiders, stock up before raid night.",
                  "A good night to fill the guild bank: buy now.",
                  "Raiders, it's cheaper tonight: buy now."],
    "raid_up": ["Up {pct} percent: buy only what tonight needs.",
                "Pricier by {pct} percent: buy just tonight's share, no stockpiling.",
                "Up {pct} percent: don't stock up, buy what you need.",
                "Pricier tonight: buy only what tonight needs.",
                "Dearer tonight: buy just tonight's share.",
                "Up tonight: buy what you need, no stockpiling."],
    "raid_steady": ["Steady price: buy what you need, no rush.",
                    "Little change: buy for tonight, no need to stock up.",
                    "No big move: buy what tonight needs."],
}
# Lead-ins, said only when the whole line still fits MAX_WORDS.
PREFIX = ["My call.", "My take.", "Here's my call.", "Grix's call.", "Grix's tip.", "Trader's tip.", "Straight talk.", "Here's the play."]

PCT = re.compile(r"([+\-−]?\d+(?:\.\d+)?)\s*%")
NUM = re.compile(r"\d+(?:[.,]\d+)*")


def _pct(text):
    m = PCT.search(str(text or ""))
    return float(m.group(1).replace("−", "-")) if m else None


def _size(text):
    """The percentage as the scene writes it, without its sign ("−9.3%" -> "9.3")."""
    m = PCT.search(str(text or ""))
    return m.group(1).lstrip("+-−") if m else None


def _num(pattern, text):
    m = re.search(pattern, str(text or ""))
    return (m.group(1), int(m.group(1).replace(",", ""))) if m else (None, None)


def sold_a_day(scene):
    """Estimated sales a day as the scene's note writes it (text, value), else (None, None)."""
    note = scene.get("note", "")
    for pat in (r"Estimated sales/day: ([\d,]+)", r"([\d,]+) sold/day", r"about ([\d,]+) a day"):
        t, v = _num(pat, note)
        if t: return t, v
    return None, None


def extreme(kind, scene):
    """("daily"|"weekly", "high"|"low") when the scene's price closed the period at its highest or lowest point, else None.
    From the scene's own words when produce.py said it, else from its own chart (the same test as produce.spark_extreme)."""
    m = re.search(r"That is its (daily|weekly) (high|low)\b", scene.get("voice", ""))
    if m: return m.group(1), m.group(2)
    spark, now = scene.get("spark"), scene.get("after", scene.get("price"))
    vals = [v for v in spark or [] if isinstance(v, (int, float)) and v > 0]
    if len(vals) < 4 or not isinstance(now, (int, float)) or now <= 0 or vals[-1] != spark[-1] or abs(vals[-1] - now) > now * .001:
        return None
    span = "weekly" if kind == "weekly" else "daily"
    way = "high" if vals[-1] >= max(vals) else "low" if vals[-1] <= min(vals) else None
    # The sparkline is made of 7-hour middle prices, so it misses a short peak: the card's own hourly line has the last word
    # (media/market_chart.is_extreme; Dec 26, "at its daily high" under a line that had been twice that overnight).
    return (span, way) if way and _line_agrees(scene, way) else None


def _line_agrees(scene, way):
    try: import market_chart
    except ImportError:   # run from studio3d/ alone: media/ sits next to it
        import pathlib, sys
        sys.path.append(str(pathlib.Path(__file__).resolve().parent.parent / "media")); import market_chart
    return market_chart.is_extreme(scene, way)


def rule(kind, scene, aired=()):
    """(rule name, fields) for one scene, or None. aired: the other scenes of the same story on air (the alert's pair)."""
    label, p = scene.get("label", ""), _pct(scene.get("metric"))
    pct = _size(scene.get("metric")); sold, n = sold_a_day(scene)
    if label in ("TOP GAINER", "TOP FALLER", "BIG MONEY"):
        if p is None: return None
        ext = extreme(kind, scene); span = ext[0] if ext else ""
        how = (scene.get("week") or {}).get("how")   # ROADMAP P30a: against its usual price this week, a jump can be a return
        if how == "usual" or how == ("under" if p > 0 else "over"): return ("up_usual" if p > 0 else "down_usual"), {}
        if p > 0:
            if ext and ext[1] == "high": return ("sell_high_thin" if n is not None and n < THIN else "sell_high"), dict(span=span, sold=sold)
            if n is not None and n < THIN: return "sell_thin", dict(sold=sold)
            return "sell_up", dict(pct=pct, sold=sold)
        if ext and ext[1] == "low": return ("buy_low" if n is not None and n >= THIN else "buy_low_thin"), dict(span=span, sold=sold)
        return "wait_down", dict(pct=pct, sold=sold)
    if label == "RECORD HIGH":
        return "sell_record", {}
    if label in ("PRICE WATCH", "MARKET ACTIVITY"):
        watch = scene if label == "PRICE WATCH" else next((s for s in aired if s.get("label") == "PRICE WATCH"), None)
        if label == "PRICE WATCH" and any(s.get("label") == "MARKET ACTIVITY" for s in aired): return None  # the call waits
        if watch is None or _pct(watch.get("metric")) is None: return None
        up, size = _pct(watch["metric"]) > 0, _size(watch["metric"])
        if not up: return "alert_buy", dict(pct=size)
        if label == "MARKET ACTIVITY":
            s_txt, s_n = _num(r"([\d,]+)", scene.get("metric")); l_txt, l_n = _num(r"([\d,]+) listed now", scene.get("note"))
            if s_n is not None and l_n is not None and l_n < s_n: return "alert_scarce", dict(sold=s_txt, listed=l_txt)
        return "alert_sell", dict(pct=size)
    if label.startswith("CHEAPER ON "):
        less = _size(scene.get("metric")); two = next((s for s in aired if str(s.get("label")).startswith("CHEAPER ON ")), None)
        if two and not str(scene.get("voice", "")).startswith("And the other way."): return None   # the call waits for the second deal
        if two: return "gap_both", dict(side=two["label"][len("CHEAPER ON "):].title(), other=label[len("CHEAPER ON "):].title())
        return "gap_buy", dict(side=label[len("CHEAPER ON "):].title(), pct=less)
    if label == "THROUGH BLACKWATER":
        if n is not None and n < BW_THIN: return "bw_skip", dict(sold=sold)
        m = re.search(r"leaves (.+?) each", scene.get("voice", ""))
        side = str(scene.get("before_key", "")).replace(" PRICE", "").title()
        if not m or not side: return None
        return "bw_flip", dict(side=side, gain=m.group(1))
    if label == "FLIP OF THE DAY":
        b, a = scene.get("before"), scene.get("after")
        if not (isinstance(b, (int, float)) and isinstance(a, (int, float)) and b > 0 and a > b): return None
        if a / b - 1 < FLIP_THIN: return "flip_skip", {}
        m = re.search(r"[Ss]potted at (.+?)[,.] [Ii]t (?:hit|reached)", scene.get("voice", ""))
        return ("flip_go", dict(buy=m.group(1))) if m else None
    if label == "TOP CRAFT":
        t, _ = _num(r"(\d+(?:\.\d+)?)% margin", scene.get("note"))
        if t is None: return None
        return ("craft_skip" if float(t) < CRAFT_THIN else "craft_go"), dict(margin=t)
    if label == "SHOPPING LIST":
        c = _pct(scene.get("note")) if _pct(scene.get("note")) is not None else _pct(scene.get("voice"))
        ext = extreme("raid", scene)
        if ext and ext[1] == "low": return "raid_low", {}
        size = _size(scene.get("note")) or _size(scene.get("voice"))
        if c is not None and c <= -RAID_MOVE: return "raid_down", dict(pct=size)
        if c is not None and c >= RAID_MOVE: return "raid_up", dict(pct=size)
        return "raid_steady", {}
    return None


def _words(text):
    return len(str(text).split())


def _source_numbers(scenes):
    return set(NUM.findall(" ".join(f"{s.get('voice', '')} {s.get('metric', '')} {s.get('title', '')} {s.get('note', '')}" for s in scenes)))


def verdict(kind, scene, aired=(), pick=None, nth=0, prefix=True, avoid=()):
    """Grix's call on one story scene, or None (no rule, or a figure it cannot trace to the scene).
    pick(slot, options): show_script.Picker; nth: how many calls the show already made (each gets its own lead-in).
    prefix: say a lead-in ("My take.") when it fits; avoid: figures the show already said, so a phrasing that doesn't say
    one of them again is taken when the rule has one (the tight show, Kevin Dec 22: less filler)."""
    pick = pick or (lambda slot, options: options[0])
    r = rule(kind, scene, aired)
    if not r: return None
    name, fields = r
    have = {k for k, v in fields.items() if v not in (None, "")}
    options = [p for p in PHRASES[name] if set(re.findall(r"{(\w+)}", p)) <= have]   # only phrasings whose facts we have
    if not options: return None
    if avoid:   # (the "Dec 22 tight" phrasings without a figure exist so a call can skip one the story just said)
        fresh = [p for p in options if not set(NUM.findall(p.format(**fields))) & set(avoid)]
        options = fresh if len(fresh) >= 2 else options
    line = pick("verdict-" + name, options).format(**fields)
    lead = pick(f"verdict-lead-{nth}", PREFIX)
    if prefix and _words(lead) + _words(line) <= MAX_WORDS:
        line = lead + " " + line
    if not set(NUM.findall(line)) <= _source_numbers([scene, *aired]):
        return None
    return Verdict(ACTION[name], name, line, scene)
