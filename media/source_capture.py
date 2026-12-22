"""Save the real sources of the news shows to a fixtures folder (script previews, media/ROADMAP.md item 49).

    python3 media/source_capture.py OUT_DIR NOW_ISO

Writes, in the layout produce.py --fixtures reads: wowhead-forever.xml (Wowhead's Forever feed), forum-<path>.json (the
Blizzard blue tracker and every WoW Forever staff post on it from the last three days), items.json, latest/113.json and
the daily recaps of NOW's day and the day before (GoldCandle's own public JSON). Prints the news shows to plan as KEY@TIME: each
forum day (today and yesterday, when staff posted) at that day's end, and each Wowhead story due at NOW. Read only, free, no keys.
"""
from __future__ import annotations
import datetime as dt, json, pathlib, sys
import news, wowhead, produce

UTC = dt.timezone.utc


def save(path: pathlib.Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data) if isinstance(data, bytes) else path.write_text(json.dumps(data, ensure_ascii=False))


def main(out: pathlib.Path, now: dt.datetime):
    feed = wowhead.fetch(); save(out / "wowhead-forever.xml", feed)
    tracker = news.fetch(news.TRACKER); save(out / ("forum-" + news.TRACKER.replace("/", "_")), tracker)
    rows = news.forever_posts(tracker, now - dt.timedelta(days=3), now)
    for r in rows:
        p = news.load_post(r["id"])
        if p: save(out / f"forum-posts_{r['id']}.json", p)
    for f in ("items.json", f"latest/{produce.HOUSE}.json"):
        save(out / f, produce.fetch(f))
    for d in (now.date(), now.date() - dt.timedelta(days=1)):
        try: save(out / f"recap/{produce.HOUSE}/daily-{d.isoformat()}.json", produce.fetch(f"recap/{produce.HOUSE}/daily-{d.isoformat()}.json"))
        except (OSError, ValueError) as e: print("no recap", d, e, file=sys.stderr)
    # A forum day's show is planned at the end of that day (produce.py makes it only on its own UTC day), a story's now.
    keys = []
    for d in (now.date() - dt.timedelta(days=1), now.date()):
        if news.forum_has_post(tracker, d):
            end = min(now, dt.datetime.combine(d, dt.time(23, 59), UTC))
            keys.append(f"{d.isoformat()}@{end:%Y-%m-%dT%H:%M:00Z}")
    keys += [f"{k}@{now:%Y-%m-%dT%H:%M:00Z}" for k in wowhead.due(wowhead.parse(feed), now, lambda d: news.forum_has_post(tracker, d))]
    for r in rows: print("forum post", r["id"], r["topic_id"], r.get("category_id"), r["_at"].isoformat(), r.get("topic_title"), file=sys.stderr)
    print(json.dumps(keys))


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]), dt.datetime.fromisoformat(sys.argv[2].replace("Z", "+00:00")).astimezone(UTC))
