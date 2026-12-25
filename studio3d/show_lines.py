"""More to say, still nothing made up (Kevin, Dec 22 2026: "more script and maybe ai generated script for free?",
"maybe more animations all in wow reference"). Pure Python, no Blender. Used by show_script.py.

Three new kinds of line, all from fixed, reviewed banks that hold no figures, prices, causes, predictions or advice:

* ASIDE: one tradeskill line after the first item story, picked by what the item is. The kind comes from the game's own
  data, never guessed by a model: the card's `about` line (media/item_info.py copies items.json's class and subclass, such as
  "Flask" or "Herb"), else a plain word in the item's own name ("Elixir of Sages" is an elixir). No kind, no aside.
  "Alchemists, warm up the cauldrons." after a flask story; "Miners, dust off your picks." after an ore.
* TAG: in the long team show, the guest's short word back after Grix thanks them ("Back to my wall!").
* RESET_OPEN: on a Tuesday (the US weekly reset) the hello says so.

Every line also names an EMOTE: a WoW-style emote the anchor can play on that line (cheer, laugh, shrug, point, rub,
bow, flex, wave, salute, nod, clap, think). show_script.py puts it on the beat as `emote`, and tags every other beat with
emote_for(), so the animation side (studio3d/grix_motion.py, stand_wall.py, show_habits.py) can key a move to the line
without reading its words. Original animation only: the names are the common emote words, nothing is copied from the game.

vet() is the gate for any new line, written by a person or by a free AI model (studio3d/script_ai.py): no digits or number
words, no money amounts, no "buy"/"sell" (only Grix's verdicts may advise, from show_verdicts.py's rule table), no causes or
predictions, no Blizzard character names or famous quotes, no proper names outside the reviewed vocabulary, and at most
MAX_WORDS words. check_names() is the show-level half: a line that isn't a verified story may only name items the show's own
scenes name. test_show_lines.py runs both over every bank.
"""
from __future__ import annotations
import re

MAX_WORDS = 10
EMOTES = ("cheer", "laugh", "shrug", "point", "rub", "bow", "flex", "wave", "salute", "nod", "clap", "think")

# Tradeskill of an item, from the game's own kind name (media/item_info.KIND values) or a word of its own name.
TRADE_OF_KIND = {"Potion": "alchemy", "Elixir": "alchemy", "Flask": "alchemy", "Herb": "herb", "Metal & Stone": "mining",
                 "Cloth": "cloth", "Leather": "leather", "Enchanting": "enchanting", "Parts": "engineering",
                 "Explosives": "engineering", "Devices": "engineering", "Elemental": "elemental", "Meat": "cooking",
                 "Food & Drink": "cooking", "Bandage": "firstaid", "Scroll": "scroll"}
TRADE_OF_WORD = [(r"\b(potion|elixir|flask)\b", "alchemy"), (r"\b(ore|bar)\b", "mining"), (r"\b(cloth|bolt)\b", "cloth"),
                 (r"\b(leather|hide)\b", "leather"), (r"\b(dust|essence|shard)\b", "enchanting"),
                 (r"\b(bandage)\b", "firstaid"), (r"\bscroll\b", "scroll")]

