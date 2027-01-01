"""The big line bank and its mix-and-match generator (Kevin, Dec 22 2026: "can we have a massive bank so we dont need to
generate some for years or a script generator?", then "Build it" and "Make sure the goblins make sense accurate,
interesting to listen to and in the world of warcraft universe"). Pure Python, no Blender, no AI model at run time.

How it works
* Parts, not sentences. Each slot (a hello, a handoff, a reply, a reaction, a trade aside, a guest's tag, a sign-off) is
  made of two lists of short, self-contained parts: say a greeting and an identity ("Lanterns are lit in Booty Bay." +
  "I'm Grix{with}."). Every part is a whole sentence, so any pairing reads right. A few hundred parts give several
  thousand lines (count_lines()).
* Every joined line goes through show_lines.vet() (no figures, prices, buy or sell, causes, predictions, Blizzard character
  names, later-expansion places or unknown names) and the old bank rules of test_show_script.py, else it is dropped.
* No repeats: walk() orders a slot's lines so that two lines in a row never share a part, and show_script.Picker walks that
  order one step a day (a week for the weekly shows). A show kind therefore never says the same line twice until it has said
  every line of the slot; test_line_bank.py checks that no slot repeats within 60 days for any show kind, and that the
  hello and the sign-off, said in every show, also never repeat across show kinds within 60 days.

Voices (one each, kept in their own parts)
* Grix, host: smug, warm, a showman who loves a bargain and a shiny coin. Speaks to "goblins" and "traders".
* Zip, alert wall: young, fast, excited; short bursts, exclamation marks.
* Mags, raid desk (he/him): calm, practical raid leader; talks in lists, guild banks and raid nights.
* Fenwick, news desk: ancient, dry, a little vague about his spectacles; remembers how things were done "in my day".

World of Warcraft: Forever, checked Dec 22 against warcraft.wiki.gg "World of Warcraft: Forever" (set in year 25 ADP, before
The Burning Crusade; level 60; Booty Bay to Ratchet and Gadgetzan to Powderfuse Port boats; Dalaran in Alterac Mountains;
Mount Hyjal) and Classic-era geography: the Steamwheedle Cartel's goblin towns Booty Bay (Stranglethorn Vale), Gadgetzan
(Tanaris), Ratchet (the Barrens) and Everlook (Winterspring), whose auction houses are the neutral ones. Lines only name
those places, the professions and the factions, never a character, and never anything from a later expansion (Kezan,
Bilgewater, Outland, Northrend and others are refused by show_lines.vet()).
"""
from __future__ import annotations
import re

import show_lines as L

# ---------------------------------------------------------------------------------------------------- hellos (Grix)
# Greeting by the lead story's mood (show_script.lead_mood: up / down / gold, "_big" folded in), then who he is.
GREET = {
    "up": ["Good news first, goblins.", "Green lights on the board.", "Shiny start today.", "Now that's how a day should start.",
           "Somebody's purse got heavier.", "The coin is flowing.", "A happy floor today.", "Sellers are smiling.",
           "Cheerful board today.", "Booty Bay will like that one.", "The counting house is humming.", "Bright day on the floor.",
           "Gadgetzan is buzzing.", "That's a lively start.", "Lanterns burn brighter today.", "The bell rang early today.",
           "Heh. A good one to open with.", "Somebody tell Ratchet.", "Coins are jingling.", "Big smiles on the floor.",
           "The ledger likes this.", "Fine start, traders.",
           "Up we go, goblins.", "A shiny board today.", "Gold is glinting today.", "Coin purses are bulging.",
           "Heh. I like this board.", "Sellers, this one's for you.", "Even the auctioneers are grinning.", "A bright board, traders.",
           "Good things on the board.", "The vault door is open.", "Cheers from the counting house.", "Ratchet's docks are cheering.",
           "A golden start, goblins.", "Everlook will hear about this.", "The scales tipped up.", "Happy sellers today.",
           "Steamwheedle smiles today.", "Fresh gold on the board.", "Heh. The lanterns look brighter."],
    "down": ["Bargain hunters, gather round.", "Cheaper goods on the board.", "Shoppers, this one's for you.",
             "A softer board today.", "Buyers get a break today.", "Mind your coin purse today.", "A quiet slide on the floor.",
             "Bargain season, goblins.", "Red lights on the board.", "The board dipped.", "Price tags are shrinking.",
             "Not every day shines, traders.", "Heh. Shoppers, wake up.", "Somebody's discount came early.",
             "Gadgetzan shoppers, look sharp.", "A cooler board today.", "Everlook shoppers, listen in.",
             "Easy on the purse today.", "A slow slide on the floor.", "Good day to browse.",
             "Shoppers, bring your bags.", "A gentler board today.", "The scales tipped down.", "Prices took a nap.",
             "Cheaper aisles today, goblins.", "Booty Bay shoppers, listen up.", "Ratchet shoppers, gather round.",
             "Good news for shoppers.", "Heh. Thrifty goblins, rejoice.", "The board cooled off.", "Discounts on the floor.",
             "Bargains in the aisles.", "A dip on the board.", "Shoppers, sharpen your pencils.", "Lighter price tags today.",
             "A soft start, traders.", "Thrifty traders, this is yours.", "The counting house is quiet.", "Sale signs on the floor.",
             "Bargain lanterns are lit."],
    "gold": ["Welcome to the trading floor.", "The boards are lit.", "Coins counted, lanterns lit.",
             "Pull up a stool, traders.", "Another day on the floor.", "Hello from the counting house.",
             "Greetings from the trading floor.", "The market's open, and so are we.", "Gold never sleeps, and neither do we.",
             "Live from the floor.", "Lanterns lit from Booty Bay to Everlook.", "Fresh ledgers, fresh coin.",
             "Welcome back, goblins.", "Steamwheedle's finest, on the air.", "The auctioneers are warmed up.",
             "Grab a seat by the lantern.", "Ink's dry, ledgers open.", "The floor is open.", "Doors open, traders.",
             "Hello, traders.", "Hello, goblins.", "Steamwheedle's floor is open.", "Bells rung, ledgers out.",
             "The counting house is open.", "Gadgetzan to Ratchet, we're live.", "Coins stacked, quills sharp.",
             "Another bell, another board.", "The auctioneers are ready.", "Gather round, traders.", "Ledgers open, goblins.",
             "Fresh from the counting house.", "From the floor to your bags.", "Lanterns on, traders.", "Fresh board, fresh coin.",
             "Step right up, goblins.", "Welcome, coin counters.", "A new board is up.", "Doors open, coin ready.",
             "Counting house news, live.", "Booty Bay to Everlook, hello."]}
