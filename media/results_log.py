"""Results log: views and watch time per GoldCandle Short (media/ROADMAP.md items 7, 22 and 23).

Kevin, Dec 22: "do all these". Later choices about openings, lengths and which shows to make more of rest on these numbers.

Two sources, both free:
  1. The channel's public feed (the same one media/shows_feed.py reads; no key, no quota): each of the 15 newest videos
     with its public view count (<media:statistics views=...>). Works today with no new permission.
  2. The YouTube Analytics API (youtubeanalytics.googleapis.com/v2/reports): views, engaged views, minutes watched,
     average seconds watched and average percentage watched per video, for every video of the channel. This needs the
     yt-analytics.readonly permission, asked in the same one Allow as the captions (media/youtube_signin.py SCOPES), and
     the YouTube Analytics API turned on in the GoldCandle Google Cloud project. Without either, the log says which and
     keeps logging public views. YouTube's own figures lag by about two days, so a new Short shows 0 there at first.
     "Viewed vs swiped away" is not in the API; that one stays in YouTube Studio.

Writes goldcandle-results.json (R2, next to goldcandle-status.json, for the owner dashboard) and appends one row per Short
per day to results-log.csv on the `results` branch, so the history outlives the 15-video feed. Also reads
media/experiments.json (one test at a time, item 22) and says how the Shorts during the test compare with the ones before,
and which show kind is ahead (item 23). It reports; Kevin decides. Never posts, uploads a video or changes a setting.

    python media/results_log.py --out goldcandle-results.json [--csv results-log.csv] [--r2]
      (env YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN optional; GOLDCANDLE_YT_CHANNEL_ID optional)
"""
from __future__ import annotations
import argparse, csv, datetime as dt, io, json, os, pathlib, statistics, sys, time, urllib.parse
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import arms, shows_feed  # noqa: E402

R2_KEY = "goldcandle-results.json"
ANALYTICS = "https://youtubeanalytics.googleapis.com/v2/reports"
SCOPE = "yt-analytics.readonly"
METRICS = ["views", "engagedViews", "estimatedMinutesWatched", "averageViewDuration", "averageViewPercentage",
           "likes", "shares", "subscribersGained"]
SHORT = {"views": "views", "engagedViews": "engaged", "estimatedMinutesWatched": "minutes",
         "averageViewDuration": "avg_secs", "averageViewPercentage": "avg_pct", "likes": "likes", "shares": "shares",
         "subscribersGained": "subs"}
CSV_FIELDS = ["date", "id", "kind", "published", "views", "engaged", "minutes", "avg_secs", "avg_pct", "likes", "test"]
EXPERIMENTS = pathlib.Path(__file__).with_name("experiments.json")
MIN_EACH_SIDE = 5      # fewer Shorts than this on either side of a test: "too few to tell"
LEAD_AFTER = 10        # a kind is "ahead" only once it has this many Shorts and twice the others' median views


def feed_views(xml_text):
    """{video id: public views} from the channel feed."""
    root, out = ET.fromstring(xml_text), {}
    for e in root.findall("a:entry", shows_feed.NS):
        vid = (e.findtext("yt:videoId", default="", namespaces=shows_feed.NS) or "").strip()
        st = e.find("media:group/media:community/media:statistics", shows_feed.NS)
        if shows_feed.VIDEO_ID.match(vid) and st is not None and str(st.get("views", "")).isdigit():
            out[vid] = int(st.get("views"))
    return out


