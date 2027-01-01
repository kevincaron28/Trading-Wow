"""More Blizzard news Shorts (Kevin, Jan 1 2027: "More news"; media/ROADMAP.md item 23). Switch: GOLDCANDLE_MORE_NEWS=off
(environment or repository variable) goes back to the rules before it.

Before: one Short a day from Blizzard's forum, made from the first post of that UTC day, so every later post that day was
lost; and every hotfix Wowhead wrote about was dropped on a day Blizzard posted anything at all.

Now every real post stands by itself:
  1. Blizzard's forum (the same WoW Forever sections, staff posts only): one Short per post, for a day after it.
     A post needs at least one listed change that no Short said yet, or one whole sentence of Blizzard's that says something
     changes, is fixed, opens or gets a date. A post with neither ("we're looking into it", "see the forums") gets none.
  2. Wowhead's reports of Blizzard changes: also hotfixes it calls "hotfixed", raid nerfs that only name the raid, and a date
     Blizzard sets ("... Goes Live February 4th": the date has to be in the headline and in the report).
  3. Nothing twice: a change one Short said is left out of the next one. A report of changes from a post that has its own
     Short needs LEFT of them still unsaid (a nerf or buff: one, when none of it was said). The same answer pasted in several topics counts once.
  4. At most MAX_DAY a UTC day, oldest first; at most wowhead.CAP of them are neither a change nor a forum post.

Every check from before holds: staff posts only, Blizzard's own words and figures, Wowhead's words never read out, a change
story with no readable list gets no Short, credits and links in the description, one Short per key.
Keys: a forum post's is <UTC day>-w8<last 8 digits of its id>, so it fits the news shows' names (Wowhead's own ids are far
below 800 million; media/player_news.py uses w9).

  python media/wowhead.py due                          the keys due now (calls due() here while the switch is on)
  python media/more_news.py replay 2026-12-15 2027-01-01 [feed.xml ...]   what the rules would have made, and why not; posts nothing
"""
from __future__ import annotations
import datetime as dt, json, os, pathlib, re, sys

import news, wowhead

UTC = dt.timezone.utc
WINDOW = wowhead.WINDOW               # a story can get its Short for a day after it was posted
BEFORE = dt.timedelta(hours=36)       # how far back posts are read to know what was said already
MAX_DAY = 6
LEFT = 3                              # unsaid changes a report needs when Blizzard's own post with them already has a Short
SPEAK = 32.0                          # seconds of changes one Short has room for (show_script.LIST_BUDGET less the hello and the close); a
MOST = 6                              # longer list used to stop the show, because its check refuses to drop a change it was given
KEY = re.compile(r"^\d{4}-\d{2}-\d{2}-w8\d{8}$")
# Sections of the same forum that are other games (retail, its test realm, Burning Crusade): their posts are never ours. A staff
# post in a section in neither list is named in the run's log, so a new WoW Forever section is noticed.
OTHER_GAMES = {171, 335, 353}

# A sentence that is news: something changes, is fixed, opens, or gets a date.
NEWSY = re.compile(r"\b(will|won['’]t|going forward|plan(s|ned)?|intend(ed)?|intention|coming (soon|to|in|on|with|next)|tomorrow|next (week|month|patch)|"
                   r"launch(es|ed|ing)?|releas(es|ed|ing)|now live|no longer|now (available|open|enabled)|(opened|enabled|disabled|removed|added|changed|"
                   r"increased|reduced|lowered|raised|fixed|adjusted)|hotfix(es|ed)?|goes live|go live|begins?|starts on|opens)\b", re.I)
# The best one says what changes: a "will", "now" or "starting" with a change in it.
PLAINLY = re.compile(r"(?=.*(\bwill\b|\bwon['’]t\b|\bstarting\b|\bnow\b|\bno longer\b|\bgoing forward\b|\b(we|have|has)(['’]ve)? (enabled|opened)\b))"
                     r"(?=.*\b(reduc|increas|adjust|chang|fix|roll|remov|add(ed|ing)?\b|enabl|open|live\b|launch|affect|lost\b|available|releas|replac|restor|lower|rais))", re.I | re.S)
