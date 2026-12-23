"""Darkmoon Faire week (media/ROADMAP.md W11, with the app's event calendar F4): a DARKMOON CARDS card in the daily for
card collectors, only on the Faire's Blizzard-posted dates.

The dates come from the shared calendar src/data/events.json (event "darkmoon-faire"), which takes a span only from
Blizzard's own post. On 23 Dec 2026 Blizzard has posted no WoW Forever Darkmoon Faire dates (fan sites report a monthly
Faire, but no Blizzard page gives them), so the calendar has no span and this card never airs: it is the hook, ready for
the day a span with its Blizzard source is added. GOLDCANDLE_DARKMOON=off turns it off (and the Faire's hellos too,
studio3d/line_bank.py).

The card names the busiest Darkmoon deck or card on the daily's house (US PvP Horde, 113): the calendar's own item list
(the four decks, "Property of the Darkmoon Faire." in Blizzard's item texts, and their Ace to Eight cards). What makes a
price good enough to say out loud:
  * the snapshot is recent (5 hours at most);
  * the item sells: 1 gold or more, 3+ listed, 3+ sold in the last 24 hours;
  * today's price is really in this snapshot: the latest row matches the last hour of the item's history.
"""
import datetime as dt, json, os, pathlib

HOUSE = 113
MAX_AGE = 5 * 3600
LABEL = "DARKMOON CARDS"
EVENT = "darkmoon-faire"
CALENDAR = pathlib.Path(__file__).resolve().parent.parent / "src" / "data" / "events.json"


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) != float("inf")


def enabled():
    return os.environ.get("GOLDCANDLE_DARKMOON", "").strip().lower() not in ("off", "0", "false", "no")


def calendar(path=CALENDAR):
    """The Faire's entry in the shared calendar, or None (missing file, no entry)."""
    try: events = json.loads(pathlib.Path(path).read_text(encoding="utf-8")).get("events") or []
    except (OSError, ValueError): return None
    return next((e for e in events if isinstance(e, dict) and e.get("id") == EVENT), None)


def on(now, event):
    """Whether `now` falls on one of the event's Blizzard-posted days (first and last day inclusive, UTC days)."""
    if not event: return False
    day = now.astimezone(dt.timezone.utc).date().isoformat()
    for s in event.get("spans") or []:
        if isinstance(s, dict) and s.get("source") and str(s.get("start", "")) <= day <= str(s.get("end", "")): return True
    return False


def selling(row):
    return isinstance(row, list) and len(row) >= 7 and all(_num(x) for x in row[:7]) and row[1] >= 10000 and row[2] >= 3 and row[6] >= 3


def scene(latest, history, catalog, now, fmt, event, skip=()):
    """The card's scene, or None. latest: latest/113.json; history(item) -> its hourly rows; event: calendar(); fmt:
    produce.py's name, gold, speech_gold; skip: item ids already in the episode."""
    if not (enabled() and on(now, event) and isinstance(latest, dict)): return None
    t = latest.get("t")
    if not _num(t) or not 0 <= now.timestamp() - t <= MAX_AGE: return None
    name, gold, speech_gold = fmt["name"], fmt["gold"], fmt["speech_gold"]
    rows = latest.get("items") or {}; picks = []
    for item in event.get("items") or []:
        row = rows.get(str(item))
        if str(item) in skip or not name(catalog, str(item)) or not selling(row): continue
        picks.append((row[1] * row[6], str(item), row))
    for _, item, row in sorted(picks, key=lambda x: (-x[0], x[1])):
        hours = history(item); last = hours[-1] if hours else None
        if not (isinstance(last, list) and len(last) >= 3 and last[0] == int(t) // 3600 and last[2] == row[1]): continue
        nm = name(catalog, item); sold = int(round(row[6])); listed = int(row[2])
        return dict(label=LABEL, title=nm, metric=gold(row[1]), tone="gold", price=row[1], icon_item=int(item),
                    note=f"Darkmoon Faire week • {sold:,} sold in 24h • {listed:,} listed", strap_title=f"{nm}, Darkmoon Faire week",
                    voice=f"Darkmoon Faire week, card collectors. {nm} is at {speech_gold(row[1])}, "
                          f"with {sold:,} sold in the last day.")
    return None