# (line, emote). Speaker-neutral: whoever read the story says it. 12 per trade, walked by show_script.Picker.
ASIDE = {
    "alchemy": [("Alchemists, warm up the cauldrons.", "rub"), ("Potion makers, this one's yours.", "point"),
                ("Alchemists, mind your vials.", "nod"), ("Bubbling news for the alchemy lab.", "laugh"),
                ("Alchemists, check your herb pouches.", "point"), ("Raid bags rattle with these.", "shrug"),
                ("Alchemists, keep the fires low and steady.", "nod"), ("The alchemy shelf is talking today.", "think"),
                ("Alchemists, stir with care.", "rub"), ("One for the potion brewers out there.", "salute"),
                ("Alchemists, corks out.", "cheer"), ("The lab is where the action is.", "point")],
    "herb": [("Herbalists, keep your sickles sharp.", "flex"), ("Herb pickers, this one's yours.", "point"),
             ("Herbalists, saddle up.", "salute"), ("Somebody's been picking flowers.", "laugh"),
             ("Herbalists, mind the mobs out there.", "nod"), ("Green fingers, gold pockets.", "rub"),
             ("Herbalists, check your bags.", "point"), ("A flower worth watching.", "think"),
             ("Herbalists, the fields are calling.", "wave"), ("Pickers, this one's for you.", "salute"),
             ("Herb bags at the ready.", "flex"), ("Herbalists, take note.", "nod")],
    "mining": [("Miners, dust off your picks.", "flex"), ("Ore haulers, this one's yours.", "point"),
               ("Miners, check the veins.", "nod"), ("Something shiny from the mines.", "rub"),
               ("Miners, mind the cave-ins.", "laugh"), ("Picks up, miners.", "cheer"),
               ("Smelters, fire up the forge.", "flex"), ("Rock and roll for the miners.", "laugh"),
               ("Miners, keep your lamps lit.", "nod"), ("Straight from the mine cart.", "point"),
               ("Blacksmiths, this one's for your anvils.", "salute"), ("Miners, take note.", "nod")],
    "cloth": [("Tailors, thread your needles.", "rub"), ("Cloth farmers, this one's yours.", "point"),
              ("Tailors, sharpen the shears.", "nod"), ("A stitch in time for the tailors.", "laugh"),
              ("Tailors, check your bags.", "point"), ("Fine news for fine fabric.", "bow"),
              ("Tailors, roll out the bolts.", "flex"), ("Gossip for the sewing circle.", "laugh"),
              ("Tailors, mind the seams.", "nod"), ("Cloth is talking today.", "think"),
              ("One for the tailors out there.", "salute"), ("Tailors, take note.", "nod")],
    "leather": [("Skinners, this one's yours.", "point"), ("Leatherworkers, check your racks.", "nod"),
                ("Skinners, sharpen your knives.", "flex"), ("Tough news for tough hides.", "laugh"),
                ("Leatherworkers, stretch those hides.", "rub"), ("Skinners, the wilds are calling.", "wave"),
                ("A hide worth watching.", "think"), ("Leatherworkers, take note.", "nod"),
                ("Skinners, saddle up.", "salute"), ("One for the tanners out there.", "salute"),
                ("Skinners, check your bags.", "point"), ("Leather is talking today.", "think")],
    "enchanting": [("Enchanters, mind the shimmer.", "rub"), ("Disenchanters, this one's yours.", "point"),
                   ("Enchanters, polish your rods.", "nod"), ("A little sparkle for the enchanters.", "laugh"),
                   ("Enchanters, check your bags.", "point"), ("Magic dust, real gold.", "rub"),
                   ("Enchanters, take note.", "nod"), ("Something glowing on the board.", "think"),
                   ("One for the enchanters out there.", "salute"), ("Enchanters, keep your runes handy.", "flex"),
                   ("Shiny news for the enchanting crowd.", "cheer"), ("Enchanters, the board is glowing.", "point")],
    "engineering": [("Engineers, try not to blow it up.", "laugh"), ("Tinkerers, this one's yours.", "point"),
                    ("Engineers, grab your wrenches.", "flex"), ("Gears are turning for the engineers.", "rub"),
                    ("Engineers, mind your eyebrows.", "laugh"), ("Goblin engineering at its finest.", "bow"),
                    ("Engineers, check your toolkits.", "nod"), ("Boom or bust for the tinkerers.", "shrug"),
                    ("One for the engineers out there.", "salute"), ("Engineers, safety goggles on.", "point"),
                    ("Tinkerers, take note.", "nod"), ("The workshop is buzzing.", "think")],
    "elemental": [("Elemental hunters, this one's yours.", "point"), ("Something stormy on the board.", "think"),
                  ("Elemental farmers, check your bags.", "nod"), ("Handle with care. Very warm.", "laugh"),
                  ("Elemental hunters, take note.", "nod"), ("A little fire and water today.", "shrug"),
                  ("One for the elemental farmers.", "salute"), ("Crafters, this one's elemental.", "point"),
                  ("Elemental hunters, saddle up.", "flex"), ("The elements are restless.", "think"),
                  ("Crafters, mind the sparks.", "rub"), ("Elemental hunters, look sharp.", "nod")],
    "cooking": [("Cooks, fire up the grill.", "rub"), ("Chefs, this one's yours.", "point"),
                ("Cooks, sharpen the cleavers.", "flex"), ("Something sizzling on the board.", "laugh"),
                ("Cooks, check your pantries.", "nod"), ("Hungry raiders, take note.", "point"),
                ("One for the cooks out there.", "salute"), ("Chefs, aprons on.", "cheer"),
                ("The kitchen is busy today.", "think"), ("Cooks, mind the campfire.", "nod"),
                ("A tasty one for the chefs.", "rub"), ("Cooks, take note.", "nod")],
    "firstaid": [("Healers, this one's for your bandages.", "point"), ("First aid fans, take note.", "nod"),
                 ("Wrap it up, medics.", "laugh"), ("One for the bandage makers.", "salute"),
                 ("Medics, check your bags.", "point"), ("First aid is talking today.", "think"),
                 ("Bandage makers, this one's yours.", "point"), ("Medics, roll the linen.", "rub"),
                 ("Patch-up news for the medics.", "nod"), ("Healers, keep your kits full.", "flex"),
                 ("Medics, take note.", "nod"), ("A quiet one for the medics.", "shrug")],
    "cards": [("Card collectors, this one's yours.", "point"), ("Deck builders, check your binders.", "nod"),
              ("A card worth a second look.", "think"), ("Shuffle up, card collectors.", "rub"),
              ("Fortune seekers, mind your decks.", "point"), ("One for the card collectors.", "salute"),
              ("Card players, look sharp.", "nod"), ("A lucky draw for someone.", "laugh"),
              ("Collectors, count your sets.", "rub"), ("Deck builders, take note.", "nod"),
              ("Card sharks, this one's yours.", "laugh"), ("Keep that deck dry, collectors.", "shrug")],
    "scroll": [("Scribes, this one's yours.", "point"), ("A scroll worth reading.", "think"),
               ("Scroll collectors, take note.", "nod"), ("Fine print for the scroll crowd.", "laugh"),
               ("Scribes, check your bags.", "point"), ("One for the scroll readers.", "salute"),
               ("Unroll this one carefully.", "rub"), ("Scribes, ink at the ready.", "flex"),
               ("The scroll shelf is talking.", "think"), ("Scroll fans, look sharp.", "nod"),
               ("A scroll for the satchel.", "shrug"), ("Scribes, take note.", "nod")]}