# ... but not one about what Blizzard will say, watch or think about.
TALK = re.compile(r"\bpodcast\b|\b(ready|plan|want|like) to (share|discuss|talk)\b|\b(share|talk|say|hear|read|learn|tell you|know) (you )?more\b|\bthoughts\b|\bfeedback\b|\bkeep (an eye|you)\b|\bcontinue to (monitor|watch|listen|look)\b|"
                  r"\bstay tuned\b|\b(more|further) (information|details|updates?)\b", re.I)
NOT_NEWS = re.compile(r"\bnew (video|trailer)\b|\bhighlight(s|ing)\b|\b(did|does|do|is|are|was|were)(n['’]t| not)\b|\bnever\b|\binterview\b", re.I)
HOTFIXED = re.compile(r"\bhotfixed\b", re.I)
VAGUE = re.compile(r"^(almost|every|all|over|more|some|several|many|most|various|another|new|\d)", re.I)   # "Almost Every ... nerfed" names nothing
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
DATED = re.compile(rf"^(?P<what>\S.{{2,48}}?)\s+(?P<verb>goes live|go live|launch(?:es|ing)?|releas(?:es|ing)|arriv(?:es|ing)|begins?|starts?|opens?|coming)\s+"
                   rf"(?:on\s+)?(?P<month>{MONTHS})\s+(?P<day>\d{{1,2}})(?:st|nd|rd|th)?\b", re.I)


def on(env=None):
    return (env if env is not None else os.environ).get("GOLDCANDLE_MORE_NEWS", "on").strip().lower() not in ("off", "0", "false", "no")


# ---------------------------------------------------------------- the same change, said once
def _words(text): return re.findall(r"[a-z]+|\d+(?:\.\d+)?", text.lower().replace("’", "'"))


def same(a: str, b: str) -> bool:
    """Two lines about one change: the same figures, and the same words but for a few left out (Wowhead's copy of Blizzard's line drops a word
    here and there), or one inside the other."""
    x, y = _words(a), _words(b)
    if not x or not y: return False
    if [w for w in x if w[0].isdigit()] != [w for w in y if w[0].isdigit()]: return False
    short, long = sorted((" ".join(x), " ".join(y)), key=len)
    if len(short.split()) >= 5 and short in long: return True
    x, y = set(x), set(y)   # one word swapped is another change ("Arcane Blast" for "Arcane Missiles"): one holds all of the other
    return (x <= y or y <= x) and len(x & y) >= 0.7 * len(x | y)


def tidy(cooked: str) -> str:
    """A post's lists with one list item per change, so the count said and the lines read are Blizzard's changes and nothing else:
    developers' notes go; a change with its details in a list below it ("... given the training for free." and four places) is the
    change; "The following recipes ...:" takes its names into the line."""
    c = re.sub(r"<li>\s*(?:<\w+>\s*)*developers?[’'] notes?\b(?:(?!<li>|</li>).)*</li>", "", cooked or "", flags=re.S | re.I)
    c = re.sub(r"<ul>\s*</ul>", "", c)
    def one(m):
        line = m.group(1).strip()
        below = [" ".join(re.sub(r"<[^>]+>", " ", x).split()) for x in re.findall(r"<li>(.*?)</li>", m.group(2), re.S)]
        if line.endswith((".", "!")): return f"<li>{line}</li>"
        if any(re.search(r"\d|[.!]$", x) or len(x.split()) > 8 for x in below): return m.group(0)   # they are the changes
        names = below if len(below) <= 6 else below[:5] + [f"{len(below) - 5} more"]
        return f"<li>{line} {', '.join(names[:-1]) + ' and ' + names[-1] if len(names) > 1 else names[0]}.</li>"
    return re.sub(r"<li>((?:(?!<ul>|<li>|</li>|<strong>).){25,}?[.!:])\s*<ul>((?:\s*<li>(?:(?!<li>|</li>).)*</li>)+)\s*</ul>\s*</li>", one, c, flags=re.S)


def _lines(post): return news.lines(post.get("cooked", ""))


def _cut(text) -> bool:
    """Can't be said whole: news.change_scenes reads a change's first sentence, up to 30 words, and takes a name like "Eureka!" for
    its end."""
    first = re.split(r"(?<=[.!?])\s+", text.strip())[0]
    if re.search(r"[.!?]\s+[a-z]", text) or first.count("(") > first.count(")"): return True
    return len(first.split()) > 30


