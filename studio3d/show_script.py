"""GoldCandle Live: one feels-live show with the whole news team (Claude, Dec 18 2026; Kevin picked
"Feels-live show": rendered, free, posted only with his tap, not a real livestream).

Grix hosts from the trading floor and throws to Zip (price alerts), Fenwick (Blizzard news) and Mags (raid
prep) for their part of the day, with short handoffs and reactions between them, then signs off. Pure Python
(no bpy), so tests and the planner can import it.

Rule 1 of media/AI_HANDOFF.md holds for every line: the stories are the verified scene lines produce.py already
wrote for each desk, copied word for word. Banter adds no numbers, prices, causes or advice: it is names, handoffs
and reactions whose direction comes from the scene's own tone and percentage. The only number banter may say is
one copied from a scene (the count of Blizzard changes). test_show_script.py checks every number in the show
against its sources.

Grix's trader verdicts (Kevin, Dec 21: "we can include trading advice"): after an item story Grix gives his call, sell,
buy, wait or skip, with its reason. They come from the rule table in show_verdicts.py, over the same verified scene, and
any number they say is copied from that scene (check() traces it). In-game auction house gold only, never real money.

  build(episodes, budget) -> show dict with "beats" (who speaks, what, which shot), consumed by show3d.py.
"""
from __future__ import annotations
import hashlib, os, re
from datetime import date as _date

NAMES = {"grix": "Grix", "zip": "Zip", "mags": "Mags", "fenwick": "Fenwick"}
# In-world segment names (Kevin, Dec 22: "Build the top four", ROADMAP W2): Zip's alerts are the Gadgetzan Wire, Mags's raid
# show is Guild Bank Hour, the faction gap is Across the Counter. Fenwick's news keeps BLIZZARD NEWS (it is Blizzard's word).
DESK_LABEL = {"grix": "LEAD ANCHOR", "zip": "GADGETZAN WIRE", "mags": "RAID DESK", "fenwick": "BLIZZARD NEWS"}
DESK = {"daily": "grix", "weekly": "grix", "alert": "zip", "raid": "mags", "news": "fenwick", "gap": "zip"}
KIND_LABEL = {"gap": "MARKET WALL"}   # desk line for a show that isn't that anchor's usual desk
STRAP = {"daily": "TOP STORY", "weekly": "WEEK IN GOLD", "alert": "BREAKING", "raid": "GUILD BANK HOUR", "news": "BLIZZARD NEWS",
         "gap": "ACROSS THE COUNTER"}
# Regular segments inside Grix's own daily and weekly show (Kevin, Dec 19: more of Mags and Fenwick). Each takes one of the
# host episode's verified scenes, word for word: Fenwick reads the index, Mags the flip, craft or flip scorecard.
SEGMENT = {"MARKET INDEX": "fenwick", "INDEX BOARD": "fenwick", "FLIP OF THE DAY": "mags", "TOP CRAFT": "mags", "FLIP SCORECARD": "mags",
           "AFTER THE PATCH": "fenwick",   # ROADMAP F2: Fenwick reads how the market moved since Blizzard's post
           "GATHERED MATS": "fenwick",     # ROADMAP F9: Fenwick reads the three gathered-material indexes (media/gathering.py)
           "IN-GAME EVENT": "fenwick"}     # Kevin, Dec 23: Fenwick reads an in-game event's Blizzard dates (media/game_events.py)
SEGMENT_STRAP = {"fenwick": "FENWICK'S LEDGER", "mags": "MAGS'S WORKBENCH"}
# A segment's own name by its card, ahead of the reader's (ROADMAP W2): Mags's flip of the day is the Dockside Flip.
LABEL_STRAP = {"FLIP OF THE DAY": "DOCKSIDE FLIP", "IN-GAME EVENT": "EVENT CALENDAR"}
# Host cards kept right after the lead and the index whenever the host has them (they come late in produce.py's list).
# The daily's ALL RULESETS card (Kevin, Dec 21; media/rulesets.py) is Grix's own chart story: a segment would show the
# reader full screen with a strap, and the four prices are the point, so the card has to be on screen.
# The daily's HARDCORE WEEK card (media/hardcore.py, Hardcore's launch week only) is one more chart story the same way.
EARLY = ("ALL RULESETS", "HARDCORE WEEK")
# The daily's COOLDOWN PICK card (Kevin, Dec 21: "love both"; media/produce.py) exists only on a day a cooldown craft pays.
# It airs as Grix's chart story right after the lead, so its bars and price line are on screen: in a short show it takes
# the second story (the index), in a long one it is one story more.
PAYDAY = ("COOLDOWN PICK",)
WPS = 2.75          # spoken words per second (Kokoro anchors at their desk speeds, a little conservative)
GAP = 0.3           # seconds of air per beat
BUDGET = 75.0       # target length (Kevin, Dec 18: no 59 s cut-off; Shorts take up to 3 min, so keep it tight at about 75 s)
BIG = 30.0          # a move this size (percent) gets the bigger reaction

# Episode length (Kevin, Dec 21: "can we do the 5 fixes other ai recommend"; media/ROADMAP.md item 37). One switch, the
# environment / repository variable GOLDCANDLE_LENGTH:
#   short (default): one story per Short, about 25 to 35 s. Grix says the figure, hello, the story (by its own desk after one
#         quick toss when it is Zip's, Mags's or Fenwick's), his call on it, the close. Aims for SHORT_BUDGET, never past
#         SHORT_MAX. With several episodes the most urgent one is the show (an alert, else the daily or weekly, else the desk).
#   long: the full news-team show of Dec 18, up to BUDGET (75 s), or LONG_TARGET for the faction and weekly shows on their
#         own (Kevin's 45 s pick of Dec 20, PR 215).
LENGTHS = ("short", "long")
SHORT_BUDGET, SHORT_MAX = 32.0, 35.0
# A news Short that reads a full change list (media/news.py full_list; Kevin, Dec 23: "the rogue hotfix video still doesnt have
# details on what the hotfixes are") gets the time to say every change. Shorts may run up to three minutes.
LIST_BUDGET, LIST_MAX = 55.0, 62.0


def full_list(episodes) -> bool:
    """A show made of one news episode that must say every change it lists."""
    return isinstance(episodes, dict) and set(episodes) == {"news"} and bool(episodes["news"].get("full_list"))
LONG_TARGET = {"gap": 45.0, "weekly": 45.0}
# Scenes of the one story a short show keeps: the alert's move and its sales, the raid's price index and its busiest item.
# The daily and weekly add the GoldCandle 100 line after their item as context (not a second item) when it fits the budget.
# The news Short keeps up to three changes (Kevin, Dec 22, media/ROADMAP.md item 50: "it mentions there are mage buffs but doesnt
# say what are the actuall buffs ... while also reducing the amount of wasted air time"): the length budget still trims them.
SHORT_KEEP = {"daily": 2, "weekly": 2, "alert": 2, "raid": 2, "news": 3, "gap": 1}
# More information (Kevin, Dec 23: "can we include more information in some shows? ... a couple items, or see more indexes";
# he picked all five suggestions): the daily and weekly Short say the lead mover, the biggest mover the other way, the
# index board (produce.py INDEX BOARD: the GoldCandle 100 and the sectors that moved most, in place of the GoldCandle 100
# card) and one money tip (flip of the day, flip scorecard or top craft);
# raid prep says its index and one shopping list card with the top three items (produce.py raid_list). To make room, a Short
# has no tradeskill aside and a shorter hello. These shows get their own length; GOLDCANDLE_MORE_INFO=off gives back the old.
# Dec 28 (ROADMAP P29f, Kevin: "analyse latest videos and anything we should polish"): the faction show says the best deal on each
# side, not only one item; Grix's call comes once, after both.
MORE_KEEP = {"daily": 4, "weekly": 4, "alert": 5, "raid": 3, "gap": 2}
# (aim by word estimate, hard maximum of the real voiced show) in seconds; real voices run about a fifth over the estimate
# Kevin, Dec 23 ("the script seems very basic, no analysis no stats"): a price alert says the price against its usual one,
# how the move built up (produce.py PRICE TRAIL) and how busy the market is, so it gets the daily's length. Dec 26 (ROADMAP A2, A3):
# also whether it jumped like this before and what moved with it, when there is something to say (media/alert_context.py).
MORE_LENGTH = {"daily": (40.0, 48.0), "weekly": (40.0, 48.0), "raid": (30.0, 36.0), "alert": (40.0, 48.0), "gap": (34.0, 42.0)}
TIP = ("FLIP OF THE DAY", "FLIP SCORECARD", "TOP CRAFT")
# Grix's track record (Kevin, Dec 25: "All five"; media/track_record.py): the daily opens on yesterday's call and what its
# price did since, right or wrong. The words carry no figures; the percent comes from the scene. The daily gets a few seconds
# more to aim for so the follow-up doesn't cost it a story; its hard maximum stays the same.
CALLBACK_ROOM = 5.5
CALLBACK = ["Yesterday I said {said} {item}. {moved} {judged}", "Yesterday's call: {said} {item}. {moved} {judged}"]
CALLBACK_FLAT = ["It's barely moved since.", "It hasn't really moved since."]
CALLBACK_JUDGED = {"right": ["Good call.", "Called it.", "I'll take that one.", "One for Grix."],
                   "wrong": ["That one's on me.", "I got that wrong.", "Not my best call.", "My mistake."],
                   "flat": ["Call it a draw.", "No harm done.", "Nothing in it yet."]}


