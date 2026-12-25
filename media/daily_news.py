"""The daily opens on Blizzard's news (media/ROADMAP.md item 23; Kevin, Dec 25: "GoldCandle news").

Blizzard news Shorts are the most watched kind on YouTube, Instagram and Facebook, and the daily one of the least. So for one
week the daily opens on the day's Blizzard news and what prices did since, then goes on with its own market stories.

It follows a news Short up, it never replaces or repeats one:
  * the story is OLD to NEWEST hours old. A newer one is left to its own Short, and is in the next day's daily instead;
  * the scheduled runs pass the news Shorts already made (studio3d/show_pick.py --news-made); any other story waits;
  * the Short reads every change. The daily says the news in one line and then what the Short couldn't know: how the
    prices of the items it names, or our own indexes, moved between the news and now.
A day with no such story, a source that is down or any trouble here leaves the daily exactly as it was. The stories come
from the same two readers as the news Shorts (media/news.py, media/wowhead.py), and every figure from our own published
hourly history. What moved, never why (rule 1 of AI_HANDOFF.md).

The switch: GOLDCANDLE_NEWS_LEAD=on or off; "test" (default) follows media/experiments.json, so the test starts and ends by
its own dates. The scene is kept beside the daily's own scenes (ep["news_lead"]): studio3d/show_script.py opens on it and
Fenwick reads it, media/thumbnail.py takes the title from it.
"""
from __future__ import annotations
import datetime as dt, os, re
from zoneinfo import ZoneInfo

UTC, TORONTO = dt.timezone.utc, ZoneInfo("America/Toronto")
SWITCH = "GOLDCANDLE_NEWS_LEAD"
LABEL = "BLIZZARD NEWS"
OLD, NEWEST = 3, 27        # hours: older than OLD (its own Short is out), and not yet offered to yesterday's daily
GAP = 3                    # hours a price may be from the hour it stands for (media/after_patch.py)
SOLD, LISTED = 10, 10      # an item has to sell and be listed for its price to be worth saying (the daily's movers rule)
ITEM_MOVE, SECTOR_MOVE = 5.0, 2.0   # percent
MAX_WORDS = 16             # the news itself, in one line
WHEN = re.compile(r"\s+(?:with tomorrow's weekly reset|tomorrow|today|now|next reset|soon)$", re.I)
COMING = re.compile(r"\b(on the way|are coming|is making|is changing|is buffing)\b", re.I)


def on(now, value=None, tests=None) -> bool:
    v = str(value if value is not None else os.environ.get(SWITCH) or "test").strip().lower()
    if v in ("on", "1", "yes", "true"): return True
    if v != "test": return False
    try:
        if tests is None:
            import results_log
            tests = results_log.load_tests()
    except (OSError, ValueError, KeyError) as e:
        print("no news lead, media/experiments.json:", e); return False
    day = now.astimezone(TORONTO).date().isoformat()
    return any(t.get("switch") == SWITCH and t["start"] <= day <= (t.get("end") or "9999-12-31") for t in tests)


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) != float("inf")


def keys(now, tracker, feed) -> list[str]:
    """News Short keys the daily could follow up: each due Wowhead story and the forum's UTC days (studio3d/show_pick.py asks
    which of them already have their Short)."""
    import news, wowhead
    days = sorted({(now - dt.timedelta(hours=h)).date() for h in (OLD, NEWEST)})
    out = [d.isoformat() for d in days if news.forum_has_post(tracker, d)]
    return out + [wowhead.key(s) for d in days for s in wowhead.day_stories(feed, d, news.forum_has_post(tracker, d)) if _due(s["at"], now)]


def _due(at, now):
    return dt.timedelta(hours=OLD) <= now - at <= dt.timedelta(hours=NEWEST)