ABILITY = r"['’s]{0,2}\s+(?:\w+\s+){0,2}(?:damage|spell|cast|aura|duration|radius|cooldown|debuff|ticks?|pulses?)\b"


def spells(lines, names) -> set:
    """Items whose name in this list is a spell's ("Ruinous Blight initial damage reduced by 10%"): they get no price line here."""
    text = "\n".join(t for _, t in lines).lower()
    return {i for i, n in names.items() if len(n) >= 6 and n.lower() in text and re.search(re.escape(n.lower()) + ABILITY, text)}


def _seconds(entry, heads) -> float:
    """About how long a change (news.entries) takes to say, a little over: words at the anchors' pace, a pause, its price line."""
    head, text, hit = entry
    if isinstance(text, list): voice = news.group_line(head, text) + " " + (news.meaning(head, text[0][1], text[0][2]) if head not in heads else "")
    else: voice = news.spoken(text, 30)
    heads.add(head)
    return len(voice.split()) / 2.75 + 0.5 + (5.0 if hit else 0.0)


def fit(post, names, want, most=MOST):
    """The changes of a post one Short says, out of the ones want(head, text) asks for: what touches people's gold first (an item
    we track, then GOLD), then the post's own order, as many as there is time for (at least one)."""
    every, _ = news.entries([post], names, limit=999, only=want)
    spell = lambda e: not isinstance(e[1], list) and re.search(r"\bspell\b", e[1], re.I)   # a monster's "Drink Healing Potion spell" sells nothing
    every.sort(key=lambda e: (0 if e[2] and not spell(e) else 1, 0 if not isinstance(e[1], list) and GOLD.search(e[1]) and not spell(e) else 1))
    out, used, heads = [], 0.0, set()
    for e in every:
        t = _seconds(e, heads)
        if out and (len(out) == most or used + t > SPEAK): continue
        out.append(e); used += t
    return out


def _said(changes, lines):
    """Blizzard's own lines behind the changes a Short says (news.entries: a line, or a run of percent changes)."""
    out = []
    for head, text, _ in changes:
        if isinstance(text, list): out += [t for h, t in lines if h == head and news.step(t) in text]
        else: out.append(text)
    return out


# ---------------------------------------------------------------- Blizzard's forum
def key_of(post_id: int, at: dt.datetime) -> str: return f"{at:%Y-%m-%d}-w8{post_id % 10**8:08d}"


def _reply(row, ours=()) -> bool:
    """Staff answering in a topic a player opened: the topic's title is a player's words, never read out. ours: the topics
    Blizzard opened itself (the tracker has their first post); a title that names hotfixes, notes or tuning is Blizzard's too."""
    return (row.get("post_number") or 1) > 1 and row["topic_id"] not in ours and news.label_for(str(row.get("topic_title") or "")) == "BLUE POST"


def gist(post) -> str | None:
    """The whole sentence of a post that says the news, in Blizzard's words, cleaned by the same rules as news.summary: the first
    one that says a change PLAINLY, else the first NEWSY one, never one only about talking (TALK); up to 30 words, or up to 42 when
    there is no shorter one."""
    pr = news._Prose(); pr.feed(post.get("cooked", "") or "")
    for most, kind in ((30, PLAINLY), (42, PLAINLY), (30, NEWSY), (42, NEWSY)):
        for para in pr.paras:
            for sent in re.split(r"(?<=[.!?])\s+", para):
                s = news.summary([dict(cooked=f"<p>{sent}</p>")], words=most)
                if s and kind.search(s) and not TALK.search(s): return s
    return None


def _clause(text: str) -> str:
    """A short card title from Blizzard's sentence: its main part, before "when", "while", a comma and the like."""
    t = re.sub(r"^(with|as of|in|after|following)\b[^,]{3,60},\s*", "", text.strip(), flags=re.I).rstrip(".!")
    cut = re.split(r",|;|\s+(?:when|while|if|because|so|that|which|for all|until|unless)\s+", t)[0].strip()
    t = cut if len(cut.split()) >= 4 else t
    w = t.split()
    while len(w) > 9 or (len(w) > 4 and w[-1].lower() in wowhead.SMALL | {"is", "are", "be", "by", "with", "from", "or"}): w.pop()
    return (w[0][:1].upper() + w[0][1:] + " " + " ".join(w[1:])).strip()