IDENT = ["I'm Grix{with}.", "Grix here{with}.", "I'm Grix{with}, on GoldCandle.", "This is GoldCandle. I'm Grix{with}.",
         "I'm Grix{with}, live on GoldCandle.", "It's GoldCandle. Grix here{with}.", "GoldCandle, live. I'm Grix{with}.",
         "You're on GoldCandle. I'm Grix{with}.", "Grix here{with}, on GoldCandle.",
         "On GoldCandle, I'm Grix{with}.", "Grix here{with}, live."]

# Tuesday is the US weekly reset (media/produce.py RESET_WEEKDAY): its greetings replace the mood greeting that day.
GREET["reset"] = ["Reset day, goblins.", "Fresh week, fresh coin.", "It's reset day on the floor.", "New week on the trading floor.",
                  "The week starts now.", "Reset day. Lanterns lit.", "A brand new week, traders.", "Weekly reset, goblins.",
                  "Raid locks are fresh.", "Reset day, traders.", "A new week of coin.", "The weekly bell just rang."]

# Holidays by month and day: greetings only, said instead of the mood greeting. Real-world dates, no claims about
# in-game events (the game's own holidays aren't in our data).
# Dec 24 and 25 greet with the game's own Feast of Winter Veil, not real-world Christmas (Kevin, Dec 22, ROADMAP W1).
HOLIDAY = {"12-24": ["Winter Veil eve, goblins.", "Winter Veil eve on the floor.", "Stockings hung on the counting house."],
           "12-25": ["Happy Winter Veil, goblins.", "Feast of Winter Veil on the floor.", "Winter Veil lanterns are lit, traders."],
           "12-31": ["Last day of the year, goblins.", "Year's end on the trading floor.", "One more ledger before midnight."],
           "01-01": ["Happy New Year, goblins.", "A brand new year of coin.", "New year, new ledger."],
           "02-14": ["Happy Valentine's Day, traders.", "A floor full of love today.", "Roses are red, gold is gold."],
           "10-31": ["Happy Halloween, goblins.", "Spooky day on the floor.", "Mind the ghosts in the vault."]}

# What such a day is called on the show's date line, and its goodbye (Jan 1, ROADMAP P30b: no hello on any Short, so the day
# is said where it costs no second of the price). At most three words, before the usual call to subscribe.
DAY_TAG = {"12-24": "WINTER VEIL EVE", "12-25": "WINTER VEIL", "12-31": "YEAR'S LAST DAY", "01-01": "NEW YEAR'S DAY",
           "02-14": "VALENTINE'S DAY", "10-31": "HALLOWEEN"}
DAY_CLOSE = {"12-24": ["Winter Veil eve.", "Hang the stockings."], "12-25": ["Happy Winter Veil.", "Feast well, goblins."],
             "12-31": ["See you next year.", "Goodbye, old ledger."], "01-01": ["Happy New Year.", "New year, goblins."],
             "02-14": ["Happy Valentine's Day.", "Hearts and coin."], "10-31": ["Happy Halloween.", "Mind the ghosts."]}
RESET_TAG, RESET_CLOSE = "RESET DAY", ["Happy reset day.", "Fresh week, goblins.", "Good luck this week."]
EDGE_TAG = {("winter-veil", "first"): "WINTER VEIL STARTS", ("winter-veil", "last"): "WINTER VEIL ENDS",
            ("darkmoon-faire", "first"): "FAIRE OPENS", ("darkmoon-faire", "last"): "FAIRE'S LAST DAY"}
EDGE_CLOSE = {("winter-veil", "first"): ["Winter Veil begins."], ("winter-veil", "last"): ["So long, Winter Veil."],
              ("darkmoon-faire", "first"): ["The Faire's open."], ("darkmoon-faire", "last"): ["Faire's last day."]}

# In-game events (Kevin, Dec 22: "Build the top four", ROADMAP W1): for the event's days the hello and the sign-off come
# from its own lists, after a holiday and the Tuesday reset hello. Feast of Winter Veil in WoW: Forever runs Dec 15 to
# Jan 2 (reported by Warcraft Tavern, Dec 15 2026; Blizzard's own Winter Veil post gives Dec 15 to Jan 2 for the main
# game). A later event goes in only once Blizzard posts its dates. (name, first day, last day as MM-DD; a span may cross
# the new year.)
EVENTS = [("winter-veil", "12-15", "01-02"),
          # Hardcore's launch week (ROADMAP W10, with F1): Blizzard opens the Hardcore ruleset in WoW: Forever on
          # Feb 4, 2027 at 3 PM PST, after that day's shows, so its week runs from the Feb 5 show to the Feb 11 one. A
          # one-time span: its days carry the year (YYYY-MM-DD) and match only that year.
          ("hardcore", "2027-02-05", "2027-02-11")]


def _calendar_spans(event_id, path=None):
    """(event, first day, last day) for each span the shared event calendar (src/data/events.json, ROADMAP F4) gives an
    event, only spans with a Blizzard source. A missing or broken file gives none, so the show never depends on it."""
    import json, os, pathlib
    if os.environ.get("GOLDCANDLE_DARKMOON", "").strip().lower() in ("off", "0", "false", "no") and event_id == "darkmoon-faire":
        return []
    path = path or pathlib.Path(__file__).resolve().parent.parent / "src" / "data" / "events.json"
    try: events = json.loads(pathlib.Path(path).read_text(encoding="utf-8")).get("events") or []
    except (OSError, ValueError): return []
    out = []
    for e in events:
        if not isinstance(e, dict) or e.get("id") != event_id: continue
        for sp in e.get("spans") or []:
            a, b = str((sp or {}).get("start", "")), str((sp or {}).get("end", ""))
            if (sp or {}).get("source") and len(a) == len(b) == 10 and a <= b: out.append((event_id, a, b))
    return out


