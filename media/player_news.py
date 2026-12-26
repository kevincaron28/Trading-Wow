"""Player News: big things WoW Forever players did, on days Blizzard is quiet (Kevin, Dec 26: "Build player news", after
seeing the rules below and a sample; media/ROADMAP.md G2). Its own short video, made on the news desk; never in the daily.

His rules:
  1. Only when Blizzard has been quiet (QUIET hours without a staff post on the forum or a change Wowhead reports), and at
     most one story a day.
  2. Only big things: a world first raid clear, a server-wide event, a record auction house sale.
  3. Two separate news sites must report it, within the last day (WINDOW). No story, no video.
  4. Guild names only, never one person's name. Nothing with drama, bans, cheating or real money in either report (SOUR).
  5. Our own words. A report is only matched to a kind of story we can tell ourselves; the names (guild, raid, item) are the
     only thing taken from it, and only when both sites give the same one. The description credits both sites.
  6. It ends on our own auction house number and never says the story caused it.
  7. Kevin sees the first three before they go out: until the file GOLDCANDLE_PLAYER_NEWS_AUTOPOST is on main, a finished one
     waits in a "Ready to post" issue (publish.py refuses it without his OK).

Free: plain GETs of public RSS feeds. A feed that can't be read is left out; with fewer than two there is simply no story.
Key: <UTC day>-w9<8 digits>, so it fits the news shows' names; Wowhead's own ids are far below 900 million.

  python media/player_news.py due                     JSON list with the one story key that may be made now, or []
  python media/player_news.py held <publication.json> "yes" when this video waits for Kevin's OK
"""
from __future__ import annotations
import datetime as dt, email.utils, json, pathlib, re, sys, zlib
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

import news, wowhead

UTC = dt.timezone.utc
FEEDS = {"Wowhead": wowhead.FEED,
         "Warcraft Tavern": "https://www.warcrafttavern.com/news-sitemap.xml",   # its RSS feed is empty (checked Dec 26)
         "Massively Overpowered": "https://massivelyop.com/feed/",
         "PC Gamer": "https://www.pcgamer.com/feeds/tag/world-of-warcraft"}
WINDOW = dt.timedelta(hours=24)
QUIET = dt.timedelta(hours=18)
SWITCH = pathlib.Path(__file__).resolve().parent.parent / "GOLDCANDLE_PLAYER_NEWS_AUTOPOST"
KEY = re.compile(r"^\d{4}-\d{2}-\d{2}-w9\d{8}$")
LABELS = ("WORLD FIRST", "SERVER EVENT", "RECORD SALE")

SOUR = re.compile(r"\bban(s|ned|ning)?\b|\bcheat|\bexploit|\bhack|\bbots?\b|\bbotting\b|\bscam|\bfraud|\baccus|\balleg|\bdrama\b|\bcontrovers|"
                  r"\bdisput|\bstole|\btheft\b|\bleak|\blawsuit|\bsued?\b|\barrest|\bharass|\btoxic|\bbull(y|ied)|\bapolog|\bdisqualif|\bstripped\b|"
                  r"\bfake[ds]?\b|\bhoax|\brumou?r|\bdeath of\b|\bpassed away\b|\breal[- ]money\b|\brmt\b|\bgold (sellers?|buyers?|buying|selling)\b|"
                  r"\btoken\b|\bboost(s|ing|ers?)?\b|[$€£]\s?\d|\b\d+ ?(dollars|euros|usd|eur)\b", re.I)
FIRST = re.compile(r"\bworld[- ]firsts?\b|\bfirst (guild|raid group|team) (in the world )?to (clear|finish|complete|beat)\b|\b(is|are) (the )?first to (clear|finish|complete)\b", re.I)
PART = re.compile(r"\b(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|\d+(st|nd|rd|th)?|penultimate|bonus|secret|hidden) boss|\b\d+\s?/\s?\d+\b|\bhalf\b|"
                  r"\brace (to|for)\b|\bcould\b|\bmay\b|\bwho will\b|\bwill (be|get)\b|\?\s*$", re.I)