# What a card title leads with when a list has it: the sections whose changes touch what people buy, sell and gather.
GOLD = re.compile(r"\bherbs?\b|\bore\b|\bpotions?\b|\bflasks?\b|\belixirs?\b|\blotus\b|\brecipes?\b|\bsells? for\b|\bgold\b|\bauction\b|\bvendor|\bdrops?\b|"
                  r"\bbind-on|\breagents?\b|\bprofession|\bcraft", re.I)


def _heads(said, lines) -> list[str]:
    out = []; said = sorted(said, key=lambda t: not GOLD.search(t))
    for t in said:
        h = next((h for h, x in lines if x == t), "")
        if 2 < len(h) <= 24 and not re.search(r"[.!?]", h) and h not in out: out.append(h)
    return out


def _bare(title): return re.sub(r"^(world of warcraft:?\s*|wow:?\s*)?forever\s*[:\-–]?\s*", "", title, flags=re.I).strip()


def _say(row, post, said, lines, ours=()):
    """What the episode calls this post: its label, title and first sentence. Names come from Blizzard's own headings and lines."""
    title = str(row.get("topic_title") or ""); label = news.label_for(title)
    ptr = re.search(r"\bptr\b|public test realm", title, re.I)
    say = {}
    if ptr:
        # never told as if it were in the live game
        say = dict(label="TEST REALM", intro=["News for the WoW Forever test realm, from Blizzard", "Blizzard posted about the WoW Forever test realm",
                                              "From Blizzard, for the WoW Forever test realm"])
    elif _reply(row, ours):
        name = _clause(said[0] if said else gist(post))
        say = dict(label="BLUE POST", untitled=True, title="Blizzard answers players" if re.match(r"(this|that|these|those|it|we|they|yes|no)\b", name, re.I) else name,
                   intro=["Blizzard answered players on the WoW Forever forums", "An answer from Blizzard on the WoW Forever forums",
                          "Blizzard replied to players about WoW Forever"])
    elif label == "HOTFIXES" and said:
        # one thread holds every hotfix list and Blizzard renames it each time; what is in this list tells two of them apart
        heads = _heads(said, lines)[:2]
        if heads: say = dict(title="Hotfixes: " + " and ".join(heads))
    elif label == "CLASS TUNING" and said:
        # Dec 12: two posts a minute apart, both "Class Tuning Incoming - December 15", one for healers and one for warriors
        heads = [h for h in _heads(said, lines) if news.is_class(h)][:2]
        if heads and not any(h.lower() in title.lower() for h in heads): say = dict(title=f"{_bare(title)}: {' and '.join(heads)}")
    elif label == "BLUE POST" and (row.get("post_number") or 1) > 1:
        say = dict(title=f"Follow-up: {_bare(title)}")
    if not said: say["gist"] = gist(post)
    return say