def analytics(access, start, end, send):
    """(rows by video id, state). state: "on", "needs_allow" (no permission), "api_off" (API not turned on) or "error ..."."""
    metrics = list(METRICS)
    for _ in range(2):
        q = urllib.parse.urlencode({"ids": "channel==MINE", "startDate": start, "endDate": end, "metrics": ",".join(metrics),
                                    "dimensions": "video", "sort": "-views", "maxResults": "200"})
        s, _, b = send("GET", f"{ANALYTICS}?{q}", {"Authorization": "Bearer " + access}, None)
        body = json.loads(b or b"{}") if b else {}
        if s == 200:
            names = [h["name"] for h in body.get("columnHeaders", [])]
            rows = {}
            for r in body.get("rows") or []:
                d = dict(zip(names, r)); vid = str(d.pop("video", ""))
                if shows_feed.VIDEO_ID.match(vid):
                    rows[vid] = {SHORT[k]: (round(v, 1) if isinstance(v, float) else v) for k, v in d.items() if k in SHORT}
            return rows, "on"
        why = json.dumps(body)[:600]
        if s == 400 and "engagedViews" in metrics:   # older API versions refuse engagedViews per video: try without it
            metrics.remove("engagedViews"); continue
        if s == 403 and ("accessNotConfigured" in why or "SERVICE_DISABLED" in why or "has not been used" in why):
            return {}, "api_off"
        if s in (401, 403) and ("insufficient" in why.lower() or "scope" in why.lower() or "PERMISSION" in why):
            return {}, "needs_allow"
        return {}, f"error {s}"
    return {}, "error 400"


def test_of(published, tests, kind="", key=""):
    """Which part of a test a Short falls in: "<name>:during", "<name>:before" or "". A test that runs every other day
    (media/arms.py) has both in the same week: "during" is the new version, "before" today's. key: the show's own (its day)."""
    for t in tests:
        if t.get("every_other_day"):
            new = arms.new_version(t, kind, key or dt.datetime.fromtimestamp(published, ZoneInfo("America/Toronto")).date().isoformat())
            if new is None: continue
            return f"{t['name']}:{'during' if new else 'before'}"
        start, end = t["start"], t.get("end") or "9999-12-31"
        day = dt.datetime.fromtimestamp(published, dt.timezone.utc).date().isoformat()
        length = (dt.date.fromisoformat(min(end, dt.date.today().isoformat())) - dt.date.fromisoformat(start)).days + 1
        before = (dt.date.fromisoformat(start) - dt.timedelta(days=max(length, 7))).isoformat()
        if start <= day <= end: return f"{t['name']}:during"
        if before <= day < start: return f"{t['name']}:before"
    return ""


def med(xs):
    xs = [x for x in xs if isinstance(x, (int, float))]
    return round(statistics.median(xs), 1) if xs else None


def compare(shorts, test):
    """Before and during one test, same show kinds only (test["kinds"], or all)."""
    kinds = set(test.get("kinds") or [])
    pick = lambda side: [s for s in shorts if s.get("test") == f"{test['name']}:{side}" and (not kinds or s["kind"] in kinds)]
    b, d = pick("before"), pick("during")
    out = {"name": test["name"], "change": test.get("change", ""), "start": test["start"], "end": test.get("end", ""),
           "before": {"shorts": len(b), "median_views": med([s.get("views") for s in b]), "median_pct": med([s.get("avg_pct") for s in b])},
           "during": {"shorts": len(d), "median_views": med([s.get("views") for s in d]), "median_pct": med([s.get("avg_pct") for s in d])}}
    old, new = ("with today's version", "with the new one") if test.get("every_other_day") else ("before", "during")
    if len(b) < MIN_EACH_SIDE or len(d) < MIN_EACH_SIDE:
        out["verdict"] = f"too few to tell ({len(b)} {old}, {len(d)} {new}; {MIN_EACH_SIDE} each needed)"
    else:
        key = "median_pct" if out["before"]["median_pct"] is not None and out["during"]["median_pct"] is not None else "median_views"
        x, y = out["before"][key], out["during"][key]
        word = "percent watched" if key == "median_pct" else "views"
        out["verdict"] = ("about the same" if x and abs(y - x) / x < 0.1 else ("better" if y > x else "worse")) + f" on {word} ({x} {old}, {y} {new})"
    return out


