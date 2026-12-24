"""Publish a GoldCandle Weekly episode to our own podcast feed on R2 (media/ROADMAP.md item 28, hosting B).

Off until Kevin turns it on: nothing is uploaded unless the switch file GOLDCANDLE_PODCAST_AUTOPOST exists at the repository
root (as GOLDCANDLE_YT_AUTOPOST does for YouTube) and the R2_* secrets are set; otherwise it only prints what it would
upload. The feed's public email (Spotify, Amazon and YouTube send their one-time ownership code there) is DEFAULT_EMAIL.
Once on, each run uploads podcast/<episode>.mp3, podcast/cover.jpg, podcast/episodes.json and podcast/feed.xml to
data.kcaron.top, and Spotify, Apple, YouTube and the other apps pick the episode up from the feed.

Every run, on or off, first checks the episode the way Apple and Spotify will (check): the MP3 (MPEG audio, 44.1 kHz,
-16 LUFS within 1 LU, true peak at or under -1 dBTP, 1 to 60 minutes), the cover (3000 x 3000 RGB JPEG) and the feed
(the tags they need, every enclosure with its length and audio/mpeg), and writes podcast-out/feed-preview.xml (the feed as
it would read with this episode) and podcast-out/check.json. Nothing is uploaded when a check fails.

The French show (media/podcast_fr.py) publishes the same way to podcast-fr/, with its own switch file
GOLDCANDLE_PODCAST_FR_AUTOPOST: podcast_feed.SHOWS says which show is which; --fr picks it.

Usage: python podcast_publish.py [--fr] podcast-out          (checks, then publishes only when switched on)
       python podcast_publish.py [--fr] --check podcast-out  (checks only; never uploads)
"""
from __future__ import annotations
import datetime as dt, hashlib, json, os, pathlib, re, subprocess as sp, sys, time, urllib.error, urllib.request
import xml.etree.ElementTree as ET

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import podcast_feed as F  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
SWITCH = ROOT / "GOLDCANDLE_PODCAST_AUTOPOST"
PUBLIC = "https://data.kcaron.top/podcast/"
BASE = "https://data.kcaron.top/"
R2_KEYS = ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")
# The feed's public email (Kevin, Dec 22: "Yes, use that one", then "Open the PR now" knowing the repository is public).
# A PODCAST_EMAIL repository variable, if one is ever set, takes its place.
DEFAULT_EMAIL = "kcaronprojects@gmail.com"
IT = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"


def email(env=None):
    return (env or os.environ).get("PODCAST_EMAIL") or DEFAULT_EMAIL


def switch(lang="en"):
    return SWITCH if lang == "en" else SWITCH.with_name(F.SHOWS[lang]["switch"])


def ready(env=None, lang="en"):
    """(True, "") when publishing is on, else (False, why)."""
    env = env or os.environ
    if not switch(lang).exists(): return False, f"switch file {switch(lang).name} is not in the repository (Kevin's yes)"
    if not all(env.get(k) for k in R2_KEYS): return False, "R2 is not configured"
    return True, ""


def put(key, data, ctype, env, cache="public, max-age=300", folder="podcast/"):
    from instagram import r2_link
    req = urllib.request.Request(r2_link("PUT", folder + key, env, seconds=900), data=data, method="PUT",
                                 headers={"Content-Type": ctype, "Cache-Control": cache})
    with urllib.request.urlopen(req, timeout=120) as r:
        if r.status not in (200, 201): raise RuntimeError(f"R2 refused {key} ({r.status})")


def listed(env, get=None, folder="podcast/"):
    """The episodes already in the feed (<folder>episodes.json), read straight from R2 (not the 5-minute CDN copy), or []
    when the file isn't there yet (first episode). Any other error stops the publish: a feed written from an empty list
    would drop every earlier episode."""
    from instagram import r2_link
    try:
        with (get or urllib.request.urlopen)(r2_link("GET", folder + "episodes.json", env, seconds=300), timeout=30) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code == 404: return []
        raise


def title(key, lang="en"):
    """Episode title without the show's name (Apple: don't repeat the show title in an episode title)."""
    d = dt.date.fromisoformat(key)
    if lang == "fr":
        from podcast_fr import jour_mois
        return f"La semaine du {jour_mois(d)} {d.year}"
    return f"The week of {d:%B} {d.day}, {d.year}"


def remote_name(out, meta, stem="goldcandle-weekly"):
    """The MP3's name on R2: the week plus 8 characters of its content hash, so a rebuilt week is a new file and no app
    or CDN keeps the old audio (the MP3s are cached for a year)."""
    digest = hashlib.sha256((pathlib.Path(out) / meta["file"]).read_bytes()).hexdigest()[:8]
    return f"{stem}-{meta['key']}-{digest}.mp3"