# ---------------------------------------------------------------- Wowhead
def topic(story: dict) -> dict | None:
    """wowhead.topic with the wider rules: the story in our own words, or None."""
    title = re.sub(r"\s+in\s+(wow:?\s*)?forever\b(\s+hotfix(es)?\b)?", "", story["title"], flags=re.I).strip()
    m = DATED.match(re.sub(r"^(world of warcraft|wow)\s*:\s*forever\s*[-–—:]?\s*", "", title, flags=re.I))
    if m:
        # the date has to be in the report itself too, and still ahead
        report = story["text"][len(story["title"]):]
        day = int(m["day"]); month = m["month"].title(); n = MONTHS.split("|").index(month) + 1
        year = story["at"].year + (1 if n < story["at"].month else 0)
        try: when = dt.date(year, n, day)
        except ValueError: return None
        if when < story["at"].date() or not re.search(rf"\b{month}\s+{day}(st|nd|rd|th)?\b", report, re.I): return None
        what = m["what"].strip(" -–—:")
        if VAGUE.match(what) or re.search(r"\b(maintenance|quest|podcast|episode)\b", what, re.I): return None
        return dict(kind="date", title=f"{what}: {month[:3]} {day}", metric=f"{month[:3].upper()} {day}",
                    voice=f"Blizzard has set the date for the Forever {what}: {month} {day}. New content can change what people buy, so plan your gold before then.")
    s = dict(story, title=re.sub(r"\b(massive|big|huge|major|more|additional|further)\s+(nerfs?|buffs?|changes)\s+to\b", r"\2 to", title, flags=re.I))
    # a raid story often names only the raid ("Massive Nerfs to Hyjal Summit"), not the word raid
    if any(r.lower() in s["text"].lower() for r in wowhead.RAIDS): s["text"] += " (raid)"
    tp = wowhead.topic(s)
    if not tp or tp["kind"] not in news.DETAIL_KINDS: return tp
    # "Elder Minderel Didn't Get Nerfed", "changes that don't match the announced nerfs", a video about professions: no change
    if NOT_NEWS.search(story["title"]) or re.search(r"\b(did|do|does)(n['’]t| not)\b", story["text"], re.I): return None
    return None if tp.get("what") and VAGUE.match(tp["what"]) else tp


def reports(items: list[dict], start: dt.datetime, now: dt.datetime, why=None) -> list[dict]:
    """Wowhead stories about something Blizzard changed or announced, told in our words, oldest first."""
    why = why if why is not None else {}; out = []
    for s in sorted(items, key=lambda s: s["at"]):
        if not start <= s["at"] <= now or "Forever" not in s.get("cats", []): continue
        k = wowhead.key(s)
        if wowhead.NOT_NEWS.search(s["title"]): why[k] = "a guide, a find, a recap or an opinion"; continue
        tp = topic(s)
        official = wowhead.OFFICIAL.search(s["text"]) or HOTFIXED.search(s["text"]) or (tp and tp["kind"] == "date")
        if not official: why[k] = "nothing Blizzard changed or announced"; continue
        if not tp: why[k] = "nothing we can tell in our own words"; continue
        out.append({**s, "headline": s["title"], "urgent": tp["kind"] in wowhead.BALANCE, **tp})
    return out