def callback(s, pick):
    """The follow-up line for media/track_record.py's scene: the call, the move since, and whether it was a good one."""
    moved = pick("callback-flat", CALLBACK_FLAT) if s["how"] == "flat" else f"It's {s['way']} {s['percent']} percent since."
    return pick("callback", CALLBACK).format(said=s["said"], item=s["title"], moved=moved, judged=pick("callback-" + s["how"], CALLBACK_JUDGED[s["how"]]))


def after_callback(line, s, card):
    """Today's hook after the follow-up: "And today, up 41 percent: Fractured Insignia." The figure and name are the hook's own."""
    m = re.fullmatch(r"(Up|Down) ([\d.,]+) percent(?: in a day)((?: as| after)[^:]+)?: (.+)\.", line)
    if not m: return line
    if str(card.get("item")) == str(s.get("item")): return "And that's today's biggest move on the board."   # the strap shows today's figure
    return f"And today, {m.group(1).lower()} {m.group(2)} percent{m.group(3) or ''}: {m.group(4)}."


def more_info(value=None):
    v = str(value if value is not None else os.environ.get("GOLDCANDLE_MORE_INFO", "on")).strip().lower()
    return v not in ("0", "off", "no", "false")


def short_keep(kind):
    return MORE_KEEP.get(kind, SHORT_KEEP.get(kind, 1)) if more_info() else SHORT_KEEP.get(kind, 1)


def _one_kind(kinds):
    ks = list(kinds or [])
    return ks[0] if len(ks) == 1 else None

# Tighter shows (Kevin, Dec 22: "the latest episodes seem to have little important information compared to all the filler
# talk or exchange"). On by default; GOLDCANDLE_TIGHT=0 gives back the looser show of the morning of Dec 22. Facts first,
# fewer and shorter exchanges, and one light goblin line per Short:
#   short: the hello names the guest and the guest reads the story straight away (no toss, no reply, no "Thanks, Zip"), as
#          the news Short already did (item 50); Grix's call has no "My take." lead-in and doesn't say again a figure the
#          show just said; one tradeskill aside when it fits; the sign-off stays (it is the call to subscribe).
#   long:  each desk gets one short toss, a reply only when it carries the news count, one reaction in the show, no bridge,
#          cross-desk link, guest tag or quip, and the hello doesn't list the team (each toss names its goblin).
# Both: a story's bare label sentence ("Raid prep report.", "Market alert.") is not read, since the strap shows it, and the
# lines that remain are the shorter ones of the same banks (Winter Veil, Hardcore week and reset-day hellos included).
TIGHT_WORDS = {"open": 7, "toss": 6, "segment": 5, "react": 4, "aside": 5}
LABEL_LEAD = re.compile(r"^(?:Raid night shopping check\.|Raid prep report\.|Before raid night, here's your shopping list\.|"
                        r"Market alert[.:]|Price alert\.)\s+(?=\S)")


def tight(value=None):
    """True unless GOLDCANDLE_TIGHT (or the argument) is 0/off/no."""
    v = str(value if value is not None else os.environ.get("GOLDCANDLE_TIGHT", "1")).strip().lower()
    return v not in ("0", "off", "no", "false")


def shorter(options, slot):
    """The lines of a bank that fit the tight word limit for this slot (placeholders not counted), in their own order; the
    whole bank when tight is off or no line fits."""
    if not tight() or slot not in TIGHT_WORDS: return options
    n = TIGHT_WORDS[slot]
    keep = [o for o in options if len(re.sub(r"\{\w+\}", "", o).split()) <= n]
    if not keep: return options
    if isinstance(options, LB.Walk):
        out = LB.Walk(keep); out.per = getattr(options, "per", 1); return out
    return keep


def shortest(options, most=5):
    """The hellos of a bank with at most `most` words (placeholders not counted), else the tight ones (TIGHT_WORDS)."""
    keep = [o for o in options if len(re.sub(r"\{\w+\}", "", o).split()) <= most]
    if not keep: return shorter(options, "open")
    if isinstance(options, LB.Walk):
        out = LB.Walk(keep); out.per = getattr(options, "per", 1); return out
    return keep


def price_first(value=None):
    """Dec 28 (ROADMAP P29h): a Short skips the hello, so the story comes about 3 s sooner. Over the room shot Grix asks the
    hook's question ("Holding some? Stick around.") and tosses to the guest by name ("Zip?"). GOLDCANDLE_HELLO=on: as before.
    Jan 1 (ROADMAP P30b, Kevin: "Build both"): on every day. A holiday, the reset and an event's first and last day kept a hello
    until then; ten watch curves lost 4 to 40 of 100 viewers in it. Those days are on the date line and in the goodbye now
    (line_bank.day_tag, day_closes)."""
    v = str(value if value is not None else os.environ.get("GOLDCANDLE_HELLO", "off")).strip().lower()
    return v in ("0", "off", "no", "false")


def unlabel(voice):
    """A story line without its bare label sentence, when tight; the rest is the scene's own words."""
    return LABEL_LEAD.sub("", voice, count=1) if tight() else voice


def length(value=None):
    """'short' or 'long': the argument, else GOLDCANDLE_LENGTH, else short. Anything else is an error, not a silent default."""
    v = (value or os.environ.get("GOLDCANDLE_LENGTH") or "short").strip().lower()
    if v not in LENGTHS:
        raise ValueError(f"GOLDCANDLE_LENGTH must be short or long, not {v!r}")
    return v


def target(kinds, mode=None):
    """Seconds a show made of these episodes aims for."""
    if length(mode) == "short" and full_list(kinds):
        return LIST_BUDGET
    episodes, kinds = kinds, list(kinds)
    if length(mode) == "short":
        k = _one_kind(kinds)
        room = CALLBACK_ROOM if k == "daily" and isinstance(episodes, dict) and episodes[k].get("yesterday") else 0.0
        return MORE_LENGTH[k][0] + room if more_info() and k in MORE_LENGTH else SHORT_BUDGET + room
    return max(LONG_TARGET[k] for k in kinds) if kinds and all(k in LONG_TARGET for k in kinds) else BUDGET


def hard_max(mode=None, episodes=None):
    """Seconds a show may never run past (show3d.py plans again with the real line lengths until it fits)."""
    if length(mode) == "short" and full_list(episodes): return LIST_MAX
    k = _one_kind(episodes)
    if length(mode) == "short" and more_info() and k in MORE_LENGTH: return MORE_LENGTH[k][1]
    return SHORT_MAX if length(mode) == "short" else 90.0


def short_pick(episodes):
    """The one episode a short show is made of: a breaking alert first, then Grix's own daily or weekly, then the desk."""
    have = [k for k in ("alert", "weekly", "daily", "news", "raid", "gap") if k in episodes and episodes[k].get("scenes")]
    return {have[0]: episodes[have[0]]} if have else episodes

# Scene priority per desk (indices into that episode's scenes): the lead story is always kept.
PRIORITY = {"daily": [0, 1, 3, 2], "weekly": [0, 1, 3, 2, 4], "alert": [0, 2, 1], "raid": [0, 2, 1, 3, 4, 5], "news": [0, 1, 2, 3, 4], "gap": [0, 2, 1, 3, 4]}

# Banter banks (media/ROADMAP.md item 18; Kevin, Dec 21: "more varied dialogue ... always be original and not repetitive").
# Every list holds names, handoffs and reactions only: no figures, prices, causes, predictions or advice (rule 1 of
# media/AI_HANDOFF.md). Picker below walks each list in a fixed shuffled order, one step per day (per week for the weekly
# and faction shows), so a show kind never repeats a line until it has used the whole list (14 lines = two weeks), and two
# shows on the same day start at different places in the list. test_show_script.py checks both, and the word limits.
# The show opens on the news (media/ROADMAP.md item 1): hook() says the lead figure first, then one short hello.
COLD_OPEN = ["I'm Grix{with}. This is GoldCandle, live.",
             "This is GoldCandle, live. I'm Grix{with}.",
             "GoldCandle, live. I'm Grix{with}.",
             "Welcome to the trading floor. I'm Grix{with}.",
             "Live from the floor, it's GoldCandle. I'm Grix{with}.",
             "Greetings, goblins. Grix here{with}. This is GoldCandle.",
             "Pull up a stool. I'm Grix{with}, and this is GoldCandle.",
             "The boards are lit. I'm Grix{with}, live on GoldCandle.",
             "Gold never sleeps, and neither do we. I'm Grix{with}.",
             "Welcome back to GoldCandle. Grix here{with}.",
             "Coins counted, lanterns lit. I'm Grix{with}. This is GoldCandle.",
             "Another day on the floor. I'm Grix{with}, on GoldCandle.",
             "Hello, traders. I'm Grix{with}, live on GoldCandle.",
             "The market's open and so are we. I'm Grix{with}."]
