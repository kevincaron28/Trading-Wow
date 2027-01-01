"""Which GoldCandle show an episode is, said the same way everywhere (Kevin, Dec 21: the Shorts don't say which show
they are, and the new thumbnails don't show on them; he wants the show named clearly and better tags and descriptions).

One place for each show's name, the fixed lines that open its description, its tags and its hashtags. Used by the
YouTube title (thumbnail.title), the description (produce.metadata), the upload (publish.youtube_request) and the
title frame that opens the video (studio3d/title_frame.py), so the title, the description and the picture never name a
show differently.

Why the first frames: TikTok, Instagram and Facebook take their cover from the video (0.5 s in), and on Dec 20 YouTube
refused a custom cover on a Short (403). The title frame makes that frame say which show it is. Since Dec 23 YouTube
gets the same title frame as its custom thumbnail (media/thumbnail.py), so every app shows the same cover for a show.

Rule 1 of AI_HANDOFF.md holds: these lines say what each show is, never a number or a claim about the market.
"""
from __future__ import annotations

CHANNEL = "https://www.youtube.com/@GrixGoldCandle"
# The podcasts on Spotify (both live since Dec 25, 2026), named in every video's description.
PODCAST = "https://open.spotify.com/show/6ikgHcuFjhaEnn03KXzGXa"      # GoldCandle Weekly, English
PODCAST_FR = "https://open.spotify.com/show/1Eq1JEzRGodhXVpNFBb3Wf"   # Semaine en Or, French
TAG_CHARS = 450          # YouTube refuses more than 500 characters of tags (a tag with a space counts 2 more)
MAX_HASHTAGS = 10        # YouTube ignores every hashtag on a video that has more than 15

SHOWS = {
    "daily": dict(
        name="Gold News", hashtag="#GoldNews",
        about="Gold News is GoldCandle's daily WoW Forever auction house report: the biggest price moves of the last 24 hours on US PvP Horde.",
        tags=["Gold News", "WoW Forever Gold News", "Daily Market Report", "WoW Prices Today", "Auction House Prices"]),
    "weekly": dict(
        name="Week in Gold", hashtag="#WeekInGold",
        about="Week in Gold is GoldCandle's weekly WoW Forever auction house recap: the last seven days on US PvP Horde.",
        tags=["Week in Gold", "Weekly Recap", "WoW Weekly Reset", "Weekly Market Report", "Auction House Prices"]),
    "raid": dict(
        name="Raid Prep", hashtag="#RaidPrep",
        about="Raid Prep is GoldCandle's raid night shopping list for WoW Forever: flask, elixir and potion prices before you raid.",
        tags=["Raid Prep", "WoW Raid", "Raid Consumables", "Flasks", "Potions", "Elixirs", "Raid Night"]),
    "alert": dict(
        name="Price Alert", hashtag="#PriceAlert",
        about="Price Alert is GoldCandle's breaking market alert: one WoW Forever item trading far from its 7-day average right now.",
        tags=["Price Alert", "Market Alert", "WoW Price Spike", "Auction House Flipping", "Auction House Prices"]),
    "news": dict(
        name="Blizzard News", hashtag="#BlizzardNews",
        about="Blizzard News is GoldCandle's quick read of the latest WoW Forever news from Blizzard: hotfixes, patch notes, server news and announcements.",
        tags=["Blizzard News", "WoW Forever News", "WoW Hotfixes", "Patch Notes", "WoW News"]),
    "player": dict(   # a news video about something players did (media/player_news.py), not Blizzard
        name="Player News", hashtag="#PlayerNews",
        about="Player News is GoldCandle's quick read of the big things WoW Forever players do: world firsts, server events and record sales.",
        tags=["Player News", "WoW Forever News", "World First", "WoW Guild", "WoW News"]),
    "gap": dict(
        name="Faction Gap", hashtag="#FactionGap",
        about="Faction Gap is GoldCandle's price check across the WoW Forever auction houses: Horde, Alliance and Blackwater.",
        tags=["Faction Gap", "Horde vs Alliance", "Blackwater Auction House", "Cross Faction Prices", "Auction House Prices"]),
}
# Every show, after its own tags: what people type to find gold-making videos, then the channel's own names.
COMMON_TAGS = ["WoW Forever", "World of Warcraft", "WoW", "WoW Gold", "WoW Gold Making", "Gold Making", "Auction House",
               "WoW Auction House", "WoW Economy", "GoldCandle", "Grix"]
COMMON_HASHTAGS = ["#WoWForever", "#WoWGold", "#AuctionHouse", "#WorldofWarcraft", "#GoldMaking", "#GoldCandle", "#Shorts"]


def kind_of(ep):
    """The entry an episode, a planned show or a publication.json goes by: its kind, or "player" for Player News."""
    return "player" if ep.get("player_news") else ep.get("kind") if ep.get("kind") != "show" else ep.get("host")


def show(kind):
    return SHOWS.get(kind) or dict(name=str(kind).title(), hashtag="#" + "".join(str(kind).title().split()), about="", tags=[])


def name(kind):
    return show(kind)["name"]


def _tag_cost(t):
    return len(t) + (2 if " " in t else 0) + 1     # quotes around a tag with a space, and the comma between tags


def tags(kind, extra=()):
    """The show's tags, then the episode's own (its lead item, say), then the common ones; no repeats, under YouTube's cap."""
    out, seen, used = [], set(), 0
    for t in list(show(kind)["tags"]) + list(extra) + COMMON_TAGS:
        t = " ".join(str(t).replace("<", "").replace(">", "").replace(",", " ").split())[:100]
        if not t or t.lower() in seen: continue
        if used + _tag_cost(t) > TAG_CHARS: continue
        out.append(t); seen.add(t.lower()); used += _tag_cost(t)
    return out


def hashtags(kind):
    """The game first: YouTube shows the first three hashtags above the title. Then the show's own, then the rest."""
    first, *rest = COMMON_HASHTAGS
    out = list(dict.fromkeys([first, show(kind)["hashtag"]] + rest))
    return " ".join(out[:MAX_HASHTAGS])
