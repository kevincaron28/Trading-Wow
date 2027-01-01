"""Wowhead's WoW Forever news as a second source for the Blizzard News show (Kevin, Dec 21 2026).

Why: on Dec 21 Blizzard said on social media that Forever gets no WoW Token or boosts, and announced mage buffs for the
weekly reset. Neither was a forum post, so the news watcher (media/news.py reads only Blizzard's forum blue tracker) made
no video. Wowhead reports those announcements within minutes, in its free RSS feed:
    https://www.wowhead.com/news/rss/forever   (RSS 2.0, <category>Forever</category>, pubDate like "Mon, 21 Dec 2026 12:59:46 -0600")

Rules (Kevin's and the coordinator's, Dec 21):
- Only WoW Forever stories (the item's own category is "Forever"), and only ones that report something Blizzard or the
  Forever team announced or changed. Fan finds, guides, podcasts, world firsts and opinion pieces are left out.
- Grix's own words: nothing from Wowhead's text or pictures is read out or shown. Each story is matched to a topic
  (class changes, no token, hotfixes, raid changes, crafting, auction house...) and told with GoldCandle's own lines;
  a story that fits no topic is skipped instead of copied.
- One Short per story (key YYYY-MM-DD-w<news id>), at most CAP a UTC day, made within a day of Wowhead's post, so the
  channel isn't flooded and a story late in the day still gets its Short.
- No repeats: when Blizzard staff posted on the forum that day (that post has its own news show), Wowhead's write-ups
  of hotfixes and patch notes are dropped (they report the same post).
- Credit: the video description names Wowhead and links each story (media/produce.py metadata).
- Free: one plain HTTP GET of a public feed, no key.
"""
from __future__ import annotations
import datetime as dt, email.utils, html, re, time, urllib.request
import xml.etree.ElementTree as ET

FEED = "https://www.wowhead.com/news/rss/forever"
CAP = 2
UTC = dt.timezone.utc
MAX_BYTES = 4 * 1024 * 1024

# Something Blizzard (or the Forever team) said or changed. Without one of these the story is Wowhead's own find.
OFFICIAL = re.compile(r"\bblizzard\b|\bforever team\b|\bdevelopers?\b|\bhotfix(es)?\b|\bpatch notes\b|\bdevelopment notes\b|"
                      r"\bannounc(ed|es|ement)\b|\bconfirm(s|ed)?\b|"
                      # a nerf, buff or tuning pass is Blizzard changing the game, even when Wowhead doesn't say "Blizzard"
                      # (Dec 21: "Eighth Boss of Barrow Deeps Nerfed" was missed for that)
                      r"\bnerf(s|ed)?\b|\bbuff(s|ed)?\b|\btuning\b", re.I)
# Kevin, Dec 21: nerfs, buffs, tuning and hotfixes are the news players need most. These always get their Short (outside
# CAP, up to MAX a day) and render before other shows (studio3d/show_pick.py, "urgent").
BALANCE = ("class", "raid", "gear", "craft", "hotfix", "patch")
MAX = 6
# Not news to read on the show: guides, podcasts, finds, opinion, recaps of other news.
NOT_NEWS = re.compile(r"\bpodcast\b|\bweekly reset with\b|\bweekly recap\b|\bguide\b|\bhow to\b|\beverything about\b|"
                      r"\bdiscovered\b|\bworld first\b|\bdatamin|\brevealed on\b|\?\s*$|\btelevision\b|\bmovie\b", re.I)

# Raid names said on screen when a story names one (a place, not Wowhead's wording).
RAIDS = ("Barrow Deeps", "Hyjal Summit", "Onyxia's Lair", "Molten Core", "Blackwing Lair", "Zul'Gurub", "Ruins of Ahn'Qiraj",
         "Temple of Ahn'Qiraj", "Naxxramas")
CLASSES = ("warrior", "paladin", "hunter", "rogue", "priest", "shaman", "mage", "warlock", "druid")


def fetch(url: str = FEED, tries: int = 3) -> bytes:
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "GoldCandleMedia/1.0 (+https://kcaron.top/goldcandle/)",
                                                       "Accept": "application/rss+xml, application/xml"})
            with urllib.request.urlopen(req, timeout=30) as res:
                data = res.read(MAX_BYTES + 1)
                if len(data) > MAX_BYTES: raise ValueError("feed too large")
                return data
        except (OSError, ValueError):
            if i == tries - 1: raise
            time.sleep(2 ** i)