TOSS = {"alert": ["Breaking news first. Zip, what's moving?", "First, a price alert. Zip?", "Zip's waving at me. Breaking news, Zip?",
                  "Something's jumping on the wall. Zip?", "Zip, you've got that look. What is it?", "An alert just lit up. Zip, talk to me.",
                  "Hold everything. Zip, what's on the wall?", "Zip's been bouncing all day. Go ahead, Zip.",
                  "First, the wire. Zip, what caught your eye?", "Zip, the alarm bell's ringing. What've we got?",
                  "Before anything else, Zip has an alert.", "Zip, you're up. What's the alert?",
                  "The wall is blinking. Zip, what's going on?", "Quick one first. Zip, what's breaking?"],
        "raid": ["Raid night shopping. Mags, what's on the list?", "Mags, you've got the raid list?", "Raiders, this one's for you. Mags?",
                 "Mags, how's the raid shopping looking?", "Over to the raid desk. Mags?", "Mags, what are raiders paying tonight?",
                 "Flasks and potions next. Mags, take it.", "Mags has the raid list. Go ahead, Mags.",
                 "Raiders, gather round. Mags, what's the word?", "Mags, what does raid night cost this time?",
                 "Time for the raid desk. Mags?", "Mags, read us the shopping list.",
                 "Guild bank check. Mags, what's on the shelf?", "Mags, how are the raid supplies looking?"],
        "news": ["Fenwick, anything from Blizzard?", "Blizzard posted again. Fenwick?", "Fenwick, you read the fine print?",
                 "Fenwick, what did Blizzard say?", "News from Blizzard. Fenwick, take it away.", "Fenwick, you've got the post?",
                 "Over to the news desk. Fenwick?", "Fenwick, what's in today's post?", "Fenwick's been reading again. Fenwick?",
                 "Blizzard had something to say. Fenwick?", "Fenwick, give us the news.", "Fenwick, dust off the spectacles. What's new?",
                 "Time for the news. Fenwick?", "Fenwick, anything worth knowing from Blizzard?"],
        "gap": ["Horde, Alliance, Blackwater. Zip, who's paying too much?", "Three auction houses, one wall. Zip, where's the gap?",
                "Same goods, three prices. Zip, show me the gold.", "Zip, which side is paying more?",
                "Horde or Alliance, Zip. Where's the bargain?", "Zip, show me where prices split.",
                "Over to the wall. Zip, who's cheaper?", "Zip, line up the auction houses.", "Faction check. Zip, take it.",
                "Zip, where does it pay to shop?", "Let's compare the houses. Zip?", "Zip, who's getting the better deal?",
                "Zip, put the factions side by side.", "Same item, different houses. Zip?"]}
REPLY = {"alert": ["Big one, Grix!", "Hot off the wire, Grix!", "On it, Grix!", "You'll want to see this, Grix.", "Right here, Grix!",
                   "Look at this one, Grix!", "Fresh on the wall, Grix.", "Here it comes, Grix!", "Got it right here, Grix.",
                   "Just came in, Grix!", "Hang on to your coins, Grix.", "This one's lively, Grix.", "All set, Grix!", "Ready, Grix!"],
         "gap": ["All three boards are up, Grix.", "Got all three houses right here, Grix.", "Boards are up, Grix.",
                 "Side by side, Grix.", "Got the houses lined up, Grix.", "Right here on the wall, Grix.",
                 "Comparing now, Grix.", "Wall's ready, Grix.", "Here's the split, Grix.", "Let's look, Grix."],
         "raid_down": ["Good news for raiders, Grix.", "Cheaper night, Grix.", "Easier on the guild bank, Grix.",
                       "Raiders will like this, Grix.", "A kinder bill tonight, Grix.", "Lighter shopping bag, Grix.",
                       "Happy raiders tonight, Grix.", "Good night to shop, Grix."],
         "raid_up": ["Bring gold, Grix.", "Pricier night, Grix.", "Heavier bill tonight, Grix.", "Raiders will feel this one, Grix.",
                     "The guild bank won't like this, Grix.", "Costly night, Grix.", "Deep pockets tonight, Grix.", "A pricey list, Grix."],
         "raid": ["Right here, Grix.", "Sure do, Grix.", "Got it, Grix.", "List's ready, Grix.", "Here we go, Grix.",
                  "All written down, Grix.", "Right in front of me, Grix.", "Ready when you are, Grix.", "Coming up, Grix.", "On it, Grix."],
         "news_count": ["Fresh from Blizzard, Grix: {changes}.", "{changes} today, Grix.", "Blizzard listed {changes}, Grix.",
                        "I count {changes}, Grix.", "{changes} in the post, Grix.", "Just posted, Grix: {changes}.",
                        "Grix, there are {changes}.", "{changes} from Blizzard, Grix.", "Here's the count, Grix: {changes}.",
                        "Right here, Grix: {changes}."],
         "news": ["Fresh from Blizzard, Grix.", "Right here, Grix.", "Just read it, Grix.", "Got the post here, Grix.",
                  "Hot off the scroll, Grix.", "Here's the word, Grix.", "Blizzard spoke, Grix.", "Read it twice, Grix.",
                  "I have it, Grix.", "In front of me, Grix."]}
SEGMENT_TOSS = {"fenwick": ["Fenwick, open the ledger.", "How's the whole market, Fenwick?", "Fenwick, what does the ledger say?",
                            "Fenwick, how's the big picture?", "Ledger time. Fenwick?", "Fenwick, read us the ledger.",
                            "Fenwick, how did the whole market do?", "Over to the ledger. Fenwick?", "Fenwick, what's the market saying?",
                            "Fenwick, give us the wide view.", "Fenwick, turn the page for us.", "The ledger, please, Fenwick.",
                            "Fenwick, how's the market overall?", "Fenwick, what's in the book today?"],
                "mags": ["Mags, what's on the workbench?", "Over to the workbench. Mags?", "Mags, what have you got?",
                         "Workbench time. Mags?", "Mags, what are you working on?", "Mags, show us the bench.",
                         "Mags, what's worth a look today?", "Mags, what's on your table?", "Over to you, Mags.",
                         "Mags, what did you find?", "Mags, tools out. What've we got?", "Mags, take the bench.",
                         "Mags, anything on the bench?", "Mags, what's the workbench say?"]}
SEGMENT_BACK = {"fenwick": ["Thanks, Fenwick.", "Good old ledger. Thanks, Fenwick.", "Thank you, Fenwick.", "Cheers, Fenwick.",
                            "Nicely read, Fenwick.", "Good, thanks, Fenwick.", "Noted, Fenwick, thanks.", "Thanks for that, Fenwick.",
                            "Much obliged, Fenwick.", "Right, thanks, Fenwick.", "Very good, Fenwick.", "Thanks, old friend."],
                "mags": ["Nice work, Mags.", "Thanks, Mags.", "Good stuff, Mags.", "Cheers, Mags.", "Thank you, Mags.",
                         "Nicely done, Mags.", "Good find, Mags.", "Thanks for that, Mags.", "Solid, Mags, thanks.",
                         "Right, thanks, Mags.", "Good bench work, Mags.", "Much obliged, Mags."]}
BRIDGE = ["Now, the big board.", "Back to the big board.", "On the big board today:", "Now to my board.", "Over on the big board:",
          "Here's what's on my board.", "Now, the rest of the market.", "Let's look at the board.", "Back to the floor.",
          "Now, my side of the floor.", "To the big board.", "On to the board.", "Next, the big board.", "Here's the board."]
REACT = {"up_big": ["Heh. Somebody's having a good day.", "Now that's a jump.", "Heh. That one's running.", "Look at it go.",
                    "Whoa. That's a climb.", "Heh. Somebody's smiling tonight.", "That's a big leap.", "Now that's lively.",
                    "Heh. That one took off.", "Well, that's a jump."],
         "up": ["Nice.", "Heh. Not bad.", "Up it goes.", "A little climb.", "Heh. Going up.", "Not bad at all.",
                "Small step up.", "Heh. Nice one.", "Moving up, then.", "A bit higher, then."],
         "down_big": ["Ouch.", "Oof. That's a big drop.", "Cheaper for buyers, then.", "That's a tumble.", "Oof. Down it went.",
                      "Big slide, that.", "Ouch, that's steep.", "Buyers will notice that.", "That one fell hard.", "Oof."],
         "down": ["A little cheaper, then.", "Noted.", "A small dip.", "Slipping a bit.", "Down a touch.", "A bit lower, then.",
                  "Easing off.", "Slightly cheaper, then.", "A small slide.", "Down a little."],
         "gold": ["Good to know.", "Noted.", "Interesting.", "Worth knowing.", "Heh. Good stuff.", "Useful.",
                  "Glad we checked.", "Good to have.", "Handy.", "Duly noted."],
         # Raid prep is told from the raider's side: they buy, so falling prices are good news (Dec 19 accuracy review:
         # Mags said "Good news for raiders" and Grix answered "Oof. That's a big drop.").
         "raid_down_big": ["Cheaper raid night, then.", "Easier on the raid budget, then.", "Raiders keep more gold tonight.",
                           "A kind night for the guild bank.", "Happy raiders, then.", "Lighter raid bill, then.",
                           "Good night to be a raider.", "The guild bank can breathe."],
         "raid_down": ["A little cheaper for raiders, then.", "Noted.", "A bit easier on raiders.", "Slightly kinder to raiders.",
                       "Raiders save a little.", "A touch easier, then.", "Small relief for raiders.", "A little lighter, then."],
         "raid_up_big": ["Pricier raid night, then.", "Ouch for the raid budget.", "Heavy night for the guild bank.",
                         "Raiders pay up tonight.", "Costly raid night, then.", "The guild bank groans.", "Big bill for raiders.",
                         "Deep pockets tonight, raiders."],
         "raid_up": ["A bit pricier for raiders, then.", "Noted.", "A touch pricier, then.", "Slightly heavier bill.",
                     "Raiders pay a little more.", "A bit more for the guild bank.", "Small bump for raiders.", "A little dearer, then."],
         "raid_gold": ["Good to know.", "Noted.", "Worth knowing.", "Handy for raiders.", "Useful.", "Good to have.",
                       "Raiders, take note.", "Duly noted."],
         "gap": ["Heh. Same goods, different prices. My kind of market.", "Heh. And the neutral house takes its cut. Respect.",
                 "Heh. Two houses, two prices.", "Pays to check both sides.", "Heh. A goblin loves a gap.",
                 "Same item, different story.", "Heh. Shop around, they say.", "The houses never agree.",
                 "Heh. That's why we check.", "Funny old market."]}
