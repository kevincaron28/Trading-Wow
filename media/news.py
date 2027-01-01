"""GoldCandle "news" episodes: Blizzard's own WoW Forever posts (hotfixes, patch notes, blue posts), read by Grix.

Free, no keys: the public JSON of Blizzard's US forums (Discourse). Blizzard's own blue tracker
(groups/blizzard-tracker/posts.json) lists every staff post; we keep the WoW Forever ones (category or "Forever" in the
topic title), then read the newest topic's staff posts one by one (posts/<id>.json).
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
# WoW: Forever (346, 347: Kaivax's "Mage Tuning Incoming - December 22" and the Forever team's letter), its Bug Report
# subcategory (352, the hotfix threads) and its PTR (355). Dec 21: the tracker showed 347 and 355, which were missed.
FOREVER_CATEGORIES = {346, 347, 352, 355}
UTC = dt.timezone.utc
# Known Blizzard community managers on the WoW forums, used when the forum JSON carries no staff flag.
BLUES = {"kaivax", "linxy", "aggrend", "randiri", "blizzard"}
STAFF_TITLE = re.compile(r"blizzard|community manager|game designer|developer|producer", re.I)
MARKET_WORDS = re.compile(r"auction|vendor|price|gold|drop|loot|recipe|craft|profession|consumable|potion|flask|elixir|herb|ore|"
                          r"cloth|leather|enchant|reagent|mount|pet|attune|raid|dungeon|reward|cost", re.I)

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

def load_post(pid: int, get=None):
    """One forum post (cooked HTML, author, staff flags); None when the forum refuses it, so one bad post never stops
    the others."""
    try: return (get or fetch)(f"posts/{pid}.json")
    except (OSError, ValueError) as e:
        print(f"forum post {pid} refused ({e})"); return None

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

def forever_posts(tracker: dict, start: dt.datetime, now: dt.datetime) -> list[dict]:
    """Blue tracker rows for WoW Forever posted since start, newest first."""
    rows = []
    for p in tracker.get("posts", []) if isinstance(tracker, dict) else []:
        if not isinstance(p, dict) or not isinstance(p.get("topic_id"), int) or not isinstance(p.get("id"), int): continue
        t = when(p.get("created_at") or "")
        if not t or not start <= t <= now: continue
        title = str(p.get("topic_title") or "")
        if p.get("category_id") not in FOREVER_CATEGORIES and not re.search(r"\bforever\b", title, re.I): continue
        rows.append(dict(p, _at=t))
    return sorted(rows, key=lambda r: r["_at"], reverse=True)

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

GREETING = re.compile(r"^(hi|hello|hey|greetings|dear|good (morning|afternoon|evening))\b[^.!?]{0,40}[,!:.]?\s*", re.I)
SIGN_OFF = re.compile(r"^(thank you|thanks|see you|cheers|sincerely|best|regards|-|–|—)", re.I)

class _Prose(html.parser.HTMLParser):
    """The post's own paragraphs, in order: no lists, headings, quotes of other players, code or link previews."""
    SKIP = {"ul", "ol", "blockquote", "aside", "h1", "h2", "h3", "h4", "pre", "code", "table", "details"}
    VOID = {"br", "hr", "img", "input", "meta", "link", "wbr", "source"}
    def __init__(self):
        super().__init__(); self.paras = []; self.depth = 0; self.p = None
    def handle_starttag(self, tag, attrs):
        if tag in self.VOID:
            if tag == "br" and self.p is not None: self.p.append(" ")
            return
        cls = dict(attrs).get("class") or ""
        if self.depth: self.depth += 1                      # inside something skipped: count nesting until it closes
        elif tag in self.SKIP or (tag == "div" and re.search(r"quote|onebox|lightbox", cls)): self.depth = 1
        elif tag == "p": self.p = []
    def handle_endtag(self, tag):
        if tag in self.VOID: return
        if self.depth: self.depth -= 1
        elif tag == "p" and self.p is not None:
            text = " ".join("".join(self.p).split())
            if text: self.paras.append(text)
            self.p = None
    def handle_data(self, data):
        if self.p is not None and not self.depth: self.p.append(data)

LEAD_IN = re.compile(r"^(as (you|many of you)(['’]ve| have| may have)? (no doubt |probably |likely )?(noticed|seen|heard|know)[^,]*,\s*|"
                     r"(we|i)(['’]d| would)? (want(ed)?|like(d)?) to (take a (moment|minute) to )?((let you know|tell you)( that)?|"
                     r"(share|update you|give you an update|confirm|clarify)( with you)? that),?\s*|"
                     r"(we|i) (are|['’]re) (happy|excited|pleased) to (let you know|share|announce)( that)?\s*)", re.I)