# Darkmoon Faire week (ROADMAP W11): its hellos and sign-offs air only on the days the shared calendar gives it, and the
# calendar takes a span only from Blizzard's own post. On 23 Dec 2026 Blizzard has posted no WoW Forever Faire dates, so
# the calendar has none and these lines never air yet: the hook is ready for the day a Blizzard span is added.
# GOLDCANDLE_DARKMOON=off leaves them out.
EVENTS += _calendar_spans("darkmoon-faire")
EVENT_GREET = {"winter-veil": [
    "Happy Winter Veil, goblins.", "Winter Veil lanterns are lit, traders.", "Feast of Winter Veil on the floor.",
    "Snow on the docks, gold on the board.", "Even Everlook is merry this week.", "Stockings hung on the vault door.",
    "Winter Veil shoppers, gather round.", "Holly on the counter, coin in the till.", "Ratchet's docks wear ribbons today.",
    "Gadgetzan has snow? Heh. In my dreams.", "Winter Veil cheer from the counting house.", "Ribbons on every crate today.",
    "Booty Bay hung its winter lanterns.", "Gifts wrapped, ledgers open.", "Cozy by the counting house fire."],
    # No market claims: the HARDCORE WEEK card (media/hardcore.py) says what moved, from verified prices.
    "hardcore": [
    "Hardcore week on the floor, goblins.", "One life, one ledger. Hardcore week.", "Hardcore is open, traders.",
    "Fresh Hardcore market, fresh ledger.", "Hardcore week. Tread carefully, goblins.", "Hardcore traders, welcome in.",
    "One life to live, coin to count.", "Hardcore week, and the counter is busy.", "New Hardcore realm, new ledger.",
    "Brave goblins only. Hardcore week.", "Hardcore week at the counting house.", "Careful out there. It's Hardcore week.",
    "Hardcore is live, ledgers ready.", "No second chances. Hardcore week.", "Welcome, Hardcore heroes."],
    # No market claims: the DARKMOON CARDS card (media/darkmoon.py) says the prices, from verified data.
    "darkmoon-faire": [
    "Darkmoon Faire week, goblins.", "The Darkmoon Faire is in town.", "Faire week on the trading floor.",
    "Tents up, the Darkmoon Faire is here.", "Darkmoon Faire week. Mind your cards.", "Card collectors, it's Faire week.",
    "Faire lanterns are lit, traders.", "Step right up, it's Darkmoon week.", "Darkmoon week at the counting house.",
    "The Faire rolled in, ledgers ready.", "Darkmoon week. Decks on the counter.", "Fortune tellers and traders, welcome.",
    "Darkmoon Faire week, coin in hand.", "Faire week, and the cards are out.", "Welcome to Darkmoon week, traders."]}
# Two words at most: the whole sign-off stays 5 to 7 words with the call to subscribe (MAX and _ok's close rule).
EVENT_CLOSE = {"winter-veil": [
    "Feast well.", "Warm feasting.", "Stay cozy.", "Snowy coins.", "Gifts wrapped.", "Merry feasting.", "Happy feasting.",
    "Stay warm.", "Ribbons on.", "Mugs up.", "Snow's falling.", "Hearth's lit.", "Scarves on.",
    "Cocoa's ready.", "Sing loudly.", "Lanterns bright.", "Mittens on.",
    "Warm wishes.", "Snowball ready.", "Bundle up."],
    "hardcore": ["Stay alive.", "Play safe.", "Tread carefully.", "Live long.", "Stay healthy.", "Don't die.",
                 "Survive, goblins.", "Careful now.", "Stay sharp.", "One life.", "Eyes open.", "Bandages ready.", "Shields up.",
                 "Keep breathing.", "Steady now.", "Potions handy.", "No heroics.",
                 "Breathe, goblins.", "Armor on."],
    "darkmoon-faire": ["Shuffle well.", "Lucky draws.", "Cards ready.", "Card luck.", "Deal well.", "Happy collecting.",
                       "Draw well.", "Fortune favors.", "Good fortune.", "Tickets ready.", "Tents glowing.", "Decks stacked.",
                       "Cards close.", "Fair winds.", "Luck's calling.", "Music's playing.", "Step lightly.", "Keep shuffling.", "Full houses.", "Wild cards."]}

# ---------------------------------------------------------------------------------------------- sign-offs (Grix, short)
# 5 to 7 words, "subscribe" and "WoW Forever deals" (ROADMAP item 36), about 2 s.
CLOSE_PRE = ["Lanterns down.", "Coins counted.", "Grix out.", "Ledger closed.", "That's the floor.", "Safe travels.",
             "Mind your purses.", "Till next bell.", "Heh. Off you go.", "Doors closing.", "Floor's closing.",
             "Counting house shut.", "Lights out, traders.", "Gold awaits.", "Until tomorrow.", "Pockets full?",
             "Bell's ringing.", "See you, goblins.", "Shop smart.", "Stay shiny.", "Ledgers shut.", "Bags packed.",
             "Purses closed.", "Quills down.", "Vault locked.", "Scales resting.", "Lights dimmed.", "Bell rung.",
             "Floor's quiet.", "Heh. Goodnight.", "Till next time.", "Count carefully.", "Keep it shiny.", "Stay thrifty.",
             "Shine on.", "Coin awaits.", "Farewell, traders.", "Bye, goblins.", "Cheers, traders.", "Off we go.",
             "Mind the coin.", "Safe flying.", "Happy hunting.", "Happy trading.", "Trade well.", "Good hunting.",
             "That's all.", "Doors locked.", "Lanterns out.", "Chests closed.", "Ink's dry.", "Boards dark.",
             "Bags full?", "Gold counted.", "Grix signing off.", "Steamwheedle out.", "Booty Bay out.", "Gadgetzan out.",
             "Ratchet out.", "Everlook out.", "Stay sharp.", "Heh. Toodles.", "Catch you later.", "Ta-ta, traders.",
             "Hold tight.", "Keep counting.", "Polish your coins.", "Farewell.", "Toodles.", "Cheers.", "Onward.",
             "Goodnight.", "Bye-bye.", "Adieu.", "Later, goblins.", "Off to market.", "Done.", "Dismissed.", "Closing time.",
             "Shiny dreams.", "Sleep tight.", "Pockets closed.", "Coins stacked.", "Tally done.", "Market's closed.",
             "Bell's rung.", "Off to count.", "Keep shining.", "Heh. Bye."]
CLOSE_CTA = ["Subscribe for WoW Forever deals.", "More WoW Forever deals? Subscribe.", "Subscribe: daily WoW Forever deals.",
             "Want WoW Forever deals? Subscribe.", "WoW Forever deals? Hit subscribe.", "Subscribe for more WoW Forever deals.",
             "Subscribe for daily WoW Forever deals."]