# A goblin quip when the long show has no trade aside (no figures, no claims about the market).
GOBLIN = [("Every copper counts on this floor.", "rub"), ("A goblin never forgets a price.", "point"),
          ("Gold glitters. Goblins notice.", "rub"), ("The ledger never lies, friend.", "nod"),
          ("Heh. I love this job.", "laugh"), ("Keep your coin purse close.", "point"),
          ("Gnomes build gadgets. Goblins build fortunes.", "flex"), ("Coins in, coins out. That's the floor.", "shrug"),
          ("No haggling on air, please.", "laugh"), ("Mind your pockets, traders.", "point"),
          ("The floor never sleeps, friend.", "nod"), ("A goblin's work is never done.", "shrug")]

# The guest's word back after "Thanks, <guest>." (long team show only).
TAG = {"zip": [("Back to my wall!", "wave"), ("Anytime, Grix!", "cheer"), ("I'll keep watching!", "point"),
               ("More where that came from!", "cheer"), ("Back to the blinking lights.", "wave"),
               ("On to the next one!", "flex"), ("The wall never rests!", "point"), ("Happy to help, Grix!", "salute"),
               ("Eyes on the wall!", "point"), ("Zip, out!", "salute")],
       "mags": [("Back to the bench.", "nod"), ("Raiders, be ready early.", "point"), ("Anytime, Grix.", "nod"),
                ("Guild bank thanks you.", "bow"), ("See you at the raid.", "salute"), ("Tools down. For now.", "shrug"),
                ("The list never ends.", "shrug"), ("Raiders, be ready.", "flex"), ("Bench is clear, Grix.", "nod"),
                ("Mags, signing off.", "salute")],
       "fenwick": [("In my day, the ledger was stone.", "think"), ("Always a pleasure, young Grix.", "bow"),
                   ("Back to my reading.", "nod"), ("Mind the fine print.", "point"), ("The ledger rests.", "nod"),
                   ("Where are my spectacles?", "shrug"), ("Ahem. Quite so.", "nod"), ("Until next time, goblins.", "wave"),
                   ("I've read worse news.", "shrug"), ("Very good, very good.", "clap")]}

