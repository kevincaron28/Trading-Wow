"""GoldCandle "news" episodes: Blizzard's own WoW Forever posts (hotfixes, patch notes, blue posts), read by Grix.

Free, no keys: the public JSON of Blizzard's US forums (Discourse). Blizzard's own blue tracker
(groups/blizzard-tracker/posts.json) lists every staff post; we keep the WoW Forever ones (category or "Forever" in the
topic title), then read that topic's staff posts in full.
- Only posts by Blizzard staff count (Discourse staff/moderator/admin flags, a Blizzard group or title, or a known
  community manager name). Player posts are never read out.
- One news episode per UTC day (its key is the date), built from the staff posts made that UTC day so far.
- Short factual lines only: up to three changes, each cut to about 24 words, with a link to the full post. When a change
  names an item GoldCandle tracks, Grix adds that item's current auction house price (our own data).
"""
from __future__ import annotations
import datetime as dt, html, html.parser, json, re, time, urllib.request

FORUM = "https://us.forums.blizzard.com/en/wow/"
TRACKER = "groups/blizzard-tracker/posts.json"
FOREVER_CATEGORIES = {346, 352}  # WoW: Forever and its Bug Report subcategory (seen on the hotfix threads)
UTC = dt.timezone.utc
# Known Blizzard community managers on the WoW forums, used when the forum JSON carries no staff flag.
BLUES = {"kaivax", "linxy", "aggrend", "randiri", "blizzard"}
STAFF_TITLE = re.compile(r"blizzard|community manager|game designer|developer|producer", re.I)
MARKET_WORDS = re.compile(r"auction|vendor|price|gold|drop|loot|recipe|craft|profession|consumable|potion|flask|elixir|herb|ore|"
                          r"cloth|leather|enchant|reagent|mount|pet|attune|raid|dungeon|reward|cost", re.I)
MAX_TOPICS = 8