GIST = re.compile(r"\b(will|won['’]t|going forward|intend|intention|plan|planned|coming|today|tomorrow|this week|next week|"
                  r"phase|realm|patch|launch|release|maintenance|change|fix|update|available|begin|starts?|ends?)\b", re.I)
FLUFF = re.compile(r"^(we appreciate|thank|thanks|we look forward|see you|we['’]re grateful|happy|enjoy)", re.I)

def summary(posts: list[dict], words: int = 30) -> str | None:
    """One line on what a prose post (a letter, an announcement) says, in Blizzard's own words.

    Kevin, Dec 19 ("Yes, add summaries"): a news episode about a post with no list of changes said only "check the
    forums". From the post's own paragraphs (greetings, dates, sign-offs, quotes of players skipped), the first whole
    sentence that says something will happen or change wins, with warm-up words ("We want to let you know that")
    taken off; else the first whole sentence that fits. A sentence is never cut short: one too long is passed over."""
    first_fit = None
    for p in posts:
        pr = _Prose(); pr.feed(p.get("cooked", "") or "")
        for para in pr.paras:
            text = GREETING.sub("", para).strip()
            if DATE_LINE.match(text) or SIGN_OFF.match(text): continue
            for sent in re.split(r"(?<=[.!?])\s+", text):
                sent = sent.strip()
                for _ in range(2): sent = LEAD_IN.sub("", sent).strip()
                n = len(sent.split())
                if not 6 <= n <= words or "http" in sent or FLUFF.match(sent) or sent.endswith("?"): continue
                sent = sent[0].upper() + sent[1:]
                sent = sent if sent[-1] in ".!" else sent.rstrip(",;:") + "."
                if GIST.search(sent): return sent
                first_fit = first_fit or sent
    return first_fit

def label_for(title: str) -> str:
    if re.search(r"hotfix", title, re.I): return "HOTFIXES"
    if re.search(r"patch notes|development notes|update notes|release notes", title, re.I): return "PATCH NOTES"
    if re.search(r"\btuning\b|class changes|balance", title, re.I): return "CLASS TUNING"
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
    first = first.rstrip(" ,;:(").rstrip(".")
    if first.count("(") > first.count(")"): first += ")"   # a list cut short inside brackets still closes them
    return first + "."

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

# Kevin, Dec 22 (media/ROADMAP.md item 50): "it mentions there are mage buffs but doesnt say what are the actuall buffs, we
# need better summaries and explanation, while also reducing the amount of wasted air time". A list of number changes of one
# kind under one heading ("Mage" > "Fireball base damage increased by 13%.") is read as one line with every figure:
# "Mage damage goes up: Pyroblast impact 11 percent, Fire Blast 9, ... and Arcane Wrath 19 percent." Only this exact shape is
# shortened (the ability, the kind of damage or healing, the direction, the percent, all copied from Blizzard's line);
# anything else is read as Blizzard wrote it, whole sentence.
CLASSES = ("warrior", "paladin", "hunter", "rogue", "priest", "shaman", "mage", "warlock", "druid")
STEP = re.compile(r"^(?P<ab>[A-Z][\w'’:\- ]{1,40}?)(?:\s*\((?P<q>[\w\- ]{1,24})\))?\s+(?:base\s+)?(?:(?P<k>impact|periodic|initial|direct)\s+)?"
                  r"(?P<m>damage|healing)\s+(?P<d>increased|reduced|decreased|lowered)\s+by\s+(?P<n>\d+(?:\.\d+)?)\s*%\.?$")


def step(text: str):
    """(ability as said, damage or healing, up?, percent as written) for a plain percent change, else None."""
    m = STEP.match(" ".join(text.split()))
    if not m: return None
    k, q = m.group("k"), (m.group("q") or "").strip()
    # "(non-periodic) base impact damage": "impact" already says non-periodic, so it is said once; any other note in
    # brackets ("Rank 1", "non-periodic" alone) is kept, without the brackets
    keep_q = q and not (k and re.search(r"periodic", q, re.I))
    said = " ".join(x for x in (m.group("ab").strip(), q if keep_q else "", k or "") if x)
    return (said, m.group("m"), m.group("d") == "increased", m.group("n"))


def is_class(head: str) -> str | None:
    h = str(head or "").strip().lower()
    return h if h in CLASSES else None