RESET_OPEN = ["Reset day on the floor. I'm Grix{with}.", "Fresh week, fresh coin. I'm Grix{with}, on GoldCandle.",
              "It's reset day, goblins. Grix here{with}.", "New week on the trading floor. I'm Grix{with}.",
              "Reset day. Lanterns lit, I'm Grix{with}.", "A brand new week. I'm Grix{with}, live on GoldCandle.",
              "Reset day, traders. This is GoldCandle. I'm Grix{with}.", "The week starts now. I'm Grix{with}."]

# Emote for a beat that has none from a bank: by its role and mood (show_script.lead_mood / raid moods).
EMOTE_BY = {("hook", "up_big"): "point", ("hook", "down_big"): "point", ("open", None): "wave", ("toss", None): "point",
            ("reply", None): "nod", ("react", "up_big"): "cheer", ("react", "up"): "clap", ("react", "down_big"): "shrug",
            ("react", "down"): "shrug", ("react", "gap"): "laugh", ("sign", None): "wave", ("verdict", None): "point",
            ("link", None): "think"}

# ---------------------------------------------------------------------------------------------- the gate for new lines
NUMBER_WORDS = ("two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
                "eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million billion "
                "dozen half double twice triple percent percentage").split()
BANNED = [r"\d", r"\b(%s)\b" % "|".join(NUMBER_WORDS), r"\bone\s+(gold|silver|copper|percent)\b", r"%",
          r"\b(buy|buying|sell|selling|invest\w*|stock up)\b",
          r"\b(because|due to|caused|thanks to the|since the)\b", r"\b(will|gonna|going to|tomorrow|next week|soon|predict\w*)\b",
          r"\b(guarantee\w*|risk-free|real money|cash|dollars?|usd)\b",
          r"time is money",
          # places and things from later expansions, which WoW: Forever (before The Burning Crusade) doesn't have
          r"\b(kezan|bilgewater|outland|northrend|pandaria|draenor|shadowlands|dragon isles|azerite|undermine|kaja'?cola|"
          r"shattrath|dalaran sewers|argus|zandalar|kul tiras|lost isles)\b", r"\b(thrall|jaina|sylvanas|gallywix|gazlowe|revilgaz|arthas|illidan|ragnaros|onyxia(?!'s lair)|nefarian|"
          r"hakkar|c'thun|kel'thuzad|vol'jin|anduin|varian|cairne|baine|garrosh|tyrande|malfurion|khadgar|medivh|chromie|"
          r"rexxar|gelbin|mekkatorque|magni|muradin|bolvar|tirion|uther|kael'thas|deathwing|ysera|alexstrasza|nozdormu)\b"]
_BAN = [re.compile(p, re.I) for p in BANNED]
# Proper names a line may use: the team, the show, the game and its factions, the houses. A model's new name is refused.
VOCAB = {"Grix", "Zip", "Mags", "Fenwick", "GoldCandle", "Blizzard", "WoW", "Forever", "Horde", "Alliance", "Blackwater",
         "Heh", "Ahem", "Oof", "Ouch", "Whoa", "Hmm", "Hrm", "Ooh", "I", "I'm", "I'll", "I've"}