# --------------------------------------------------------------------------------------------- handoffs (Grix to a desk)
TOSS_LEAD = {
    "alert": ["Breaking news first.", "Hold everything.", "The wall is blinking.", "An alarm just rang.", "Quick one first.",
              "Over to the Gadgetzan Wire.", "Fresh on the Gadgetzan Wire.", "The Gadgetzan Wire is buzzing.",
              "Something's moving.", "The bell's clanging.", "Stop the presses.", "Zip's waving again.", "Lights on the wall.",
              "Fresh off the wire.", "Heads up, traders."],
    "raid": ["Raid night shopping.", "Guild bank check.", "Raiders, gather round.", "Over to the raid desk.", "Flasks and potions.",
             "Raid prep time.", "Big raid ahead.", "Shopping list time.", "Raiders, listen up.", "Bags and bandoliers.",
             "The guild bank is waiting.", "Before the raid.",
             "Guild Bank Hour.", "Time for Guild Bank Hour.", "Onyxia's Lair raiders, listen up.", "Hyjal Summit crews, gather round.",
             "Barrow Deeps teams, this one's yours."],
    "news": ["News from Blizzard.", "Blizzard posted.", "The news desk is up.", "Fresh ink from Blizzard.", "Time for the news.",
             "A new post went up.", "Word from Blizzard.", "Over to the news desk.", "Paper's in.", "Bulletin time.",
             "The scroll arrived.", "Something official."],
    "gap": ["Every house, one wall.", "Faction check.", "Horde, Alliance, Blackwater.", "Same goods, different prices.",
            "Let's compare the houses.", "Over to the wall.", "Side by side now.", "Gap hunting time.",
            "Shop around, they say.", "Across the factions.", "Let's line them up.", "Check both sides.",
            "Across the counter now.", "Both sides of the counter.", "Horde coin, Alliance coin."]}
TOSS_ASK = {
    "alert": ["Zip, what's moving?", "Zip?", "Zip, talk to me.", "Zip, what've we got?", "Go ahead, Zip.", "Zip, what is it?",
              "Zip, what caught your eye?", "Zip, you're up.", "Zip, what's on the wall?", "What's jumping, Zip?"],
    "raid": ["Mags, what's on the list?", "Mags?", "Mags, take it.", "Go ahead, Mags.", "Mags, how's it looking?",
             "Mags, what are raiders paying?", "Mags, read us the list.", "What's the word, Mags?", "Mags, you're up.",
             "Mags, what's on the shelf?"],
    "news": ["Fenwick?", "Fenwick, what did they say?", "Fenwick, take it away.", "Fenwick, you've read it?",
             "Go ahead, Fenwick.", "Fenwick, what's new?", "Fenwick, give us the news.", "Fenwick, spectacles on.",
             "What's the word, Fenwick?", "Fenwick, you're up."],
    "gap": ["Zip, where's the gap?", "Zip?", "Zip, who's cheaper?", "Zip, show me.", "Go ahead, Zip.", "Zip, line them up.",
            "Zip, where's the bargain?", "Zip, you're up.", "Zip, which side?", "Zip, what's the split?"]}

# ------------------------------------------------------------------------------------------- replies (desk back to Grix)
# Each desk's own voice. They tease the story, never say it: no figures (the news count reply stays in show_script).
REPLY_A = {
    "alert": ["Big one!", "Hot off the wire!", "On it!", "Look at this one!", "Fresh on the wall!", "Here it comes!",
              "Just came in!", "Hang on to your coins!", "This one's lively!", "All set!", "Whoa, check this!", "Wall's lit up!",
              "Ooh, a good one!", "Couldn't wait to show you!", "Right here!"],
    "gap": ["All three boards are up.", "Houses lined up.", "Boards are up.", "Side by side now.", "Wall's ready.",
            "Both counters lit up!", "Horde side, Alliance side, ready!",
            "Here's the split.", "Comparing now.", "Got the factions here.", "Three houses, ready.", "Lined up and lit."],
    "raid": ["Right here.", "List's ready.", "Here we go.", "All written down.", "Ready when you are.", "Got it.",
             "Onyxia's Lair list is ready.", "Barrow Deeps bags are counted.", "Hyjal Summit list is up.",
             "Bench is set.", "The list is long.", "Checked it twice.", "Guild bank's open.", "Bags are counted.",
             "Raid notes are ready.", "Flasks lined up.", "Supplies counted.", "Shelf is checked."],
    "raid_down": ["Good news for raiders.", "Cheaper night.", "Easier on the guild bank.", "Raiders will like this.",
                  "A kinder bill tonight.", "Lighter shopping bag.", "Happy raiders tonight.", "Good night to shop.",
                  "The guild bank can relax.", "A gentle bill.", "Good shopping tonight.", "The list got cheaper.",
                  "Raiders will cheer."],
    "raid_up": ["Bring gold.", "Pricier night.", "Heavier bill tonight.", "Raiders will feel this one.",
                "The guild bank won't like this.", "Costly night.", "Deep pockets tonight.", "A pricey list.",
                "Brace the guild bank.", "Count your coins tonight.", "The list got pricey.",
                "Raiders will grumble."],
    "news": ["Fresh from Blizzard.", "Just read it.", "Got the post here.", "Hot off the scroll.", "Here's the word.",
             "Blizzard spoke.", "Read it twice.", "In front of me.", "The ink's still wet.", "I read it so you needn't.",
             "Squinted at every word.", "Read it by candlelight."]}
REPLY_B = {"alert": ["Grix!", "boss Grix!"], "gap": ["Grix.", "boss Grix."], "raid": ["Grix."],
           "raid_down": ["Grix."], "raid_up": ["Grix."], "news": ["Grix.", "young Grix."]}

# --------------------------------------------------------------------------------------------- reactions (Grix, then "Thanks, X.")
REACT_A = {"up_big": ["Heh.", "Whoa.", "Ooh.", "Well, well.", "Would you look.", "Wow."],
           "up": ["Heh.", "Nice.", "Not bad.", "Well.", "Good.", "Ooh."],
           "down_big": ["Oof.", "Ouch.", "Yikes.", "Well, well.", "Whoa.", "Hmm."],
           "down": ["Hmm.", "Noted.", "Well.", "Heh.", "Oh."],
           "gold": ["Heh.", "Hmm.", "Noted.", "Good.", "Ah."],
           "gap": ["Heh.", "Ha.", "Well, well.", "Would you look.", "Ooh."],
           "raid_down_big": ["Heh.", "Good.", "Well, well.", "Ha.", "Nice."],
           "raid_down": ["Good.", "Noted.", "Heh.", "Nice.", "Ah."],
           "raid_up_big": ["Oof.", "Ouch.", "Yikes.", "Whoa.", "Hmm.", "Well, well."],
           "raid_up": ["Hmm.", "Noted.", "Well.", "Oof.", "Ah."],
           "raid_gold": ["Noted.", "Good.", "Hmm.", "Heh.", "Well."]}