def meaning(head: str, noun: str, up: bool) -> str:
    """One short line on what a class's damage or healing change can mean for players and the auction house. A hedged rule
    of the game (stronger classes get more raid spots; mages and warlocks wear cloth and drink mana potions), never a price
    call: GoldCandle's own figures are the only prices said."""
    c = is_class(head)
    if not c: return ""
    who = c + "s"
    if up:
        return f"For the auction house: stronger {who} can mean more of them in raids, and more demand for their gear."
    return f"For the auction house: weaker {who} can mean fewer in raids, and less demand for their gear."


def group_line(head: str, steps: list) -> str:
    noun, up = steps[0][1], steps[0][2]
    who = f"{head.strip().title()} {noun}" if is_class(head) else noun.capitalize()
    said = [f"{ab} {n}" for ab, _, _, n in steps]
    said[0] += " percent"
    if len(said) > 1: said[-1] = "and " + said[-1] + " percent"
    return f"{who} goes {'up' if up else 'down'}: " + ", ".join(said) + "."


def group_card(head: str, steps: list, total: int) -> dict:
    noun, up = steps[0][1], steps[0][2]
    ns = sorted(float(n) for _, _, _, n in steps)
    fmt = lambda x: f"{x:g}%"
    span = fmt(ns[0]) if ns[0] == ns[-1] else f"{fmt(ns[0])} to {fmt(ns[-1])}"
    tag = ("BUFF" if up else "NERF") if is_class(head) else ("UP" if up else "DOWN")
    return dict(label=(short(head, 3).rstrip("…").upper()[:22] or "CHANGE"), title=f"{noun.capitalize()} {'up' if up else 'down'} {span}",
                metric=tag, tone="up" if up else "down", note=f"{len(steps)} of {total} changes • full post on the Blizzard forums",
                rows=step_rows(steps))


def step_rows(steps: list) -> list:
    """One card row per change (Kevin, Dec 22: "can we add visual for the alersts also"): the ability as said, its percent in
    green for a buff or red for a nerf, a bar as long as the change. group_line says "percent" after the first and last
    figure only, so the rows between are marked bare (broadcast_v2.card_cues lights them on the plain number)."""
    return [dict(key=ab, label=f"{'+' if up else '−'}{n}%", value=float(n), tone="up" if up else "down", bare=0 < i < len(steps) - 1)
            for i, (ab, _, up, n) in enumerate(steps)]


def entries(posts: list[dict], names: dict, limit: int = 3, only=None):
    """The changes a show reads, in pick_changes order: each is (head, text, hit) for one change, or (head, [steps], None)
    for a run of plain percent changes of one kind and direction under one heading (read as one line, one slot).
    only(head, text): keep just these changes (a Wowhead story about one class reads that class's lines)."""
    picked, total = pick_changes(posts, names, limit=999)
    if only: picked = [c for c in picked if only(*c[:2])]
    groups, order = {}, []
    for head, text, hit in picked:
        st = None if hit else step(text)
        if st:
            k = (head, st[1], st[2])
            if k not in groups: groups[k] = []; order.append(("g", k))
            groups[k].append(st)
        else:
            order.append(("c", (head, text, hit)))
    out = []
    for kind, v in order:
        if kind == "g":
            out.append((v[0], groups[v], None) if len(groups[v]) > 1 else (v[0], _text_of(posts, v[0], groups[v][0]), None))
        else:
            out.append(v)
        if len(out) == limit: break
    return out, total


def _text_of(posts, head, st):
    """Blizzard's own line for a lone step (a group of one is read as posted)."""
    for p in posts:
        for h, text in lines(p.get("cooked", "")):
            if h == head and step(text) == st: return text
    return st[0]


def change_scenes(changes, total, prices, speech_gold, pick, first_slot=1):
    """Cards and lines for entries(): a group card says every figure; a single change is Blizzard's whole first sentence.
    The meaning line goes once, after the first class group."""
    out, meant = [], False
    for head, text, hit in changes:
        if isinstance(text, list):
            sc = group_card(head, text, total); sc["voice"] = group_line(head, text)
            m = "" if meant else meaning(head, text[0][1], text[0][2])
            if m: sc["voice"] += " " + m; meant = True
        else:
            sc = dict(label=(short(head, 3).rstrip("…").upper()[:22] or "CHANGE"), title=short(text, 11), metric=verb_tag(text),
                      tone="gold", note="Full post on the Blizzard forums", voice=spoken(text, 30))
            st = None if hit else step(text)
            if st: sc.update(rows=step_rows([st]), tone="up" if st[2] else "down")
            if hit: add_price(sc, hit, prices, speech_gold, lambda options, slot=f"news-item{first_slot + len(out)}": pick(slot, options))
        out.append(sc)
    return out