NAME = r"[A-Z0-9][\w'’-]*(?:\s+(?:of|the|and)\s+[A-Z0-9][\w'’-]*|\s+[A-Z0-9][\w'’-]*){0,3}"
GUILD = (re.compile(rf"\b[Bb]y\s+(?:the\s+)?(?:guild\s+)?({NAME})(?=\s+(?:[Ii]n|[Oo]n|[Aa]fter|[Ww]ith|[Aa]t)\b|\s*[,.!:;\u2013\u2014-]|\s*$)"),
         re.compile(rf"^({NAME}?)\s+(?:[Hh]as\s+|[Ii]s\s+|[Aa]re\s+)?(?:[Tt]he\s+)?(?:[Cc]laim|[Cc]lear|[Gg]et|[Gg]ot|[Tt]ake|[Tt]ook|[Ww]in|[Ww]on|[Ee]arn|[Ss]ecure|[Aa]chieve|[Bb]eat|[Ff]inish|[Cc]omplete|[Ff]irst)(?:s|es|ed|d)?\b"))
NOT_GUILD = {"wow", "world", "world first", "guild", "guilds", "raid", "raiders", "players", "blizzard", "horde", "alliance", "forever", "wow forever",
             "world of warcraft", "the", "a", "team", "race", "warcraft", "wowhead", "first", "how", "watch", "classic"}
# Boss counts and last bosses we checked on two sites (Dec 26); a raid that isn't here is told without them.
RAID_FACTS = {"Hyjal Summit": (13, "the Wild King")}
EVENTS = [(re.compile(r"(gates? of ahn'?\s?qiraj|\baq gates?\b|\bscarab gong\b)", re.I), re.compile(r"\bopen(s|ed)?\b|\brung\b|\brang\b", re.I),
           dict(title="The gates of Ahn'Qiraj are open", metric="GATES OPEN", hook="The gates of Ahn'Qiraj are open.",
                voice="Players turned in the war supplies, rang the gong, and opened the gates."))]
SALE = re.compile(r"\b(sells|sold|auctioned|goes|went|bought)\b[^.]{0,40}?\bfor\b[^.\d]{0,20}([\d][\d,.]*)\s?(k|thousand|million|m)?\s+gold\b", re.I)


def url_is_sitemap(data): return b"<urlset" in data[:3000]


def parse(site, data):
    """[{site, title, link, text, at, forever}] of one feed. Items that aren't about WoW Forever are dropped."""
    if site == "Wowhead": rows = [dict(title=s["title"], link=s["link"], text=s["text"], at=s["at"], forever="Forever" in s["cats"]) for s in wowhead.parse(data)]
    elif url_is_sitemap(data):   # a sitemap has addresses and times only: the headline is read from the address, so it confirms a
        rows = []                # story by its names but never starts one (no capitals to tell a guild's name by)
        for u in ET.fromstring(data).findall("{*}url"):
            link = (u.findtext("{*}loc") or "").strip(); at = news.when(u.findtext("{*}lastmod") or "")
            if not at or not re.match(r"^https://[\w.-]+/[\w/-]+$", link): continue
            title = link.rstrip("/").rsplit("/", 1)[-1].replace("-", " ")
            rows.append(dict(title=title, link=link, text=title, at=at, forever="/forever/" in link or " forever" in title))
    else:
        rows = []
        for it in ET.fromstring(data).findall("./channel/item"):
            title = wowhead.plain(it.findtext("title") or ""); link = (it.findtext("link") or "").strip()
            try: at = email.utils.parsedate_to_datetime(it.findtext("pubDate") or "").astimezone(UTC)
            except (TypeError, ValueError): continue
            if not title or not re.match(r"^https://[\w.-]+/[\w./%+=&?-]*$", link): continue
            text = title + ". " + wowhead.plain(it.findtext("description") or "")
            rows.append(dict(title=title, link=link, text=text, at=at, forever=bool(re.search(r"\bforever\b", text, re.I))))
    return [dict(r, site=site) for r in rows if r["forever"]]


def body(page):
    """An article page's own paragraphs as plain text (Wowhead keeps them in its post markup)."""
    markup, names = wowhead.article_parts(page)
    if markup: return re.sub(r"\[[^\]]*\]", " ", markup)
    return " ".join(wowhead.plain(p) for p in re.findall(r"<p[ >].*?</p>", page, re.S | re.I))