REACT_B = {"up_big": ["Somebody's having a good day.", "That's a jump.", "That one's running.", "Look at it go.",
                      "That's a climb.", "Somebody's smiling tonight.", "That took off.", "Booty Bay felt that one.",
                      "Sellers, rejoice.", "The board is glowing.", "That's a rocket.", "Somebody tell the cartel.",
                      "That's a leap.", "Up and away."],
           "up": ["A little climb.", "Going up.", "Small step up.", "Moving up, then.", "A bit higher, then.", "Up it goes.",
                  "A gentle rise.", "Climbing a little.", "Steady upward.", "Every copper counts."],
           "down_big": ["That's a big drop.", "Cheaper for buyers, then.", "That's a tumble.", "Down it went.", "Big slide, that.",
                        "Buyers will notice that.", "That fell hard.", "Shoppers, wake up.", "A steep slide.",
                        "Somebody's purse is lighter.", "Straight down the well.", "Bargain alert."],
           "down": ["A little cheaper, then.", "A small dip.", "Slipping a bit.", "Down a touch.", "A bit lower, then.",
                    "Easing off.", "A small slide.", "Down a little.", "A softer price.", "Shoppers, take note.",
                    "A quiet dip.", "Cheaper by a hair.", "Buyers, take a look.", "A gentle slide."],
           "gold": ["Good to know.", "Interesting.", "Worth knowing.", "Useful.", "Glad we checked.", "Good to have.", "Handy.",
                    "That's one for the ledger.", "Into the ledger it goes.", "Duly noted.", "Now we know.",
                    "Write that down, goblins.", "Good to see."],
           "gap": ["Same goods, different prices.", "A goblin loves a gap.", "Pays to check both sides.", "The houses never agree.",
                   "That's why we check.", "Funny old market.", "The neutral house takes its cut.", "Shop around, they say.",
                   "Every faction has its price.", "Gadgetzan would approve.", "Steamwheedle loves a split.",
                   "Booty Bay would be proud.", "Different house, different price.",
                   "Horde coin, Alliance coin, same shine.", "Steamwheedle doesn't pick sides.", "Goblins trade with both sides.",
                   "Both counters, one cartel.", "Blackwater sits in the middle.", "A goblin serves every faction."],
           "raid_down_big": ["Cheaper raid night, then.", "Raiders keep more gold tonight.", "A kind night for the guild bank.",
                             "Happy raiders, then.", "The guild bank can breathe.", "Good night to be a raider.",
                             "Fill those bags, raiders.", "Lighter raid bill, then.", "Raid night on a budget.",
                             "The guild bank smiles.", "Pack extra flasks, raiders.", "Cheap courage tonight.",
                             "Raiders, rejoice.", "Your guild master will be pleased."],
           "raid_down": ["A little cheaper for raiders.", "A bit easier on raiders.", "Raiders save a little.",
                         "Small relief for raiders.", "A touch easier, then.", "Kinder on the guild bank.",
                         "A few coins saved.", "Slightly lighter bags.", "The guild bank sighs.", "A small break, raiders.",
                         "Every copper helps, raiders.", "Gentle on the purse."],
           "raid_up_big": ["Pricier raid night, then.", "Heavy night for the guild bank.", "Raiders pay up tonight.",
                           "The guild bank groans.", "Big bill for raiders.", "Deep pockets tonight, raiders.",
                           "Costly raid night, then.", "Brace yourselves, raiders.", "Empty the guild bank, then.",
                           "Raiders, check your purses.", "That's a steep shopping list."],
           "raid_up": ["A bit pricier for raiders.", "A touch pricier, then.", "Slightly heavier bill.",
                       "Raiders pay a little more.", "A bit more for the guild bank.", "Small bump for raiders.",
                       "Count your copper, raiders.", "A few coins more.", "The guild bank winces.", "Mind the raid budget.",
                       "A heavier purse needed.", "Raiders, dig a little deeper."],
           "raid_gold": ["Good to know.", "Worth knowing.", "Handy for raiders.", "Raiders, take note.", "Into the raid notes.",
                         "Steady raid night.", "The guild bank shrugs.", "Same old shopping list.", "Raiders, carry on.",
                         "Nothing to fear tonight.", "Flasks as usual.", "Business as usual."]}

# -------------------------------------------------------------------------------------- trade asides (Grix, after his call)
# Who he speaks to, then what he tells them: any pairing within a trade reads right.
ASIDE_WHO = {"alchemy": ["Alchemists,", "Potion brewers,", "Flask makers,", "Lab goblins,"],
             "herb": ["Herbalists,", "Herb pickers,", "Flower hunters,"],
             "mining": ["Miners,", "Ore haulers,", "Pick swingers,", "Prospectors,"],
             "cloth": ["Tailors,", "Cloth farmers,", "Stitchers,"],
             "leather": ["Skinners,", "Leatherworkers,", "Tanners,"],
             "enchanting": ["Enchanters,", "Disenchanters,", "Rune scribblers,"],
             "engineering": ["Engineers,", "Tinkerers,", "Gadgeteers,"],
             "elemental": ["Elemental hunters,", "Crafters,", "Spark chasers,"],
             "cooking": ["Cooks,", "Chefs,", "Campfire cooks,"],
             "firstaid": ["Medics,", "Bandage makers,", "Healers,"],
             "scroll": ["Scroll readers,", "Scribes,", "Scroll collectors,"],
             "cards": ["Card collectors,", "Deck builders,", "Fortune seekers,", "Card sharks,"]}