def plain(text: str) -> str:
    """Feed text without markup: the description is escaped HTML with a "Continue reading" link."""
    text = re.sub(r"<[^>]+>", " ", html.unescape(text or ""))
    text = re.sub(r"continue reading\s*»?", " ", text, flags=re.I)
    return " ".join(text.split())


def parse(data: bytes) -> list[dict]:
    """Feed items: title, link, text (title + description, plain), category, at (UTC). Bad items are skipped."""
    root = ET.fromstring(data)
    out = []
    for it in root.findall("./channel/item"):
        title = plain(it.findtext("title") or ""); link = (it.findtext("link") or "").strip()
        try: at = email.utils.parsedate_to_datetime(it.findtext("pubDate") or "").astimezone(UTC)
        except (TypeError, ValueError): continue
        if not title or not re.match(r"^https://www\.wowhead\.com/news=\d+/[\w-]+$", link): continue
        cats = [(c.text or "").strip() for c in it.findall("category")]
        out.append(dict(title=title, link=link, text=title + ". " + plain(it.findtext("description") or ""), cats=cats, at=at))
    return out


VERB = r"(buffed|nerfed|hotfixed|fixed|removed|renamed|reduced|increased|changed|adjusted|disabled|reverted)"
SMALL = {"and", "of", "the", "a", "an", "to", "for", "in", "on", "with", "&"}
CARD = 26   # the title card fits two lines of about 13 letters


def subject(title: str) -> dict | None:
    """What changed and how, from the story's headline (Kevin, Dec 22: "the patch notes and updates episodes actually list
    the updates"): {"what": "Arcanum of Rapidity Enchant", "verb": "buffed", "extra": "for casters"}, or None. Only the
    changed thing's name and the direction are kept; Wowhead's own sentences are never read out."""
    t = re.sub(r"\s+in\s+(wow:\s*)?forever(\s+hotfix(es)?)?\s*$|\s+(wow:\s*)?forever\s+hotfix(es)?\s*$", "", title.strip(), flags=re.I)
    parts = [x.strip() for x in re.split(r"\s+[-\u2013\u2014:]\s+", t) if x.strip()]
    for part in reversed(parts):
        m = re.match(r"^(nerfs?|buffs?|changes?|fix(?:es)?)\s+(?:coming\s+)?to\s+(?:the\s+)?(.+)$", part, re.I)
        if m:
            verb = {"n": "nerfed", "b": "buffed", "c": "changed", "f": "fixed"}[m.group(1)[0].lower()]
            return dict(what=m.group(2).strip(), verb=verb, extra="")
        m = re.match(rf"^(?:another\s+)?(?:the\s+)?(.+?)\s+(?:has\s+been\s+|have\s+been\s+|being\s+)?{VERB}\b\s*(.*)$", part, re.I)
        if m and len(m.group(1).split()) <= 8:
            what = re.sub(r"^(another|new)\s+", "", m.group(1), flags=re.I).strip()
            extra = m.group(3).strip()
            extra = extra if (re.match(r"^(for|in|on|at|with)\b", extra, re.I) and len(extra.split()) <= 5
                              and not re.search(r"yesterday|today|latest|'s\b|\bforever\b", extra, re.I)) else ""
            return dict(what=what, verb=m.group(2).lower(), extra=extra.lower())
    return None


def card_title(what: str, verb: str) -> str:
    """'<what> <verb>' cut by whole words to fit the title card, never ending on 'and', 'of' and the like."""
    words = what.split()
    while len(words) > 1 and (len(" ".join(words + [verb])) > CARD or words[-1].lower() in SMALL):
        words.pop()
    while len(words) > 1 and words[-1].lower() in SMALL: words.pop()
    return " ".join(words + [verb])


