"""Publishing step for rendered GoldCandle episodes. OFF unless Kevin turns it on.

Modes (env GOLDCANDLE_PUBLISH, default "off"):
  off      do nothing, touch no network (the default everywhere)
  dry-run  build the exact YouTube / TikTok requests and write publish-plan.json; no network
  live     upload, but only when every guard below passes

Guards for live (all required):
  * the MP4's sha256 matches publication.json (the file Kevin reviewed is the file sent)
  * approval: GOLDCANDLE_APPROVED_SHA equals that sha256 (Kevin approved this exact episode),
    or GOLDCANDLE_AUTOPUBLISH == "on" (Kevin's standing yes for unattended posting)
  * the data is fresh enough for its kind (an old alert is never posted)
  * the platform's own credentials are present as GitHub secrets (none exist today)
  * once only (Dec 19: the Blizzard news episode went up on YouTube twice when a retry re-ran publish): each platform
    and episode gets a GitHub label "posted <platform> <episode id>" before the upload. Creating a label either works
    or finds it already there, so a re-run, a second run or the tap workflow skips a platform that already has it.

YouTube: Data API v3 resumable upload (videos.insert, snippet+status), privacy from
GOLDCANDLE_YT_PRIVACY (default "private"). TikTok: Content Posting API direct post with
FILE_UPLOAD, or with GOLDCANDLE_TIKTOK_MODE=inbox an upload to the creator's TikTok inbox (they post it
with one tap, caption in publish-result.json and the job summary), privacy from GOLDCANDLE_TIKTOK_PRIVACY (default "SELF_ONLY"; unaudited TikTok apps
can only post SELF_ONLY), AI-generated label always on.
Instagram: a Reel on Grix's own account, AI-generated label on (media/instagram.py).
Usage: python media/publish.py <episode dir> [--platform youtube] [--platform tiktok] [--platform instagram]
"""
import argparse, base64, datetime as dt, hashlib, json, os, pathlib, subprocess, sys, urllib.error, urllib.parse, urllib.request
from zoneinfo import ZoneInfo

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import instagram, captions, french

MODES = ("off", "dry-run", "live")
PLATFORMS = ("youtube", "tiktok")            # posted when no platform is named
KNOWN = PLATFORMS + ("instagram", "facebook") # Instagram: media/instagram.py, or Buffer; Facebook Page: Buffer only
# Oldest data each kind may carry when it goes out. A weekly's data ends at the US weekly reset (media/produce.py), so
# it can go out until the next reset (10:00 Toronto time in winter, 11:00 in summer), when the next week's recap is due.
# A daily covers one day, so it may go out until the next daily's data (24 h). Raid prep is about tonight's raid, so it
# may go out until midnight Toronto time on its raid day (deadline() below; the 36 h here is only a fallback).
MAX_AGE = {"alert": dt.timedelta(hours=6), "daily": dt.timedelta(hours=24),
           "raid": dt.timedelta(hours=36), "weekly": dt.timedelta(days=7),
           "news": dt.timedelta(hours=24), "gap": dt.timedelta(hours=48)}
TORONTO = ZoneInfo("America/Toronto")
YT_TOKEN = "https://oauth2.googleapis.com/token"
YT_UPLOAD = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"
# Captions (media/ROADMAP.md item 24): captions.insert needs one of these permissions on the YouTube sign-in. The sign-in made
# from media/PUBLISHING_SETUP.md before Dec 21 has only youtube.upload, so captions are skipped (logged) until Kevin signs in
# again with youtube.force-ssl added. A captions problem never stops or fails a post.
YT_CAPTIONS = "https://www.googleapis.com/upload/youtube/v3/captions?uploadType=multipart&part=snippet"
# A note from the channel under a video whose call's price moved after the show (media/fresh_check.py, Kevin Dec 23). Needs the
# same youtube.force-ssl permission as captions. YouTube's API can't pin a comment, so pinning it is a tap in YouTube Studio.
YT_COMMENT = "https://www.googleapis.com/youtube/v3/commentThreads?part=snippet"
YT_CAPTION_SCOPES = ("https://www.googleapis.com/auth/youtube.force-ssl", "https://www.googleapis.com/auth/youtubepartner")
# Every video goes into its show's playlist (media/playlists.py; Kevin Dec 23, "Build both"): playlistItems.insert, which
# needs the youtube, youtube.force-ssl or youtubepartner permission on the sign-in (the upload-only sign-in can't add to a
# playlist). Without it, or without a playlist id, the video still posts and the playlist step is skipped and logged.
YT_PLAYLIST_ITEMS = "https://www.googleapis.com/youtube/v3/playlistItems?part=snippet"
YT_PLAYLIST_SCOPES = ("https://www.googleapis.com/auth/youtube", "https://www.googleapis.com/auth/youtube.force-ssl",
                      "https://www.googleapis.com/auth/youtubepartner")