ASIDE_DO = {"alchemy": ["warm up the cauldrons.", "mind your vials.", "check your herb pouches.", "stir with care.",
                        "corks out.", "this one's yours.", "keep the fires steady.", "polish the glassware.",
                        "the lab is calling.", "count your empty vials."],
            "herb": ["keep your sickles sharp.", "saddle up.", "mind the mobs out there.", "check your bags.",
                     "the fields are calling.", "this one's yours.", "watch for the flowers.", "keep your gloves handy.",
                     "Stranglethorn is waiting.", "pack an extra bag.", "pick carefully.", "the meadows are blooming."],
            "mining": ["dust off your picks.", "check the veins.", "mind the cave-ins.", "keep your lamps lit.",
                       "this one's yours.", "the forges are hungry.", "sharpen your picks.", "the mines are calling.",
                       "check your bags.", "watch your toes."],
            "cloth": ["thread your needles.", "sharpen the shears.", "roll out the bolts.", "mind the seams.",
                      "this one's yours.", "check your bags.", "warm up the looms.", "count your spools.", "press your seams.", "measure twice."],
            "leather": ["sharpen your knives.", "stretch those hides.", "the wilds are calling.", "this one's yours.",
                        "check your racks.", "check your bags.", "saddle up.", "oil the tanning racks.", "scrape those hides.", "watch for wolves."],
            "enchanting": ["mind the shimmer.", "polish your rods.", "this one's yours.", "keep your runes handy.",
                           "check your bags.", "the board is glowing.", "mind the sparkle.", "dust your workbench.", "steady your rods.", "the runes are humming."],
            "engineering": ["try not to blow it up.", "grab your wrenches.", "mind your eyebrows.", "safety goggles on.",
                            "this one's yours.", "check your toolkits.", "the workshop is buzzing.", "keep the sparks low.", "tighten the bolts.", "mind the fuses."],
            "elemental": ["this one's yours.", "handle with care.", "check your bags.", "mind the sparks.",
                          "look sharp.", "the elements are restless.", "keep a steady hand.", "stay grounded.", "keep it bottled.", "careful with that spark."],
            "cooking": ["fire up the grill.", "sharpen the cleavers.", "check your pantries.", "aprons on.",
                        "this one's yours.", "mind the campfire.", "the kitchen is busy.", "salt the pots.", "taste as you go.", "mind the spice."],
            "firstaid": ["roll the linen.", "keep your kits full.", "this one's yours.", "check your bags.",
                         "wrap it up.", "patch-up time.", "mind the knots.", "stock the satchel.", "clean hands, please.", "wrap them snug."],
            "cards": ["this one's yours.", "shuffle your decks.", "check your binders.", "count your sets.",
                      "mind the corners.", "keep your decks dry.", "look sharp.", "check your bags.", "sort your suits.",
                      "the deck is calling."],
            "scroll": ["this one's yours.", "unroll it carefully.", "ink at the ready.", "check your bags.",
                       "mind the fine print.", "look sharp.", "keep them dry.", "read before you use.", "roll them tight.", "store them flat."]}

# ------------------------------------------------------------------------------------------- guest tags (after "Thanks, X.")
TAG_A = {"zip": ["Back to my wall!", "Anytime, boss!", "On to the next one!", "Happy to help!", "Zip out!",
                 "Eyes on the wall!", "Gotta run!", "Back to the blinking!", "That was fun!", "More soon!", "Zoom!",
                 "Wall's waiting!", "Yes, boss!", "Watching it all!"],
         "mags": ["Back to the bench.", "Anytime, Grix.", "Tools down.", "Bench is clear.", "Mags out.",
                  "The list never ends.", "Raiders, be ready.", "See you at the raid.", "Back to the guild bank.",
                  "Good luck, raiders.", "Pack your bags.", "Bench is calling.", "Steady on.",
                  "See you in Barrow Deeps.", "Hyjal Summit awaits.", "Amulets on, raiders.", "Fire resistance for the Lair.",
                  "Drakefire Amulet ready?", "The Lair runs hot."],
         "fenwick": ["Always a pleasure.", "Back to my reading.", "Ahem. Quite so.", "Very good, very good.",
                     "Until next time, goblins.", "The ledger rests.", "Mind the fine print.", "Where are my spectacles?",
                     "Back to my scrolls.", "Hmm, yes, quite.", "Off to the archive.", "Splendid, my boy.", "Quite the day."]}
TAG_B = {"zip": ["", "The wall never rests!", "Keep watching!", "Lights still blinking!", "So much to watch!"],
         "mags": ["", "Guild bank thanks you.", "Bags packed.", "Raid night awaits.", "Flasks first."],
         "fenwick": ["", "In my day, the ledger was stone.", "I've read worse news.", "Now, where was I?",
                     "Back in my day, gold was heavier."]}

# ------------------------------------------------------------------------------------- parts added later (free AI or a person)
# studio3d/line_parts_extra.json: {"<part>": [part, ...]}, written by `script_ai.py vet --part ... --save` after the gate;
# reviewed in a pull request like any code. PARTS names each list a part may join, with its partners and its slot rules.
import json as _json, pathlib as _pathlib
EXTRA_FILE = _pathlib.Path(__file__).with_name("line_parts_extra.json")


def parts():
    """{part name: (the list it extends, its partner list, slot, side)}; side 'a' goes first in a line, 'b' second."""
    out = {}
    for m in GREET: out[f"greet.{m}"] = (GREET[m], IDENT, "open", "a")
    out["ident"] = (IDENT, GREET["gold"], "open", "b")
    out["close_pre"] = (CLOSE_PRE, CLOSE_CTA, "close", "a")
    for d in TOSS_LEAD: out[f"toss_lead.{d}"] = (TOSS_LEAD[d], TOSS_ASK[d], "toss", "a")
    for d in TOSS_ASK: out[f"toss_ask.{d}"] = (TOSS_ASK[d], TOSS_LEAD[d], "toss", "b")
    for r in REPLY_A: out[f"reply.{r}"] = (REPLY_A[r], None, "reply", "a")
    for m in REACT_A: out[f"react_a.{m}"] = (REACT_A[m], REACT_B[m], "react", "a")
    for m in REACT_B: out[f"react_b.{m}"] = (REACT_B[m], REACT_A[m], "react", "b")
    for t in ASIDE_WHO: out[f"aside_who.{t}"] = (ASIDE_WHO[t], ASIDE_DO[t], "aside", "a")
    for t in ASIDE_DO: out[f"aside_do.{t}"] = (ASIDE_DO[t], ASIDE_WHO[t], "aside", "b")
    for g in TAG_A: out[f"tag_a.{g}"] = (TAG_A[g], [x for x in TAG_B[g] if x], "tag", "a")
    for g in TAG_B: out[f"tag_b.{g}"] = (TAG_B[g], TAG_A[g], "tag", "b")
    return out