# ---------------------------------------------------------------- what gets a Short
def stories(tracker, load_post, items, article, now, names=None, start=None, why=None) -> list[dict]:
    """Every story that gets a Short, oldest first: {"key", "at", "source": "forum" or "wowhead", "told": told(text), a
    change this one leaves out, ...}. load_post(id): a forum post; article(story): wowhead.article_parts of its page, or None when it can't be read.
    why: a dict that gets {key: the reason} for everything left out."""
    why = why if why is not None else {}
    first = start or dt.datetime.combine((now - WINDOW).date(), dt.time(0), UTC)
    rows = news.forever_posts(tracker, first - BEFORE, now) if isinstance(tracker, dict) else []
    found = reports(items or [], first, now, why)
    if not any(r["_at"] >= now - WINDOW for r in rows) and not any(s["at"] >= now - WINDOW for s in found) and not start: return []
    names = (names() if callable(names) else names) or {}   # a function: the item list is only read when there is something to tell
    posts = {}; ours = {p["topic_id"] for p in tracker["posts"] if p.get("post_number") == 1 and news.is_staff(p)} if rows else set()
    for r in rows:
        p = load_post(r["id"])
        if not isinstance(p, dict) or not news.is_staff(p): why[key_of(r["id"], r["_at"])] = "can't be read, or isn't by Blizzard"; continue
        posts[r["id"]] = dict(p, cooked=tidy(p.get("cooked", "")))
    line = [("forum", r["_at"], r) for r in rows if r["id"] in posts] + [("wowhead", s["at"], s) for s in found]
    out, told, texts, per_day = [], [], [], {}
    for source, at, x in sorted(line, key=lambda v: (v[1], v[0])):
        known = list(told); is_told = lambda text, known=known: any(same(text, t) for t in known)
        day = per_day.setdefault(at.date(), {"all": 0, "other": 0, "kinds": set()})
        if source == "forum":
            k = key_of(x["id"], at); post = posts[x["id"]]; lines = _lines(post)
            text = " ".join(re.sub(r"<[^>]+>", " ", post.get("cooked", "")).split())
            if any(same(text, t) for t in texts): why[k] = "the same answer as in another topic"; continue
            texts.append(text)
            fresh = [t for _, t in lines if not is_told(t)]
            g = None if lines else gist(post)
            if lines and not fresh: why[k] = "every change in it was already in a Short"; continue
            if not lines and not g: why[k] = "nothing in it changes, opens or gets a date"; continue
            if g and is_told(g): why[k] = "already in a Short"; continue
            # a change too long to say whole is left to the full post, unless the list has nothing else
            skip = (lambda t, is_told=is_told: is_told(t) or _cut(t)) if any(not _cut(t) for t in fresh) else is_told
            off = spells(lines, names); items_here = {i: n for i, n in names.items() if i not in off}
            said = _said(fit(post, items_here, lambda head, t: not skip(t)), lines)
            entry = dict(key=k, at=at, source="forum", row=x, post=post, off=off, told=lambda t, said=frozenset(said): t not in said, say=_say(x, post, said, lines, ours), urgent=bool(said))
            saying = said or [g]
        else:
            k = wowhead.key(x); page = None; lines = []; skip = is_told; again = False
            if x["kind"] in news.DETAIL_KINDS:
                hit = news.blizzard_post(x, {"posts": [dict(r) for r in rows if r["id"] in posts]}, posts.get)
                if hit:
                    lines = [(h, t) for h, t in _lines(hit[0]) if hit[2](h, t)]
                    again = any(s["source"] == "forum" and s["post"]["id"] == hit[0].get("id") for s in out)   # that post has its own Short
                    skip = lambda t, is_told=is_told: is_told(t) or _cut(t)
                    saying = _said(fit(hit[0], names, lambda head, t: hit[2](head, t) and not skip(t)), lines)
                    skip = lambda t, said=frozenset(saying): t not in said
                if not lines:
                    skip = is_told; page = article(x)
                    listed = [c["text"] for c in news.wowhead_lines(page)]
                    if not listed: why[k] = "a change, but no list of it that we can read"; continue
                    lines = [("", t) for t in listed]; saying = [t for t in listed if not is_told(t)]
                some_told = any(is_told(t) for _, t in lines)
                # a nerf or buff that post's Short had no room for still gets told; a small fix doesn't
                if not saying or (len(saying) < LEFT and (some_told or (again and x["kind"] == "hotfix"))): why[k] = "Blizzard's own post with it already has a Short"; continue
            else:
                if x["kind"] in day["kinds"]: why[k] = "the same news as an earlier story that day"; continue
                if day["other"] >= wowhead.CAP: why[k] = f"over {wowhead.CAP} a day"; continue
                saying = [x["title"]]
            entry = dict(key=k, at=at, source="wowhead", story=x, page=page, told=skip, urgent=x["urgent"])
        if day["all"] >= MAX_DAY: why[k] = f"over {MAX_DAY} a day"; continue
        day["all"] += 1
        if source == "wowhead" and x["kind"] not in news.DETAIL_KINDS: day["other"] += 1; day["kinds"].add(x["kind"])
        told += saying
        out.append(dict(entry, saying=saying))
    return [s for s in out if s["at"] >= first]


def due_stories(tracker, load_post, items, article, now, names=None, why=None):
    return [s for s in stories(tracker, load_post, items, article, now, names, why=why) if now - WINDOW <= s["at"] <= now]


