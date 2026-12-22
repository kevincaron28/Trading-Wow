"""What each GoldCandle episode posted where, for Kevin's owner dashboard (Kevin, Dec 22: "the dashboard also includes the
new socials").

media/publish.py keeps one GitHub label per platform and episode ("posted <platform> <episode id>", the post-once
record) whose description says what happened: "posted <video id> <time>", "uploading since <time>" or "upload may have
gone through; not retried". This reads those labels with the workflow's own token and writes goldcandle-status.json:

    {"v": 1, "updated": 1797900000, "tiktok": "buffer", "instagram": "buffer", "facebook": "buffer",
     "episodes": [{"episode": "goldcandle-113-daily-2026-12-21", "kind": "daily", "key": "2026-12-21",
                   "platforms": {"youtube": {"state": "posted", "id": "FAVGdfoif5k", "at": "2026-12-21 18:35Z"},
                                 "tiktok": {"state": "posted", "id": "...", "at": "..."}, ...}}, ...],
     "alerts": [{"number": 271, "title": "...", "url": "https://github.com/...", "created": "..."}]}

Newest episodes first, the last 14 days. "tiktok"/"instagram"/"facebook" say how each platform posts now: "buffer"
(automatic, through Buffer: the switch files GOLDCANDLE_TIKTOK_BUFFER and GOLDCANDLE_SOCIAL_BUFFER on main), or
"direct"/"inbox" otherwise. "alerts" are the open goldcandle-render-alert issues (studio3d/render_watch.py). Uploaded to R2 next to
shows.json by .github/workflows/goldcandle-shows-feed.yml; the dashboard reads it without a GitHub key, so its keyless
hourly allowance stays for the live progress. Never posts anything anywhere.

    python media/show_status.py --out goldcandle-status.json   (env GH_TOKEN, GITHUB_REPOSITORY)
"""
from __future__ import annotations
import argparse, datetime as dt, json, os, pathlib, re, subprocess, time

R2_KEY = "goldcandle-status.json"
PLATFORMS = ("youtube", "tiktok", "instagram", "facebook")
LABEL = re.compile(r"^posted (youtube|tiktok|instagram|facebook) (goldcandle-\d+-([a-z]+)-(\d{4}-\d{2}-\d{2}(?:-[\w-]+)?))$")
KEEP_DAYS = 14


def state_of(description):
    """{'state', 'id', 'at'} from a post-once record's description (media/publish.py PostedRecord)."""
    d = " ".join(str(description or "").split())
    m = re.match(r"^posted (\d{4}-\d{2}-\d{2} \d{2}:\d{2}Z)", d)   # a Buffer post has no video ID of its own yet
    if m:
        return {"state": "posted", "id": "", "at": m.group(1)}
    m = re.match(r"^posted (\S+)(?: (\d{4}-\d{2}-\d{2} \d{2}:\d{2}Z))?", d)
    if m:
        return {"state": "posted", "id": m.group(1)[:80], "at": m.group(2) or ""}
    m = re.match(r"^uploading since (\d{4}-\d{2}-\d{2} \d{2}:\d{2}Z)", d)
    if m:
        return {"state": "uploading", "id": "", "at": m.group(1)}
    if d.startswith("upload may have gone through"):
        return {"state": "unclear", "id": "", "at": ""}
    if d == "":
        return {"state": "posted", "id": "", "at": ""}   # a label with no note: the record says it posted
    return {"state": "unclear", "id": "", "at": ""}


def episodes(labels, now=None):
    """Episodes from the labels, newest day first; each lists only the platforms that have a record."""
    now = now or dt.datetime.now(dt.timezone.utc)
    cut = (now - dt.timedelta(days=KEEP_DAYS)).date().isoformat()
    out = {}
    for lb in labels:
        m = LABEL.match(lb.get("name", ""))
        if not m:
            continue
        platform, ep, kind, key = m.groups()
        if key[:10] < cut:
            continue
        e = out.setdefault(ep, {"episode": ep, "kind": kind, "key": key, "platforms": {}})
        e["platforms"][platform] = state_of(lb.get("description"))
    return sorted(out.values(), key=lambda e: (e["key"][:10], max([p["at"] for p in e["platforms"].values()] or [""])), reverse=True)


def routes(root="."):
    """How each platform posts now, from the switch files on main (see the publish job in goldcandle-studio3d-show.yml)."""
    r = pathlib.Path(root)
    tiktok = "buffer" if (r / "GOLDCANDLE_TIKTOK_BUFFER").exists() else "inbox"
    social = "buffer" if (r / "GOLDCANDLE_SOCIAL_BUFFER").exists() else "direct"
    return {"tiktok": tiktok, "instagram": social, "facebook": social if social == "buffer" else "off"}


def build(labels, alerts, root=".", now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    return {"v": 1, "updated": int(now.timestamp()), **routes(root), "episodes": episodes(labels, now),
            "alerts": [{"number": i["number"], "title": str(i.get("title", ""))[:140], "url": i.get("html_url", ""),
                        "created": i.get("created_at", "")} for i in alerts if "pull_request" not in i][:10]}


def gh_pages(path):
    """Every item of a paged GitHub list (gh api)."""
    out, page = [], 1
    while page <= 20:
        sep = "&" if "?" in path else "?"
        r = subprocess.run(["gh", "api", f"{path}{sep}per_page=100&page={page}"], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"gh api {path}: {r.stderr.strip()[:200]}")
        items = json.loads(r.stdout)
        out += items
        if len(items) < 100:
            return out
        page += 1
    return out


def r2_put(text, env=None):
    from instagram import r2_link
    import urllib.request
    env = env or os.environ
    url = r2_link("PUT", R2_KEY, env, seconds=600)
    req = urllib.request.Request(url, data=text.encode(), method="PUT",
                                 headers={"Content-Type": "application/json", "Cache-Control": "public, max-age=120"})
    with urllib.request.urlopen(req, timeout=30) as r:
        if r.status not in (200, 201): raise RuntimeError(f"R2 refused {R2_KEY} ({r.status})")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=R2_KEY)
    ap.add_argument("--r2", action="store_true", help="also upload to R2 when the R2_* secrets are set")
    a = ap.parse_args(argv)
    repo = os.environ["GITHUB_REPOSITORY"]
    labels = gh_pages(f"repos/{repo}/labels")
    alerts = gh_pages(f"repos/{repo}/issues?labels=goldcandle-render-alert&state=open")
    text = json.dumps(build(labels, alerts), ensure_ascii=False, separators=(",", ":"))
    pathlib.Path(a.out).write_text(text, encoding="utf-8")
    d = json.loads(text)
    print(f"{len(d['episodes'])} episodes, {len(d['alerts'])} open alerts, tiktok {d['tiktok']}, instagram {d['instagram']}")
    if a.r2:
        import sys
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        if all(os.environ.get(k) for k in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")):
            r2_put(text); print("uploaded to R2")
        else:
            print("R2 is not configured: skipped")


if __name__ == "__main__":
    main()
