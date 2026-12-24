"""The GoldCandle app's episode list: the home screen's show card and "See all episodes" (Kevin, Dec 21).

Reads the GoldCandle YouTube channel's free public feed (https://www.youtube.com/feeds/videos.xml?channel_id=...; no API
key, no quota) and writes shows.json, the small file the app reads:

    {"v": 1, "updated": 1797858000, "channel": "https://www.youtube.com/@GrixGoldCandle",
     "episodes": [{"id": "33kD1W_GP-o", "title": "Raid Prep | ...", "kind": "raid", "show": "Raid Prep",
                   "published": 1797642300}, ...]}

Newest first. The feed holds the channel's 15 latest public videos, so a video made private or deleted leaves the list
on the next run. Which show an episode is comes from its title, which starts with the show's name ("Gold News | ...",
thumbnail.title); a title without one is kind "other".

Published by .github/workflows/goldcandle-shows-feed.yml to Cloudflare R2 (data.kcaron.top/shows.json, what the app
reads first) and to the repository's `shows` branch (the app's fallback). Never posts anything anywhere.

YouTube's feed answers HTTP 503 for hours on some nights (Dec 22, 23 and 24, up to 3 h 19 min). With --keep-hours N, a
failed read keeps the list already on R2 while that list is under N hours old: a warning, not a failed run (each failed
run emails Kevin). Older than that, or no list to keep, and the run fails as before.

    python media/shows_feed.py --out shows.json [--r2] [--keep-hours 6]
"""
from __future__ import annotations
import argparse, datetime as dt, json, os, re, sys, time, urllib.request
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shows  # noqa: E402

HANDLE_URL = shows.CHANNEL                      # https://www.youtube.com/@GrixGoldCandle
FEED_URL = "https://www.youtube.com/feeds/videos.xml?channel_id={}"
R2_KEY = "shows.json"
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015",
      "media": "http://search.yahoo.com/mrss/"}
CHANNEL_ID = re.compile(r"^UC[A-Za-z0-9_-]{22}$")
VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
UA = "Mozilla/5.0 (compatible; GoldCandle-shows-feed/1.0)"


def get(url, timeout=30, tries=3):
    last = None
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.8"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # network hiccup or YouTube's occasional 5xx on the feed
            last = e
            time.sleep(3 * (n + 1))
    raise RuntimeError(f"could not read {url}: {last}")


def channel_id_from_page(html):
    """The channel's UC… ID from its @handle page: the canonical link, else the page's own externalId."""
    for pat in (r'<link rel="canonical" href="https://www\.youtube\.com/channel/(UC[A-Za-z0-9_-]{22})"',
                r'"externalId":"(UC[A-Za-z0-9_-]{22})"', r'<meta itemprop="identifier" content="(UC[A-Za-z0-9_-]{22})"',
                r'"browseId":"(UC[A-Za-z0-9_-]{22})"'):
        m = re.search(pat, html)
        if m: return m.group(1)
    return None


def kind_of(title):
    """The show a title names: its first part ("Gold News | ..." → daily), else the show name found earliest anywhere in
    it (titles before Dec 21 ended "| WoW Forever Gold News, Dec 20"), else "other"."""
    head = title.split("|", 1)[0].strip().lower()
    for kind, s in shows.SHOWS.items():
        if head == s["name"].lower(): return kind
    legacy = re.search(r"\bGoldCandle (Daily|Weekly|Raid|Alert|News|Gap)\b", title, re.I)   # titles before Dec 20
    if legacy: return legacy.group(1).lower()
    found = [(m.start(), kind) for kind, s in shows.SHOWS.items()
             for m in [re.search(r"\b" + re.escape(s["name"]) + r"\b", title, re.I)] if m]
    return min(found)[1] if found else "other"