# WoW: Forever places and words a line may name (set in year 25 ADP, before The Burning Crusade; checked Dec 22 against
# warcraft.wiki.gg "World of Warcraft: Forever"): the Steamwheedle Cartel's goblin towns and their zones, the capitals.
LORE = {"Steamwheedle", "Cartel", "Booty", "Bay", "Gadgetzan", "Tanaris", "Ratchet", "Barrens", "Everlook", "Winterspring",
        "Stranglethorn", "Vale", "Orgrimmar", "Undercity", "Ironforge", "Stormwind", "Dalaran", "Azeroth", "Kalimdor", "Hyjal",
        "Merry", "Christmas", "New", "Year", "Valentine's", "Day", "Halloween"}
# Kevin, Dec 22 ("Build the top four", ROADMAP W1 to W4): the in-game Feast of Winter Veil, the three Forever raids by name
# (docs/WOW_FOREVER_CONTEXT.md: Barrow Deeps, Hyjal Summit, Onyxia's Lair and its Drakefire Amulet; the raid's name is
# allowed, the dragon's name alone stays refused above), and the show's own segment names on the straps.
LORE |= {"Winter", "Veil", "Feast", "Barrow", "Deeps", "Summit", "Onyxia's", "Lair", "Drakefire", "Amulet"}
# Hardcore, the ruleset Blizzard opens on Feb 4, 2027 (ROADMAP F1 and W10: its launch week hellos and sign-offs).
LORE |= {"Hardcore"}
# Darkmoon Faire week (ROADMAP W11): the game's own item texts on WoW Forever's auction houses, from Blizzard's item API,
# name it ("Property of the Darkmoon Faire." on the Beasts, Elementals, Portals and Warlords decks; Darkmoon Special
# Reserve, Darkmoon Dog), and Blizzard's own Darkmoon Faire post for the classic game:
# https://worldofwarcraft.blizzard.com/en-gb/news/23302786. Its lines air only on Blizzard-posted Forever dates.
LORE |= {"Darkmoon", "Faire"}
SEGMENT_WORDS = {"Wire", "Guild", "Bank", "Hour", "Ledger", "Workbench"}
VOCAB |= LORE | SEGMENT_WORDS
PLACEHOLDER = re.compile(r"\{(\w+)\}")


def vet(text, placeholders=()):
    """Reasons a candidate line can't air ([] means it may). placeholders: the {names} the line may use."""
    t = str(text or "").strip(); why = []
    if not t: return ["empty"]
    bare = PLACEHOLDER.sub("", t)
    if len(t.split()) > MAX_WORDS: why.append(f"over {MAX_WORDS} words")
    for p in _BAN:
        m = p.search(bare)
        if m: why.append(f"has {m.group(0)!r}")
    bad = [p for p in PLACEHOLDER.findall(t) if p not in placeholders]
    if bad: why.append(f"unknown placeholder {bad}")
    if not re.search(r"[.!?]$", t): why.append("no end punctuation")
    for name in proper_names(bare):
        if name not in VOCAB: why.append(f"names {name!r}")
    return why


def proper_names(text):
    """Capitalised words that don't start a sentence (the names a line uses)."""
    out = []
    for sent in re.split(r"(?<=[.!?:])\s+", str(text).strip()):
        ws = re.findall(r"[A-Za-z][\w'&-]*", sent)
        out += [w for w in ws[1:] if w[0].isupper()]
    return out