def episode(story, catalog, prices, base_episode, speech_gold, tracker, load_post, shape=None):
    """The episode of one story from stories(), by the same builders as before (news.post_episode, news.wowhead_episode)."""
    k = story["key"]
    if story["source"] == "wowhead":
        tidied = lambda pid: (lambda p: dict(p, cooked=tidy(p.get("cooked", ""))) if isinstance(p, dict) else p)(load_post(pid))
        ep = news.wowhead_episode(story["story"], catalog, prices, k, base_episode, speech_gold, tracker, tidied, article=story["page"], told=story["told"])
        # an article's list too long for one Short: the last cards go, and the first card no longer says "every change"
        while ep and len(ep["scenes"]) > 2 and sum(len(s["voice"].split()) / 2.75 + 0.5 for s in ep["scenes"][1:]) > SPEAK + 8:
            ep["scenes"].pop(); ep["scenes"][0]["note"] = ep["scenes"][0]["note"].replace("every change from the write-up", "the main changes from the write-up")
            for s in ep["scenes"][1:]: s["note"] = s["note"].replace("Every change, from", "The main changes, from")
        return ep
    catalog = {i: v for i, v in catalog.items() if i not in story["off"]}
    row, post = story["row"], dict(story["post"], _at=story["at"])
    pick = (lambda slot, options: options[shape(k, slot, len(options))]) if shape else (lambda slot, options: options[0])
    ep = news.post_episode([post], {"id": row["topic_id"], "title": row.get("topic_title") or ""}, catalog, prices, k, base_episode, speech_gold, pick,
                           told=story["told"], say=story["say"])
    if story["urgent"]: ep["urgent"] = True   # a list of changes renders first, like Wowhead's (studio3d/show_pick.py)
    return ep


# ---------------------------------------------------------------- reading the sources
def _kept(name, get, minutes=50):
    """One hour's check plans several stories from the same pages: each post and article is read once (a file in the machine's
    temp folder), not once per story."""
    import tempfile, time
    f = pathlib.Path(tempfile.gettempdir()) / "goldcandle-news" / f"{name}.json"
    try:
        if time.time() - f.stat().st_mtime < minutes * 60: return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError): pass
    data = get()
    if data is not None:
        try: f.parent.mkdir(exist_ok=True); f.write_text(json.dumps(data), encoding="utf-8")
        except OSError: pass
    return data


def live_post(pid): return _kept(f"post-{int(pid)}", lambda: news.load_post(pid))


def live_article(story):
    """(markup, names) of the story's page, or None. A page that can't be read is named for the news source alert."""
    k = wowhead.key(story)
    try: page = _kept(f"article-{wowhead.news_id(story)}", lambda: wowhead.fetch_article(story["link"]))
    except (OSError, ValueError) as e: print("SOURCE DOWN: wowhead-article", k, e, file=sys.stderr); return None
    parts = wowhead.article_parts(page)
    if not parts[0]: print("SOURCE DOWN: wowhead-layout", k, "the article page has no post text we can read (WH.markup.printHtml missing)", file=sys.stderr); return None
    return parts


def due(now, items, tracker, names=None, load_post=live_post, article=live_article):
    """Keys due a Short now, and in the log (stderr) why every other story of the last day gets none."""
    why = {}
    got = [s["key"] for s in due_stories(tracker, load_post, items, article, now, names, why)]
    for k, reason in sorted(why.items()): print(f"no Short for {k}: {reason}", file=sys.stderr)
    # Kevin, Dec 23: a change story with no readable list is never missed in silence. Only the ones the rules before would have
    # named too, so a wider net doesn't mean more alerts.
    for s in items:
        k = wowhead.key(s)
        if why.get(k, "").startswith("a change, but no list") and wowhead.OFFICIAL.search(s["text"]) and now - WINDOW <= s["at"] <= now:
            print(f"SOURCE DOWN: wowhead-changes {k}: the story is about a change but lists none we can read, so no Short was made", file=sys.stderr)
    for p in (tracker or {}).get("posts", []):
        at = news.when(p.get("created_at") or "")
        if at and at >= now - WINDOW and p.get("category_id") not in news.FOREVER_CATEGORIES | OTHER_GAMES and "forever" not in str(p.get("topic_title")).lower():
            print(f"a Blizzard post in a forum section we don't know ({p.get('category_id')}): {p.get('topic_title')}", file=sys.stderr)
    return got