def part_fits(name, text):
    """Reasons a new part can't join its list ([] = it may): the gate on the part, then on the lines it makes with its
    partners; at least half of those lines must pass (the rest are simply never made)."""
    lst, partners, slot, side = parts()[name]
    t = str(text).strip(); ph = ("with",) if slot == "open" else ()
    if not t: return ["empty"]
    if t in lst: return ["already in the bank"]
    if slot == "reply":
        line = t.rstrip("!.") + ", Grix" + (t[-1] if t[-1] in "!." else ".")
        return [] if _ok("reply", line) else ["the line it makes doesn't pass"]
    why = L.vet(t, ph)
    if why: return why
    made = [((t + " " + q) if side == "a" else (q + " " + t)).strip() for q in partners]
    good = sum(_ok(slot, m, ph, (t, q) if side == "a" else (q, t)) for m, q in zip(made, partners))
    return [] if good >= max(1, 0.5 * len(partners)) else [f"only {good} of {len(partners)} lines it makes pass"]


def _load_extra():
    try: data = _json.loads(EXTRA_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError): return
    table = parts()
    for name, items in data.items():
        if name not in table: continue
        lst = table[name][0]
        for t in items:
            if isinstance(t, str) and t not in lst and not part_fits(name, t): lst.append(t)


# Emotes for the parts above, by slot (the whole line takes its first part's emote when one is listed).
EMOTE = {"open": "wave", "close": "wave", "toss": "point", "reply": "nod", "aside": "point", "tag": "salute"}
PART_EMOTE = {"Heh.": "laugh", "Whoa.": "cheer", "Ooh.": "cheer", "Oof.": "shrug", "Ouch.": "shrug", "Yikes.": "shrug",
              "Ha.": "laugh", "Wow.": "clap", "Nice.": "clap", "Good.": "nod", "Hmm.": "think", "Noted.": "nod",
              "Well.": "think", "Well, well.": "rub", "Would you look.": "point", "Not bad.": "clap"}
TAG_EMOTE = {"zip": "wave", "mags": "nod", "fenwick": "bow"}

# The rules the old bank tests apply to every banter line (test_show_script.py), kept here for the generator too.
ADVICE = re.compile(r"\b(buy|sell|sold|invest|should|predict|tomorrow|guarantee|profit|because|due to)\b", re.I)
MAX = {"open": 12, "close": 7, "close-day": 9, "toss": 10, "reply": 9, "react": 8, "aside": 9, "tag": 9}


class Walk(list):
    """A slot's lines in walking order: two lines in a row never share a part. show_script.Picker walks it as it is
    instead of shuffling it. per: days between two uses (7 for the reset-day hello, 365 for a holiday). spread: every show
    of every day takes the next line, so all the shows of a few days in a row say different ones (an event's goodbyes)."""
    per = 1; spread = False


STOPWORDS = {"this", "that", "your", "with", "from", "goblins", "traders", "grix", "it's"}


def _echo(text, parts=None):
    """True when the two parts say the same word twice ("Noted. Shoppers, take note.", "Pick swingers, sharpen your
    picks."). parts: the pieces the line was joined from; else its sentences."""
    parts = [p for p in parts if p] if parts else re.split(r"(?<=[.!?])\s+", text)
    if len(parts) < 2: return False
    stem = lambda w: w[:4]
    bag = [{stem(re.sub(r"'s$", "", w)) for w in re.findall(r"[a-z']+", p.lower())
            if (len(w) >= 4 or w in ("heh", "oof", "ooh", "hmm", "zip", "zip's")) and w not in STOPWORDS} for p in parts]
    return any(bag[i] & bag[j] for i in range(len(bag)) for j in range(i + 1, len(bag)))


def _ok(slot, text, ph=(), parts=None):
    if _echo(text.replace("{with}", ""), [x.replace("{with}", "") for x in parts] if parts else None): return False
    words = len(text.split())
    if slot in ("close", "close-day") and not (5 <= words <= MAX[slot] and re.search(r"[Ss]ubscribe", text) and "WoW Forever deals" in text): return False
    return words <= MAX[slot] and not ADVICE.search(text) and not L.vet(text, ph)


def walk(slot, a, b, ph=(), join=" "):
    """Every a x b pairing that passes the rules, in an order where neighbours share no part: pass k pairs a[j] with
    b[(j + k) % B] for every j, so each pass uses every first part once and the passes together visit every pair."""
    A, B = len(a), len(b); rows, seen = [], set()
    for x, y in ((a[j], b[(j + k) % B]) for k in range(B) for j in range(A)):
        t = (x + join + y).strip() if y else x
        if t not in seen and _ok(slot, t, ph, (x, y)):
            rows.append((t, x, y)); seen.add(t)
    # Dropped pairs can leave two lines with a shared part side by side: move a later line up between them.
    clash = lambda r, q: r[1] == q[1] or (r[2] and r[2] == q[2])
    for i in range(1, len(rows)):
        if clash(rows[i - 1], rows[i]):
            j = next((j for j in range(i + 1, len(rows)) if not clash(rows[i - 1], rows[j])
                      and (i + 1 >= len(rows) or not clash(rows[j], rows[i]))), None)
            if j is not None: rows[i], rows[j] = rows[j], rows[i]
    return Walk(r[0] for r in rows)


def opens(mood):
    m = "reset" if mood == "reset" else "up" if str(mood).startswith("up") else "down" if str(mood).startswith("down") else "gold"
    w = walk("open", GREET[m], IDENT, ("with",))
    if m == "reset": w.per = 7
    return w


def holiday(key):
    k = str(key)[5:10]
    if k not in HOLIDAY: return None
    w = walk("open", HOLIDAY[k], IDENT, ("with",)); w.per = 365
    return w


def event(key):
    """The in-game event running on a dated key ("2026-12-22..." -> "winter-veil"), or None."""
    md = str(key)[5:10]
    if len(md) != 5 or md[2] != "-": return None
    for name, a, b in EVENTS:
        if len(a) == 10:   # a one-time span with its year (Hardcore's launch week)
            if a <= str(key)[:10] <= b: return name
            continue
        if (a <= md <= b) if a <= b else (md >= a or md <= b): return name
    return None