def clean(story, fetch=wowhead.fetch):
    """Rule 4 on the full reports, not only their headlines. A page we can't read counts as not clean: no story."""
    for r in story["reports"][:2]:
        try: text = body(fetch(r["link"]).decode("utf-8", "replace"))
        except (OSError, ValueError) as e: print("player news: couldn't read", r["site"], type(e).__name__, file=sys.stderr); return False
        m = SOUR.search(text)
        if len(text) < 200 or m or not all(_has(text, n) for n in story["names"]):
            print(f"player news: {r['site']}'s report left the story out ({m.group(0) if m else 'the names or the text are missing'})", file=sys.stderr); return False
    return True


def read(fetch=wowhead.fetch, feeds=FEEDS):
    out = []
    for site, url in feeds.items():
        try: got = parse(site, fetch(url)); out += got; print(f"player news: {site}, {len(got)} Forever stories", file=sys.stderr)
        except (OSError, ValueError, ET.ParseError) as e: print(f"player news: {site} left out ({type(e).__name__}: {str(e)[:80]})", file=sys.stderr)
    return out


def _guild(title):
    t = re.sub(r"\s+in\s+(wow:?\s*|world of warcraft:?\s*)?(classic\s+)?forever\s*$", "", title.strip(), flags=re.I)
    for rx in GUILD:
        for m in rx.finditer(t):
            g = m.group(1).strip()
            if g.lower() not in NOT_GUILD and not any(r.lower() in g.lower() for r in wowhead.RAIDS) and len(g) >= 3: return g
    return None


def _has(text, name): text = text.replace("\u2019", "'"); return re.search(r"(?<![\w'])" + re.escape(name) + r"(?![\w'])", text, re.I) is not None


def said(name): return name.title() if name.isupper() and len(name) > 3 else name   # "POLAR" is read as a word, not letter by letter


def _gold(m): return round(float(m.group(2).replace(",", "").rstrip(".")) * {"k": 1e3, "t": 1e3, "m": 1e6}.get((m.group(3) or " ")[0].lower(), 1))


def tell(r, items=None):
    """What a report says, as (identity, story in our words), or None when it is no kind of story we tell."""
    raid = next((x for x in wowhead.RAIDS if _has(r["title"], x)), None)
    if raid and FIRST.search(r["title"]) and not PART.search(r["title"]):
        g = _guild(r["title"])
        if not g: return None
        n, last = RAID_FACTS.get(raid, (None, None))
        return ("first", raid, g.lower()), dict(label="WORLD FIRST", title=f"{g} clears {raid}", metric="WORLD FIRST", names=[g, raid],
                hook=f"World first! {said(g)} cleared {raid}.",
                voice=f"All {n} bosses are down, and {last} fell last." if n else f"{said(g)} is the first guild in the world to finish the raid.")
    for what, how, told in EVENTS:
        if what.search(r["title"]) and how.search(r["title"]): return ("event", told["title"]), dict(told, label="SERVER EVENT", names=[])
    m = SALE.search(r["title"])
    if m and items:
        hit = news.item_in(r["title"], items)
        if hit and _gold(m) >= 1000:
            g = f"{_gold(m):,}"
            return ("sale", hit[1], g), dict(label="RECORD SALE", title=hit[1], metric=f"{g}g", names=[hit[1]], item=hit[0],
                    hook=f"One {hit[1]} just sold for {g} gold.", voice=f"Two news sites report the sale: {g} gold for one {hit[1]}.")
    return None


def confirms(identity, story, r):
    """Whether another site's report is about the same thing, by its names."""
    if identity[0] == "first": return FIRST.search(r["text"]) is not None and all(_has(r["text"], n) for n in story["names"])
    if identity[0] == "event": return any(w.search(r["text"]) and h.search(r["text"]) and t["title"] == identity[1] for w, h, t in EVENTS)
    m = SALE.search(r["text"]); return bool(m) and _has(r["text"], story["names"][0]) and f"{_gold(m):,}" == identity[2]