def topic(story: dict) -> dict | None:
    """The story told in GoldCandle's own words, or None when it fits no topic we can say ourselves.

    Returns title (short screen headline), metric (screen tag), voice (Grix's line), kind (for repeats and ordering)."""
    t = story["text"]; low = t.lower()
    sub = subject(story.get("title") or t.split(". ")[0])
    # Dec 23: "Rogue DMT Nerfed" (a headline in the past tense) is a change already made, not one "on the way".
    live = bool(re.search(r"\b(has|have) (just )?been (nerfed|buffed|changed|fixed|hotfixed)|\bjust (been )?(nerfed|buffed)|\bnow live\b|\blive now\b", low)) \
        or bool(sub and sub["verb"].endswith("ed") and not re.search(r"\b(coming|tomorrow|incoming|next reset|planned|will be)\b", low))
    when = ("now" if live else
            "with tomorrow's weekly reset" if "tomorrow" in low and re.search(r"reset|maintenance", low) else
            "tomorrow" if "tomorrow" in low else
            "with the weekly reset" if re.search(r"weekly (reset|maintenance)|next reset", low) else
            "today" if "today" in low else "soon")
    # Short: the title card fits two lines of about 13 letters (Dec 21 still cut "Mage buffs at tomorrow's…").
    short_when = {"with tomorrow's weekly reset": "tomorrow", "with the weekly reset": "next reset"}.get(when, when)
    buff = bool(re.search(r"\bbuff", low)); nerf = bool(re.search(r"\bnerf", low))
    way = "buffs" if buff and not nerf else "nerfs" if nerf and not buff else "changes"

    if re.search(r"\b(wow )?token\b|\bboosts?\b", low) and re.search(r"\bno plans?\b|\bnot\b|\bwon'?t\b|\bnever\b", low):
        return dict(kind="policy", title="No WoW Token for Forever", metric="NO TOKEN",
                    voice=("Blizzard says it again" if re.search(r"\bagain\b", low) else "Blizzard confirms it") +
                          ": no WoW Token and no paid boosts are planned for Forever. "
                          "Nobody can buy gold from Blizzard, so the gold you make on the auction house keeps its value.")
    named = [c for c in CLASSES if re.search(rf"\b{c}s?\b", low)]
    if len(named) == 1 and re.search(r"\bbuff|\bnerf|\btuning\b|\bchanges?\b|\badjust", low):
        c = named[0]; C = c.title()
        if way == "buffs":
            extra = f"Stronger {c}s usually mean more of them in raid groups, so watch the gear and consumables they use."
        elif way == "nerfs":
            extra = f"Some players may bench their {c}s for a while, which can cool demand for {c} gear."
        else:
            extra = f"If you play a {c}, check the details before you spend gold on new gear."
        return dict(kind="class", title=f"{C} {way} {short_when}".replace(" soon", ""), metric={"buffs": "BUFF", "nerfs": "NERF"}.get(way, "CHANGE"),
                    voice=(f"{C} players, {way} just went live. {extra}" if live else f"{C} players, {way} are on the way {when}. {extra}"))
    # Kevin, Dec 22: "the patch notes and updates episodes actually list the updates": a hotfix or patch story names what
    # changed (from its headline, and Blizzard's own lines when the forum has them, media/news.py), or it gets no Short.
    if re.search(r"\bhotfix", low) or (sub and sub["verb"] in ("hotfixed", "fixed", "removed", "disabled", "reverted")):
        if not sub: return None
        what, verb = sub["what"], sub["verb"]
        tail = f" {sub['extra']}" if sub["extra"] else ""
        said = {"hotfixed": "hotfixed", "fixed": "fixed"}.get(verb, verb)
        return dict(kind="hotfix", title=card_title(what, verb), metric={"buffed": "BUFF", "nerfed": "NERF"}.get(verb, "HOTFIX"),
                    what=what, voice=f"In a Forever hotfix, Blizzard {said} {what}{tail}." + {
                        "buffed": " Buffed items can jump in price, so check yours before you sell.",
                        "nerfed": " Nerfed items can lose value fast, so think twice before you buy."}.get(verb, ""))
    if re.search(r"\bpatch notes\b|\bdevelopment notes\b|\bptr\b", low):
        return None   # the patch notes' own forum post has its news show (media/news.py), which reads the changes
    if re.search(r"\bauction house\b", low):
        return dict(kind="ah", title="Auction house news", metric="AH",
                    voice="Blizzard has news about the Forever auction house. Check the details, linked below, before you list anything big.")
    if re.search(r"\bherbalism|\bmining\b|\balchemy|\bprofessions?\b|\brecipes?\b|\bcrafting\b|\bpotions?\b|\bflasks?\b|\bconsumables?\b", low) \
            and (buff or nerf or re.search(r"\bchanges?\b|\bnew\b", low)):
        if sub and sub["verb"] in ("buffed", "nerfed", "changed", "reduced", "increased", "adjusted"):
            return dict(kind="craft", title=card_title(sub["what"], sub["verb"]), metric={"buffed": "BUFF", "nerfed": "NERF"}.get(sub["verb"], "CHANGE"),
                        what=sub["what"], voice=f"Blizzard {sub['verb']} {sub['what']} in Forever. Changes like these move herb, potion and flask prices fast, so keep an eye on the market.")
        return dict(kind="craft", title=f"Crafting {way} {short_when}".replace(" soon", ""), metric={"buffs": "BUFF", "nerfs": "NERF"}.get(way, "CHANGE"),
                    voice=f"Crafting and gathering {way} are coming {when}. Changes like these move herb, potion and flask prices fast, so keep an eye on the market.")
    if re.search(r"\braids?\b|\bboss(es)?\b|\bencounters?\b", low) and (buff or nerf):
        easier = nerf and not buff
        raid = next((r for r in RAIDS if r.lower() in low), None)
        what = raid or "Raid"
        title = (f"{what} nerfed" if live else f"{what} {'nerfs' if easier else 'changes'} {short_when}".replace(" soon", "")) if easier \
            else f"{what} changes {short_when}".replace(" soon", "")
        # Kevin, Dec 22 ("doesnt say what"): which boss, when the story names it by its place in the raid
        boss = re.search(r"\b(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|final|last) boss\b", low)
        where = (f"the {boss.group(1)} boss of {raid}" if boss and raid else raid) or "Forever raids"
        if live and easier:
            voice = f"Blizzard just made {where} easier. More groups clearing usually means more demand for raid consumables, so stock up early."
        elif easier:
            voice = f"Blizzard is making {where} easier {when}. More groups clearing usually means more demand for raid consumables."
        else:
            voice = f"Blizzard is changing {where} {when}. Check what changed before raid night."
        return dict(kind="raid", title=title, metric="NERF" if easier else "CHANGE", voice=voice)
    if sub and sub["verb"] in ("buffed", "nerfed") and re.search(r"\benchant|\bgear\b|\bitems?\b|\bweapon|\barmor\b|\btrinket|\bset\b", low):
        return dict(kind="gear", title=card_title(sub["what"], sub["verb"]), metric="BUFF" if sub["verb"] == "buffed" else "NERF", what=sub["what"],
                    voice=f"Blizzard {sub['verb']} {sub['what']}{' ' + sub['extra'] if sub['extra'] else ''} in Forever. "
                          + ("Buffed items can jump in price, so check yours before you sell." if sub["verb"] == "buffed" else "Prices for it may drop, so think before you buy."))
    if re.search(r"\b(gear|items?)\b", low) and buff:
        return dict(kind="gear", title=f"Gear buffs {short_when}".replace(" soon", ""), metric="BUFF",
                    voice=f"Blizzard is buffing gear in Forever {when}. Buffed items can jump in price, so check yours before you sell.")
    return None