FRENCH_ONLY = ("youtube",)
TT_TOKEN = "https://open.tiktokapis.com/v2/oauth/token/"
TT_INIT = "https://open.tiktokapis.com/v2/post/publish/video/init/"
TT_INBOX = "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/"
BUFFER_API = "https://api.buffer.com"
BUFFER_UPLOAD = "https://uploads.buffer.com/uploads"
BUFFER_ONE_REQUEST = 95 * 1024 * 1024   # Buffer takes up to 100 MB in one upload request; bigger files go in parts
BUFFER_PART = 50 * 1024 * 1024

class Refused(Exception):
    """A guard stopped the upload. Nothing was sent."""

class NotSent(RuntimeError):
    """The platform said no before it took the video, so trying again later can't make a second copy."""

def mode():
    m = os.environ.get("GOLDCANDLE_PUBLISH", "off").strip().lower() or "off"
    if m not in MODES: raise Refused(f"Unknown GOLDCANDLE_PUBLISH={m!r}; use one of {MODES}")
    return m

def load(folder):
    folder = pathlib.Path(folder)
    md = json.loads((folder / "publication.json").read_text())
    video = folder / (md["episode_id"] + ".mp4")
    return md, video

def kind_of(md):
    return md["episode_id"].split("-")[2]

def check_file(md, video):
    if not video.exists(): raise Refused(f"Missing video {video.name}")
    digest = hashlib.sha256(video.read_bytes()).hexdigest()
    if digest != md.get("sha256"): raise Refused("Video does not match the reviewed sha256")
    return digest

def deadline(md, kind=None):
    """When an episode's data was meant to go out by. Used to render the most urgent episode first; nothing is refused for it."""
    kind = kind or kind_of(md)
    stamp = dt.datetime.fromisoformat(md["data_timestamp_utc"])
    if kind == "raid":
        day = stamp.astimezone(TORONTO).date() + dt.timedelta(days=1)
        return dt.datetime.combine(day, dt.time(0), TORONTO).astimezone(dt.timezone.utc)
    return stamp + MAX_AGE[kind]

def check_fresh(md, now):
    """Late episodes still go out (Kevin, Dec 19: "Remove them"). Returns a note when the data is past the time it was
    meant for, so the log shows it; never refuses."""
    if now > deadline(md):
        return f"Posting late: data from {md['data_timestamp_utc']} was meant to go out by {deadline(md).isoformat()}"
    return None

def check_approval(digest, md=None):
    if md and md.get("player_news"):   # Kevin, Dec 26: he sees the first three Player News videos before they go out
        import player_news
        if player_news.held(md) and os.environ.get("GOLDCANDLE_APPROVED_SHA", "").strip().lower() != digest:
            raise Refused("Player News waits for Kevin's OK (GOLDCANDLE_PLAYER_NEWS_AUTOPOST isn't on main)")
    if os.environ.get("GOLDCANDLE_AUTOPUBLISH", "").lower() == "on": return "standing approval"
    if os.environ.get("GOLDCANDLE_APPROVED_SHA", "").strip().lower() == digest: return "approved this episode"
    raise Refused("No approval: set GOLDCANDLE_APPROVED_SHA to this episode's sha256, or turn on auto-publish")

# Tags for an episode made before publication.json carried its own (media/shows.py writes them since Dec 21).
DEFAULT_TAGS = ["WoW Forever", "World of Warcraft", "Auction House", "GoldCandle", "WoW Gold"]

def youtube_request(md):
    y = md["youtube"]
    privacy = os.environ.get("GOLDCANDLE_YT_PRIVACY", "private")
    if privacy not in ("private", "unlisted", "public"): raise Refused(f"Bad GOLDCANDLE_YT_PRIVACY={privacy!r}")
    body = {"snippet": {"title": y["title"][:100], "description": y["description"][:5000],
                        "tags": y.get("tags") or DEFAULT_TAGS,
                        "categoryId": "20", "defaultLanguage": y.get("language", "en"),
                        "defaultAudioLanguage": y.get("language", "en")},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": bool(y.get("made_for_kids", False)),
                       "containsSyntheticMedia": os.environ.get("GOLDCANDLE_YT_SYNTHETIC", "off") == "on",
                       "embeddable": True}}
    out = {"url": YT_UPLOAD, "body": body}
    if y.get("comment"): out["comment"] = str(y["comment"])[:2000]
    return out