LINK = {"mags": ["{item}? That's on my raid list, Fenwick.", "That's on my raid list too, Fenwick.",
                 "Hey, {item} is on my list, Fenwick.", "{item}? Raiders use that, Fenwick.",
                 "My raiders know {item}, Fenwick.", "{item} again? It's on my list, Fenwick."],
        "grix": ["Heh. {item} was on my board today too.", "{item} again. It was on my board too.",
                 "{item}? That was on my board.", "Heh. I had {item} on my board too.",
                 "{item} keeps turning up today.", "Funny, {item} was on my board."]}
# The close (Kevin, Dec 21: "can we do the 5 fixes other ai recommend"; media/ROADMAP.md item 36): about 2 seconds, 5 to 7
# words, always "subscribe" and "WoW Forever deals". The app plug moved to the YouTube description (media/produce.py metadata),
# so nothing here names the app or the store. No team names either: everyone on air was named in the hello. Every show kind
# walks the same 14 closers with its own Picker place, so two shows on one day still close differently.
CTA = "Subscribe for daily WoW Forever deals."
CLOSE = [CTA, "Grix out. Subscribe for WoW Forever deals.", "Want daily WoW Forever deals? Subscribe.",
         "Subscribe, goblins: daily WoW Forever deals.", "Daily WoW Forever deals? Hit subscribe.",
         "Subscribe for more WoW Forever deals.", "Hit subscribe for daily WoW Forever deals.",
         "Subscribe for WoW Forever deals. Grix out.", "Subscribe now for daily WoW Forever deals.",
         "Subscribe, traders, for daily WoW Forever deals.", "More WoW Forever deals daily: subscribe.",
         "Lanterns down. Subscribe for WoW Forever deals.", "Coins counted. Subscribe for WoW Forever deals.",
         "Gold awaits. Subscribe for WoW Forever deals."]
# The big bank (studio3d/line_bank.py, Kevin Dec 22: "a massive bank ... or a script generator", "Build it"): every list above
# becomes the generated lines in walking order (no two neighbours share a part) with the hand-written lines after them.
# Picker walks a line_bank.Walk as it is, one step a day, so a show kind says no line twice within 60 days.
import line_bank as LB   # noqa: E402
COLD_OPEN = LB.merged(LB.opens("gold"), COLD_OPEN)
CLOSE = LB.merged(LB.closes(), CLOSE)
TOSS = {k: LB.merged(LB.tosses(k), v) for k, v in TOSS.items()}
REPLY = {k: (LB.merged(LB.replies(k), v) if k in LB.REPLY_A else v) for k, v in REPLY.items()}
REACT = {k: (LB.merged(LB.reacts(k), v) if k in LB.REACT_A else v) for k, v in REACT.items()}
# The question ending (Kevin, Dec 25: "All five"; script research idea 6, media/ROADMAP.md G3): for a one-week test against the
# close above, every other day (media/experiments.json, media/arms.py). It asks about the call Grix just made, so it only
# repeats his own verdict; a show with no call (Blizzard news) asks what viewers think. No figures, nothing new claimed.
ASK = {"sell": ["I'm selling. Are you? Tell me below.", "Selling or keeping yours? Tell me below.", "I'd list mine now. Would you?"],
       "buy": ["I'm buying. Are you? Tell me below.", "Buying or waiting? Tell me below.", "I'd stock up now. Would you?"],
       "wait": ["I'm holding. Are you? Tell me below.", "Holding or selling? Tell me below."],
       "flip": ["I'd flip it again. Would you?", "Flipping or skipping? Tell me below."],
       "craft": ["I'd craft it. Would you?", "Crafting or skipping? Tell me below."],
       "skip": ["I'm skipping it. Are you?", "Would you skip it? Tell me below."],
       "raid": ["Stocking up tonight? Tell me below.", "Raiders, is your bag ready? Tell me."],
       "news": ["Good change or bad? Tell me below.", "Happy with this one? Tell me below."],
       "player": ["Is your guild next? Tell me below.", "Were you racing too? Tell me below."]}


def ask(kind, key, beats):
    """The question a tested show ends on, or None for today's close."""
    if not ARMS.runs("question_ending", kind, key): return None
    call = next((b["verdict"] for b in reversed(beats) if b.get("verdict")), None)
    return ASK["raid"] if kind == "raid" else ASK.get(call or "news", ASK["news"]) if call or kind == "news" else None


SIGN = SIGN_SOLO = SIGN_ONE = CLOSE   # one closer list for a team show, a solo show and a show with one guest

PCT = re.compile(r"([+\-−]?\d+(?:\.\d+)?)\s*%")


def pct(text):
    m = PCT.search(str(text or ""))
    return float(m.group(1).replace("−", "-")) if m else None


def words(text):
    return len(str(text).split())


def seconds(text):
    return words(text) / WPS + GAP


def team_phrase(ids):
    names = [NAMES[i] for i in ids]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


EPOCH = _date(2026, 1, 1)
WEEKLY_KINDS = ("weekly", "gap")       # one show a week: the list moves one step per week, not per day
KIND_ORDER = ("daily", "alert", "news", "raid", "weekly", "gap")