def by_kind(shorts):
    groups = {}
    for s in shorts: groups.setdefault(s["kind"], []).append(s)
    kinds = {k: {"shorts": len(v), "median_views": med([s.get("views") for s in v]), "median_pct": med([s.get("avg_pct") for s in v])}
             for k, v in sorted(groups.items())}
    lead = ""
    for k, v in kinds.items():
        rest = med([s.get("views") for s in shorts if s["kind"] != k])
        if v["shorts"] >= LEAD_AFTER and rest and v["median_views"] and v["median_views"] >= 2 * rest:
            lead = f"{k} leads: median {v['median_views']} views over {v['shorts']} Shorts, {rest} for the rest"
    return kinds, lead


def build(episodes, views, rows, state, tests, now=None, keys=None):
    """keys: video id -> the show's key, for a test that runs every other day (else the day it was posted)."""
    now = now or time.time()
    shorts = []
    for e in episodes:
        r = rows.get(e["id"], {})
        s = {"id": e["id"], "title": e["title"], "kind": e["kind"], "published": e["published"],
             "views": max(views.get(e["id"], 0), r.get("views", 0)) if (e["id"] in views or r) else None,
             **{k: r.get(k) for k in ("engaged", "minutes", "avg_secs", "avg_pct", "likes", "shares", "subs")},
             "test": test_of(e["published"], tests, e["kind"], (keys or {}).get(e["id"], ""))}
        shorts.append(s)
    kinds, lead = by_kind(shorts)
    active = [t for t in tests if not t.get("end") or t["end"] >= dt.date.today().isoformat()]
    return {"v": 1, "updated": int(now), "watch_time": state, "shorts": shorts, "kinds": kinds, "lead": lead,
            "tests": [compare(shorts, t) for t in tests], "active_test": active[0]["name"] if active else ""}


def csv_rows(result, day):
    return [{"date": day, "id": s["id"], "kind": s["kind"],
             "published": dt.datetime.fromtimestamp(s["published"], dt.timezone.utc).strftime("%Y-%m-%d %H:%MZ"),
             **{k: ("" if s.get(k) is None else s.get(k)) for k in ("views", "engaged", "minutes", "avg_secs", "avg_pct", "likes")},
             "test": s.get("test", "")} for s in result["shorts"]]


def older_rows(old_text, older, day):
    """Today's rows for Shorts that left the feed's 15 newest (about three days of shows): YouTube's own figures, with the
    kind and date the log already has. Without them a Short's history stopped after a few days (Dec 23)."""
    seen = {}
    for r in csv.DictReader(io.StringIO(old_text or "")): seen[r["id"]] = r
    out = []
    for o in older:
        was = seen.get(o["id"])
        if not was: continue
        views = max(o.get("views") or 0, int(was["views"] or 0))   # YouTube's figures lag the feed's by about two days
        row = {"date": day, "id": o["id"], "kind": was["kind"], "published": was["published"], "test": was.get("test", ""), "views": views,
               **{k: ("" if o.get(k) is None else o.get(k)) for k in ("engaged", "minutes", "avg_secs", "avg_pct", "likes")}}
        if any(str(row[k]) != (was.get(k) or "") for k in ("views", "engaged", "minutes", "likes")): out.append(row)   # a row only when something changed
    return out


def merge_csv(old_text, rows):
    """Old log plus today's rows; a Short already logged today is replaced, so the job can run twice a day."""
    today = {(r["date"], r["id"]) for r in rows}
    old = [r for r in csv.DictReader(io.StringIO(old_text or "")) if (r.get("date"), r.get("id")) not in today]
    buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=CSV_FIELDS, extrasaction="ignore", lineterminator="\n")
    w.writeheader(); w.writerows(old + rows)
    return buf.getvalue()