def fetch(path, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(FORUM + path, headers={"User-Agent": "GoldCandleMedia/1.0 (+https://kcaron.top/goldcandle/)",
                                                                "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as res:
                data = res.read(8 * 1024 * 1024 + 1)
                if len(data) > 8 * 1024 * 1024: raise ValueError("forum file too large")
                return json.loads(data)
        except (OSError, ValueError):
            if i == tries - 1: raise
            time.sleep(2 ** i)

def load_topic(tid: int, get=None):
    """A topic with all its posts; None when the forum refuses it (deleted, private or busy), so one bad topic never
    stops the others."""
    get = get or fetch
    for path in (f"t/{tid}.json?print=true", f"t/{tid}.json"):
        try: return get(path)
        except (OSError, ValueError) as e: print(f"forum topic {tid}: {path} refused ({e})")
    return None

def when(s):
    try: return dt.datetime.fromisoformat(str(s).replace("Z", "+00:00")).astimezone(UTC)
    except ValueError: return None

def is_staff(u: dict) -> bool:
    if not isinstance(u, dict): return False
    if u.get("staff") or u.get("moderator") or u.get("admin"): return True
    for k in ("primary_group_name", "flair_name", "flair_group_name"):
        if re.search(r"blizz", str(u.get(k) or ""), re.I): return True
    if STAFF_TITLE.search(str(u.get("user_title") or u.get("title") or "")): return True
    return base_name(u.get("username")) in BLUES

def base_name(username) -> str:
    """Forum usernames carry a numeric suffix (Kaivax-1234567); the community manager list holds bare names."""
    return re.sub(r"-\d+$", "", str(username or "")).lower()

def forever_topics(tracker: dict, start: dt.datetime, now: dt.datetime) -> list[int]:
    """Topic ids of WoW Forever staff posts made since start, newest first (one entry per topic)."""
    rows = []
    for p in tracker.get("posts", []) if isinstance(tracker, dict) else []:
        if not isinstance(p, dict) or not isinstance(p.get("topic_id"), int): continue
        t = when(p.get("created_at") or "")
        if not t or not start <= t <= now: continue
        title = str(p.get("topic_title") or "")
        if p.get("category_id") not in FOREVER_CATEGORIES and not re.search(r"\bforever\b", title, re.I): continue
        rows.append((t, p["topic_id"]))
    out = []
    for _, tid in sorted(rows, reverse=True):
        if tid not in out: out.append(tid)
    return out[:MAX_TOPICS]

DATE_LINE = re.compile(r"^(january|february|march|april|may|june|july|august|september|october|november|december)\s+\d", re.I)

class _Lines(html.parser.HTMLParser):
    """The innermost list items of a post, each with the heading it sits under.

    Blizzard's notes use <p><strong>Section</strong></p> or <hN> headings and nested lists (Mage > Arcane > change).
    A heading is a short heading tag or a paragraph that is all bold; dates ("December 17, 2026") are skipped.
    """
    def __init__(self):
        super().__init__(); self.items = []; self.heading = ""; self.stack = []; self.hbuf = None
        self.p = None; self.p_bold = 0; self.in_strong = 0
    def handle_starttag(self, tag, attrs):
        if tag in ("h1", "h2", "h3", "h4"): self.hbuf = []
        elif tag == "p" and not self.stack: self.p = []; self.p_bold = 0
        elif tag == "strong": self.in_strong += 1
        elif tag == "li":
            if self.stack: self.stack[-1]["parent"] = True
            self.stack.append({"text": [], "parent": False, "label": ""})
    def _set_heading(self, text):
        text = " ".join(text.split())
        if text and not DATE_LINE.match(text) and len(text) <= 60: self.heading = text
    def handle_endtag(self, tag):
        if tag in ("h1", "h2", "h3", "h4") and self.hbuf is not None:
            self._set_heading("".join(self.hbuf)); self.hbuf = None
        elif tag == "p" and self.p is not None:
            text = "".join(self.p)
            if text.strip() and self.p_bold >= len(text.strip()) - 1: self._set_heading(text)
            self.p = None
        elif tag == "strong": self.in_strong = max(0, self.in_strong - 1)
        elif tag == "li" and self.stack:
            li = self.stack.pop()
            text = " ".join("".join(li["text"]).split())
            if not li["parent"] and len(text) >= 12:
                parents = [x["label"] for x in self.stack if x["label"]]
                self.items.append((parents[0] if parents else self.heading, text))
    def handle_data(self, data):
        if self.hbuf is not None: self.hbuf.append(data)
        if self.p is not None:
            self.p.append(data)
            if self.in_strong: self.p_bold += len(data.strip())
        if self.stack:
            li = self.stack[-1]
            if li["parent"]: return
            li["text"].append(data)
            if not li["label"] and data.strip(): li["label"] = " ".join(data.split())

def lines(cooked: str):
    p = _Lines(); p.feed(cooked or ""); return p.items

def staff_posts(topic: dict, start: dt.datetime, now: dt.datetime) -> list[dict]:
    out = []
    for p in (topic.get("post_stream") or {}).get("posts", []):
        if not isinstance(p, dict) or not is_staff(p): continue
        t = when(p.get("created_at") or "")
        if t and start <= t <= now: out.append(dict(p, _at=t))
    return out

def label_for(title: str) -> str:
    if re.search(r"hotfix", title, re.I): return "HOTFIXES"
    if re.search(r"patch notes|development notes|update notes|release notes", title, re.I): return "PATCH NOTES"
    if re.search(r"maintenance|realm|server|outage|restart", title, re.I): return "SERVER NEWS"
    return "BLUE POST"

def short(text: str, words: int) -> str:
    w = text.split()
    s = " ".join(w[:words]).rstrip(",;:")
    if len(w) > words: s += "…"
    return s

def spoken(text: str, words: int = 22) -> str:
    """The first sentence of a change, cut at a comma when it runs past the word limit."""
    first = re.split(r"(?<=[.!?])\s+", text.strip())[0]
    w = first.split()
    if len(w) > words:
        cut = " ".join(w[:words])
        first = cut[:cut.rfind(",")] if "," in cut[len(cut) // 2:] else cut
    return first.rstrip(" ,;:(").rstrip(".") + "."

def verb_tag(text: str) -> str:
    t = text.lower()
    for k, v in (("fixed", "FIXED"), ("removed", "REMOVED"), ("added", "ADDED"), ("now ", "CHANGED"), ("increased", "UP"),
                 ("reduced", "DOWN"), ("decreased", "DOWN"), ("lowered", "DOWN")):
        if t.startswith(k) or f" {k}" in t[:40]: return v
    return "CHANGED"

def item_in(text: str, names: dict) -> tuple[str, str] | None:
    """The longest GoldCandle item name that appears as whole words in the change."""
    best = None
    low = text.lower()
    for item, nm in names.items():
        if len(nm) < 6 or nm.lower() not in low: continue
        if not re.search(r"(?<![\w'])" + re.escape(nm.lower()) + r"(?![\w'])", low): continue
        if best is None or len(nm) > len(best[1]): best = (item, nm)
    return best

def pick_changes(posts: list[dict], names: dict, limit: int = 3):
    """Market-relevant changes first (named GoldCandle items, then loot/price words), then in the post's own order."""
    rows = []
    for p in posts:
        for i, (head, text) in enumerate(lines(p.get("cooked", ""))):
            if re.match(r"developers?[’']? notes?", text, re.I): continue  # commentary, not a change
            hit = item_in(spoken(text), names)
            score = (0 if hit else 1, 0 if MARKET_WORDS.search(text) else 1, i)
            rows.append((score, head, text, hit))
    rows.sort(key=lambda r: r[0])
    seen, out = set(), []
    for _, head, text, hit in rows:
        if text in seen: continue
        seen.add(text); out.append((head, text, hit))
        if len(out) == limit: break
    total = sum(len(lines(p.get("cooked", ""))) for p in posts)
    return out, total

def news_episode(tracker: dict, topic_loader, catalog: dict, prices: dict, key: str, now: dt.datetime,
                 base_episode, gold, speech_gold):
    """The day's news episode, or None when Blizzard staff posted nothing in WoW: Forever this UTC day."""
    day = dt.date.fromisoformat(key)
    start = dt.datetime.combine(day, dt.time(0), UTC)
    if not start <= now < start + dt.timedelta(days=1, hours=6): return None
    found = []
    for tid in forever_topics(tracker, start, now):
        topic = topic_loader(tid)
        if not isinstance(topic, dict): continue
        topic.setdefault("id", tid)
        posts = staff_posts(topic, start, now)
        if posts: found.append((max(p["_at"] for p in posts), topic, posts))
    if not found: return None
    found.sort(key=lambda r: r[0], reverse=True)
    newest, topic, posts = found[0]
    title = re.sub(r"^(world of warcraft:?\s*|wow:?\s*)?forever\s*[:\-–]?\s*", "", str(topic.get("title") or ""), flags=re.I).strip() or "WoW Forever news"
    label = label_for(str(topic.get("title") or ""))
    names = {}
    for item, row in catalog.items():
        if isinstance(row, list) and row and isinstance(row[0], str) and row[0].strip(): names[item] = row[0].strip()
    changes, total = pick_changes(posts, names)
    url = f"{FORUM}t/{topic['id']}/{posts[-1].get('post_number', 1)}"
    ep = base_episode("news", key, newest.timestamp())
    stamp = newest.strftime("%H:%M UTC")
    count = f"{total}" if total >= 2 else "NEW"
    intro = {"HOTFIXES": "Blizzard just posted new hotfixes for WoW Forever",
             "PATCH NOTES": "Blizzard just posted patch notes for WoW Forever",
             "SERVER NEWS": "Blizzard posted a server update for WoW Forever"}.get(label, "Blizzard posted news for WoW Forever")
    voice = f"{intro}. {short(title, 14).rstrip('…')}." + (f" {total} changes are listed. Here is what matters for your gold." if total >= 2 else "")
    ep["scenes"] = [dict(label=label, title=short(title, 10), metric=count, tone="gold",
                         note=f"Official Blizzard forum post • {stamp}", voice=voice)]
    for head, text, hit in changes:
        scene = dict(label=(short(head, 3).rstrip("…").upper()[:22] or "CHANGE"), title=short(text, 11), metric=verb_tag(text),
                     tone="gold", note="Full post on the Blizzard forums", voice=spoken(text))
        if hit:
            item, nm = hit
            row = prices.get(item)
            market = row[1] if isinstance(row, list) and len(row) > 1 and isinstance(row[1], (int, float)) and row[1] > 0 else None
            if market:
                g = market / 10000
                scene["metric"] = f"{g:,.0f}g" if g >= 10 else f"{g:.2f}g" if g >= 1 else f"{market / 100:.0f}s"
                scene["note"] = f"{nm}: market price now on US PvP Horde"
                scene["voice"] += f" {nm} trades near {speech_gold(market)} on the auction house right now."
        ep["scenes"].append(scene)
    if not changes:
        ep["scenes"][0]["voice"] += " Check the full post on the Blizzard forums for the details."
    ep["source"] = url
    ep["post_ids"] = [p.get("id") for p in posts]
    return ep