def entry(out, before=(), lang="en"):
    """This week's feed entry. A week already in the feed keeps its first publish time (and its guid), so a rebuilt
    episode, or a Tuesday run that fell back to last week's recap, replaces the audio without showing up in the apps
    as a new episode."""
    out = pathlib.Path(out); meta = json.loads((out / "episode.json").read_text())
    notes = (out / "notes.txt").read_text()
    first = next((x.get("published") for x in before if x.get("key") == meta["key"]), None)
    return dict(key=meta["key"], title=title(meta["key"], lang), notes=notes, file=remote_name(out, meta, F.SHOWS[lang]["stem"]),
                bytes=meta["bytes"], seconds=meta["seconds"], published=int(first or time.time()))


# ---------------------------------------------------------------------------------------------- checks
def loudness(mp3):
    """(integrated LUFS, true peak dBTP) by ffmpeg's ebur128."""
    log = sp.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(mp3), "-af", "ebur128=peak=true", "-f", "null", "-"],
                 capture_output=True, text=True, timeout=600).stderr
    s = log[log.rindex("Summary:"):]
    return float(re.search(r"I:\s+(-?[\d.]+) LUFS", s).group(1)), float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", s).group(1))


def check_audio(mp3):
    """(problems, measured figures): [] when the MP3 meets Apple's and Spotify's audio rules."""
    p = json.loads(sp.check_output(["ffprobe", "-v", "error", "-show_entries",
                                    "format=duration,bit_rate:stream=codec_name,sample_rate,channels", "-of", "json", str(mp3)]))
    st = (p.get("streams") or [{}])[0]; fm = p.get("format") or {}
    secs = float(fm.get("duration") or 0); kbps = round(int(fm.get("bit_rate") or 0) / 1000)
    i, tp = loudness(mp3)
    got = dict(codec=st.get("codec_name"), sample_rate=int(st.get("sample_rate") or 0), channels=st.get("channels"),
               kbps=kbps, seconds=round(secs, 1), lufs=i, true_peak=tp)
    bad = []
    if got["codec"] != "mp3": bad.append(f"not MP3 audio ({got['codec']})")
    if got["sample_rate"] not in (44100, 48000): bad.append(f"sample rate {got['sample_rate']}")
    if not 96 <= kbps <= 320: bad.append(f"bit rate {kbps} kbps (Spotify takes 96 to 320)")
    if not 60 <= secs <= 3600: bad.append(f"length {secs:.0f} s")
    if abs(i + 16) > 1.0: bad.append(f"loudness {i} LUFS (target -16 within 1 LU)")
    if tp > -1.0: bad.append(f"true peak {tp} dBTP (at most -1)")
    return bad, got


def check_cover(jpg):
    from PIL import Image
    with Image.open(jpg) as im: got = dict(format=im.format, size=list(im.size), mode=im.mode)
    ok = (got["format"], tuple(got["size"]), got["mode"]) == ("JPEG", (3000, 3000), "RGB")
    return ([] if ok else [f"cover is {got} (needs 3000 x 3000 RGB JPEG)"]), got


def check_feed(xml, needs_email=True):
    """Problems with a feed, [] when it has what Apple Podcasts, Spotify and YouTube read: channel title, description,
    language, link, itunes:image (a .jpg or .png address), itunes:category, itunes:explicit, itunes:author, the owner's
    email (the ownership code goes there), and per episode a title, a guid, a pubDate, a duration and an https enclosure
    with its length and audio/mpeg; descriptions at most 4,000 characters."""
    try: ch = ET.fromstring(xml.encode() if isinstance(xml, str) else xml).find("channel")
    except ET.ParseError as e: return [f"feed is not valid XML ({e})"]
    if ch is None: return ["feed has no channel"]
    bad = [f"channel has no {t.replace(IT, 'itunes:')}" for t in ("title", "description", "language", "link", f"{IT}image",
                                                                 f"{IT}category", f"{IT}explicit", f"{IT}author") if ch.find(t) is None]
    img = ch.find(f"{IT}image")
    if img is not None and not re.search(r"^https://.+\.(jpe?g|png)$", img.get("href") or ""): bad.append("itunes:image is not an https .jpg or .png address")
    if (ch.findtext(f"{IT}explicit") or "") not in ("true", "false"): bad.append("itunes:explicit is not true or false")
    if needs_email and not (ch.findtext(f"{IT}owner/{IT}email") or "").strip(): bad.append("no owner email (Spotify and YouTube send their code there)")
    if len(ch.findtext("description") or "") > F.DESCRIPTION_MAX: bad.append("show description over 4,000 characters")
    items = ch.findall("item")
    if not items: bad.append("feed has no episode")
    guids = [i.findtext("guid") for i in items]
    if len(set(guids)) != len(guids): bad.append("two episodes share a guid")
    for n, it in enumerate(items):
        e = it.find("enclosure"); t = it.findtext("title") or f"episode {n + 1}"
        for tag in ("title", "guid", "pubDate", f"{IT}duration"):
            if not (it.findtext(tag) or "").strip(): bad.append(f"{t}: no {tag.replace(IT, 'itunes:')}")
        if any(s["show"].lower() in t.lower() for s in F.SHOWS.values()): bad.append(f"{t}: the title repeats the show's name")
        if len(it.findtext("description") or "") > F.DESCRIPTION_MAX: bad.append(f"{t}: description over 4,000 characters")
        if e is None: bad.append(f"{t}: no enclosure"); continue
        if e.get("type") != "audio/mpeg": bad.append(f"{t}: enclosure type {e.get('type')}")
        if not (e.get("length") or "").isdigit() or int(e.get("length")) <= 0: bad.append(f"{t}: enclosure has no length")
        if not (e.get("url") or "").startswith("https://"): bad.append(f"{t}: enclosure is not https")
    return bad


