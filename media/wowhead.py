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
- A cap: at most CAP Wowhead stories in a day's news show (one news show a day), so the channel isn't flooded.
- No repeats: when the day's show already reads Blizzard's own forum post, Wowhead's write-ups of hotfixes and patch
  notes are dropped (they report the same post).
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
                      r"\bannounc(ed|es|ement)\b|\bconfirm(s|ed)?\b", re.I)
# Not news to read on the show: guides, podcasts, finds, opinion, recaps of other news.
NOT_NEWS = re.compile(r"\bpodcast\b|\bweekly reset with\b|\bweekly recap\b|\bguide\b|\bhow to\b|\beverything about\b|"
                      r"\bdiscovered\b|\bworld first\b|\bdatamin|\brevealed on\b|\?\s*$|\btelevision\b|\bmovie\b", re.I)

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
        if not title or not re.match(r"^https://www\.wowhead\.com/", link): continue
        cats = [(c.text or "").strip() for c in it.findall("category")]
        out.append(dict(title=title, link=link, text=title + ". " + plain(it.findtext("description") or ""), cats=cats, at=at))
    return out


def topic(story: dict) -> dict | None:
    """The story told in GoldCandle's own words, or None when it fits no topic we can say ourselves.

    Returns title (short screen headline), metric (screen tag), voice (Grix's line), kind (for repeats and ordering)."""
    t = story["text"]; low = t.lower()
    when = ("with tomorrow's weekly reset" if "tomorrow" in low and re.search(r"reset|maintenance", low) else
            "tomorrow" if "tomorrow" in low else
            "with the weekly reset" if re.search(r"weekly (reset|maintenance)|next reset", low) else
            "today" if "today" in low else "soon")
    short_when = {"with tomorrow's weekly reset": "at tomorrow's reset", "with the weekly reset": "at the weekly reset"}.get(when, when)
    buff = bool(re.search(r"\bbuff", low)); nerf = bool(re.search(r"\bnerf", low))
    way = "buffs" if buff and not nerf else "nerfs" if nerf and not buff else "changes"

    if re.search(r"\b(wow )?token\b|\bboosts?\b", low) and re.search(r"\bno plans?\b|\bnot\b|\bwon'?t\b|\bnever\b", low):
        return dict(kind="policy", title="Still no WoW Token in Forever", metric="NO TOKEN",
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
        return dict(kind="class", title=f"{C} {way} {short_when}", metric={"buffs": "BUFF", "nerfs": "NERF"}.get(way, "CHANGE"),
                    voice=f"{C} players, {way} are on the way {when}. {extra}")
    if re.search(r"\bhotfix", low):
        return dict(kind="hotfix", title="New Forever hotfixes", metric="HOTFIX",
                    voice="Blizzard pushed new hotfixes for Forever. Wowhead has the full list, linked below.")
    if re.search(r"\bpatch notes\b|\bdevelopment notes\b|\bptr\b", low):
        return dict(kind="patch", title="New Forever patch notes", metric="PATCH",
                    voice="New patch notes are out for Forever. Wowhead has the full write-up, linked below.")
    if re.search(r"\bauction house\b", low):
        return dict(kind="ah", title="Auction house news", metric="AH",
                    voice="Blizzard has news about the Forever auction house. Check the details, linked below, before you list anything big.")
    if re.search(r"\bherbalism|\bmining\b|\balchemy|\bprofessions?\b|\brecipes?\b|\bcrafting\b|\bpotions?\b|\bflasks?\b|\bconsumables?\b", low) \
            and (buff or nerf or re.search(r"\bchanges?\b|\bnew\b", low)):
        return dict(kind="craft", title=f"Crafting {way} {short_when}".replace(" soon", ""), metric={"buffs": "BUFF", "nerfs": "NERF"}.get(way, "CHANGE"),
                    voice=f"Crafting and gathering {way} are coming {when}. Changes like these move herb, potion and flask prices fast, so keep an eye on the market.")
    if re.search(r"\braids?\b|\bboss(es)?\b|\bencounters?\b", low) and (buff or nerf):
        easier = nerf and not buff
        return dict(kind="raid", title=f"Raid {'nerfs' if easier else 'changes'} {short_when}".replace(" soon", ""),
                    metric="NERF" if easier else "CHANGE",
                    voice=("Blizzard is making Forever raids easier " + when + ". More groups clearing usually means more demand for raid consumables."
                           if easier else "Blizzard is changing Forever raids " + when + ". Check what changed before raid night."))
    if re.search(r"\b(gear|items?)\b", low) and buff:
        return dict(kind="gear", title=f"Gear buffs {short_when}".replace(" soon", ""), metric="BUFF",
                    voice=f"Blizzard is buffing gear in Forever {when}. Buffed items can jump in price, so check yours before you sell.")
    return None


def stories(items: list[dict], start: dt.datetime, now: dt.datetime, covered_forum: bool = False, cap: int = CAP) -> list[dict]:
    """Today's WoW Forever announcements Wowhead reported, told in our words: newest first, at most `cap`, one per topic.

    covered_forum: the day's show already reads Blizzard's own forum post, so hotfix and patch note write-ups repeat it."""
    out, kinds = [], set()
    for s in sorted(items, key=lambda s: s["at"], reverse=True):
        if not start <= s["at"] <= now: continue
        if "Forever" not in s.get("cats", []): continue
        if NOT_NEWS.search(s["title"]) or not OFFICIAL.search(s["text"]): continue
        tp = topic(s)
        if not tp: print("wowhead: no topic of ours for", s["title"]); continue
        if covered_forum and tp["kind"] in ("hotfix", "patch"): continue
        if tp["kind"] in kinds and tp["kind"] not in ("class",): continue
        kinds.add(tp["kind"]); out.append({**s, "headline": s["title"], **tp})   # title: ours; headline: Wowhead's, for logs only
        if len(out) == cap: break
    return out