def said_count(changes) -> int:
    return sum(len(t) if isinstance(t, list) else 1 for _, t, _ in changes)


def news_episode(tracker: dict, post_loader, catalog: dict, prices: dict, key: str, now: dt.datetime,
                 base_episode, gold, speech_gold, shape=None):
    """The day's Blizzard forum news episode (key YYYY-MM-DD), or None when staff posted nothing in WoW: Forever.
    shape(key, slot, n): produce.shape, which picks one of n sentence shapes per day (media/ROADMAP.md item 38); without
    it every line keeps its first shape."""
    return blizzard_episode(tracker, post_loader, catalog, prices, key, now, base_episode, gold, speech_gold, shape)

def forum_has_post(tracker, day: dt.date) -> bool:
    """Blizzard staff posted in WoW: Forever on the forum that UTC day (its own news show reads it)."""
    start = dt.datetime.combine(day, dt.time(0), UTC)
    return bool(forever_posts(tracker, start, start + dt.timedelta(days=1))) if isinstance(tracker, dict) else False

# How a kind of change is said in plain words, and what it means (Kevin, Dec 23: "say it plainly"). Keyed by the change
# with its numbers taken out; anything not here is said the way the list has it.
PLAIN = {
    "spell power coefficient removed": ("no longer scale with spell power",
                                        "Spell power gear and consumables no longer make them hit harder."),
}
AURA = [(r"\bMod Melee Attack Speed\b", "melee attack speed"), (r"\bMod Ranged Attack Speed\b", "ranged attack speed"),
        (r"\bRanged and melee attack speed\b", "ranged and melee attack speed"), (r"\bSpell Speed\b", "spell haste"),
        (r"\bApply Aura:\s*", ""), (r"\s+-\s*%", "")]
NUMBER_WORDS = {2: "Two", 3: "Three", 4: "Four", 5: "Five", 6: "Six", 7: "Seven", 8: "Eight", 9: "Nine", 10: "Ten",
                11: "Eleven", 12: "Twelve"}


def _aura(text: str) -> str:
    """A tooltip effect in plain words: "Ranged and Mod Melee Attack Speed 1%" -> "1% ranged and melee attack speed"."""
    t = re.sub(r"^effect\s*#?\d+\s*:?\s*", "", text.strip(), flags=re.I)
    for pat, rep in AURA: t = re.sub(pat, rep, t, flags=re.I)
    t = " ".join(t.split()).strip(" :")
    m = re.match(r"^(.*?)\s+(-?\d+(?:\.\d+)?%)$", t)
    return f"{m.group(2)} {m.group(1)[0].lower() + m.group(1)[1:]}" if m else t


def _label(c: dict) -> str:
    """How a change's thing is named: "Shadow Oil's Shadow Bolt", or one name when the item and its spell share it."""
    if c["spell"] and c["spell"] != c["thing"]: return f"{c['thing']}'s {c['spell']}"
    return c["thing"] or c["spell"]