# ---------------------------------------------------------------- the story's own change list (Kevin, Dec 23)
# "the rogue hotfix video still doesnt have details on what the hotfixes are ... on wow head sites all patch notes changes etc
# are always shown". Wowhead's article page carries the changes in its post markup (BBCode passed to WH.markup.printHtml),
# inside [quote] blocks, with items, spells and creatures as [item=ID] / [spell=ID] / [npc=ID] and their names in the page's
# WH.Gatherer.addData(type, env, {...}) calls (1 creature, 3 item, 5 quest, 6 spell). Only those listed changes are read,
# as facts (the thing, what changed, old and new values); Wowhead's own sentences around them are not.
ARTICLE_TYPES = {"1": "npc", "3": "item", "5": "quest", "6": "spell"}


def fetch_article(link: str) -> str:
    """The story's article page (its www.wowhead.com/news= link redirects to the full page)."""
    return fetch(link).decode("utf-8", "replace")


def article_parts(page: str) -> tuple[str, dict]:
    """(post markup, {("item", "3824"): "Shadow Oil", ...}) from an article page; ("", {}) when the page has neither."""
    import json
    m = re.search(r"WH\.markup\.printHtml\(", page)
    markup = ""
    if m:
        try: markup = json.JSONDecoder().raw_decode(page[m.end():].lstrip())[0]
        except ValueError: markup = ""
    names = {}
    for a in re.finditer(r"WH\.Gatherer\.addData\((\d+),\s*\d+,\s*", page):
        kind = ARTICLE_TYPES.get(a.group(1))
        if not kind: continue
        try: data = json.JSONDecoder().raw_decode(page[a.end():])[0]
        except ValueError: continue
        for i, v in (data.items() if isinstance(data, dict) else []):
            if isinstance(v, dict) and v.get("name_enus"): names[(kind, str(i))] = html.unescape(str(v["name_enus"]))
    return (markup if isinstance(markup, str) else ""), names