def load_tests(path=EXPERIMENTS):
    """One test at a time: tests may not overlap. Raises ValueError on a bad file."""
    tests = json.loads(pathlib.Path(path).read_text(encoding="utf-8")).get("tests", [])
    for t in tests:
        if not t.get("name") or not t.get("change"): raise ValueError("each test needs a name and the one change it makes")
        dt.date.fromisoformat(t["start"]); t.get("end") and dt.date.fromisoformat(t["end"])
    spans = sorted((t["start"], t.get("end") or "9999-12-31", t["name"]) for t in tests)
    for (s1, e1, n1), (s2, e2, n2) in zip(spans, spans[1:]):
        if s2 <= e1: raise ValueError(f"tests {n1} and {n2} overlap; run one test at a time")
    return tests


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=R2_KEY); ap.add_argument("--csv", default="")
    ap.add_argument("--r2", action="store_true")
    a = ap.parse_args(argv)
    cid = shows_feed.resolve_channel_id()
    xml_text = shows_feed.get(shows_feed.FEED_URL.format(cid))
    episodes, views = shows_feed.parse_feed(xml_text), feed_views(xml_text)
    rows, state = {}, "needs_allow"
    if all(os.environ.get(k) for k in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")):
        import publish, youtube_signin
        try:
            access, granted = youtube_signin.access_now()
            if granted and SCOPE not in granted: state = "needs_allow"
            else:
                end = dt.date.today().isoformat()
                rows, state = analytics(access, "2026-12-01", end, publish.http)
        except RuntimeError as e:
            state = "error " + str(e)[:80]
    tests = load_tests()
    known = {e["id"] for e in episodes}   # Shorts older than the feed's 15 still get YouTube's figures
    keys = {}
    if any(t.get("every_other_day") for t in tests) and os.environ.get("GITHUB_REPOSITORY"):
        import retention
        try: keys = {p["id"]: p["key"] for p in retention.posted(os.environ["GITHUB_REPOSITORY"])}
        except Exception as e: print(f"::warning::The shows' days weren't read ({type(e).__name__}); the test goes by the posting day.")
    result = build(episodes, views, rows, state, tests, keys=keys)
    result["older"] = [{"id": k, **v} for k, v in rows.items() if k not in known]
    text = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
    pathlib.Path(a.out).write_text(text, encoding="utf-8")
    print(f"{len(result['shorts'])} Shorts in the feed, watch time: {state}, lead: {result['lead'] or 'none yet'}")
    for t in result["tests"]: print(f"test {t['name']}: {t['verdict']}")
    if a.csv:
        p = pathlib.Path(a.csv)
        old, day = p.read_text(encoding="utf-8") if p.exists() else "", dt.date.today().isoformat()
        p.write_text(merge_csv(old, csv_rows(result, day) + older_rows(old, result["older"], day)), encoding="utf-8")
    if a.r2 and all(os.environ.get(k) for k in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")):
        from instagram import r2_link
        import urllib.request
        req = urllib.request.Request(r2_link("PUT", R2_KEY, os.environ, seconds=600), data=text.encode(), method="PUT",
                                     headers={"Content-Type": "application/json", "Cache-Control": "public, max-age=300"})
        with urllib.request.urlopen(req, timeout=30) as r:
            if r.status not in (200, 201): raise RuntimeError(f"R2 refused {R2_KEY} ({r.status})")
        print("uploaded to R2")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        lines = ["## GoldCandle results", f"Watch time from YouTube: **{state}**", "", "| Short | Kind | Views | % watched | Avg s |", "|---|---|---|---|---|"]
        lines += [f"| {s['title'][:60]} | {s['kind']} | {s['views'] if s['views'] is not None else ''} | {s['avg_pct'] or ''} | {s['avg_secs'] or ''} |" for s in result["shorts"]]
        lines += ["", "By kind: " + ", ".join(f"{k} {v['shorts']} Shorts, median {v['median_views']} views" for k, v in result["kinds"].items())]
        lines += [f"Test {t['name']}: {t['verdict']}" for t in result["tests"]]
        with open(summary, "a", encoding="utf-8") as f: f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
