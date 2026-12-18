"""GoldCandle "news" episodes: Blizzard's own WoW Forever posts (hotfixes, patch notes, blue posts), read by Grix.

Free, no keys: the public JSON of Blizzard's US forums (Discourse), category WoW: Forever (346) and its subcategories.
- Only posts by Blizzard staff count (Discourse staff/moderator/admin flags, a Blizzard group or title, or a known
  community manager name). Player posts are never read out.
- One news episode per UTC day (its key is the date), built from the staff posts made that UTC day so far.
- Short factual lines only: up to three changes, each cut to about 24 words, with a link to the full post. When a change
  names an item GoldCandle tracks, Grix adds that item's current auction house price (our own data).
"""
from __future__ import annotations
import datetime as dt, html, html.parser, json, re, time, urllib.request

FORUM = "https://us.forums.blizzard.com/en/wow/"
CATEGORY = "c/wow-forever/346/l/latest.json"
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

def candidates(latest: dict, start: dt.datetime) -> list[dict]:
    """Topics in WoW: Forever bumped since start with a staff member among their posters."""
    users = {u.get("id"): u for u in latest.get("users", []) if isinstance(u, dict)}
    out = []
    for t in (latest.get("topic_list") or {}).get("topics", []):
        if not isinstance(t, dict) or not isinstance(t.get("id"), int): continue
        last = when(t.get("last_posted_at") or t.get("bumped_at") or "")
        if not last or last < start: continue
        staff = any(is_staff(users.get(p.get("user_id"))) for p in t.get("posters", []) if isinstance(p, dict))
        staff = staff or base_name(t.get("last_poster_username")) in BLUES
        if staff: out.append(t)
    out.sort(key=lambda t: t.get("last_posted_at") or "", reverse=True)
    return out[:MAX_TOPICS]

class _Lines(html.parser.HTMLParser):
    """List items of a post, each with the heading above it."""
    def __init__(self):
        super().__init__(); self.items = []; self.heading = ""; self.buf = None; self.hbuf = None; self.depth = 0
    def handle_starttag(self, tag, attrs):
        if tag in ("h1", "h2", "h3", "h4"): self.hbuf = []
        elif tag == "li":
            self.depth += 1
            if self.depth == 1: self.buf = []
    def handle_endtag(self, tag):
        if tag in ("h1", "h2", "h3", "h4") and self.hbuf is not None:
            self.heading = " ".join("".join(self.hbuf).split()); self.hbuf = None
        elif tag == "li":
            if self.depth == 1 and self.buf is not None:
                text = " ".join("".join(self.buf).split())
                if len(text) >= 12: self.items.append((self.heading, text))
                self.buf = None
            self.depth = max(0, self.depth - 1)
    def handle_data(self, data):
        if self.hbuf is not None: self.hbuf.append(data)
        if self.buf is not None: self.buf.append(data)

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

def spoken(text: str, words: int = 24) -> str:
    s = short(text, words).rstrip("…").rstrip(".") + "."
    return s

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
            hit = item_in(text, names)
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

def news_episode(latest: dict, topic_loader, catalog: dict, prices: dict, key: str, now: dt.datetime,
                 base_episode, gold, speech_gold):
    """The day's news episode, or None when Blizzard staff posted nothing in WoW: Forever this UTC day."""
    day = dt.date.fromisoformat(key)
    start = dt.datetime.combine(day, dt.time(0), UTC)
    if not start <= now < start + dt.timedelta(days=1, hours=6): return None
    found = []
    for t in candidates(latest, start):
        topic = topic_loader(t["id"])
        posts = staff_posts(topic, start, now)
        if posts: found.append((max(p["_at"] for p in posts), t, posts))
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
                scene["metric"] = f"{g:,.0f}g" if g >= 10 else f"{g:.2f}g"
                scene["note"] = f"{nm}: market price now on US PvP Horde"
                scene["voice"] += f" {nm} trades near {speech_gold(market)} on the auction house right now."
        ep["scenes"].append(scene)
    if not changes:
        ep["scenes"][0]["voice"] += " Check the full post on the Blizzard forums for the details."
    ep["source"] = url
    ep["post_ids"] = [p.get("id") for p in posts]
    return ep