def _plain_change(text: str, names: dict, side: str = "both") -> str:
    """One change as plain text. side: "both" says "from X to Y" for a [del]X[/del][ins]Y[/ins] edit, "after" keeps only
    what it says now, "before" only what it said before."""
    def name(m):
        return names.get((m.group(1), m.group(2)), "")
    t = text.replace("\r", " ").replace("\n", " ")
    t = re.sub(r"\[(item|spell|npc|quest)=(\d+)[^\]]*\]", name, t)
    if side == "after":
        t = re.sub(r"\[del\].*?\[/del\]", " ", t); t = re.sub(r"\[/?ins\]", "", t)
    elif side == "before":
        t = re.sub(r"\[ins\].*?\[/ins\]", " ", t); t = re.sub(r"\[/?del\]", "", t)
    else:
        t = re.sub(r"\[del\](.*?)\[/del\]\s*\[ins\](.*?)\[/ins\]", lambda m: f"from {m.group(1).strip()} to {m.group(2).strip()}", t)
        t = re.sub(r"\[ins\](.*?)\[/ins\]", lambda m: f"now {m.group(1).strip()}", t)
        t = re.sub(r"\[del\](.*?)\[/del\]", lambda m: f"no longer {m.group(1).strip()}", t)
    t = re.sub(r"\[url=[^\]]*\](.*?)\[/url\]", r"\1", t)
    t = re.sub(r"\[[^\]]*\]", " ", t)
    t = html.unescape(" ".join(t.split())).strip(" -–:")
    t = re.sub(r"\b(.{3,40}?) and \1\b", r"\1", t)          # "Bloodfang and Bloodfang" (two ranks of one spell)
    t = re.sub(r"^(.{3,40}?) - \1\b", r"\1", t)              # "Dragonbreath Chili - Dragonbreath Chili spell power..."
    return t


def _entities(text: str, names: dict) -> list[tuple[str, str]]:
    """[(kind, name)] of the items, spells and creatures a change names, in order, once each."""
    out = []
    for k, i in re.findall(r"\[(item|spell|npc|quest)=(\d+)", text):
        n = names.get((k, i))
        if n and n not in [x[1] for x in out]: out.append((k, n))
    return out


def article_changes(markup: str, names: dict, limit: int = 24) -> list[dict]:
    """The changes the article lists: every [li] of its [quote] blocks, or a quote's whole text when it has no list. Each is
    {"block": index of its quote, "text": the change in plain words, "thing": the item, spell or creature it names first,
    "item": True when that is an item, "spell": a second name (the spell an item casts), "rest": what changed, "before" and
    "after": the two sides of an edit, "value": the old value ("was 0.56") or the amount ("by 25%"), "effect": a tooltip
    effect line ("Effect #2: Apply Aura: ...")}. Lines naming nothing we could resolve are left out."""
    out = []
    for b, q in enumerate(re.findall(r"\[quote[^\]]*\](.*?)\[/quote\]", markup or "", re.S | re.I)):
        items = re.findall(r"\[li\](.*?)\[/li\]", q, re.S | re.I) or [q]
        for it in items:
            line = _plain_change(it, names)
            if len(line) < 8 or not re.search(r"[A-Za-z]{3}", line): continue
            if re.search(r"\[(item|spell|npc)=", it) and not _entities(it, names): continue
            if any(o["text"] == line for o in out): continue
            ents = _entities(it, names)
            left, rest = line.split(" - ", 1) if " - " in line else ("", line)
            thing = ents[0][1] if ents else (left or "")
            spell = ents[1][1] if len(ents) > 1 and ents[1][1] != thing else ""
            if spell and rest.startswith(spell): rest = rest[len(spell):].strip()
            elif not left and thing and rest.startswith(thing): rest = rest[len(thing):].strip()
            was = re.search(r"\(was ([^)]+)\)", rest)
            by = re.search(r"\b(?:by|to)\s+(-?\d+(?:\.\d+)?\s*%?)", rest)
            out.append(dict(block=b, text=line, thing=thing, item=bool(ents and ents[0][0] == "item"), spell=spell,
                            rest=re.sub(r"\s*\(was [^)]+\)", "", rest).strip(" .:"),
                            before=_plain_change(it, names, "before"), after=_plain_change(it, names, "after"),
                            value=(f"was {was.group(1).strip()}" if was else f"by {by.group(1).strip()}" if by else ""),
                            effect=bool(re.match(r"\s*(\[b\])?\s*effect\s*#?\d", it, re.I))))
            if len(out) == limit: return out
    return out