def stories(now, tracker, feed, episode, made=None):
    """[(at, title, tag, scenes, link, Wowhead link or None)], newest first. episode(kind, key, story, at) -> the news Short's
    own episode (media/news.py), or None. made: the news Shorts already made; None when nothing keeps count (a sample)."""
    import after_patch, news, wowhead
    out = []
    days = sorted({(now - dt.timedelta(hours=h)).date() for h in (OLD, NEWEST)})
    for d in days:
        for s in wowhead.day_stories(feed, d, news.forum_has_post(tracker, d)):
            k = wowhead.key(s)
            if not _due(s["at"], now) or (made is not None and k not in made): continue
            ep = episode("wowhead", k, s, now)
            if ep: out.append((s["at"], s["title"], s["metric"], ep["scenes"], ep.get("blizzard") or ep["source"], s["link"], s["voice"]))
        k = d.isoformat()
        if (made is not None and k not in made) or not news.forum_has_post(tracker, d): continue
        end = min(now - dt.timedelta(hours=OLD), dt.datetime.combine(d, dt.time(23, 59, 59), UTC))
        ep = episode("forum", k, None, end) if end.date() == d else None
        if not ep: continue
        at = dt.datetime.fromtimestamp(ep["snapshot"], UTC); first = ep["scenes"][0]; label = first["label"]
        # A staff reply in a player's topic is a fine Short but no headline for the daily: changes, or a topic of Blizzard's own.
        if not _due(at, now) or not (label in after_patch.KINDS or ep["source"].endswith("/1")): continue
        what = {"HOTFIXES": "New hotfixes", "PATCH NOTES": "New patch notes"}.get(label) or first["title"].rstrip("…").strip()
        n = str(first.get("metric", ""))
        said = f"Blizzard posted {what[0].lower() + what[1:] if label in ('HOTFIXES', 'PATCH NOTES') else what} for WoW Forever" if label in after_patch.KINDS else f"Blizzard posted: {what}"
        out.append((at, what, f"{n} CHANGES" if n.isdigit() else "NEW", ep["scenes"], ep["source"], None, said + "."))
    return sorted(out, key=lambda s: s[0], reverse=True)


def news_line(what, voice, scenes) -> str:
    """The news in one line that is still true hours later, then its first change when that fits."""
    first = re.split(r"(?<=[.!?])\s+", voice.strip())[0]
    line = f"Blizzard announced {what}." if COMING.search(first) else re.sub(r"\bjust | in Forever(?=\.$)", "", first)
    for s in scenes[1:2]:
        change = re.split(r"(?<=[.!?])\s+", str(s.get("voice", "")).strip())[0]
        if ":" in change: change = change.split(":")[0].rstrip() + "."      # the names of a list: the Short reads them
        if change and len((line + " " + change).split()) <= MAX_WORDS: line += " " + change
    return line


def items(scenes, names) -> list[str]:
    """Catalog items the story's change list names, whole names only (news.item_in finds one; a list has several)."""
    text = " \n ".join(" ".join([str(s.get("title", "")), str(s.get("voice", ""))] + [str(r.get("key", "")) for r in s.get("rows") or []]) for s in scenes).lower()
    found = []
    for item, nm in sorted(names.items(), key=lambda kv: -len(kv[1])):
        low = nm.lower()
        if len(nm) < 6 or low not in text: continue
        m = re.search(r"(?<![\w'])" + re.escape(low) + r"(?![\w'])", text)
        if m: found.append(item); text = text.replace(low, " ")
    return found


def item_move(hours, at, now):
    """(price at the news, price now) from an item's hourly rows [hour, _, market price, ...], or None. The hour before the
    last has to agree on the direction with at least half the move, so one odd listing isn't told as a move."""
    pts = [(r[0], r[2]) for r in hours or [] if isinstance(r, list) and len(r) >= 3 and _num(r[0]) and _num(r[2]) and r[2] > 0]
    h0, h1 = int(at.timestamp()) // 3600, int(now.timestamp()) // 3600
    before = [p for p in pts if h0 - GAP <= p[0] <= h0]; after = [p for p in pts if h0 < p[0] <= h1]
    if not before or len(after) < 2 or after[-1][0] < h1 - GAP: return None
    b, a, prev = before[-1][1], after[-1][1], after[-2][1]
    if abs(a / b - 1) * 100 >= ITEM_MOVE and (prev / b - 1) * (1 if a > b else -1) < abs(a / b - 1) / 2: return None
    return b, a