def article_scenes(changes: list[dict], subject: str = "") -> list[dict]:
    """Cards and lines for the changes a Wowhead article lists (wowhead.article_changes), every one said (Kevin, Dec 23).
    Changes of one kind in one list ("... spell power coefficient removed (was 0.56)") make one card, with a row each
    (item, spell, old value), and one line that names every thing with its old value; a list that isn't the first is
    said as more of them. Tooltip effect lines become one plain sentence about what the item gives now. Anything else is
    its own card, said as written. subject: the item or thing the story is about (used for effect lines)."""
    out, meant = [], set()
    effects = [c for c in changes if c["effect"]]
    tooltip = [c for c in changes if not c["effect"] and re.match(r"(enchant|tooltip|item)\s+text\b", c["text"], re.I)]
    if effects:
        now = [_aura(c["after"]) for c in effects if _aura(c["after"])]
        who = subject or (effects[0]["thing"] if effects[0]["thing"] else "It")
        said = f"{who} now gives " + " and ".join(now) + "." if now else ""
        for c in tooltip:
            m = re.search(r"from (.+?) to (.+)$", c["text"])
            if m: said += f" Its tooltip now reads {m.group(2).strip().rstrip('.')}, not {m.group(1).strip()}."
        # a row for what each effect gives now ("new" where it gave nothing before), and the tooltip's new text
        rows = [dict(key=_aura(c["after"]), label="new" if not re.search(r"\d", _aura(c["before"])) else "now", value=1.0, tone="up",
                     bare=True, nobar=True) for c in effects[:8] if _aura(c["after"])]
        for c in tooltip:
            m = re.search(r"from (.+?) to (.+)$", c["text"])
            if m: rows.append(dict(key=f"Tooltip: {m.group(2).strip().rstrip('.')}", label="now", value=1.0, tone="up", bare=True, nobar=True))
        out.append(dict(label="CHANGE", title=short(f"{who} now gives " + (now[-1] if now else "more"), 9), metric="BUFF", tone="up",
                        note="Every change, from Wowhead's write-up", voice=said.strip(), rows=rows))
    rest = [c for c in changes if not c["effect"] and c not in tooltip] + ([c for c in tooltip] if not effects else [])
    # Blizzard's own percent lines quoted in the article ("Mage > Fireball base damage increased by 13%") are read the way
    # the forum show reads them: one line per class and direction with every figure (group_line, group_card).
    steps, keep = {}, []
    for c in rest:
        words = c["text"].split(" ", 1)
        head, text = (words[0], words[1]) if len(words) > 1 and is_class(words[0]) else ("", c["text"])
        st = step(text.rstrip("."))
        if st: steps.setdefault((c["block"], st[1], st[2]), []).append((c, st, head))
        else: keep.append(c)
    for k, items in steps.items():
        head = next((h for _, _, h in items if h), "")
        if len(items) == 1: keep.append(items[0][0]); continue
        items = [(c, st) for c, st, _ in items]
        sts = [st for _, st in items]
        sc = group_card(head, sts, len(changes)); sc["voice"] = group_line(head, sts)
        m = meaning(head, sts[0][1], sts[0][2])
        if m: sc["voice"] += " " + m
        sc["note"] = "Every change, from Wowhead's write-up"
        out.append(sc)
    rest = [c for c in rest if c in keep]
    groups, order = {}, []
    for c in rest:
        key = (c["block"], re.sub(r"[-\d.%]+", "#", c["rest"].lower()).strip())
        if key not in groups: groups[key] = []; order.append(key)
        groups[key].append(c)
    first_block = min((c["block"] for c in rest), default=0)
    for key in order:
        group = groups[key]
        if len(group) == 1:
            c = group[0]
            text = c["text"] if c["text"].endswith((".", "!")) else c["text"] + "."
            out.append(dict(label="CHANGE", title=short(text, 11), metric=verb_tag(text), tone="gold",
                            note="Every change, from Wowhead's write-up", voice=text))
            continue
        kind = key[1].replace("#", "").strip(" .")
        plain, means = PLAIN.get(kind, (kind, ""))
        n = len(group)
        if key[0] == first_block:
            who = f"{NUMBER_WORDS.get(n, str(n))} {'items' if all(c['item'] for c in group) else 'effects'}"
        else:
            who = f"{NUMBER_WORDS.get(n, str(n))} more effects"
        # Script research idea 2 (Kevin, Dec 23: "Ideas 1, 2, 3 and 8"): the line names every thing, but not its old value
        # ("was 0.56" means nothing to a listener); the card keeps each old value on its row. Each thing keeps its full
        # name (Shadow Oil's Shadow Bolt), so the line has every detail but the coefficients (Kevin, Dec 23: details).
        names = list(dict.fromkeys(_label(c) for c in group))
        said = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
        voice = f"{who} {plain}: {said}."
        if means and kind not in meant: voice += " " + means; meant.add(kind)
        tone = "down" if re.search(r"remov|reduc|nerf|lower|no longer", plain, re.I) else "up" if re.search(r"increas|buff", plain, re.I) else "gold"
        out.append(dict(label="CHANGES", title=short(f"{who} {plain}", 9), metric=str(n), tone=tone,
                        note="Every change, from Wowhead's write-up", voice=voice,
                        rows=[dict(key=(f"{c['thing']} · {c['spell']}" if c["spell"] else c["thing"])[:40], label=c["value"] or "changed",
                                   value=1.0, tone=tone if tone != "gold" else "down", bare=True, nobar=True) for c in group[:12]]))
    return out