def parse_feed(xml_text):
    """Episodes from the channel's Atom feed, newest first. Entries without a valid video ID or date are skipped."""
    root = ET.fromstring(xml_text)
    out = []
    for e in root.findall("a:entry", NS):
        vid = (e.findtext("yt:videoId", default="", namespaces=NS) or "").strip()
        title = " ".join((e.findtext("a:title", default="", namespaces=NS) or "").split())
        when = (e.findtext("a:published", default="", namespaces=NS) or "").strip()
        if not VIDEO_ID.match(vid) or not title or not when: continue
        try: published = int(dt.datetime.fromisoformat(when.replace("Z", "+00:00")).timestamp())
        except ValueError: continue
        kind = kind_of(title)
        out.append({"id": vid, "title": title[:200], "kind": kind,
                    "show": shows.name(kind) if kind != "other" else "", "published": published})
    out.sort(key=lambda x: -x["published"])
    return out


def build(episodes, now=None):
    return {"v": 1, "updated": int(now if now is not None else time.time()), "channel": HANDLE_URL, "episodes": episodes}


def resolve_channel_id():
    given = (os.environ.get("GOLDCANDLE_YT_CHANNEL_ID") or "").strip()
    if given:
        if not CHANNEL_ID.match(given): raise SystemExit("GOLDCANDLE_YT_CHANNEL_ID is not a YouTube channel ID (UC…)")
        return given
    cid = channel_id_from_page(get(HANDLE_URL))
    if not cid: raise SystemExit(f"no channel ID found on {HANDLE_URL}; set the repository variable GOLDCANDLE_YT_CHANNEL_ID")
    return cid


def r2_put(text, env=None):
    """Uploads shows.json to R2 with a 5-minute cache (the app also adds a 10-minute ?t= bucket)."""
    from instagram import r2_link
    env = env or os.environ
    url = r2_link("PUT", R2_KEY, env, seconds=600)
    req = urllib.request.Request(url, data=text.encode(), method="PUT",
                                 headers={"Content-Type": "application/json", "Cache-Control": "public, max-age=300"})
    with urllib.request.urlopen(req, timeout=30) as r:
        if r.status not in (200, 201): raise RuntimeError(f"R2 refused shows.json ({r.status})")


def r2_get(env=None):
    """The shows.json now on R2, read with a signed link (no public cache in between)."""
    from instagram import r2_link
    with urllib.request.urlopen(r2_link("GET", R2_KEY, env or os.environ, seconds=600), timeout=30) as r:
        return r.read().decode("utf-8")


def kept_list(hours):
    """(text, age in hours) of the published list when it is under `hours` old, else None. Every good run stamps
    `updated`, even when the episodes did not change, so its age is the time since YouTube last answered."""
    try:
        text = r2_get(); doc = json.loads(text)
        age = (time.time() - doc["updated"]) / 3600
        ok = bool(doc["episodes"]) and age < hours
    except Exception as e:  # no R2 secrets, R2 down, or a broken file: nothing to keep
        print(f"no published list to keep: {type(e).__name__}"); return None
    return (text, age) if ok else None


def set_output(name, value):
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f: f.write(f"{name}={value}\n")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="shows.json")
    ap.add_argument("--r2", action="store_true", help="also upload to R2 when the R2_* secrets are set")
    ap.add_argument("--keep-hours", type=float, default=0,
                    help="when YouTube does not answer, keep the published list while it is under this many hours old")
    a = ap.parse_args(argv)
    try:
        cid = resolve_channel_id()
        xml_text = get(FEED_URL.format(cid))
    except RuntimeError as e:   # get() gave up; a bad channel ID (SystemExit) still fails the run
        kept = kept_list(a.keep_hours) if a.keep_hours > 0 else None
        if not kept: raise
        with open(a.out, "w", encoding="utf-8") as f: f.write(kept[0])
        set_output("fresh", "false")
        print(f"::warning::YouTube did not answer, kept the published list from {kept[1]:.1f} h ago ({e})")
        return
    episodes = parse_feed(xml_text)
    text = json.dumps(build(episodes), ensure_ascii=False, separators=(",", ":"))
    with open(a.out, "w", encoding="utf-8") as f: f.write(text)
    set_output("fresh", "true")
    print(f"channel {cid}: {len(episodes)} episodes")
    for e in episodes: print(f"  {e['kind']:<7} {e['id']} {e['title']}")
    if a.r2:
        if all(os.environ.get(k) for k in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")):
            r2_put(text); print("uploaded to R2")
        else:
            print("R2 is not configured: skipped (the app falls back to the shows branch)")


if __name__ == "__main__":
    main()
