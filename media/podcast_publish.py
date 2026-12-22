"""Publish a GoldCandle Weekly episode to our own podcast feed on R2 (media/ROADMAP.md item 28, hosting B).

Off until Kevin turns it on: nothing is uploaded unless the switch file GOLDCANDLE_PODCAST_AUTOPOST exists at the repository
root (as GOLDCANDLE_YT_AUTOPOST does for YouTube) and the R2_* secrets are set; otherwise it only prints what it would
upload. The feed's public email (Spotify, Amazon and YouTube send their one-time ownership code there) is DEFAULT_EMAIL. Once on, each run uploads podcast/<episode>.mp3, podcast/cover.jpg, podcast/episodes.json
and podcast/feed.xml to data.kcaron.top, and Spotify, Apple, YouTube and the other apps pick the episode up from the feed.

Usage: python podcast_publish.py podcast-out
"""
from __future__ import annotations
import json, os, pathlib, sys, time, urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import podcast_feed as F  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
SWITCH = ROOT / "GOLDCANDLE_PODCAST_AUTOPOST"
PUBLIC = "https://data.kcaron.top/podcast/"
R2_KEYS = ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")
# The feed's public email (Kevin, Dec 22: "Yes, use that one", then "Open the PR now" knowing the repository is public).
# A PODCAST_EMAIL repository variable, if one is ever set, takes its place.
DEFAULT_EMAIL = "kcaronprojects@gmail.com"


def email(env=None):
    return (env or os.environ).get("PODCAST_EMAIL") or DEFAULT_EMAIL


def ready(env=None):
    """(True, "") when publishing is on, else (False, why)."""
    env = env or os.environ
    if not SWITCH.exists(): return False, "switch file GOLDCANDLE_PODCAST_AUTOPOST is not in the repository (Kevin's yes)"
    if not all(env.get(k) for k in R2_KEYS): return False, "R2 is not configured"
    return True, ""


def put(key, data, ctype, env, cache="public, max-age=300"):
    from instagram import r2_link
    req = urllib.request.Request(r2_link("PUT", "podcast/" + key, env, seconds=900), data=data, method="PUT",
                                 headers={"Content-Type": ctype, "Cache-Control": cache})
    with urllib.request.urlopen(req, timeout=120) as r:
        if r.status not in (200, 201): raise RuntimeError(f"R2 refused {key} ({r.status})")


def listed(get=None):
    """The episodes already in the feed (podcast/episodes.json), or [] before the first one."""
    try:
        with (get or urllib.request.urlopen)(PUBLIC + f"episodes.json?t={int(time.time())}", timeout=30) as r: return json.loads(r.read())
    except Exception: return []  # noqa: BLE001 - first episode, or the file isn't there yet


def entry(out):
    out = pathlib.Path(out); meta = json.loads((out / "episode.json").read_text())
    notes = (out / "notes.txt").read_text()
    return dict(key=meta["key"], title=f"{F.SHOW}: week of {meta['key']}", notes=notes, file=meta["file"],
                bytes=meta["bytes"], seconds=meta["seconds"], published=int(time.time()))


def main(out, env=None):
    env = env or os.environ
    e = entry(out); ok, why = ready(env)
    if not ok: print(f"Not published ({why}). Would upload {e['file']} ({e['bytes']:,} bytes) and update the feed."); return False
    eps = [x for x in listed() if x.get("key") != e["key"]] + [e]
    out = pathlib.Path(out)
    put(e["file"], (out / e["file"]).read_bytes(), "audio/mpeg", env, cache="public, max-age=31536000, immutable")
    cover = out / "goldcandle-weekly-cover.jpg"
    if cover.exists(): put("cover.jpg", cover.read_bytes(), "image/jpeg", env, cache="public, max-age=86400")
    put("episodes.json", json.dumps(eps).encode(), "application/json", env)
    put("feed.xml", F.feed(eps, PUBLIC, PUBLIC + "cover.jpg", email(env)).encode(), "application/rss+xml; charset=utf-8", env)
    print(f"Published {e['file']}: {len(eps)} episodes in {PUBLIC}feed.xml"); return True


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "podcast-out")