def wowhead_episode(story: dict, catalog: dict, prices: dict, key: str, base_episode, speech_gold, tracker=None, post_loader=None,
                    article=None, told=None):
    """One Short for one WoW Forever announcement Wowhead reported (Kevin, Dec 21), told in our words (media/wowhead.py).
    key is YYYY-MM-DD-w<Wowhead news id>; the video description credits and links Wowhead (produce.metadata).

    Kevin, Dec 22 (media/ROADMAP.md item 50): "it mentions there are mage buffs but doesnt say what are the actuall buffs".
    For a class or raid story, Blizzard's own staff post on the forum (tracker, post_loader) gives the
    changes: the one posted from a day and a half before Wowhead's story to two hours after it that names the same class
    or raid. Its changes are read like the forum show's (every figure, Blizzard's words), the story's first line before them.
    With no such post, the show says so in one line instead of guessing.
    told(text): a change another Short already said (media/more_news.py), left out of this one."""
    told = told or (lambda text: False)
    ep = base_episode("news", key, story["at"].timestamp())
    ep["source"] = story["link"]; ep["post_ids"] = []; ep["wowhead"] = [story["link"]]
    if story.get("urgent"): ep["urgent"] = True   # a nerf, buff or hotfix renders first (studio3d/show_pick.py)
    scene = dict(label="WOWHEAD REPORTS", title=story["title"], metric=story["metric"], tone="gold",
                 note=f"Reported by Wowhead • {story['at']:%H:%M} UTC", voice=story["voice"])
    names = catalog_names(catalog)
    hit = item_in(story["text"], names)
    ep["scenes"] = [scene]
    if story.get("kind") in DETAIL_KINDS:
        found = blizzard_post(story, tracker, post_loader)
        if found:
            post, url, only = found
            changes, total = entries([post], names, limit=8, only=lambda head, text: only(head, text) and not told(text))
            if changes:
                first = re.split(r"(?<=[.!?])\s+", story["voice"].strip())
                scene["voice"] = first[0]
                scene["note"] += " • changes from Blizzard's own post"
                more = change_scenes(changes, total, prices, speech_gold, lambda slot, options: options[0])
                if not any("For the auction house" in sc["voice"] for sc in more) and len(first) > 1:
                    more[-1]["voice"] += " " + " ".join(first[1:])
                ep["scenes"] += more; ep["blizzard"] = url; ep["post_ids"] = [post.get("id")]; ep["full_list"] = True
    # Kevin, Dec 23: "the rogue hotfix video still doesnt have details on what the hotfixes are". Wowhead's own article lists
    # them (article: wowhead.article_parts of its page); every listed change is read, and a story about a change with none
    # listed anywhere makes no Short (produce.py names it in the day's news alert).
    listed = [c for c in wowhead_lines(article) if not told(c["text"])]
    if listed and not ep.get("blizzard"):
        first = re.split(r"(?<=[.!?])\s+", scene["voice"].strip())
        scene["voice"] = first[0]
        scene["note"] += " • every change from the write-up"
        ep["scenes"] += article_scenes(listed, story.get("what") or ""); ep["full_list"] = True
    elif story.get("kind") in DETAIL_KINDS and not ep.get("blizzard"):
        return None
    if hit: add_price(scene, hit, prices, speech_gold)
    return ep


def wowhead_lines(article):
    """The change lines of an article (markup, names), or []."""
    if not article: return []
    import wowhead
    markup, names = article
    return wowhead.article_changes(markup, names)


DETAIL_KINDS = ("class", "raid", "hotfix", "craft", "gear")   # stories we can match to one post by a name in it
GENERIC = {"enchant", "enchants", "consumable", "consumables", "item", "items", "gear", "farm", "gold", "the", "and", "of",
           "oil", "oils", "set", "bonus"}


class _AllOf:
    """search(text): every pattern is in text (a changed thing named by two words, in any order)."""
    def __init__(self, pats): self.pats = pats
    def search(self, text): return all(p.search(text) for p in self.pats)


def blizzard_post(story: dict, tracker, post_loader):
    """(post, url, only) for Blizzard's own forum post behind a Wowhead story, or None. only(head, text) keeps the changes
    about the story's class or raid (a tuning post can cover several)."""
    if not isinstance(tracker, dict) or not post_loader: return None
    low = story["text"].lower()
    if story.get("kind") == "class":
        c = next((c for c in CLASSES if re.search(rf"\b{c}s?\b", low)), None)
        if not c: return None
        word = re.compile(rf"\b{c}s?\b", re.I)
        only = lambda head, text: bool(word.search(head) or word.search(text))
    elif story.get("what"):
        # Dec 23 (Kevin: "list the updates or notes"): a hotfix, crafting or gear story names the changed thing; Blizzard's
        # line about it has its first two telling words (Arcanum of Rapidity Enchant -> "arcanum", "rapidity").
        keys = [w for w in re.findall(r"[a-z']+", story["what"].lower()) if w not in GENERIC and len(w) > 2][:2]
        if not keys: return None
        pats = [re.compile(rf"\b{re.escape(k)}", re.I) for k in keys]
        word = _AllOf(pats)
        only = lambda head, text: word.search(f"{head} {text}")
    else:
        import wowhead
        r = next((r for r in wowhead.RAIDS if r.lower() in low), None)
        if not r: return None
        word = re.compile(re.escape(r), re.I)
        only = lambda head, text: bool(word.search(head) or word.search(text))
    for row in forever_posts(tracker, story["at"] - dt.timedelta(hours=36), story["at"] + dt.timedelta(hours=2)):
        p = post_loader(row["id"])
        if not isinstance(p, dict) or not is_staff(p) or not lines(p.get("cooked", "")): continue
        if not (word.search(str(row.get("topic_title") or "")) or word.search(p.get("cooked", ""))): continue
        return p, f"{FORUM}t/{row['topic_id']}/{p.get('post_number', 1)}", only
    return None