def check_names(show, episodes):
    """Show-level guard: a line that isn't a verified story or Grix's verdict names only what the show's scenes name.
    Raises with the offending lines."""
    have = set(VOCAB)
    for ep in episodes.values():
        for s in ep.get("scenes", []) + ([ep["news_lead"]] if ep.get("news_lead") else []):
            for f in ("title", "voice", "label", "about", "strap_title"):
                have.update(re.findall(r"[A-Za-z][\w'&-]*", str(s.get(f) or "")))
    bad = []
    for b in show["beats"]:
        if b.get("role") in ("story", "verdict", "hook"): continue
        extra = [n for n in proper_names(b["voice"]) if n not in have]
        if extra: bad.append((b["speaker"], b["role"], extra, b["voice"]))
    if bad:
        raise ValueError(f"show names things its sources don't: {bad}")
    return True


# ------------------------------------------------------------------------------------------------------------ picking
# The index card names the sector that moved most in its own verified line ("Herbs moved most: down 39 percent.",
# media/produce.py SECTORS); the herb index card is about herbs. Consumables and raid prep have no one trade.
SECTOR_TRADE = {"Herbs": "herb", "Ore": "mining", "Cloth": "cloth", "Leather": "leather", "Enchanting mats": "enchanting",
                "Elemental mats": "elemental"}
CARD = re.compile(r"\b(Ace|Two|Three|Four|Five|Six|Seven|Eight) of (Portals|Beasts|Elementals|Warlords)\b")


def trade(scene):
    """Tradeskill the scene's item belongs to, from the game's own kind name, else its own name; for an index card, the
    sector its own line says moved most. None when unknown."""
    if not scene: return None
    about = str(scene.get("about") or "")
    kind = about.split(" • ")[0].strip()
    if kind in TRADE_OF_KIND: return TRADE_OF_KIND[kind]
    name = str(scene.get("title") or "")
    if scene.get("label") == "MARKET INDEX":
        m = re.search(r"\b(%s) moved most\b" % "|".join(map(re.escape, SECTOR_TRADE)), str(scene.get("voice") or ""))
        return SECTOR_TRADE[m.group(1)] if m else None
    if scene.get("label") == "ALCHEMY MATS" and name == "Herb index": return "herb"
    if CARD.search(name): return "cards"   # a Darkmoon card (Five of Portals), by its own name
    if not (scene.get("item") or scene.get("icon_item") or scene.get("ruleset_item") or _item_label(scene)): return None
    for pat, t in TRADE_OF_WORD:
        if re.search(pat, name, re.I): return t
    return None


ITEM_LABELS = ("TOP GAINER", "TOP FALLER", "RECORD HIGH", "PRICE WATCH", "FLIP OF THE DAY", "TOP CRAFT", "COOLDOWN PICK",
               "ALL RULESETS", "HARDCORE WEEK", "EUROPE", "NEW THIS WEEK", "DARKMOON CARDS", "THROUGH BLACKWATER", "SHOPPING LIST", "BUSIEST")


def _item_label(scene):
    lab = str(scene.get("label") or "")
    return lab.startswith("CHEAPER ON ") or any(lab.startswith(x) for x in ITEM_LABELS)


def is_tuesday(key):
    from datetime import date
    try: return date.fromisoformat(str(key)[:10]).weekday() == 1
    except ValueError: return False


def react_emote(mood):
    """Grix's emote on a reaction. Raid prep is told from the raider's side: falling prices are the good news."""
    raid = {"raid_down_big": "cheer", "raid_down": "clap", "raid_up_big": "shrug", "raid_up": "shrug", "raid_gold": "nod"}
    return raid.get(mood) or EMOTE_BY.get(("react", mood)) or "nod"


def emote_for(beat, mood=None):
    e = EMOTE_BY.get((beat.get("role"), mood)) or EMOTE_BY.get((beat.get("role"), None))
    return e


def texts(bank):
    return [t for t, _ in bank]


def emote_of(bank, text):
    return next((e for t, e in bank if t == text), None)


def all_banks():
    """(slot, [(line, emote)]) for every bank here, for the tests and for script_ai.py's examples."""
    out = [("aside-" + k, v) for k, v in ASIDE.items()] + [("goblin", GOBLIN)] + [("tag-" + k, v) for k, v in TAG.items()]
    out.append(("reset-open", [(t, "wave") for t in RESET_OPEN]))
    return out