# An event's first and last day get their own hello (Kevin, Dec 23: "mention in game wow events ... when they start when
# they end"), so even a one-story Short says it on those days; the dates and Blizzard's highlights are the IN-GAME EVENT
# card's (media/game_events.py). Only on a span the shared calendar gives with a Blizzard source (Winter Veil: Blizzard's
# post 24315750, Dec 15 to Jan 2). GOLDCANDLE_EVENTS=off leaves them out.
EVENT_EDGE = {"winter-veil": {"first": ["Winter Veil starts today, goblins.", "First day of Winter Veil, traders.",
                                        "Feast of Winter Veil begins today."],
                              "last": ["Last day of Winter Veil, goblins.", "Final day of Winter Veil, traders.",
                                       "Winter Veil ends today, traders."]},
              "darkmoon-faire": {"first": ["The Darkmoon Faire opens today, goblins.", "First day of the Darkmoon Faire."],
                                 "last": ["Last day of the Darkmoon Faire, goblins.", "Final day of the Darkmoon Faire."]}}


def event_edge(key):
    """'first' or 'last' when a dated key is an event's first or last day on the calendar's Blizzard-sourced spans, with
    the event: (event, edge), else None."""
    import os
    if os.environ.get("GOLDCANDLE_EVENTS", "on").strip().lower() in ("0", "off", "no", "false"): return None
    day = str(key)[:10]
    for e in EVENT_EDGE:
        for _, a, b in _calendar_spans(e):
            if day == b: return e, "last"
            if day == a: return e, "first"
    return None


def event_opens(key):
    """The event's hellos for a dated key in its span, else None. Walked one step a day like any small bank. On the event's
    first and last day, that day's own hellos (EVENT_EDGE)."""
    edge = event_edge(key)
    if edge: return walk("open", EVENT_EDGE[edge[0]][edge[1]], IDENT, ("with",))
    e = event(key)
    return walk("open", EVENT_GREET[e], IDENT, ("with",)) if e else None


def day_tag(key, tuesday=False):
    """What a dated key's day is on the date line: a holiday, an event's first or last day, the weekly reset, or ""."""
    return DAY_TAG.get(str(key)[5:10]) or EDGE_TAG.get(event_edge(key)) or (RESET_TAG if tuesday else "")


def day_closes(key, tuesday=False):
    """The goodbyes of such a day, in the same order, or None on any other day."""
    pre = DAY_CLOSE.get(str(key)[5:10]) or EDGE_CLOSE.get(event_edge(key)) or (RESET_CLOSE if tuesday else None)
    if not pre: return None
    w = walk("close-day", pre, CLOSE_CTA); w.per = 7 if pre is RESET_CLOSE else 365
    return w


def closes():
    return walk("close", CLOSE_PRE, CLOSE_CTA)


def event_closes(key):
    """The event's sign-offs for a dated key in its span (its own short line, then the usual call to subscribe), else None."""
    e = event(key)
    if not e: return None
    w = walk("close", EVENT_CLOSE[e], CLOSE_CTA); w.spread = True   # Jan 1 (ROADMAP P30-6): "Gifts wrapped." closed 5 of 14 shows
    return w


def tosses(desk):
    return walk("toss", TOSS_LEAD[desk], TOSS_ASK[desk])


def replies(slot):
    a = [x.rstrip("!.") for x in REPLY_A[slot]]; end = REPLY_A[slot][0][-1]
    out = Walk()
    for t in walk("reply", [x + "," for x in a], REPLY_B[slot]):
        out.append(t if t.endswith(("!", ".")) else t + end)
    return out


def reacts(mood):
    return walk("react", REACT_A[mood], REACT_B[mood])


def asides(trade):
    who = [w for w in ASIDE_WHO[trade]]
    return _with_tail(walk("aside", who, ASIDE_DO[trade]))


ASIDE_LEAD = ["", "Say,", "Oh, and", "Psst,"]   # Grix's lead-in; the next word drops its capital ("Say, miners, ...")


def _with_tail(base):
    """The asides with each lead-in in turn, walked so that neighbours differ in both the lead-in and the line."""
    def lead(x, t): return t if not x else f"{x} {t[0].lower()}{t[1:]}"
    out = Walk(); B = len(base)
    for k in range(len(ASIDE_LEAD)):
        for j, t in enumerate(base):
            c = lead(ASIDE_LEAD[(j + k) % len(ASIDE_LEAD)], t)
            if c not in out and _ok("aside", c): out.append(c)
    return out


def tags(guest):
    return walk("tag", TAG_A[guest], TAG_B[guest])


VARY = {"aside": ("point", "rub", "nod", "flex", "salute", "think"), "tag": ("salute", "wave", "nod", "bow", "cheer")}


def emote(slot, text, guest=None):
    """The emote for a line: its opening sound's own ("Oof." shrugs), else one of the slot's set, the same for the same line."""
    import hashlib
    first = re.match(r"^(Well, well\.|Would you look\.|Not bad\.|[A-Z][a-z]+\.)", text)
    if first and first.group(1) in PART_EMOTE: return PART_EMOTE[first.group(1)]
    if slot in VARY: return VARY[slot][int(hashlib.sha256(text.encode()).hexdigest()[:6], 16) % len(VARY[slot])]
    return EMOTE.get(slot)


def merged(walked, extra):
    """A walked bank with hand-written lines (the older banks) added at the end, once each."""
    out = Walk(walked); out.per = getattr(walked, "per", 1)
    for t in extra:
        if t not in out: out.append(t)
    return out


_load_extra()


def count_lines():
    """{slot: number of distinct lines}, for the tests and the report."""
    out = {f"open-{m}": len(opens(m)) for m in GREET}
    out.update({f"holiday-{k}": len(holiday("2026-" + k)) for k in HOLIDAY})
    out["close"] = len(closes())
    out.update({f"event-{e}": len(walk("open", EVENT_GREET[e], IDENT, ("with",))) for e, _, _ in EVENTS})
    out.update({f"event-close-{e}": len(walk("close", EVENT_CLOSE[e], CLOSE_CTA)) for e, _, _ in EVENTS})
    out.update({f"toss-{d}": len(tosses(d)) for d in TOSS_LEAD})
    out.update({f"reply-{s}": len(replies(s)) for s in REPLY_A})
    out.update({f"react-{m}": len(reacts(m)) for m in REACT_A})
    out.update({f"aside-{t}": len(asides(t)) for t in ASIDE_WHO})
    out.update({f"tag-{g}": len(tags(g)) for g in TAG_A})
    return out