def catalog_names(catalog: dict) -> dict:
    names = {}
    for item, row in catalog.items():
        if isinstance(row, list) and row and isinstance(row[0], str) and row[0].strip(): names[item] = row[0].strip()
    return names

def add_price(scene: dict, hit, prices: dict, speech_gold, pick=None):
    """The item's current market price on the card and in the line, and how far it sits from its own week.
    pick(options): which sentence shape the spoken line takes (media/ROADMAP.md item 38); without it, the first."""
    pick = pick or (lambda options: options[0])
    item, nm = hit
    row = prices.get(item)
    market = row[1] if isinstance(row, list) and len(row) > 1 and isinstance(row[1], (int, float)) and row[1] > 0 else None
    if not market: return
    g = market / 10000
    scene["metric"] = f"{g:,.0f}g" if g >= 10 else f"{g:.2f}g" if g >= 1 else f"{market / 100:.0f}s"
    scene["note"] = f"{nm}: market price now on US PvP Horde"
    avg = row[5] if len(row) > 5 and isinstance(row[5], (int, float)) and row[5] > 0 else None
    c = (market / avg - 1) * 100 if avg else 0
    # Script research idea 2: the item was just named by the change itself, so the price line says "It", not the name again.
    it = bool(re.search(r"\b" + re.escape(nm) + r"\b", scene.get("voice", "")))
    if abs(c) >= 5:
        # The price and how far it sits from its own week, so viewers see whether the market already moved.
        g = speech_gold(market)
        week = f"{abs(c):.0f} percent {'above' if c > 0 else 'below'} its seven day average"
        scene["voice"] += " " + (pick([f"It trades near {g}, {week}.", f"It's about {g} now, {week}.", f"It's near {g} now, {week}."]) if it else
                                 pick([f"{nm} trades near {g}, {week}.", f"{nm}: about {g}, {week}.", f"Near {g} now: {nm}, {week}."]))
        scene["note"] += f" • {'+' if c > 0 else '−'}{abs(c):.0f}% vs 7-day average"
    else:
        g = speech_gold(market)
        scene["voice"] += " " + (pick([f"It trades near {g} on the auction house right now.", f"On the auction house, it trades near {g} now.",
                                       f"It's near {g} on the auction house now."]) if it else
                                 pick([f"{nm} trades near {g} on the auction house right now.",
                                       f"On the auction house, {nm} trades near {g} now.", f"{nm} is near {g} on the auction house now."]))

def blizzard_episode(tracker: dict, post_loader, catalog: dict, prices: dict, key: str, now: dt.datetime,
                     base_episode, gold, speech_gold, shape=None):
    """The day's episode from Blizzard's own forum posts, or None when staff posted nothing in WoW: Forever this UTC day."""
    pick = (lambda slot, options: options[shape(key, slot, len(options))]) if shape else (lambda slot, options: options[0])
    day = dt.date.fromisoformat(key)
    start = dt.datetime.combine(day, dt.time(0), UTC)
    if not start <= now < start + dt.timedelta(days=1, hours=6): return None
    rows = forever_posts(tracker, start, now)
    if not rows: return None
    posts, topic = [], None
    for tid in list(dict.fromkeys(r["topic_id"] for r in rows))[:4]:   # newest WoW Forever blue post first; next topic if unreadable
        title = next(r.get("topic_title") or "" for r in rows if r["topic_id"] == tid)
        for r in [r for r in rows if r["topic_id"] == tid][:5]:
            p = post_loader(r["id"])
            if not isinstance(p, dict) or not is_staff(p): continue
            t = when(p.get("created_at") or "")
            if t and start <= t <= now and p.get("topic_id", tid) == tid: posts.append(dict(p, _at=t))
        if posts: topic = {"id": tid, "title": title}; break
    if not posts: return None
    return post_episode(posts, topic, catalog, prices, key, base_episode, speech_gold, pick)