def lead(upto, found, catalog_names, latest, history, indexes, sectors, fmt):
    """The daily's opening scene, or None. upto: the hour prices are read to (the daily's snapshot);
    found: stories(); latest: latest/113.json's items; history(item) -> hourly rows;
    indexes() -> index/113.json's "indexes"; fmt: produce.py's pct, speech_pct, speech_gold."""
    import after_patch
    pct, speech_pct, speech_gold = fmt["pct"], fmt["speech_pct"], fmt["speech_gold"]
    best = None
    for story in found:
        moves = []
        for item in items(story[3], catalog_names):
            row = (latest or {}).get(str(item))
            if not (isinstance(row, list) and len(row) >= 7 and all(_num(x) for x in row[:7]) and row[2] >= LISTED and row[6] >= SOLD): continue
            got = item_move(history(item), story[0], upto)
            if got: moves.append((round((got[1] / got[0] - 1) * 100, 1), catalog_names[item], got[1], item))
        # An item in the headline goes first when it moved, so the hook's figure is about what it names; then the biggest move.
        head = lambda m: m[1].lower() in story[1].lower() and abs(m[0]) >= ITEM_MOVE
        moves.sort(key=lambda m: (not head(m), -abs(m[0]), m[1]))
        if best is None or (moves and abs(moves[0][0]) >= ITEM_MOVE): best = (story, moves)
        if moves and abs(moves[0][0]) >= ITEM_MOVE: break     # the newest story that moved an item's price; else the newest
    if not best: return None
    (at, title, tag, scenes, link, wowhead_link, voice), moves = best
    what = WHEN.sub("", title).strip()
    line = news_line(what, voice, scenes)
    ago = f"{at.astimezone(TORONTO):%b} {at.astimezone(TORONTO).day}, {at.astimezone(TORONTO):%I:%M %p} ET".replace(" 0", " ")
    who = "Reported by Wowhead" if wowhead_link else "Blizzard's forum"
    s = dict(label=LABEL, title=what, metric=tag, tone="gold", note=f"{who} • {ago} • what moved since, not why",
             news=dict(at=int(at.timestamp()), link=link, wowhead=wowhead_link))
    way = lambda c: "up" if c > 0 else "down"
    if moves and abs(moves[0][0]) >= ITEM_MOVE:
        c, nm, price, item = moves[0]
        own = nm.lower() in what.lower()
        s.update(move=dict(name=nm, pct=c, own=own), icon_item=item)
        if own: s.update(metric=pct(c), tone=way(c), strap_title=f"{what}, since the news")
        # Grix's hook just said this item's move (opening below), so Fenwick says the next two items', or its price now.
        rest = [m for m in moves[1:] if abs(m[0]) >= ITEM_MOVE][:2]
        s["voice"] = line + (" Since then, " + " and ".join(f"{m[1]} is {way(m[0])} {speech_pct(m[0])}" for m in rest) + "." if rest
                             else f" {nm} now trades near {speech_gold(price)}.")
        rows = moves[:4]
        s["rows"] = [dict(key=m[1], label=pct(m[0]), value=max(abs(m[0]), .1), tone=way(m[0]) if m[0] else None) for m in rows]
        return {**s, **opening(s, speech_pct)}
    h0, h1 = int(at.timestamp()) // 3600, int(upto.timestamp()) // 3600
    idx = indexes() or {}
    get = lambda k: after_patch.since((idx.get(k) or {}).get("hourly"), h0, h1)
    market = get("gl100"); sec = []
    for k, nm in sectors.items():
        g = get(k)
        if g: sec.append((round((g[1] / g[0] - 1) * 100, 1), nm))
    sec.sort(key=lambda m: (-abs(m[0]), m[1]))
    if market:
        m = round((market[1] / market[0] - 1) * 100, 1)
        hundred = f"the GoldCandle one hundred is {way(m)} {speech_pct(m)}" if abs(m) >= .1 else "the GoldCandle one hundred hasn't moved"
        big = [x for x in sec if abs(x[0]) >= SECTOR_MOVE][:3]
        s["voice"] = f"{line} Since then, " + (f"{big[0][1].lower()} {'are' if big[0][1].endswith('s') else 'is'} {way(big[0][0])} {speech_pct(big[0][0])}, and " if big else "") + hundred + "."
        s["rows"] = [dict(key="GoldCandle 100", label=pct(m), value=max(abs(m), .1), tone=way(m) if m else None, best=True)] + \
                    [dict(key=nm, label=pct(c), value=max(abs(c), .1), tone=way(c) if c else None) for c, nm in sec[:3]]
        s["since"] = True
    else:
        s["voice"] = line
    return {**s, **opening(s, speech_pct)}


def opening(s, speech_pct) -> dict:
    """hook: Grix's first line, the news and, when one of its items moved, the figure. headline: the same for the title."""
    import thumbnail
    mv, what = s.get("move"), s["title"]
    if mv:
        c = mv["pct"]
        return dict(hook=f"{what}, and {"it's" if mv['own'] else mv['name'] + ' is'} {'up' if c > 0 else 'down'} {speech_pct(c)} since.",
                    headline=f"{what}: {'price' if mv['own'] else mv['name']} {thumbnail.verb(c)} {thumbnail.whole(c)} since")
    if s.get("since"): return dict(hook=f"{what}. Here's what prices did since.", headline=f"{what}: what prices did since")
    return dict(hook=f"{what}, and today's biggest movers.", headline=f"{what}, and today's biggest movers")