def tiktok_mode():
    m = os.environ.get("GOLDCANDLE_TIKTOK_MODE", "direct")
    if m not in ("direct", "inbox", "buffer"): raise Refused(f"Bad GOLDCANDLE_TIKTOK_MODE={m!r}")
    return m

def tiktok_request(md, size):
    t = md["tiktok"]
    source = {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": size, "total_chunk_count": 1}
    if tiktok_mode() == "buffer":
        # Dec 21: public TikTok posts with no tap, free. TikTok only lets audited apps post publicly, and it doesn't
        # audit tools that post to their owner's own account, so the post goes through Buffer (free plan: 3 channels,
        # automatic publishing to a TikTok business account, free API). Labeled as AI-generated, like everything here.
        return {"url": BUFFER_API, "buffer": True, "caption": t["caption"][:2200],
                "metadata": {"tiktok": {"isAiGenerated": True, "isBrandOrganic": bool(t.get("own_brand", True))}}}
    if tiktok_mode() == "inbox":
        # Upload to the creator's TikTok inbox (scope video.upload). TikTok notifies the account owner,
        # who adds the caption, picks who can see it and posts it with one tap. No app audit needed.
        return {"url": TT_INBOX, "body": {"source_info": source}, "caption": t["caption"][:2200]}
    privacy = os.environ.get("GOLDCANDLE_TIKTOK_PRIVACY", "SELF_ONLY")
    if privacy not in ("SELF_ONLY", "MUTUAL_FOLLOW_FRIENDS", "FOLLOWER_OF_CREATOR", "PUBLIC_TO_EVERYONE"):
        raise Refused(f"Bad GOLDCANDLE_TIKTOK_PRIVACY={privacy!r}")
    body = {"post_info": {"title": t["caption"][:2200], "privacy_level": privacy,
                          "disable_comment": False, "disable_duet": False, "disable_stitch": False,
                          "video_cover_timestamp_ms": 500, "is_aigc": True,
                          "brand_content_toggle": False, "brand_organic_toggle": bool(t.get("own_brand", True))},
            "source_info": source}
    return {"url": TT_INIT, "body": body}

def captions_request(md, folder):
    """The captions upload for an episode folder, or None: switched off (GOLDCANDLE_YT_CAPTIONS=off) or no show timeline."""
    if os.environ.get("GOLDCANDLE_YT_CAPTIONS", "on").strip().lower() == "off": return None
    text = captions.for_episode(folder)
    if not text: return None
    lang = md.get("youtube", {}).get("language", "en")
    name = {"en": "English", "fr": "Français"}.get(lang, lang)
    return {"url": YT_CAPTIONS, "snippet": {"language": lang, "name": name, "isDraft": False}, "srt": text}

def playlist_request(md):
    """The playlist step for an episode: {"url", "playlist_id"} for its show's playlist (media/playlists.py), {"skip": why}
    when that playlist has no id yet, or None for an episode with no show playlist or with GOLDCANDLE_YT_PLAYLISTS=off."""
    import playlists
    if not playlists.on(): return None
    show, pid = playlists.playlist_for(md)
    if not show: return None
    if not pid:
        return {"skip": f"no {show} playlist id yet ({playlists.ENV}; media/PUBLISHING_SETUP.md, Playlists); the video posts without a playlist"}
    return {"url": YT_PLAYLIST_ITEMS, "playlist_id": pid}

def plan(md, video, platforms):
    size = video.stat().st_size if video.exists() else 0
    out = {"episode_id": md["episode_id"], "sha256": md.get("sha256"), "platforms": {}}
    if "youtube" in platforms:
        out["platforms"]["youtube"] = youtube_request(md)
        cap = captions_request(md, video.parent)
        if cap: out["platforms"]["youtube"]["captions"] = cap
        pl = playlist_request(md)
        if pl: out["platforms"]["youtube"]["playlist"] = pl
    if "tiktok" in platforms: out["platforms"]["tiktok"] = tiktok_request(md, size)
    if "instagram" in platforms:
        out["platforms"]["instagram"] = buffer_request("instagram", md) if instagram_route() == "buffer" else instagram.request(md)
    if "facebook" in platforms: out["platforms"]["facebook"] = buffer_request("facebook", md)
    return out

def instagram_route():
    r = os.environ.get("GOLDCANDLE_INSTAGRAM_ROUTE", "direct")
    if r not in ("direct", "buffer"): raise Refused(f"Bad GOLDCANDLE_INSTAGRAM_ROUTE={r!r}")
    return r

def buffer_request(service, md):
    """A Reel on Grix's Instagram or on the GoldCandle Facebook Page through Buffer (Kevin, Dec 21: "Add both").
    Same caption as TikTok; Instagram carries the AI-generated label."""
    caption = md["tiktok"]["caption"][:2200]
    meta = {"instagram": {"instagram": {"type": "reel", "shouldShareToFeed": True, "isAiGenerated": True}},
            "facebook": {"facebook": {"type": "reel"}}}[service]
    return {"url": BUFFER_API, "buffer": True, "service": service, "caption": caption, "metadata": meta}

# ---- network (only reached in live mode) ----
def http(method, url, headers=None, body=None):
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()

def need(*names):
    vals = [os.environ.get(n, "") for n in names]
    missing = [n for n, v in zip(names, vals) if not v]
    if missing: raise Refused("Missing secrets: " + ", ".join(missing))
    return vals

def form(d): return urllib.parse.urlencode(d).encode()

def upload_youtube(req, data, send):
    cid, secret, refresh = need("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")
    s, _, b = send("POST", YT_TOKEN, {"Content-Type": "application/x-www-form-urlencoded"},
                   form({"client_id": cid, "client_secret": secret, "refresh_token": refresh, "grant_type": "refresh_token"}))
    if s != 200: raise NotSent(f"YouTube token refresh failed ({s})")
    tok = json.loads(b); auth = {"Authorization": "Bearer " + tok["access_token"]}
    s, h, _ = send("POST", req["url"], {**auth, "Content-Type": "application/json; charset=UTF-8",
                   "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(len(data))},
                   json.dumps(req["body"]).encode())
    location = {k.lower(): v for k, v in h.items()}.get("location")
    if s != 200 or not location: raise NotSent(f"YouTube upload session failed ({s})")
    s, _, b = send("PUT", location, {**auth, "Content-Type": "video/mp4"}, data)
    if s not in (200, 201): raise NotSent(f"YouTube upload failed ({s})")
    out = {"video_id": json.loads(b)["id"]}
    if req.get("captions"):
        out["captions"] = youtube_captions(req["captions"], out["video_id"], auth, tok.get("scope"), send)
    if req.get("playlist"):
        out["playlist"] = youtube_playlist(req["playlist"], out["video_id"], auth, tok.get("scope"), send)
    if req.get("comment"):
        out["comment"] = youtube_comment(req["comment"], out["video_id"], auth, tok.get("scope"), send)
    return out

def youtube_playlist(pl, video_id, auth, granted, send):
    """Add a video just posted to its show's playlist. Returns "added" or "skipped: <why>"; never raises (the video is up)."""
    try:
        if pl.get("skip"):
            why = "skipped: " + pl["skip"]
        elif granted is not None and not any(sc in str(granted).split() for sc in YT_PLAYLIST_SCOPES):
            why = ("skipped: the YouTube sign-in has no playlist permission (youtube or youtube.force-ssl); "
                   "sign in again with it added (media/PUBLISHING_SETUP.md)")
        else:
            body = {"snippet": {"playlistId": pl["playlist_id"], "resourceId": {"kind": "youtube#video", "videoId": video_id}}}
            s, _, b = send("POST", pl["url"], {**auth, "Content-Type": "application/json; charset=UTF-8"}, json.dumps(body).encode())
            if s in (200, 201): return "added"
            try: reason = json.loads(b)["error"]["errors"][0]["reason"]
            except Exception: reason = ""
            why = f"skipped: YouTube refused the playlist ({s}{' ' + reason if reason else ''})"
    except Exception as e:
        why = f"skipped: playlist error ({type(e).__name__})"
    print("YouTube playlist " + why, flush=True)
    return why

def youtube_comment(text, video_id, auth, granted, send):
    """Post the moved-price note as a comment from the channel. Returns "posted" or "skipped: <why>"; never raises, because
    the video is already up (same rule as captions)."""
    try:
        if granted is not None and not any(sc in str(granted).split() for sc in YT_CAPTION_SCOPES):
            why = "skipped: the YouTube sign-in has no comment permission (youtube.force-ssl)"
        else:
            body = {"snippet": {"videoId": video_id, "topLevelComment": {"snippet": {"textOriginal": text}}}}
            s, _, _ = send("POST", YT_COMMENT, {**auth, "Content-Type": "application/json; charset=UTF-8"}, json.dumps(body).encode())
            if s in (200, 201): return "posted"
            why = f"skipped: YouTube refused the comment ({s})"
    except Exception as e:
        why = f"skipped: comment error ({type(e).__name__})"
    print("YouTube price note " + why, flush=True)
    return why

def youtube_captions(cap, video_id, auth, granted, send):
    """Upload the captions file to a video just posted. Returns "uploaded" or "skipped: <why>"; never raises, because the
    video is already up and a captions problem must not mark the post as failed or unclear."""
    try:
        if granted is not None and not any(sc in str(granted).split() for sc in YT_CAPTION_SCOPES):
            why = ("skipped: the YouTube sign-in has no captions permission (youtube.force-ssl); "
                   "sign in again with it added (media/PUBLISHING_SETUP.md, Captions)")
            print("YouTube captions " + why, flush=True); return why
        edge = "gc" + hashlib.sha256(video_id.encode()).hexdigest()[:24]
        meta = json.dumps({"snippet": dict(cap["snippet"], videoId=video_id)})
        body = (f"--{edge}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{meta}\r\n"
                f"--{edge}\r\nContent-Type: application/octet-stream\r\n\r\n{cap['srt']}\r\n--{edge}--\r\n").encode("utf-8")
        s, _, b = send("POST", cap["url"], {**auth, "Content-Type": f"multipart/related; boundary={edge}"}, body)
        if s in (200, 201): return "uploaded"
        try: reason = json.loads(b)["error"]["errors"][0]["reason"]
        except Exception: reason = ""
        why = f"skipped: YouTube refused the captions ({s}{' ' + reason if reason else ''})"
        if s == 403:
            why += "; the YouTube sign-in may need youtube.force-ssl (media/PUBLISHING_SETUP.md, Captions)"
    except Exception as e:
        why = f"skipped: captions upload error ({type(e).__name__})"
    print("YouTube captions " + why, flush=True)
    return why

def save_tiktok_refresh(new, old, run=None):
    return save_secret("TIKTOK_REFRESH_TOKEN", new, old, "TikTok", run)

def save_secret(name, new, old, who, run=None):
    """Keep a platform's renewed sign-in. TikTok can hand back a new refresh token each time it is used, and the old one then stops working (Dec 18: the
    first upload worked, every later one was refused). Save the new one to the goldcandle-publish environment at once,
    with the repo-limited key GOLDCANDLE_SECRETS_PAT ("Environments: read and write" on this repository only).
    The value goes to gh on stdin and is never printed. Returns True when it was saved or nothing changed."""
    if not new or new == old:
        return True
    print("::add-mask::" + new, flush=True)  # hidden by the runner if anything ever echoes it
    pat, repo = os.environ.get("GOLDCANDLE_SECRETS_PAT", ""), os.environ.get("GITHUB_REPOSITORY", "")
    if not pat or not repo:
        print(f"::warning::{who} gave a new sign-in, but GOLDCANDLE_SECRETS_PAT is not set, so it was not saved. "
              f"{who} will refuse the next upload until it is reconnected.")
        return False
    r = (run or subprocess.run)(["gh", "secret", "set", name, "--env", "goldcandle-publish", "--repo", repo],
            input=new, text=True, capture_output=True, env={**os.environ, "GH_TOKEN": pat})
    if r.returncode != 0:
        print(f"::warning::GitHub did not accept {who}'s new sign-in (gh exit {r.returncode}). {who} may refuse the next upload.")
        return False
    os.environ[name] = new
    print(f"Saved {who}'s new sign-in to GitHub.")
    return True

def tiktok_access(send):
    """A TikTok access token from the saved sign-in, saving TikTok's new sign-in if it hands one back."""
    key, secret, refresh = need("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_REFRESH_TOKEN")
    s, _, b = send("POST", TT_TOKEN, {"Content-Type": "application/x-www-form-urlencoded"},
                   form({"client_key": key, "client_secret": secret, "refresh_token": refresh, "grant_type": "refresh_token"}))
    tok = json.loads(b) if b else {}
    if s != 200 or "access_token" not in tok:
        why = tok.get("error") or f"HTTP {s}"
        raise NotSent(f"TikTok refused the saved sign-in ({why}); reconnect TikTok")
    save_tiktok_refresh(tok.get("refresh_token"), refresh)
    return tok

def buffer_call(send, key, query, variables=None):
    s, _, b = send("POST", BUFFER_API, {"Authorization": "Bearer " + key, "Content-Type": "application/json"},
                   json.dumps({"query": query, "variables": variables or {}}).encode())
    try: d = json.loads(b) if b else {}
    except ValueError: d = {}
    if s != 200 or d.get("errors"):
        why = "; ".join(e.get("message", "?") for e in d.get("errors", [])) or f"HTTP {s}"
        raise NotSent(f"Buffer refused the request ({why[:200]})")
    return d.get("data") or {}

NAMES = {"tiktok": "TikTok (grix.goldcandle)", "instagram": "Instagram (grix.goldcandle)", "facebook": "Facebook (the GoldCandle Page)"}

def buffer_channel(send, key, service="tiktok"):
    """(organization id, channel id) of the first Buffer channel on that network. BUFFER_CHANNEL_ID picks a TikTok one."""
    orgs = buffer_call(send, key, "query { account { organizations { id name } } }").get("account", {}).get("organizations") or []
    want = os.environ.get("BUFFER_CHANNEL_ID", "") if service == "tiktok" else ""
    for org in orgs:
        chans = buffer_call(send, key, "query($i: ChannelsInput!) { channels(input: $i) { id name service isQueuePaused } }",
                            {"i": {"organizationId": org["id"]}}).get("channels") or []
        for c in chans:
            if c.get("service") == service and (not want or c["id"] == want):
                return org["id"], c["id"]
    raise NotSent(f"Buffer has no {NAMES[service]} channel connected (connect it in Buffer)")

def buffer_upload(send, key, org, data, name):
    """Sends the video to Buffer's upload server (tus) and returns its asset id."""
    b64 = lambda v: base64.b64encode(v.encode()).decode()
    head = {"Authorization": "Bearer " + key, "Tus-Resumable": "1.0.0", "Upload-Length": str(len(data)),
            "Upload-Metadata": f"filename {b64(name)},organizationId {b64(org)}"}
    if len(data) <= BUFFER_ONE_REQUEST:
        s, h, b = send("POST", BUFFER_UPLOAD, {**head, "Content-Type": "application/offset+octet-stream"}, data)
        if s not in (200, 201): raise NotSent(f"Buffer upload failed ({s})")
        loc = {k.lower(): v for k, v in h.items()}.get("location", "")
    else:
        s, h, b = send("POST", BUFFER_UPLOAD, head, b"")
        if s != 201: raise NotSent(f"Buffer upload could not start ({s})")
        loc = {k.lower(): v for k, v in h.items()}.get("location", "")
        url = urllib.parse.urljoin(BUFFER_UPLOAD + "/", loc)
        for at in range(0, len(data), BUFFER_PART):
            s, h, b = send("PATCH", url, {"Authorization": "Bearer " + key, "Tus-Resumable": "1.0.0", "Upload-Offset": str(at),
                                          "Content-Type": "application/offset+octet-stream"}, data[at:at + BUFFER_PART])
            if s not in (200, 204): raise NotSent(f"Buffer upload stopped at {at // (1024 * 1024)} MB ({s})")
    try: asset = json.loads(b) if b else {}
    except ValueError: asset = {}
    aid = asset.get("id") or loc.rstrip("/").rsplit("/", 1)[-1]
    if not aid: raise NotSent("Buffer took the video but gave no asset id")
    return aid

POST_NOW = """mutation($input: CreatePostInput!) { createPost(input: $input) {
  ... on PostActionSuccess { post { id dueAt } }
  ... on MutationError { message } } }"""

def upload_buffer(req, data, send):
    key = need("BUFFER_API_KEY")[0]
    org, channel = buffer_channel(send, key, req.get("service", "tiktok"))
    asset = buffer_upload(send, key, org, data, "goldcandle.mp4")
    out = buffer_call(send, key, POST_NOW, {"input": {"channelId": channel, "text": req["caption"], "schedulingType": "automatic",
                      "mode": "shareNow", "assets": [{"video": {"id": asset, "metadata": {"thumbnailOffset": 500}}}],
                      "metadata": req["metadata"]}}).get("createPost") or {}
    if "post" not in out: raise NotSent(f"Buffer did not take the post ({(out.get('message') or 'no answer')[:200]})")
    return {"buffer_post_id": out["post"]["id"], "via": "buffer"}

def upload_tiktok(req, data, send):
    if req.get("buffer"): return upload_buffer(req, data, send)
    auth = {"Authorization": "Bearer " + tiktok_access(send)["access_token"]}
    s, _, b = send("POST", req["url"], {**auth, "Content-Type": "application/json; charset=UTF-8"}, json.dumps(req["body"]).encode())
    d = json.loads(b) if b else {}
    if s == 401 or d.get("error", {}).get("code") == "scope_not_authorized":
        raise NotSent("TikTok refused: the saved TikTok sign-in lacks this permission (reconnect TikTok with video.upload)")
    code = d.get("error", {}).get("code", "ok")
    if code == "spam_risk_too_many_pending_share":
        raise NotSent("TikTok's inbox already holds as many drafts as it allows (5 in 24 hours); post or delete some in TikTok")
    if s != 200 or code != "ok": raise NotSent(f"TikTok init failed ({s}, {code})")
    n = len(data)
    s, _, _ = send("PUT", d["data"]["upload_url"], {"Content-Type": "video/mp4", "Content-Length": str(n),
                   "Content-Range": f"bytes 0-{n-1}/{n}"}, data)
    if s not in (200, 201): raise NotSent(f"TikTok upload failed ({s})")
    out = {"publish_id": d["data"]["publish_id"]}
    if req["url"] == TT_INBOX: out.update({"inbox": True, "caption": req.get("caption", "")})
    return out

# ---- once-only record (GitHub labels) ----
def record_name(platform, episode_id):
    n = f"posted {platform} {episode_id}"
    return n if len(n) <= 50 else f"posted {platform} " + hashlib.sha256(episode_id.encode()).hexdigest()[:16]

class PostedRecord:
    """One GitHub label per platform and episode. The first try creates it (GitHub refuses a second label with the same
    name, so two tries can't both get it); every later try finds it and skips that platform. A failure the platform
    refused outright removes the label so a later try can post; a failure where the video may have gone through keeps
    it. Off without GITHUB_REPOSITORY and a GitHub token (local runs and tests)."""
    def __init__(self, send):
        self.send = send
        self.repo = os.environ.get("GITHUB_REPOSITORY", "")
        self.token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN", "")
        self.api = os.environ.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")

    @property
    def on(self): return bool(self.repo and self.token)

    def _call(self, method, name=None, body=None):
        url = f"{self.api}/repos/{self.repo}/labels" + ("/" + urllib.parse.quote(name, safe="") if name else "")
        h = {"Authorization": "Bearer " + self.token, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if body is not None: h["Content-Type"] = "application/json"
        s, _, b = self.send(method, url, h, json.dumps(body).encode() if body is not None else None)
        try: d = json.loads(b) if b else {}
        except ValueError: d = {}
        return s, d

    def _note(self, platform, eid, text):
        try:
            s, _ = self._call("PATCH", record_name(platform, eid), {"description": text[:100]})
            if s != 200: print(f"::warning::Could not update the posted record for {platform} (HTTP {s}).")
        except Exception as e:
            print(f"::warning::Could not update the posted record for {platform}: {type(e).__name__}")

    def claim(self, platform, eid):
        """None when this try may upload; otherwise what the record says (already posted, or another try has it)."""
        if not self.on: return None
        now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%MZ")
        s, d = self._call("POST", body={"name": record_name(platform, eid), "color": "ededed", "description": f"uploading since {now}"})
        if s == 201: return None
        if s == 422:
            _, d = self._call("GET", record_name(platform, eid))
            return d.get("description") or "posted before"
        raise NotSent(f"could not check GitHub's record of what already posted (HTTP {s}), so nothing was uploaded")

    def done(self, platform, eid, out):
        if self.on:
            self._note(platform, eid, f"posted {out.get('video_id') or out.get('publish_id') or out.get('media_id') or ''} "
                       + dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%MZ"))

    def unclear(self, platform, eid):
        if self.on: self._note(platform, eid, "upload may have gone through; not retried")

    def release(self, platform, eid):
        if not self.on: return
        try: self._call("DELETE", record_name(platform, eid))
        except Exception as e: print(f"::warning::Could not clear the posted record for {platform}: {type(e).__name__}")

def run(folder, platforms=PLATFORMS, now=None, send=http):
    """Returns a result dict; writes publish-plan.json (dry-run, live) and publish-result.json (live)."""
    m = mode()
    folder = pathlib.Path(folder)
    if m == "off": return {"mode": "off", "message": "Publishing is off. Nothing was sent."}
    md, video = load(folder)
    skipped = {}
    if french.is_french(md):   # the French weekly: YouTube only, and only while it is switched on (media/french.py)
        if not french.on(): raise Refused(f"the French weekly is off ({french.SWITCH}); nothing French is posted")
        skipped = {n: "French episodes post on YouTube only" for n in platforms if n not in FRENCH_ONLY}
        platforms = tuple(n for n in platforms if n in FRENCH_ONLY)
    p = plan(md, video, platforms)
    (folder / "publish-plan.json").write_text(json.dumps(p, indent=2, ensure_ascii=False))
    if m == "dry-run": return {"mode": "dry-run", "message": "Dry run: requests written to publish-plan.json. Nothing was sent.", "plan": p}
    digest = check_file(md, video)
    late = check_fresh(md, now or dt.datetime.now(dt.timezone.utc))
    if late: print(late)
    why = check_approval(digest, md)
    data = video.read_bytes(); done = {}; failed = {}
    eid, rec = md["episode_id"], PostedRecord(send)
    # Each platform on its own: a TikTok problem never stops (or repeats) the YouTube post, and the other way round.
    for name, req in p["platforms"].items():
        try:
            held = rec.claim(name, eid)
        except NotSent as e:
            failed[name] = str(e); continue
        if held:
            skipped[name] = f"already posted ({held}); not uploaded again"; continue
        try:
            done[name] = (upload_buffer if req.get("buffer") else
                          {"youtube": upload_youtube, "tiktok": upload_tiktok, "instagram": instagram.upload}[name])(req, data, send)
        except Refused:
            rec.release(name, eid); raise
        except NotSent as e:
            rec.release(name, eid); failed[name] = str(e)
        except Exception as e:
            rec.unclear(name, eid)
            failed[name] = f"{e} (the video may have gone through, so it is not retried; check the channel)"
        else:
            rec.done(name, eid, done[name])
    result = {"mode": "live", "approval": why, "episode_id": eid, "sha256": digest, "posted": done,
              "posted_at_utc": dt.datetime.now(dt.timezone.utc).isoformat()}
    if failed: result["failed"] = failed
    if skipped: result["skipped"] = skipped
    (folder / "publish-result.json").write_text(json.dumps(result, indent=2))
    return result

def main():
    a = argparse.ArgumentParser(); a.add_argument("folder")
    a.add_argument("--platform", action="append", choices=KNOWN)
    args = a.parse_args()
    try:
        r = run(args.folder, tuple(args.platform or PLATFORMS))
    except Refused as e:
        print(f"Not published: {e}"); sys.exit(2)
    print(r["message"] if "message" in r else f"Posted {r['episode_id']}: {json.dumps(r['posted'])}")
    yt = r.get("posted", {}).get("youtube", {})
    if yt.get("video_id"): print(f"YouTube: https://youtu.be/{yt['video_id']}")
    if yt.get("captions"): print(f"YouTube captions: {yt['captions']}")
    if yt.get("playlist"): print(f"YouTube playlist: {yt['playlist']}")
    if yt.get("comment"): print(f"YouTube price note comment: {yt['comment']}")
    ig = r.get("posted", {}).get("instagram", {})
    if ig: print(f"Instagram: {ig.get('link') or 'posted'}")
    if r.get("posted", {}).get("facebook"): print("Facebook: posted on the GoldCandle Page through Buffer")
    tt = r.get("posted", {}).get("tiktok", {})
    if tt.get("inbox"):
        note = ("### TikTok draft waiting in your TikTok inbox\nOpen TikTok, tap the notification, paste this caption and post:\n\n"
                + tt.get("caption", "") + "\n")
        print(note)
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as fh: fh.write(note)

    for name, why in r.get("skipped", {}).items(): print(f"{name}: {why}")
    if r.get("failed"):
        for name, why in r["failed"].items(): print(f"{name} not posted: {why}")
        sys.exit(1)

if __name__ == "__main__":
    main()