WINDOW = dt.timedelta(hours=24)   # a story can still get its Short for a day after Wowhead posts it
KEY = re.compile(r"^(\d{4}-\d{2}-\d{2})-w(\d{1,9})$")


def news_id(story: dict) -> str:
    return re.match(r"^https://www\.wowhead\.com/news=(\d+)/", story["link"]).group(1)


def key(story: dict) -> str:
    """Episode key of a Wowhead story: its UTC day and Wowhead's news id, e.g. 2026-12-21-w384317 (one Short each)."""
    return f"{story['at']:%Y-%m-%d}-w{news_id(story)}"


def day_stories(items: list[dict], day: dt.date, forum_post: bool = False, cap: int = CAP) -> list[dict]:
    """The UTC day's WoW Forever announcements Wowhead reported, in our words: oldest first. Balance changes (nerfs,
    buffs, tuning, hotfixes, patch notes) always qualify; other news is one per topic and at most `cap`; MAX in all.
    Oldest first keeps the pick stable while later stories arrive, so the channel isn't flooded.

    forum_post: Blizzard staff posted on the forum that day, so that post's own show covers hotfixes and patch notes and
    Wowhead's write-ups of them would repeat it."""
    out, seen = [], set()
    for s in sorted(items, key=lambda s: s["at"]):
        if s["at"].date() != day or "Forever" not in s.get("cats", []): continue
        if NOT_NEWS.search(s["title"]) or not OFFICIAL.search(s["text"]): continue
        tp = topic(s)
        if not tp: print("wowhead: no topic of ours for", s["title"]); continue
        if forum_post and tp["kind"] in ("hotfix", "patch"): continue
        # one per topic, except balance changes: each nerf or buff is its own news (the title tells them apart)
        tag = tp["title"] + s["link"] if tp["kind"] in BALANCE else tp["kind"]
        if tag in seen: continue
        others = sum(1 for o in out if o["kind"] not in BALANCE)
        if tp["kind"] not in BALANCE and others >= cap: continue
        seen.add(tag); out.append({**s, "headline": s["title"], "urgent": tp["kind"] in BALANCE, **tp})   # title: ours; headline: Wowhead's, for logs only
        if len(out) == MAX: break
    return out


def due(items: list[dict], now: dt.datetime, forum_post=lambda day: False) -> list[str]:
    """Keys of the stories that may get a Short now: within their day's cap and posted in the last WINDOW."""
    days = sorted({s["at"].date() for s in items if now - WINDOW <= s["at"] <= now})
    return [key(s) for d in days for s in day_stories(items, d, forum_post(d)) if now - WINDOW <= s["at"] <= now]


def find(items: list[dict], k: str, now: dt.datetime, forum_post: bool = False) -> dict | None:
    """The story keyed k, when it still qualifies (its day's cap, the window); else None."""
    m = KEY.match(k)
    if not m: raise ValueError("not a Wowhead story key")
    day = dt.date.fromisoformat(m.group(1))
    s = next((s for s in day_stories(items, day, forum_post) if news_id(s) == m.group(2)), None)
    return s if s and now - WINDOW <= s["at"] <= now else None


if __name__ == "__main__":
    # python media/wowhead.py due  ->  JSON list of story keys due now (studio3d/show_pick.py). Exits non-zero when the
    # feed can't be read, so the picker can tell Kevin.
    import json, sys
    import news
    now = dt.datetime.now(UTC)
    import more_news
    try: items = parse(fetch())
    except (OSError, ValueError, ET.ParseError) as e:
        if not more_news.on(): raise
        items = []; print("SOURCE DOWN: wowhead", e, file=sys.stderr)   # Blizzard's own posts still get theirs
    try: tracker = news.fetch(news.TRACKER)
    except (OSError, ValueError) as e: tracker = None; print("SOURCE DOWN: blizzard-forum", e, file=sys.stderr)
    if more_news.on():   # Kevin, Jan 1 2027: "More news" (media/more_news.py); GOLDCANDLE_MORE_NEWS=off keeps the rules below
        def names():
            import produce
            try: return news.catalog_names(produce.fetch("items.json"))
            except (OSError, ValueError) as e: print("item list not read:", e, file=sys.stderr); return {}
        print(json.dumps(more_news.due(now, items, tracker, names)))
    else: print(json.dumps(due(items, now, lambda d: news.forum_has_post(tracker, d))))