class Picker:
    """Deterministic choice per episode key, so a re-render says the same thing and two days differ.

    With a dated key, each list is walked in a fixed shuffled order (shuffled by the line text, so adding a line keeps the
    others' places), one step per day, or per week for the weekly and faction shows. A show kind therefore says every line
    of a list once before any line comes back, and each show kind starts at its own place in the list, so two shows on the
    same day don't open or sign off the same way. Without a dated key it falls back to a hash of the key."""
    def __init__(self, key, kind=None):
        self.key, self.kind = str(key), kind
        try:
            self.day = (_date.fromisoformat(self.key[:10]) - EPOCH).days
            if len(self.key) > 10:   # a second show of one kind on one day starts far from the first in every list
                self.day += 997 + int(hashlib.sha256(self.key[10:].encode()).hexdigest()[:6], 16) % 997
        except ValueError:
            self.day = None

    def _place(self, kind, n_options):
        step = max(1, n_options // len(KIND_ORDER))
        k = KIND_ORDER.index(kind) if kind in KIND_ORDER else 0
        if kind not in WEEKLY_KINDS:
            return (self.day + k * step) % n_options
        # A weekly show moves one step a week. The daily-cadence shows sit on places of the day's parity (the step is even), so
        # the weekly show takes a place of the other parity: two weeks share a step but differ in parity, which walks a
        # list of 14 through all 14 places in 14 weeks and never lands on a place a same-day show uses.
        week = self.day // 7
        if n_options % 2 == 0 and step % 2 == 0:
            half = n_options // 2
            return (1 - self.day % 2) + 2 * ((week // 2 + k) % half)
        return (week + k * step) % n_options

    def __call__(self, slot, options):
        if self.day is None or len(options) < 2:
            h = int(hashlib.sha256(f"{self.key}/{slot}".encode()).hexdigest()[:8], 16)
            return options[h % len(options)]
        if isinstance(options, LB.Walk):
            if getattr(options, "spread", False):   # every show of every day takes the next line
                k = KIND_ORDER.index(self.kind) if self.kind in KIND_ORDER else 0
                return options[(self.day * len(KIND_ORDER) + k) % len(options)]
            return options[self._walk_place(len(options), getattr(options, "per", 1))]
        order = sorted(options, key=lambda o: hashlib.sha256(f"{slot}/{o}".encode()).hexdigest())
        return order[self._place(self.kind, len(order))]

    def _walk_place(self, n, per=1):
        """Place in a big walked bank (line_bank.Walk). A bank long enough for 60 days of every show kind (the hello and
        the sign-off) is shared: each day takes the next six lines, one per show kind, so no show repeats any show's line
        within n / 6 days. A smaller bank is walked one step a day (a week for the weekly shows) from a place fixed per kind.
        A bank said only on some days (per 7: the reset-day hello; per 365: a holiday) moves on one place per show that day."""
        K = len(KIND_ORDER); k = KIND_ORDER.index(self.kind) if self.kind in KIND_ORDER else 0
        if per > 1:   # said only on some days (Tuesdays, a holiday): every show that day takes the next line
            return ((self.day // per) * K + k) % n
        if n >= K * 60:
            return (self.day * K + k) % n
        return (self.day + k * max(1, n // K)) % n   # weekly shows too: same day, different kinds, different places


def changes(n):
    return f"{n} change" + ("s" if n != 1 else "")


def lead_mood(scene):
    tone, p = scene.get("tone", "gold"), pct(scene.get("metric"))
    if tone in ("up", "down"):
        return tone + ("_big" if p is not None and abs(p) >= BIG else "")
    return "gold"


import show_verdicts as V   # noqa: E402  (Grix's calls: the rule table and its phrasings live there)
import show_lines as L      # noqa: E402  (tradeskill asides, guest tags, reset-day hellos and emotes; Dec 22)
try:
    import spoken_money as SM, arms as ARMS   # noqa: E402  (rounded prices in the voice, media/spoken_money.py; script research idea 3)
except ImportError:             # run from studio3d/ alone: media/ sits next to it
    import sys as _sys, pathlib as _pl
    _sys.path.append(str(_pl.Path(__file__).resolve().parent.parent / "media")); import spoken_money as SM, arms as ARMS  # noqa: E402

# Script research idea 1 (Kevin, Dec 23: "Ideas 1, 2, 3 and 8"): the hook keeps its figure first (ROADMAP item 1) and adds
# one short question that points at Grix's call, so the viewer has a reason to stay for it. Only in a show that airs a
# verdict on the hook's own story; no numbers, prices, advice words or causes (show_lines.vet checks every line).
TEASE = {"up": ["Got some? Stay for my call.", "Holding any? Here's my call.", "Sitting on some? Hear my call.",
                "In your bank? Stick around.", "Got a stack? Stay for my call.", "Holding some? Stick around."],
         "down": ["Buyer or seller? Stay for my call.", "Shopping for it? Hear my call.", "Watching this one? Stay for my call.",
                  "Need some? Stick around.", "On your list? Hear my call."],
         "raid": ["Raiders, stay for my call.", "Raid night shopping? Hear my call.", "Filling the guild bank? Stick around."],
         "gap": ["Which side to shop? Stay for my call.", "Horde or Alliance? Hear my call.", "Shopping for it? Stick around."]}


def tease_on(value=None) -> bool:
    v = str(value if value is not None else os.environ.get("GOLDCANDLE_HOOK_TEASE", "on")).strip().lower()
    return v not in ("0", "off", "no", "false")


def hook(ep):
    """(spoken line, card scene) for the first seconds: the lead story's own figure, said first and shown from frame one.
    The figure is copied from the scene's metric, the name from its title; nothing is rounded or added."""
    s, kind = ep["scenes"][0], ep["kind"]; metric, label = str(s.get("metric", "")), str(s.get("label", ""))
    name = str(s.get("title", "")).rstrip("….").strip(); p = pct(metric); card = dict(s, strap_title=s.get("strap_title") or name)
    if ep.get("player_news"):   # something players did (media/player_news.py): its own first line, "World first! ..."
        return s["hook"], card
    if kind == "news":
        n = news_count(ep); what = {"HOTFIXES": "hotfixes", "PATCH NOTES": "patch notes"}.get(label)
        card.update(metric=(f"{n} CHANGE" + ("S" if n != 1 else "")) if n else "JUST POSTED", strap_title=f"Blizzard {what}" if what else name)
        # Script research idea 2 (Kevin, Dec 23: "Ideas 1, 2, 3 and 8"): when the post lists more changes than the show reads
        # (produce.py keeps the ones that touch an item with a price), the hook says so in the post's own words, so it never
        # promises a change the viewer doesn't hear.
        read = sum(1 for sc in ep["scenes"][1:] if sc.get("voice"))
        if n and read < n: return f"{n} change{'s' if n != 1 else ''} from Blizzard, and here's what matters for your gold.", card
        if n: return f"{n} change{'s' if n != 1 else ''} from Blizzard: {'the ' + what + ' are out' if what else name}.", card
        if label == "WOWHEAD REPORTS":   # a Blizzard announcement Wowhead reported (media/wowhead.py), in our words
            card.update(metric="JUST IN"); return f"Forever news: {name}.", card
        return f"New from Blizzard: {what or name}.", card
    if p:
        size = PCT.search(metric).group(1).lstrip("+-−"); way = "Up" if p > 0 else "Down"
        if kind == "alert":
            card["strap_title"] = f"{name}, vs its 7-day average"
            return f"{size} percent {'above' if p > 0 else 'below'} its seven day average: {name}.", card
        if label.startswith("CHEAPER ON "):
            return f"{size} percent less on {label[len('CHEAPER ON '):].title()}: {name}.", card
        if kind in ("daily", "weekly") or label == "RAID PREP INDEX":
            span = "this week" if kind == "weekly" else "in a day"; card["strap_title"] = f"{name}, {span}"
            why = s.get("why") or {}   # what else moved with it, only when the data or Blizzard's post shows it (media/reason.py, P30c)
            if why: card["strap_title"] = f"{name}, {why['short']}"; card["span"] = f"{span}, {why['short']}"
            return f"{way} {size} percent {span}{' ' + why['clause'] if why else ''}: {name}.", card
    if kind == "raid" and label == "RAID BILL":   # its gold, as a price is said (media/raid_bill.py, ROADMAP P30g)
        m = re.search(r"(?:costs|each:) ((?:[\d,]+ gold(?:, \d+ silver)?)|(?:\d+ silver(?:, \d+ copper)?))", s["voice"])
        if m: return f"{name}: {m.group(1)}.", card
    if kind == "raid":
        return "Raid night prices are in.", card
    return f"{name}: {metric}.", card


# The hook already said the lead figure and the item's name (audit P7, Kevin Dec 22: "+93%" on the title card, "Up 93 percent
# in a day: X" in the hook, then "Biggest gainer in 24 hours: X. It jumped 93 percent" in the story, all within 9 seconds).
# The story that follows the hook says what the hook didn't: where the price is now, and its high or low when the card has it.
# Daily and weekly only: the alert's and raid prep's first story is their whole chart moment, so they keep their own line.
# Every word is cut from the scene's own verified voice, so nothing new is said and check() still traces every number.
PRICE = re.compile(r"\b(?:to|now|at) ((?:[\d,]+ gold(?:, \d+ silver)?)|(?:\d+ silver(?:, \d+ copper)?)|(?:\d+ copper))\b")


def after_hook(kind, s):
    """The lead story's line when the hook just said its figure and name; None keeps the scene's own line."""
    v = str(s.get("voice", "")); label = str(s.get("label", ""))
    # Kevin, Dec 23 ("repeating that one item went up 193% 2 or 3 timed"): the raid prep and faction-gap leads also said the
    # hook's figure again. Raid prep keeps its opening words over the index chart; the gap says each side's sales a day
    # (the card's own small print) in place of "That's 26 percent less on Alliance."
    if kind == "raid" and label == "RAID PREP INDEX" and pct(s.get("metric")) is not None:
        size = PCT.search(str(s.get("metric"))).group(1).lstrip("+-−")
        rest = " ".join(x for x in re.split(r"(?<=\.)\s+", v) if x and not re.search(r"\b" + re.escape(size) + r" percent\b", x))
        return rest or None
    if kind == "raid" and label == "RAID BILL" and s.get("told"):   # the hook said the gold: what it was last time, and for what
        lead = v.split(". ")[0].rstrip(".") + "."
        return f"{lead} That's {s['told']}, for one of each on the list."
    if kind == "gap" and label.startswith("CHEAPER ON "):
        size = PCT.search(str(s.get("metric", ""))) and PCT.search(str(s.get("metric"))).group(1).lstrip("+-−")
        if not size: return None
        rest = re.sub(r"\s*That's " + re.escape(size) + r" percent less on \w+\.", "", v).strip()
        m = re.search(r"sales a day: ([\d,]+) (Alliance|Horde), ([\d,]+) (Alliance|Horde)", str(s.get("note", "")))
        if m: rest += f" About {m.group(1)} sell a day on {m.group(2)}, {m.group(3)} on {m.group(4)}."
        return rest if rest != v else None
    if kind in ("daily", "weekly") and label in ("TOP GAINER", "TOP FALLER", "BIG MONEY"):
        m = PRICE.search(v)
        if not m: return None
        usual = next((x for x in re.split(r"(?<=\.)\s+", v) if "usual" in x), "") if s.get("week") else ""   # the week behind it (P30a)
        tail = re.search(r"(That is its (?:daily|weekly) (?:high|low)\.|It (?:touched|dipped to) [^.]+ (?:in those 24 hours|during the week)\.)", v)
        who = f"The {'week' if kind == 'weekly' else 'day'}'s biggest {'gainer' if label == 'TOP GAINER' else 'faller'}"
        if label == "BIG MONEY":   # the gold spent on it is the story (P30d): "About 28 thousand gold of it traded in a day, now 61 gold."
            gold = re.search(r"(\w[^.]* gold of it traded in a day)\.", v)
            return (f"{gold.group(1)}. Now {m.group(1)}." if gold else f"Now {m.group(1)}.") + (" " + tail.group(1) if tail else "") + (" " + usual if usual else "")
        return f"{who}, now {m.group(1)}." + (" " + tail.group(1) if tail else "") + (" " + usual if usual else "")
    return None


def brief(s):
    """The weekly flip scorecard without its "Best: ..." sentence (the card still shows it), said when the full line would
    cost the weekly its money tip (Kevin, Dec 23, picked the tip; since the rounded prices of PR 407 it no longer fitted)."""
    v = str(s.get("voice", ""))
    return re.split(r"\s+(?=Best: )", v, maxsplit=1)[0] if s.get("label") == "FLIP SCORECARD" else v


RAID_LEAD = ("RAID BILL", "RAID PREP INDEX")   # raid prep opens on its bill in gold, or on the index without one


def raid_price_mood(ep):
    """Direction of raid consumable prices, from the raid prep index scene only. The units-sold scene's tone is about
    sales (more bought is "up"), which said nothing about prices, so without the index the mood stays neutral."""
    idx = next((s for s in ep.get("scenes", []) if s.get("label") in RAID_LEAD), None)
    if idx and idx["label"] == "RAID BILL": idx = dict(idx, metric=f"{idx['change']:+}%".replace("-", "−"))   # its move, not its gold
    return lead_mood(idx) if idx else "gold"


def news_count(ep):
    """Number of listed changes, only when the scene says so in its own words ("3 changes are listed")."""
    s = ep["scenes"][0]
    m = re.search(r"\b(\d+) changes? (?:are|is) listed", s.get("voice", ""))
    if m and str(s.get("metric", "")).strip() == m.group(1):
        return int(m.group(1))
    return None


def items_named(ep, idx):
    """Item names a desk's chosen scenes name (scene titles that are items, as produce.py writes them)."""
    out = []
    for i in idx:
        s = ep["scenes"][i]; t = str(s.get("title", ""))
        if t and not re.search(r"\b(index|GoldCandle 100|Sold in|Flips|Across|Flasks, elixirs|Hotfixes|Patch|Items selling)\b", t, re.I) and len(t) < 40:
            out.append(t)
    return out


def more_order(kind, ep, skip_lead=False):
    """Scene order for the more-information shows, by label (produce.py's scene order differs from day to day): the lead,
    the biggest mover the other way, the index board (else the GoldCandle 100), one money tip, then the rest. Raid prep: its
    index, the shopping list card, then the rest."""
    sc = ep["scenes"]; n = range(len(sc)); lab = lambda i: sc[i].get("label")
    if kind == "raid":
        first = [i for i in n if lab(i) in RAID_LEAD] + [i for i in n if lab(i) == "SHOPPING LIST" and sc[i].get("rows")]
        out = first + [i for i in n if i not in first]
    elif kind == "alert":   # the price, the market's sales (Grix's call rests on them), then what is newest to a trader
        rank = ("MARKET ACTIVITY", "PAST JUMPS", "PAST DROPS", "SAME RECIPES", "PRICE TRAIL")
        out = [0] + sorted([i for i in n if i], key=lambda i: rank.index(lab(i)) if lab(i) in rank else len(rank))
    elif kind == "gap":   # the biggest gap, the best deal the other way, then Blackwater
        side = lambda i: str(lab(i)).startswith("CHEAPER ON ")
        out = [0] + [i for i in n if i and side(i)] + [i for i in n if i and not side(i)]
    else:
        tip = ([i for i in n if lab(i) in PAYDAY] or [i for i in n if lab(i) in TIP])[:1]   # a paying cooldown is the day's tip
        board = [i for i in n if lab(i) == "INDEX BOARD"]
        groups = [[0], [i for i in n if i and lab(i) in ("TOP GAINER", "TOP FALLER")][:1], board or [i for i in n if lab(i) == "MARKET INDEX"], tip]
        out = list(dict.fromkeys(i for g in groups for i in g))
        out += [i for i in n if i not in out and lab(i) not in TIP + PAYDAY and not (board and lab(i) == "MARKET INDEX")]
    return [i for i in out if not (skip_lead and i == 0)]


def segment_scenes(kind, ep, keep, skip_lead=False):
    if more_info() and (kind in MORE_KEEP or kind == "raid") and (kind != "raid" or any(s.get("rows") for s in ep["scenes"])):
        picked = more_order(kind, ep, skip_lead)[:keep]
        if kind == "alert":   # aired as: price, trail, past jumps, what moved with it, sales (Grix's call follows them)
            air = ("PRICE TRAIL", "PAST JUMPS", "PAST DROPS", "SAME RECIPES", "MARKET ACTIVITY")
            return sorted(picked, key=lambda i: (i != 0, air.index(ep["scenes"][i].get("label")) if ep["scenes"][i].get("label") in air else -1, i))
        if kind == "raid":   # kept by importance (index, list, then sales), aired as index, what raiders bought, the list
            lab = lambda i: ep["scenes"][i].get("label")
            air = sorted(picked, key=lambda i: (lab(i) not in RAID_LEAD, lab(i) != "RAID CONSUMABLES", picked.index(i)))
            return air
        return picked
    # A full list keeps every change (Jan 1, 2027: PRIORITY stops at four, so check() stopped every Short with five or more).
    everything = range(len(ep["scenes"]))
    order = [i for i in (everything if kind == "news" and ep.get("full_list") else PRIORITY.get(kind, everything)) if i < len(ep["scenes"]) and not (skip_lead and i == 0)]
    if kind in ("daily", "weekly"):
        early = [i for i, s in enumerate(ep["scenes"]) if s.get("label") in EARLY and not (skip_lead and i == 0)]
        pay = [i for i, s in enumerate(ep["scenes"]) if s.get("label") in PAYDAY and not (skip_lead and i == 0)]
        base = [i for i in order if i not in early and i not in pay]
        order = base[:1] + pay + base[1:2] + early + base[2:]
    return sorted(order[:keep])


def build(episodes: dict, budget: float | None = None, max_extra: int = 3, timing=None, mode=None, extras=True):
    """episodes: kind -> verified episode (produce.py --plan-only output). With "daily" or "weekly" Grix also
    presents his own desk; without one (a raid or news episode on its own) he opens, tosses to that desk and closes.
    timing(beat) -> seconds, when the planner already knows a line's real spoken length (show3d.py); else words/WPS.
    mode: "short" or "long" (default: GOLDCANDLE_LENGTH, else short); budget: seconds to aim for (default: target())."""
    mode = length(mode)
    if mode == "short":
        episodes = short_pick(episodes)
    budget = target(episodes, mode) if budget is None else budget
    timing = timing or (lambda b: seconds(b["voice"]))
    guests = [k for k in ("alert", "news", "raid", "gap") if k in episodes and episodes[k].get("scenes")]
    host_kind = "weekly" if "weekly" in episodes else "daily" if "daily" in episodes else None
    if host_kind is None and not guests:
        raise ValueError("a show needs Grix's daily or weekly episode, or a desk episode for him to toss to")
    host = episodes[host_kind or guests[0]]
    pick = Picker(host.get("key", host.get("date", "")), host_kind or guests[0])
    # Breaking alerts go first; the others follow by how much they matter today.
    def score(k):
        ep = episodes[k]
        if k == "alert": return 99.0
        if k == "news": return 1.5 if len(ep["scenes"]) > 1 else 0.6
        p = pct(ep["scenes"][0].get("metric")); return abs(p) / 40 if p is not None else 0.5
    later = sorted([k for k in guests if k != "alert"], key=score, reverse=True)

    # How many scenes each desk keeps: start full, trim until the estimate fits. Reactions are what make it
    # feel like a team, so they outlast a desk's third story; a guest desk is dropped only as the last resort.
    # An EARLY card (the daily's ALL RULESETS) is one story more, not instead of one; the length budget below still trims.
    early = lambda k: sum(any(s.get("label") in labels for s in episodes[k]["scenes"]) for labels in (EARLY, PAYDAY)) if k in ("daily", "weekly") else 0
    keep = {k: min(len(PRIORITY.get(k, episodes[k]["scenes"])) + early(k), len(episodes[k]["scenes"]), 1 + max_extra + (k == "gap") + early(k)) for k in [host_kind] * bool(host_kind) + guests}
    # aside: one tradeskill line after the first item story; tag: a guest's word back after Grix thanks them; quip: a goblin
    # line when the long show has no aside (show_lines.py, Kevin Dec 22: "more script"). They are the first lines cut.
    flags = dict(react=2, link=True, bridge=True, segments=True, aside=True, tag=True, quip=True, tease=True)
    if mode == "short":   # one story: no segments, bridge or cross-desk link; one reaction if it fits; straight from toss to story
        keep = {k: len(episodes[k]["scenes"]) if (k == "news" and episodes[k].get("full_list")) else min(short_keep(k), len(episodes[k]["scenes"])) for k in keep}
        # quick: the desk's own short reply after Grix's toss (Zip, Mags), so a guest says a word of their own in a Short
        # too (media/ROADMAP.md item 49); cut before the aside when the show runs long.
        flags = dict(react=1, link=False, bridge=False, segments=False, reply=False, aside=True, tag=False, quip=False, quick=True, tease=True)
        if set(keep) == {"news"}:   # item 50: the hook names the post and the hello names Fenwick, so he reads the changes
            flags.update(react=0, toss=False)   # straight away: no "Fenwick?", no "7 changes, Grix" again, no "Noted. Thanks"
        if tight():   # every Short goes the news Short's way: the hello names the guest, who reads the story straight away
            flags.update(react=0, toss=False, quick=False, direct=True)
        if more_info():   # room for the facts: no tradeskill aside, and the shortest hellos of the bank
            flags.update(aside=False, short_open=True)
    elif tight():     # long: one short toss per desk, a reply only with the news count, one reaction, no bridge/link/tag/quip
        flags.update(react=1, link=False, bridge=False, tag=False, quip=False, reply="count")
    if not extras:   # the show with no extra lines at all (test_show_lines.py compares against it)
        flags.update(aside=False, quick=False, quip=False, tag=False, tease=False)
    order_kinds = list(guests)
    show = None
    extras = [f for f in ("tease", "aside", "quick", "quip", "tag") if flags.get(f)]
    keep0 = dict(keep)

    def fitted(show):
        """The extras were cut first; give back each one that still fits now that the show is trimmed, unless a story that
        was cut would fit again without them (a story always comes before an extra line)."""
        for k in [k for k in keep if keep[k] < keep0[k] and k in order_kinds + [host_kind]]:
            keep[k] += 1
            back = _assemble(episodes, host_kind, order_kinds, later, keep, flags, pick)
            keep[k] -= 1
            if sum(timing(b) for b in back["beats"]) <= budget: return show
        for f in extras:
            if flags.get(f): continue
            flags[f] = True
            again = _assemble(episodes, host_kind, order_kinds, later, keep, flags, pick)
            est = sum(timing(b) for b in again["beats"])
            if est <= budget: again["estimate"] = round(est, 1); show = again
            else: flags[f] = False
        return show
    for _ in range(60):
        show = _assemble(episodes, host_kind, order_kinds, later, keep, flags, pick)
        est = sum(timing(b) for b in show["beats"])
        show["estimate"] = round(est, 1)
        if est <= budget:
            return fitted(show)
        live = [k for k in keep if k in order_kinds + [host_kind]]
        over = lambda floor: {k: keep[k] for k in live if keep[k] > floor}
        cut = next((f for f in ("tag", "quip", "quick", "aside", "tease") if flags.get(f)), None)
        if cut:   # the extra lines go before anything that carries news
            flags[cut] = False; continue
        if flags["link"] and est - budget < 3:
            flags["link"] = False; continue
        if flags["segments"] and len(order_kinds) > 1:  # a full house already: the tosses go before anyone's stories
            flags["segments"] = False; continue
        if flags.get("verdicts", 9) > 1:  # Grix keeps his call on the show's first item story; the others go before stories do
            flags["verdicts"] = 1; continue
        if mode == "short" and more_info() and not flags.get("brief") and any(
                brief(episodes[host_kind]["scenes"][i]) != episodes[host_kind]["scenes"][i].get("voice")
                for i in (segment_scenes(host_kind, episodes[host_kind], keep[host_kind]) if host_kind else [])):
            flags["brief"] = True; continue   # a shorter money tip before a whole story goes
        if over(2):
            k = max(over(2), key=lambda k: (keep[k], k == host_kind)); keep[k] -= 1; continue
        if flags["react"] > 1:
            flags["react"] -= 1; continue
        if mode == "short" and flags["react"]:  # a short show keeps its story's figures before Grix's "Thanks, Zip"
            flags["react"] = 0; continue
        if over(1):
            k = max(over(1), key=lambda k: (keep[k], k != host_kind)); keep[k] -= 1; continue
        if flags["link"]:
            flags["link"] = False; continue
        if flags["bridge"]:  # the host's bridge line goes before the last reaction: the banter is the point
            flags["bridge"] = False; continue
        if flags["react"]:
            flags["react"] = 0; continue
        if len(order_kinds) > (0 if host_kind else 1):  # drop the least important guest desk (the breaking alert last)
            drop = min(order_kinds, key=score); order_kinds.remove(drop); later = [k for k in later if k != drop]; continue
        return show
    return show


def _assemble(episodes, host_kind, guests, later, keep, flags, pick):
    host = episodes[host_kind or guests[0]]
    meta_kind = host_kind or guests[0]
    present = list(dict.fromkeys(["grix"] + [DESK[k] for k in (["alert"] if "alert" in guests else []) + later]))
    # Who reads each of the host's stories. The lead is always Grix's, and a desk that already has its own episode in this
    # show (or had its one segment) leaves the story to him.
    idx = segment_scenes(host_kind, host, keep[host_kind]) if host_kind else []
    reader = {}
    for i in idx[1:]:
        a = SEGMENT.get(host["scenes"][i].get("label")) if flags["segments"] else None
        if a and a not in present: reader[i] = a; present.append(a)
    beats = []
    def beat(speaker, voice, shot, role, kind=None, scene=None, partner=None, strap=None, emote=None):
        beats.append(dict(speaker=speaker, voice=voice.strip(), shot=shot, role=role, kind=kind, partner=partner,
                          scene=scene, tone=(scene or {}).get("tone", "gold"), strap=strap))
        if emote: beats[-1]["emote"] = emote

    asided = [False]
    def aside(speaker, scene, kind):
        """One tradeskill line after the show's first item story whose item has a known kind (show_lines.trade)."""
        if asided[0] or not flags.get("aside"): return
        t = L.trade(scene)
        if not t: return
        line = pick("aside-" + t, shorter(LB.merged(LB.asides(t), L.texts(L.ASIDE[t])), "aside")); asided[0] = True
        if beats and beats[-1]["role"] == "verdict": speaker = beats[-1]["speaker"]   # Grix goes on after his own call
        beat(speaker, line, "single", "aside", kind=kind, scene=scene, emote=L.emote_of(L.ASIDE[t], line) or LB.emote("aside", line))

    others = [p for p in present if p != "grix"]
    lead_kind = "alert" if "alert" in guests else meta_kind
    player = "PLAYER NEWS" if host.get("player_news") else None   # what the news desk's straps say on those videos
    line, card = hook(episodes[lead_kind])
    yesterday = host.get("yesterday") if lead_kind == host_kind == "daily" else None
    if yesterday:
        beat("grix", callback(yesterday, pick), "single", "callback", kind=lead_kind, scene=yesterday, strap=yesterday["label"],
             emote={"right": "flex", "wrong": "shrug", "flat": "think"}[yesterday["how"]])
        line = after_callback(line, yesterday, card)
    beat("grix", line, "single", "hook", kind=lead_kind, scene=card, strap=player or STRAP[lead_kind])
    hkey = host.get("day") or host.get("key", host.get("date", ""))   # day: a late show greets the day it is made
    m = lead_mood(card) if card else "gold"
    opens = LB.holiday(hkey) or (LB.merged(LB.opens("reset"), L.RESET_OPEN) if L.is_tuesday(hkey) else   # US weekly reset day
             LB.event_opens(hkey) or   # an in-game event's days (Feast of Winter Veil; ROADMAP W1)
             (COLD_OPEN if not m.startswith(("up", "down")) else LB.opens(m)))
    named = others if (not tight() or not flags.get("toss", True)) else []   # tight long: each toss names its goblin
    direct = bool(flags.get("short_open") or flags.get("direct")) and price_first()   # no hello: see price_first
    if direct: beat("grix", "", "quad", "open", kind=meta_kind, scene=host["scenes"][0], emote="nod")   # its words come last, below
    else: beat("grix", pick("open", shortest(opens) if flags.get("short_open") else shorter(opens, "open")).format(**{"with": (", with " + team_phrase(named)) if named else ""}),
         "quad", "open", kind=meta_kind, scene=host["scenes"][0])
    chosen_items = {}; reacted = [0]; called = set()

    def verdict(desk, scene, aired, lead=""):
        """Grix's call right after the scene it is about (show_verdicts.py): at most one per desk and reader, and no more in
        the show than flags["verdicts"]. Returns True when he said one."""
        if desk in called or len(called) >= flags.get("verdicts", 9): return False
        said = {n for b in beats for n in numbers(b["voice"])} if tight() else set()
        v = V.verdict(desk[0], scene, aired, pick, nth=len(called), prefix=not tight(), avoid=said)
        if not v: return False
        called.add(desk)
        beat("grix", (lead + " " + v.line).strip(), "single", "verdict", kind=desk[0], scene=scene)
        beats[-1]["verdict"] = v.action   # listeners react to the call (show_react.py, ROADMAP item 9)
        if v.rule == "gap_both": beats[-1]["covers"] = [str(s.get("title", "")) for s in (scene, *aired)]   # one call for both items
        return True

    def guest(kind):
        ep = episodes[kind]; a = DESK[kind]
        n = news_count(ep) if kind == "news" and len(ep["scenes"]) > 1 else None
        idx = segment_scenes(kind, ep, keep[kind], skip_lead=n is not None)
        if flags.get("toss", True):
            beat("grix", pick("toss-" + kind, shorter(TOSS[kind], "toss")), "two", "toss", kind=kind, partner=a)
        lead = ep["scenes"][0]
        quick = flags.get("quick") and kind in ("alert", "raid", "gap") and flags.get("toss", True)
        if not flags.get("reply", True) and not quick and (n is None or not flags.get("toss", True)):
            pass   # a short show goes straight from the toss to the story (a news count reply still carries its figure)
        elif flags.get("reply") == "count" and not (kind == "news" and n is not None):
            pass   # tight long show: a reply only when it carries the news count
        elif kind == "news":
            if n is not None:  # "3 changes" is copied from the post's own scene (metric and voice agree)
                beat(a, pick("reply-news", REPLY["news_count"]).format(changes=changes(n)), "two", "reply", kind=kind, partner="grix", scene=lead)
            else:
                beat(a, pick("reply-news0", REPLY["news"]), "two", "reply", kind=kind, partner="grix")
        elif kind == "raid":
            m = raid_price_mood(ep); slot = "raid_down" if m.startswith("down") else "raid_up" if m.startswith("up") else "raid"
            beat(a, pick("reply-raid", REPLY[slot]), "two", "reply", kind=kind, partner="grix", scene=lead)
        else:
            beat(a, pick("reply-" + kind, REPLY[kind]), "two", "reply", kind=kind, partner="grix", scene=lead)
        for j, i in enumerate(idx):
            s = ep["scenes"][i]
            said = unlabel((after_hook(kind, s) if kind == lead_kind and i == 0 and flags.get("after_hook", True) else None) or s["voice"])
            if s.get("label") == "YOUR GOLD": beat("grix", said, "chart", "story", kind=kind, scene=s, strap="YOUR GOLD"); beats[-1]["desk"] = DESK_LABEL["grix"]; continue   # Player News: Grix ends on our own number
            beat(a, said, "single" if j == 0 else "chart", "story", kind=kind, scene=s, strap=(player or STRAP[kind]) if j == 0 else None)
            if player: beats[-1]["desk"] = "NEWS DESK"
            verdict((kind, a), s, [ep["scenes"][x] for x in idx if x != i])
            aside(a, s, kind)
        chosen_items[kind] = items_named(ep, idx)
        story = ep["scenes"][idx[0]]
        if kind == "news" and flags["link"]:
            said = " ".join(ep["scenes"][i]["voice"] for i in idx)
            for other in ("raid", "daily", "weekly"):
                if other in episodes and (other in guests or (host_kind and other == host_kind)):
                    names = items_named(episodes[other], segment_scenes(other, episodes[other], keep.get(other, 1)))
                    hit = next((n for n in names if n in said), None)
                    if hit:
                        who = DESK[other]
                        beat(who, pick("link-" + who, LINK[who]).format(item=hit), "two", "link", kind=kind, partner=a)
                        break
        if flags["react"] > reacted[0]:
            reacted[0] += 1
            mood = "gold" if kind == "news" else "gap" if kind == "gap" else ("raid_" + raid_price_mood(ep)) if kind == "raid" else lead_mood(story)
            line = pick("react-" + kind, shorter(REACT[mood], "react"))
            beat("grix", f"{line} Thanks, {NAMES[a]}.", "two", "react", kind=kind, partner=a, scene=story,
                 emote=L.react_emote(mood))
            if flags.get("tag") and a in L.TAG:   # the guest's word back (long show only)
                tl = pick("tag-" + a, LB.merged(LB.tags(a), L.texts(L.TAG[a])))
                beat(a, tl, "two", "tag", kind=kind, partner="grix", emote=L.emote_of(L.TAG[a], tl) or LB.emote("tag", tl, a))

    if "alert" in guests:
        guest("alert")
    back = ""
    for j, i in enumerate(idx):
        s = host["scenes"][i]; v = unlabel(brief(s) if flags.get("brief") else s["voice"]); a = reader.get(i)
        if host_kind == lead_kind and i == 0 and flags.get("after_hook", True):
            v = after_hook(host_kind, s) or v
        if j == 0 and flags["bridge"] and len(beats) > 2:   # more than the hook and the hello came first
            v = pick("bridge", BRIDGE) + " " + v
        if a:
            beat("grix", (back + " " + pick("segment-" + a, shorter(SEGMENT_TOSS[a], "segment"))).strip(), "two", "toss", kind=host_kind, partner=a)
            beat(a, v, "single", "story", kind=host_kind, scene=s, strap=LABEL_STRAP.get(s.get("label"), SEGMENT_STRAP[a]))
            back = pick("back-" + a, SEGMENT_BACK[a])
        else:
            beat("grix", (back + " " + v).strip(), "single" if j == 0 else "chart", "story", kind=host_kind, scene=s, strap=STRAP[host_kind] if j == 0 else None)
            back = ""
        if verdict((host_kind, a or "grix"), s, [], back):
            back = ""
        if not back:
            aside(a or "grix", s, host_kind)
    for k in later:
        if k in guests:
            guest(k)
    if flags.get("quip") and not asided[0]:   # long show with no item of a known kind: one goblin line before the close
        q = pick("quip", L.texts(L.GOBLIN)); beat("grix", q, "single", "aside", kind=meta_kind, emote=L.emote_of(L.GOBLIN, q))
    team = team_phrase(others) if others else ""
    signs = (LB.day_closes(hkey, L.is_tuesday(hkey)) if direct else None) or LB.event_closes(hkey) or ((SIGN_ONE if len(others) == 1 else SIGN) if others else SIGN_SOLO)   # ROADMAP W1
    question = ask(meta_kind, hkey, beats)
    if question and player: question = ASK["player"]
    beat("grix", pick("sign-ask", question) if question else pick("sign", signs).format(team=team), "quad", "sign", kind=meta_kind)

    tease = ""
    if flags.get("tease") and tease_on() and not yesterday and beats and beats[0]["role"] == "hook" and lead_kind != "news":
        lead_title = str((beats[0].get("scene") or {}).get("title", ""))
        if any(b["role"] == "verdict" and str((b.get("scene") or {}).get("title", "")) == lead_title or lead_title in b.get("covers", ()) for b in beats):
            slot = "raid" if lead_kind == "raid" else "gap" if lead_kind == "gap" else ("down" if m.startswith("down") else "up")
            tease = pick("tease-" + slot, TEASE[slot])
            if not direct:
                beats[0]["tease"] = tease   # show3d.tease_words puts it on screen
                beats[0]["voice"] = beats[0]["voice"] + " " + tease
    if direct:
        room = next(b for b in beats if b["role"] == "open"); guest_name = NAMES[DESK[lead_kind]] if DESK[lead_kind] in others else ""
        if tease: room["voice"] = tease + (f" {guest_name}?" if guest_name else "")
        elif guest_name: room["voice"] = pick("toss-" + lead_kind, shorter(TOSS[lead_kind], "toss"))
        else: beats.remove(room)   # Grix alone, his question already asked or none to ask: straight to the story
    if (episodes.get("raid") or {}).get("raid_on"):
        for b in beats:
            if b.get("kind") == "raid": b["voice"] = not_tonight(b["voice"])
    # Script research idea 3: every line but the hook (whose figure is the card's from frame one) says prices the way
    # people talk; the card keeps them exact. b["written"] keeps the scene's own words.
    # Two prices of one story that rounding would make sound the same are said exactly, whichever lines they are in
    # (Kevin, Dec 25: "some times it moves a couple silver but anchors says twice a gold because of rounding").
    about = lambda b: str((b.get("scene") or {}).get("title") or "")
    told = [(about(b), SM.prices(b["voice"])) for b in beats]
    for k, b in enumerate(beats):
        if b["role"] != "hook":
            said = SM.say(b["voice"], [p for j, (t, ps) in enumerate(told) if j != k and t and t == about(b) for p in ps])
            if said != b["voice"]: b["written"] = b["voice"]; b["voice"] = said
    for b in beats:   # every line names a WoW-style emote the animation can play (show_lines.EMOTES)
        if "emote" not in b:
            e = L.emote_for(b, lead_mood(b["scene"]) if b["role"] == "hook" and b["scene"] else None)
            if e: b["emote"] = e
    ticker = []
    for k in ["alert", host_kind] + later:
        if k and k in episodes and (k == host_kind or k in guests):
            ticker += [t for t in (episodes[k].get("ticker") or []) if t not in ticker]
    # The wire carries the other movers: an item a desk talks about on air is left off it, because the wire and the desk
    # can quote different measures of one item (Flask of Supreme Power: closing price -44% on the daily wire, market price
    # -46% at the raid desk, both true but confusing side by side).
    spoken = {str((b["scene"] or {}).get("title", "")).upper() for b in beats if b["role"] == "story" and b["scene"]}
    ticker = [t for t in ticker if not any(n and str(t[0]).startswith(n + " ") for n in spoken)]
    house = host.get("house")
    if meta_kind == "gap" and not any((b["scene"] or {}).get("label") == "THROUGH BLACKWATER" for b in beats if b["role"] == "story"):
        house = re.sub(r",\s*BLACKWATER\b", "", house or "")   # the bar names only the houses the show prices (P29f)
    return dict(kind="show", host=meta_kind, **({"player_news": True} if player else {}), length="short" if flags.get("reply", True) is False else "long", key=host.get("key"), date=host.get("date"), period=host.get("period"), house=house,
                **({"day_tag": LB.day_tag(hkey, L.is_tuesday(hkey))} if direct and LB.day_tag(hkey, L.is_tuesday(hkey)) else {}),
                **({"calls": host["calls"]} if host.get("calls") and (yesterday or not host.get("yesterday")) else {}),   # judged on air so far, for tomorrow's score (track_record.py)
                snapshot=host.get("snapshot"), source=host.get("source"), type="GOLDCANDLE LIVE",
                desks=[k for k in ["alert", host_kind] + later if k and (k == host_kind or k in guests)],
                anchors=present, ticker=ticker[:12], beats=beats,
                sources={k: episodes[k].get("source") for k in episodes})


def not_tonight(line):
    """A raid prep line for a show that is up when the raid is on or over (media/live_day.py raid_on): the same call without
    "tonight" (Kevin, Dec 24: a late raid prep still goes out)."""
    for a, b in ((r"what tonight needs", "what you need"), (r"tonight's (share|supply)", r"your \1"), (r"for tonight", "for the next raid"),
                 (r"\s*\btonight\b", "")):
        line = re.sub(a, b, line)
    return line


def numbers(text):
    """Numbers as a viewer hears them (digits only; "one hundred" style words come from produce.py itself)."""
    return re.findall(r"\d+(?:[.,]\d+)?", str(text))


def check(show, episodes):
    """Rule 1 guard: every number spoken in the show appears in its verified source scenes (the note counts: it is the card's
    own verified small print, where Grix's calls take a sales-a-day figure from)."""
    corpus = " ".join(f"{s.get('voice', '')} {s.get('metric', '')} {s.get('title', '')} {s.get('note', '')}" for ep in episodes.values() for s in ep["scenes"])
    y = (episodes.get("daily") or {}).get("yesterday")   # the track record's percent, from the two traced prices (track_record.py)
    if y: corpus += f" {y['title']} {round(abs(y['after'] / y['before'] - 1) * 100)}"
    # A rounded price traces to its exact one (idea 3), and so does a percent the card only writes with its sign: the raid
    # bill's note says "−7.6%" and Grix says "about 8 percent" (Jan 1: raid prep stopped on this all afternoon).
    have = set(numbers(corpus)) | set(numbers(SM.rounded(corpus))) | set(numbers(SM.rounded(corpus.replace("%", " percent"))))
    bad = [(b["speaker"], n, b["voice"]) for b in show["beats"] for n in numbers(b["voice"]) if n not in have]
    if bad:
        raise ValueError(f"show says numbers its sources don't: {bad}")
    # Kevin, Dec 23: a news Short that lists changes says every one (media/news.py full_list); one that would drop a change
    # stops the run, so the render alert tells him, instead of posting a Short with changes missing.
    if full_list(episodes) or (set(episodes) == {"news"} and episodes["news"].get("full_list")):
        said = " ".join(b["voice"] + " " + b.get("written", "") for b in show["beats"])
        lost = [sc["voice"][:60] for sc in episodes["news"]["scenes"][1:] if sc.get("voice") and sc["voice"] not in said and SM.say(sc["voice"]) not in said]
        if lost:
            raise ValueError(f"news Short drops listed changes: {lost}")
    return L.check_names(show, episodes)   # and names only what its scenes name (show_lines.py)


if __name__ == "__main__":
    import json, sys, pathlib
    eps = {}
    for f in sys.argv[1:]:
        e = json.loads(pathlib.Path(f).read_text()); eps[e["kind"]] = e
    s = build(eps); check(s, eps)
    for b in s["beats"]:
        print(f"{b['speaker']:8} {b['shot']:6} {b['role']:5} {b['voice']}")
    print("estimate", s["estimate"], "s")