def post_episode(posts: list[dict], topic: dict, catalog: dict, prices: dict, key: str, base_episode, speech_gold, pick, told=None, say=None):
    """The episode that reads these staff posts of one topic ({"id", "title"}).
    media/more_news.py makes one per post, with told(text): a change another Short already said, left out of this one; and say:
    its own "label", "title" (from the changes), "intro" (the sentence shapes), "gist" (the sentence a post with no list is read by)
    and "untitled" (the title is only on the card: the line says the same right after)."""
    say = say or {}
    posts.sort(key=lambda p: p["_at"])
    newest = posts[-1]["_at"]
    title = re.sub(r"^(world of warcraft:?\s*|wow:?\s*)?forever\s*[:\-–]?\s*", "", str(topic.get("title") or ""), flags=re.I).strip() or "WoW Forever news"
    title = say.get("title") or title
    label = say.get("label") or label_for(str(topic.get("title") or ""))
    names = catalog_names(catalog)
    # Kevin, Dec 22-23: patch notes and hotfix episodes list the changes. Up to six are said (a long post's market changes
    # first); the card says how many the post has in all.
    changes, total = entries(posts, names, limit=6, only=(lambda head, text: not told(text)) if told else None)
    url = f"{FORUM}t/{topic['id']}/{posts[-1].get('post_number', 1)}"
    ep = base_episode("news", key, newest.timestamp())
    stamp = newest.strftime("%H:%M UTC")
    count = f"{total}" if total >= 2 else "NEW"
    # Sentence shapes (media/ROADMAP.md item 38): one per day, never more words than the first. "{total} changes are listed"
    # stays word for word in every shape: studio3d/show_script.news_count reads the count from it.
    intro = pick("news-intro", say.get("intro") or {"HOTFIXES": ["Blizzard just posted new hotfixes for WoW Forever", "New WoW Forever hotfixes from Blizzard",
                                             "Fresh hotfixes for WoW Forever, from Blizzard"],
                                "PATCH NOTES": ["Blizzard just posted patch notes for WoW Forever", "New WoW Forever patch notes from Blizzard",
                                                "Fresh patch notes for WoW Forever, from Blizzard"],
                                "CLASS TUNING": ["Blizzard just posted class tuning for WoW Forever", "New WoW Forever class tuning from Blizzard",
                                                 "Fresh class tuning for WoW Forever, from Blizzard"],
                                "SERVER NEWS": ["Blizzard posted a server update for WoW Forever", "A WoW Forever server update from Blizzard",
                                                "Server news for WoW Forever, from Blizzard"]}.get(
                                    label, ["Blizzard posted news for WoW Forever", "News for WoW Forever, from Blizzard",
                                            "Blizzard has WoW Forever news"]))
    market_hit = any(hit for _, _, hit in changes)
    after = pick("news-after", ["Here is what matters for your gold.", "Here's what touches your gold.", "These matter for your gold."]
                 if market_hit else ["Here they all are.", "Here they are.", "All of them follow."] if said_count(changes) >= total else
                 ["Here are the main ones.", "The main ones follow.", "Here are the big ones."])
    voice = f"{intro}." + ("" if say.get("untitled") else f" {short(title, 14).rstrip('…')}.") + (f" {total} changes are listed. {after}" if total >= 2 else "")
    ep["scenes"] = [dict(label=label, title=short(title, 10), metric=count, tone="gold",
                         note=f"Official Blizzard forum post • {stamp}", voice=voice)]
    ep["scenes"] += change_scenes(changes, total, prices, speech_gold, pick)
    if changes: ep["full_list"] = True
    if not changes:
        gist = say.get("gist") or summary(posts)
        ep["scenes"][0]["voice"] += (" " + pick("news-gist", [f"In their words: {gist} The full post is on the Blizzard forums.",
                                                               f"In their words: {gist} Full post on the Blizzard forums.",
                                                               f"Their words: {gist} The full post is on the Blizzard forums."]) if gist else
                                     " " + pick("news-gist0", ["Check the full post on the Blizzard forums for the details.",
                                                               "The details are in the full post on the Blizzard forums.",
                                                               "Read the full post on the Blizzard forums for details."]))
    ep["source"] = url
    ep["post_ids"] = [p.get("id") for p in posts]
    return ep