# ---------------------------------------------------------------- the past weeks, without making or posting anything
def replay(start: dt.date, end: dt.date, tracker, load_post, items, article, names=None) -> list[dict]:
    """One row per WoW Forever post or report from start to end: what the rules before made of it, what these make."""
    why = {}; lo = dt.datetime.combine(start, dt.time(0), UTC); hi = dt.datetime.combine(end, dt.time(0), UTC) + dt.timedelta(days=1)
    new = {s["key"]: s for s in stories(tracker, load_post, items, article, hi, names, start=lo, why=why)}
    rows = [dict(key=key_of(r["id"], r["_at"]), at=r["_at"], source="forum", title=str(r.get("topic_title") or ""), id=r["id"]) for r in news.forever_posts(tracker, lo, hi)]
    rows += [dict(key=wowhead.key(s), at=s["at"], source="wowhead", title=s["title"]) for s in items if lo <= s["at"] <= hi and "Forever" in s["cats"]]
    days = {}
    for r in sorted(rows, key=lambda r: r["at"]):
        d = r["at"].date()
        # before: the day's first forum post that could be read took the day's one forum Short
        if r["source"] == "forum" and d not in days and isinstance(load_post(r["id"]), dict): days[d] = r["key"]
    old = set(days.values())
    for d in {r["at"].date() for r in rows}:
        for s in wowhead.day_stories(items, d, d in days):
            # before: a change story needed a list too (Blizzard's post, or the article)
            if s["kind"] in news.DETAIL_KINDS and not news.blizzard_post(s, tracker, load_post) and not news.wowhead_lines(article(s)): continue
            old.add(wowhead.key(s))
    # ... and from Dec 23 the show kept four changes of a list and its own check then refused it (show_script.segment_scenes)
    ids = {r["key"]: r["id"] for r in rows if r["source"] == "forum"}
    refused = {k for k in old if k in ids and len(news.entries([load_post(ids[k])], names or {}, limit=6)[0]) > 4}
    return [dict(r, before=r["key"] in old - refused, refused=r["key"] in refused, after=r["key"] in new, story=new.get(r["key"]), why=why.get(r["key"], "")) for r in sorted(rows, key=lambda r: r["at"])]


def _older(tracker, since):
    """Blizzard's tracker holds its newest 20 posts; older ones are read page by page, back to since."""
    posts = list(tracker.get("posts", []))
    for _ in range(12):
        oldest = min((news.when(p["created_at"]) for p in posts), default=None)
        if not oldest or oldest <= since: break
        page = news.fetch(f"{news.TRACKER}?before={oldest:%Y-%m-%dT%H:%M:%S}.000Z").get("posts", [])
        have = {p["id"] for p in posts}; page = [p for p in page if p["id"] not in have]
        if not page: break
        posts += page
    return {"posts": posts}


def report(rows, catalog, prices, tracker, load_post) -> str:
    from produce import base_episode, speech_gold
    out = [f"{len(rows)} posts and reports; Shorts before: {sum(r['before'] for r in rows)}, now: {sum(r['after'] for r in rows)}", "",
           "| UTC | From | Headline | Before | Now | Why not |", "|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['at']:%b %d %H:%M} | {'Blizzard' if r['source'] == 'forum' else 'Wowhead'} | {r['title'].replace('|', '/')} | {'yes' if r['before'] else 'refused by the show' if r['refused'] else ''} | "
                   f"{'yes' if r['after'] else ''} | {r['why'] if not r['after'] else ''} |")
    out += ["", "What each one would say:", ""]
    for r in rows:
        if not r["after"]: continue
        ep = episode(r["story"], catalog, prices, base_episode, speech_gold, tracker, load_post)
        out.append(f"- **{r['key']}** {'(new) ' if not r['before'] else ''}" + (" / ".join(f"[{s['label']}: {s['title']}] {s['voice']}" for s in ep["scenes"]) if ep else "NO EPISODE"))
    return "\n".join(out)


if __name__ == "__main__":
    if sys.argv[1:2] != ["replay"]: sys.exit(__doc__)
    import produce
    lo, hi = (dt.date.fromisoformat(x) for x in sys.argv[2:4])
    got = {}
    for data in [pathlib.Path(f).read_bytes() for f in sys.argv[4:]] + [wowhead.fetch()]: got.update({s["link"]: s for s in wowhead.parse(data)})
    tr = _older(news.fetch(news.TRACKER), dt.datetime.combine(lo, dt.time(0), UTC) - BEFORE)
    items_json = produce.fetch("items.json"); names_ = news.catalog_names(items_json)
    print(report(replay(lo, hi, tr, live_post, list(got.values()), live_article, names_), items_json, {}, tr, live_post))