def check(out, eps=None, env=None, lang="en"):
    """Check this episode and write feed-preview.xml and check.json in `out`. Returns (problems, the feed's episodes)."""
    out = pathlib.Path(out); env = env or os.environ; meta = json.loads((out / "episode.json").read_text())
    S = F.SHOWS[lang]; public = BASE + S["folder"]
    e = entry(out, eps or (), lang); eps = [x for x in (eps or []) if x.get("key") != e["key"]] + [e]
    a_bad, audio = check_audio(out / meta["file"])
    if meta["bytes"] != (out / meta["file"]).stat().st_size: a_bad.append("episode.json bytes differ from the MP3")
    cover = out / f"{S['stem']}-cover.jpg"
    c_bad, art = check_cover(cover) if cover.exists() else (["no cover"], {})
    xml = F.feed(eps, public, public + "cover.jpg", email(env), lang=lang)
    bad = a_bad + c_bad + check_feed(xml)
    (out / "feed-preview.xml").write_text(xml)
    (out / "check.json").write_text(json.dumps(dict(ok=not bad, problems=bad, audio=audio, cover=art, feed_episodes=len(eps),
                                                    remote_file=e["file"], title=e["title"]), indent=1))
    return bad, eps


def served(url, get=None):
    """Problems with the public MP3 address after an upload: Apple needs byte ranges (206) and audio/mpeg."""
    req = urllib.request.Request(url, headers={"Range": "bytes=0-99"})
    try:
        with (get or urllib.request.urlopen)(req, timeout=30) as r:
            ctype = r.headers.get("Content-Type", "")
            return ([] if r.status == 206 else [f"{url} answered {r.status}, not 206 to a byte range"]) + \
                   ([] if ctype.startswith("audio/mpeg") else [f"{url} is served as {ctype or 'no type'}"])
    except Exception as e:  # noqa: BLE001
        return [f"{url} could not be read ({type(e).__name__})"]


def main(out, env=None, lang="en"):
    """True when published, False when the episode passed its checks but posting is off, None when a check failed."""
    env = env or os.environ; out = pathlib.Path(out); S = F.SHOWS[lang]; folder = S["folder"]; public = BASE + folder
    ok, why = ready(env, lang)
    bad, eps = check(out, listed(env, folder=folder) if ok else None, env, lang)
    for b in bad: print("::error::Podcast check:", b)
    e = eps[-1]
    if bad: print("Not published: the episode failed its checks."); return None   # the job fails (exit 1)
    print(f"Checks passed: {e['title']} ({e['seconds']} s, {e['bytes']:,} bytes); feed preview in {out / 'feed-preview.xml'}")
    if not ok: print(f"Not published ({why}). Would upload {e['file']} and update {public}feed.xml."); return False
    meta = json.loads((out / "episode.json").read_text())
    put(e["file"], (out / meta["file"]).read_bytes(), "audio/mpeg", env, cache="public, max-age=31536000, immutable", folder=folder)
    cover = out / f"{S['stem']}-cover.jpg"
    if cover.exists(): put("cover.jpg", cover.read_bytes(), "image/jpeg", env, cache="public, max-age=86400", folder=folder)
    put("episodes.json", json.dumps(eps).encode(), "application/json", env, folder=folder)
    put("feed.xml", F.feed(eps, public, public + "cover.jpg", email(env), lang=lang).encode(), "application/rss+xml; charset=utf-8", env, folder=folder)
    print(f"Published {e['file']}: {len(eps)} episodes in {public}feed.xml")
    for b in served(public + e["file"]): print("::warning::", b)
    return True


if __name__ == "__main__":
    args = [x for x in sys.argv[1:] if not x.startswith("--")]; lang = "fr" if "--fr" in sys.argv[1:] else "en"; where = args[0] if args else "podcast-out"
    if "--check" in sys.argv[1:]:   # check only, never uploads (every run, any branch)
        problems, eps = check(where, None, lang=lang)
        for b in problems: print("::error::Podcast check:", b)
        print(open(pathlib.Path(where) / "check.json").read()); sys.exit(1 if problems else 0)
    sys.exit(0 if main(where, lang=lang) is not None else 1)
