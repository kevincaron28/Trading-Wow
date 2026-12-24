"""Views per GoldCandle post on TikTok, Instagram and Facebook, once a day (Kevin, Dec 23: "have a clear history of all my
social views").

Every episode goes to these three through Buffer (media/publish.py), and Buffer keeps each post's numbers and refreshes
them daily (developers.buffer.com/guides/post-metrics.html). They are read with the key that already posts
(BUFFER_API_KEY); nothing new to connect, and three or four requests a day out of the free plan's 3,000 a month.

Appends to social-log.csv on the `results` branch, next to results-log.csv; the owner dashboard reads both:

    date,platform,id,kind,sent,headline,views,likes,comments,shares
    2026-12-24,tiktok,<buffer post id>,daily,2026-12-23T19:20:00Z,Major Rejuvenation Potion,41,2,0,0
    2026-12-24,tiktok,total,,,12 posts,310,9,1,0

A post gets a row only on days its numbers changed. "total" is every post of that account added up, one row a day, so a
day without one is a day that wasn't read. Buffer stops refreshing a post after 30 days; its last numbers stay in the total.
A network that gives Buffer no views gets empty views, never 0. Reads only: never posts, edits or deletes anything.

    python media/social_log.py --csv social-log.csv      (env BUFFER_API_KEY)
"""
from __future__ import annotations
import argparse, csv, datetime as dt, io, json, os, pathlib, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

FIELDS = ["date", "platform", "id", "kind", "sent", "headline", "views", "likes", "comments", "shares"]
NUMBERS = ["views", "likes", "comments", "shares"]
PLATFORMS = ("tiktok", "instagram", "facebook")
TYPES = {"views": "views", "reactions": "likes", "comments": "comments", "shares": "shares"}   # Buffer's names -> ours
KINDS = (("faction", "gap"), ("weekly", "weekly"), ("raid", "raid"), ("alert", "alert"), ("news", "news"), ("daily", "daily"))
MAX_PAGES = 12
SENT = {}   # which numbers Buffer sent for each network, for the message when views are missing
# Ids are written into the query as JSON strings, so no guess at Buffer's input type names is needed.
POSTS = """query { posts(first: 50%s, input: { organizationId: %s, filter: { status: [sent], channelIds: %s } }) {
  edges { node { id text dueAt channelId metrics { type value } metricsUpdatedAt } }
  pageInfo { hasNextPage endCursor } } }"""


def about(text):
    """(kind, headline) from a caption: "Daily Market • US PvP Horde • DEC 23, 2026 (24H ...). Black Lotus: +12%. ..."."""
    head = str(text or "").split("•", 1)[0].lower()
    kind = next((k for word, k in KINDS if word in head), "")
    m = re.search(r"\)\.\s+(.+?)(?::\s|\.\s|$)", str(text or ""), re.S)
    return kind, " ".join(m.group(1).split())[:80] if m else ""


def number(v):
    return max(0, int(round(v))) if isinstance(v, (int, float)) and not isinstance(v, bool) else ""


def read_post(node, services):
    platform = services.get(node.get("channelId"))
    metrics = node.get("metrics")
    if platform not in PLATFORMS or not node.get("id") or not metrics: return None   # no numbers yet: not a post with 0
    got = {TYPES[m["type"]]: number(m.get("value")) for m in metrics if m.get("type") in TYPES}
    if platform == "facebook" and "views" not in got:   # Dec 23: Buffer sent likes for 15 posts there, and nothing called "views"
        got["views"] = next((number(m.get("value")) for m in metrics if m.get("type") == "impressions"), "")
    kind, headline = about(node.get("text"))
    return {"platform": platform, "id": str(node["id"]), "kind": kind, "sent": str(node.get("dueAt") or ""), "headline": headline,
            **{n: got.get(n, "") for n in NUMBERS}}


def fetch(key, send, call):
    """Every sent post Buffer still lists for the three accounts, and which accounts are connected."""
    posts, connected = [], set()
    for org in call(send, key, "query { account { organizations { id name } } }").get("account", {}).get("organizations") or []:
        chans = call(send, key, "query($i: ChannelsInput!) { channels(input: $i) { id name service isQueuePaused } }",
                     {"i": {"organizationId": org["id"]}}).get("channels") or []
        services = {c["id"]: c["service"] for c in chans if c.get("service") in PLATFORMS}
        connected |= set(services.values())
        after = ""
        for _ in range(MAX_PAGES if services else 0):
            page = call(send, key, POSTS % (after, json.dumps(org["id"]), json.dumps(sorted(services)))).get("posts") or {}
            nodes = [e.get("node") or {} for e in page.get("edges") or []]
            for n in nodes: SENT.setdefault(services.get(n.get("channelId")), set()).update(str(m.get("type")) for m in n.get("metrics") or [])
            posts += [p for p in (read_post(n, services) for n in nodes) if p]
            info = page.get("pageInfo") or {}
            if not info.get("hasNextPage") or not info.get("endCursor"): break
            after = ", after: " + json.dumps(info["endCursor"])
    return posts, connected


def merge(old_text, posts, connected, day):
    """The old log plus today's changes and totals. Running twice in a day replaces that day's rows."""
    old = [r for r in csv.DictReader(io.StringIO(old_text or "")) if r.get("date") != day]
    last = {}
    for r in old:
        if r["id"] != "total": last[(r["platform"], r["id"])] = r
    rows = []
    for p in posts:
        was = last.get((p["platform"], p["id"]))
        now = {k: str(p[k]) for k in NUMBERS}
        if was and all((was.get(k) or "") == now[k] for k in NUMBERS): continue
        row = {"date": day, **p, **now}
        rows.append(row); last[(p["platform"], p["id"])] = row
    for platform in PLATFORMS:
        mine = [r for (pf, _), r in last.items() if pf == platform]
        if platform not in connected or not mine: continue
        add = lambda k: sum(int(r[k]) for r in mine if r.get(k)) if any(r.get(k) for r in mine) else ""
        rows.append({"date": day, "platform": platform, "id": "total", "kind": "", "sent": "", "headline": f"{len(mine)} posts",
                     **{k: str(add(k)) for k in NUMBERS}})
    buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=FIELDS, extrasaction="ignore", lineterminator="\n")
    w.writeheader(); w.writerows(old + rows)
    return buf.getvalue(), [r for r in rows if r["id"] == "total"]


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--csv", required=True); a = ap.parse_args(argv)
    key = os.environ.get("BUFFER_API_KEY", "")
    if not key:
        print("::notice::No BUFFER_API_KEY, so TikTok, Instagram and Facebook views weren't read."); return
    import publish
    posts, connected = fetch(key, publish.http, publish.buffer_call)
    p = pathlib.Path(a.csv)
    text, totals = merge(p.read_text(encoding="utf-8") if p.exists() else "", posts, connected, dt.date.today().isoformat())
    p.write_text(text, encoding="utf-8")
    lines = [f"{t['platform']}: {t['headline']}, {t['views'] or 'no'} views, {t['likes'] or 'no'} likes" for t in totals]
    print("\n".join(lines) or f"Connected: {', '.join(sorted(connected)) or 'none'}. No post has numbers yet.")
    for name in sorted(connected - {t["platform"] for t in totals if t["views"]}):
        print(f"::notice::Buffer gave no views for {name} yet. It sent: {', '.join(sorted(SENT.get(name, ()))) or 'nothing'}.")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("\n## TikTok, Instagram and Facebook (from Buffer)\n" + "\n".join("- " + x for x in lines or ["No post has numbers yet."]) + "\n")


if __name__ == "__main__":
    main()