def stories(reports, now, items=None):
    """Stories two sites report, both within WINDOW, oldest first: [{key, at, reports, ...our words}]."""
    fresh = sorted((r for r in reports if now - WINDOW <= r["at"] <= now), key=lambda r: r["at"]); out, seen = [], set()
    for r in fresh:
        t = tell(r, items)
        if not t or t[0] in seen: continue
        same = [r] + [o for o in fresh if o["site"] != r["site"] and confirms(*t, o)]
        sites = list({o["site"]: o for o in reversed(same)}.values())[::-1]
        if len(sites) < 2: continue
        seen.add(t[0])
        # Anything sour about these names, on any site we read, drops the story (rule 4), not only in the two reports.
        about = same + [o for o in reports if t[1]["names"] and _has(o["text"], t[1]["names"][0])]
        if any(SOUR.search(o["text"]) for o in about): print("player news: left out, a report has drama or money in it:", t[0], file=sys.stderr); continue
        at = min(o["at"] for o in sites)
        out.append(dict(t[1], key=f"{at:%Y-%m-%d}-w9{zlib.crc32('/'.join(t[0]).encode()) % 10**8:08d}", at=at, reports=[dict(site=o["site"], link=o["link"]) for o in sites]))
    return out


def quiet(now, tracker, wowhead_items):
    """Nothing from Blizzard in the last QUIET hours: no staff post on the forum, no change Wowhead reports. Unknown is not quiet."""
    if not isinstance(tracker, dict) or not tracker.get("posts") or not wowhead_items: return False
    if news.forever_posts(tracker, now - QUIET, now): return False
    days = {now.date(), (now - QUIET).date()}
    return not any(now - QUIET <= s["at"] <= now for d in days for s in wowhead.day_stories(wowhead_items, d))


def open_now(now):
    """Hours when no scheduled show starts or renders (Toronto): 9 PM to noon, and on weekly reset day only until 4 AM. So a
    player story never holds a show up."""
    h = now.astimezone(ZoneInfo("America/Toronto"))
    return h.hour < 4 if h.weekday() == 1 else (h.hour >= 21 or h.hour < 12)


def money(recap, key_day, now):
    """Our own number to end on (rule 6): raid supply sales in the latest daily recap, or None. Says when, never why."""
    try: c = float((recap.get("raid") or {})["change"]); end = float(recap["end"])
    except (AttributeError, KeyError, TypeError, ValueError): return None
    if not 1 <= abs(c) <= 300 or not 0 <= now.timestamp() - end <= 86400 * 1.5: return None
    way = "rose" if c > 0 else "fell"; n = f"{abs(c):.0f}"
    return dict(label="YOUR GOLD", title="Raid supplies sold", metric=f"{'+' if c > 0 else '−'}{n}%", tone="up" if c > 0 else "down",
                note=f"US PvP Horde, 24 hours to {dt.datetime.fromtimestamp(end, UTC):%b %d, %H:%M} UTC",
                voice=f"And raid supplies on our auction house? Sales {way} {n} percent in a day.")


def episode(story, recap, now, base_episode, bars=None):
    """The Player News episode for the news desk (studio3d/show_script.py), or None without a number of ours to end on."""
    end = money(recap, story["key"][:10], now)
    if not end: return None
    if bars: end.update(bars(recap["raid"]))
    ep = base_episode("news", story["key"], story["at"].timestamp())
    who = " and ".join(r["site"] for r in story["reports"][:2])
    ep.update(type="PLAYER NEWS", player_news=True, source=story["reports"][0]["link"], post_ids=[], reports=story["reports"][:2], full_list=True,
              scenes=[dict(label=story["label"], title=story["title"], metric=story["metric"], tone="gold", hook=story["hook"], voice=story["voice"],
                           note=f"Reported by {who}"), end])
    return ep


def held(md, switch=SWITCH):
    """This video waits for Kevin's OK (rule 7)."""
    return bool(md.get("player_news")) and not pathlib.Path(switch).exists()


def due(now, fetch=wowhead.fetch, tracker=None, items=None):
    if not open_now(now): return []
    reports = read(fetch); got = stories(reports, now, items)
    if not got: return []
    if not quiet(now, tracker, wowhead.parse(fetch(wowhead.FEED))): print("player news: Blizzard has news, so this waits:", got[0]["title"], file=sys.stderr); return []
    return [got[0]["key"]] if clean(got[0], fetch) else []


if __name__ == "__main__":
    if sys.argv[1:2] == ["held"]: print("yes" if held(json.loads(pathlib.Path(sys.argv[2]).read_text(encoding="utf-8"))) else "no"); sys.exit()
    now = dt.datetime.now(UTC)
    if not open_now(now): print("[]"); sys.exit()
    import produce
    print(json.dumps(due(now, tracker=news.fetch(news.TRACKER), items=news.catalog_names(produce.fetch("items.json")))))
