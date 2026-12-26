"""One YouTube playlist per GoldCandle show (Kevin, Dec 23: "Build both" on "one playlist per show type: Daily market show,
Weekly recap, Raid prep, News, and the French recap. Each new video gets added by itself, and existing videos get sorted
into them").

Which playlist a show goes in (PLAYLIST_OF):
  daily, alert, gap  -> Gold News, the daily market show. A Price Alert and a Faction Gap check are market reports too,
                        short and between dailies, so they sit with the daily show rather than with Blizzard's game news.
  weekly             -> Week in Gold, the weekly recap
  raid               -> Raid Prep
  news               -> Blizzard News (Blizzard's hotfixes, patch notes and announcements only)
  a French episode   -> Semaine en Or, the French recap (episode id ending -fr, or language fr; media/french.py)

Playlist ids (never hard-coded here), first one found wins, per show:
  1. env GOLDCANDLE_YT_PLAYLISTS, a JSON object {"daily": "PL...", ...}: the goldcandle-publish environment variable that
     the setup job saves (.github/workflows/goldcandle-youtube-playlists.yml). GOLDCANDLE_YT_PLAYLISTS=off turns adding
     videos to playlists off everywhere (the video still posts).
  2. for the French one only: env GOLDCANDLE_YT_FR_PLAYLIST or a root file of that name (the French weekly's own setting).
  3. the committed file media/youtube_playlists.json (same JSON), if someone saves the ids there instead.
Without an id, or without the youtube / youtube.force-ssl permission on the sign-in, a video posts outside the playlist
and the log says why (publish.youtube_playlist). Never fails a post.

Setup (hand-started only; dry run unless --apply):
  python media/playlists.py setup [--apply] [--max-adds N] [--out youtube_playlists.json]
finds or creates the five playlists (public), records their ids, then sorts every GoldCandle video already on the channel
into its show's playlist. Safe to run again: a playlist is found by its id or its title, and a video already in its
playlist is not added twice. Nothing is ever removed from a playlist or deleted.
"""
from __future__ import annotations
import argparse, json, os, pathlib, re, subprocess, sys, urllib.parse

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
IDS_FILE = HERE / "youtube_playlists.json"
ENV = "GOLDCANDLE_YT_PLAYLISTS"
FR_ENV = "GOLDCANDLE_YT_FR_PLAYLIST"   # the French weekly's own setting (media/french.py), still honoured
OFF = ("0", "off", "no", "false")
ID = re.compile(r"[A-Za-z0-9_-]{10,64}")

# names[0] is the show's name; the "GoldCandle ..." ones are how the first videos (Dec 18 and 19) were titled.
# Titles and descriptions in plain words: what each show is, no numbers, no market claims (AI_HANDOFF rule 1).
PLAYLISTS = {
    "daily": dict(title="Gold News: the daily WoW Forever market show",
                  description="Every Gold News episode: GoldCandle's daily WoW Forever auction house report on US PvP Horde, "
                              "with the biggest price moves of the day, plus Price Alerts and Faction Gap checks. "
                              "AI-generated goblin presenters. Independent fan project.",
                  names=("Gold News", "Price Alert", "Faction Gap", "GoldCandle Daily", "GoldCandle Alert"), tags=("#GoldNews", "#PriceAlert", "#FactionGap")),
    "weekly": dict(title="Week in Gold: the weekly recap",
                   description="Every Week in Gold episode: GoldCandle's weekly WoW Forever auction house recap, from one "
                               "weekly reset to the next, on US PvP Horde. AI-generated goblin presenters. Independent fan project.",
                   names=("Week in Gold",), tags=("#WeekInGold",)),
    "raid": dict(title="Raid Prep: raid night shopping list",
                 description="Every Raid Prep episode: GoldCandle's raid night shopping list for WoW Forever, with flask, "
                             "elixir and potion prices before you raid. AI-generated goblin presenters. Independent fan project.",
                 names=("Raid Prep", "GoldCandle Raid"), tags=("#RaidPrep",)),
    "news": dict(title="Blizzard News: WoW Forever news",
                 description="Every Blizzard News episode: GoldCandle's quick read of the latest WoW Forever news from "
                             "Blizzard, with hotfixes, patch notes, server news and announcements. AI-generated goblin "
                             "presenters. Independent fan project.",
                 names=("Blizzard News", "GoldCandle News"), tags=("#BlizzardNews",)),
    "french": dict(title="Semaine en Or : le récap en français",
                   description="Chaque épisode de Semaine en Or : le récap hebdomadaire de GoldCandle pour l'hôtel des "
                               "ventes de WoW Forever (É.-U., JcJ, Horde), d'une réinitialisation hebdomadaire à la suivante, "
                               "en français. Animateurs et voix IA. Projet de fan indépendant.",
                   names=("Semaine en Or",), tags=("#SemaineEnOr",)),
}
ORDER = ("daily", "weekly", "raid", "news", "french")
PLAYLIST_OF = {"daily": "daily", "alert": "daily", "gap": "daily", "weekly": "weekly", "raid": "raid", "news": "news"}


def is_french(md) -> bool:
    """Same rule as media/french.py is_french: language fr, or an episode id / file name ending -fr."""
    d = md or {}
    if d.get("lang") == "fr" or (d.get("youtube") or {}).get("language") == "fr": return True
    return str(d.get("episode_id") or d.get("filename") or "").endswith("-fr")


def show_of(md):
    """The playlist key ("daily", "weekly", "raid", "news", "french") for an episode's publication.json, or None."""
    if is_french(md): return "french"
    if (md or {}).get("player_news"): return None   # Blizzard's list is for Blizzard's posts only
    parts = str((md or {}).get("episode_id") or "").split("-")
    return PLAYLIST_OF.get(parts[2]) if len(parts) > 2 and parts[0] == "goldcandle" else None


def on(env=None) -> bool:
    return str((env if env is not None else os.environ).get(ENV, "")).strip().lower() not in OFF


def _json_ids(text):
    try: d = json.loads(text) if str(text or "").strip() else {}
    except ValueError: return {}
    return {k: v.strip() for k, v in d.items() if k in PLAYLISTS and isinstance(v, str) and ID.fullmatch(v.strip())} \
        if isinstance(d, dict) else {}


def ids(env=None, root=ROOT, file=None):
    """{show: playlist id} from the places above (the first one with an id wins, per show)."""
    env = env if env is not None else os.environ
    f = pathlib.Path(file) if file else (pathlib.Path(root) / "media" / IDS_FILE.name)
    out = _json_ids(f.read_text(encoding="utf-8")) if f.is_file() else {}
    fr = str(env.get(FR_ENV, "")).strip()
    if not fr and (pathlib.Path(root) / FR_ENV).is_file(): fr = (pathlib.Path(root) / FR_ENV).read_text(encoding="utf-8").strip()
    if ID.fullmatch(fr): out["french"] = fr
    out.update(_json_ids(env.get(ENV, "")))
    return out


def playlist_for(md, env=None, root=ROOT, file=None):
    """(show, playlist id or "") for an episode; (None, "") for one that has no show playlist."""
    show = show_of(md)
    return (show, ids(env, root, file).get(show, "")) if show else (None, "")


# ---------------------------------------------------------------- setup and sorting (hand-started only)
API = "https://www.googleapis.com/youtube/v3"
WRITE_SCOPES = ("https://www.googleapis.com/auth/youtube", "https://www.googleapis.com/auth/youtube.force-ssl",
                "https://www.googleapis.com/auth/youtubepartner")


def can_write(granted) -> bool:
    """True when the sign-in can add to playlists (None = Google didn't say, so try)."""
    return granted is None or any(s in str(granted).split() for s in WRITE_SCOPES)


class YouTube:
    """The few Data API calls the setup needs. send(method, url, headers, body) -> (status, headers, body)."""
    def __init__(self, access, send):
        self.auth, self.send = {"Authorization": "Bearer " + access}, send

    def get(self, path, **q):
        s, _, b = self.send("GET", f"{API}/{path}?" + urllib.parse.urlencode(q), self.auth, None)
        if s != 200: raise RuntimeError(f"YouTube refused {path} ({s}{reason(b)})")
        return json.loads(b or b"{}")

    def pages(self, path, **q):
        token = None
        while True:
            d = self.get(path, **q, **({"pageToken": token} if token else {}))
            yield from d.get("items") or []
            token = d.get("nextPageToken")
            if not token: return

    def post(self, path, part, body):
        s, _, b = self.send("POST", f"{API}/{path}?part={part}", {**self.auth, "Content-Type": "application/json; charset=UTF-8"},
                            json.dumps(body).encode())
        if s not in (200, 201): raise RuntimeError(f"YouTube refused {path} ({s}{reason(b)})")
        return json.loads(b or b"{}")


def reason(b):
    try: return " " + json.loads(b)["error"]["errors"][0]["reason"]
    except Exception: return ""


def find_playlists(yt, known):
    """{show: (id, title)} for the channel's playlists that are ours: by a known id, else by its exact title, else by a
    title that starts with the show's name (a playlist Kevin made by hand, like "Semaine en Or (en français)")."""
    mine = [(p["id"], (p.get("snippet") or {}).get("title", "")) for p in yt.pages("playlists", part="snippet", mine="true", maxResults=50)]
    out = {}
    for show in ORDER:
        want = PLAYLISTS[show]
        hit = next((p for p in mine if p[0] == known.get(show)), None) \
            or next((p for p in mine if p[1].strip().casefold() == want["title"].casefold()), None) \
            or next((p for p in mine if p[1].strip().casefold().startswith(want["names"][0].casefold())), None)
        if hit: out[show] = hit
    return out


def create_playlist(yt, show):
    p = PLAYLISTS[show]
    body = {"snippet": {"title": p["title"], "description": p["description"],
                        "defaultLanguage": "fr" if show == "french" else "en"},
            "status": {"privacyStatus": "public"}}
    return yt.post("playlists", "snippet,status", body)["id"]


def classify(title, description, episode=None):
    """The show of a video already on the channel: from its episode id when GitHub's post-once record knows it, else from
    the show name its title starts with ("Week in Gold | ..."), else from the show's hashtag in its description, else
    None (left unsorted and listed)."""
    if episode: return show_of({"episode_id": episode})
    t, d = str(title or ""), str(description or "")
    for show in ("french",) + tuple(s for s in ORDER if s != "french"):   # French first: its titles may name an English show
        if any(t.casefold().startswith(n.casefold()) for n in PLAYLISTS[show]["names"]): return show
    for show in ("french",) + tuple(s for s in ORDER if s != "french"):
        if any(h.casefold() in d.casefold() for h in PLAYLISTS[show]["tags"]): return show
    for show in ("french",) + tuple(s for s in ORDER if s != "french"):
        if any(re.search(r"(^|\W)" + re.escape(n) + r"(\W|$)", t + "\n" + d, re.I) for n in PLAYLISTS[show]["names"]): return show
    return None


def is_goldcandle(title, description):
    text = f"{title}\n{description}".casefold()
    return "goldcandle" in text or "wow forever" in text or any(n.casefold() in text for p in PLAYLISTS.values() for n in p["names"])


def posted_episodes(labels):
    """{video id: episode id} from the post-once records ("posted youtube <episode id>", described "posted <video id> ...",
    media/publish.py PostedRecord). Records under a hashed name carry no episode id and are left to the title."""
    out = {}
    for lb in labels or []:
        m = re.match(r"^posted youtube (goldcandle-\d+-[a-z]+-\S+)$", lb.get("name", ""))
        v = re.match(r"^posted ([\w-]{6,20}) \d{4}-", " ".join(str(lb.get("description") or "").split()))
        if m and v: out[v.group(1)] = m.group(1)
    return out


def setup(yt, granted, apply=False, max_adds=100, known=None, labels=(), log=print):
    """Find or create the playlists, then sort the channel's videos into them. Returns
    {"ids", "created", "added", "already", "unsorted", "skipped", "dry_run"}. Dry run (apply False): reads only."""
    res = {"ids": {}, "created": [], "added": [], "already": 0, "unsorted": [], "skipped": [], "dry_run": not apply}
    if not can_write(granted):
        log("Playlists skipped: the YouTube sign-in has no playlist permission (youtube or youtube.force-ssl); "
            "sign in again with it added (media/PUBLISHING_SETUP.md, Playlists). Nothing was changed.")
        res["skipped"].append("no playlist permission"); return res
    found = find_playlists(yt, known or {})
    for show in ORDER:
        if show in found:
            res["ids"][show] = found[show][0]; log(f"Playlist {show}: found '{found[show][1]}' ({found[show][0]})")
        elif apply:
            res["ids"][show] = create_playlist(yt, show); res["created"].append(show)
            log(f"Playlist {show}: created '{PLAYLISTS[show]['title']}' ({res['ids'][show]})")
        else:
            log(f"Playlist {show}: would create '{PLAYLISTS[show]['title']}' (public)")
    ch = (yt.get("channels", part="contentDetails", mine="true").get("items") or [{}])[0]
    uploads = ((ch.get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads")
    if not uploads: log("No uploads list on the channel; nothing to sort."); return res
    inside = {show: {i["contentDetails"]["videoId"] for i in yt.pages("playlistItems", part="contentDetails", playlistId=pid, maxResults=50)}
              for show, pid in res["ids"].items()}
    episodes = posted_episodes(labels)
    for item in yt.pages("playlistItems", part="snippet,contentDetails", playlistId=uploads, maxResults=50):
        sn, vid = item.get("snippet") or {}, (item.get("contentDetails") or {}).get("videoId")
        title, desc = sn.get("title", ""), sn.get("description", "")
        if not vid or not is_goldcandle(title, desc): continue
        show = classify(title, desc, episodes.get(vid))
        if not show: res["unsorted"].append(f"{vid} {title}"); log(f"Unsorted (no show found): {vid} {title}"); continue
        if vid in inside.get(show, set()): res["already"] += 1; continue
        if not apply or show not in res["ids"]:
            res["added"].append(f"{show} {vid}"); log(f"Would add to {show}: {vid} {title}"); continue
        if len(res["added"]) >= max_adds:
            res["skipped"].append(f"{show} {vid} (over --max-adds; run again tomorrow)"); continue
        try:
            yt.post("playlistItems", "snippet", {"snippet": {"playlistId": res["ids"][show],
                    "resourceId": {"kind": "youtube#video", "videoId": vid}}})
        except RuntimeError as e:
            res["skipped"].append(f"{show} {vid} ({e})"); log(f"Not added to {show}: {vid} ({e})")
            if "quotaExceeded" in str(e): log("YouTube's daily quota is used up; run again tomorrow."); break
            continue
        inside.setdefault(show, set()).add(vid); res["added"].append(f"{show} {vid}"); log(f"Added to {show}: {vid} {title}")
    return res


def save_ids(ids_now, pat, repo, run=None):
    """Save the ids as the goldcandle-publish environment variable GOLDCANDLE_YT_PLAYLISTS (the posting jobs read it), with
    the environments key GOLDCANDLE_SECRETS_PAT. True when saved."""
    if not pat or not repo: return False
    r = (run or subprocess.run)(["gh", "variable", "set", ENV, "--env", "goldcandle-publish", "--repo", repo, "--body",
                                 json.dumps(ids_now, sort_keys=True)], capture_output=True, text=True, env={**os.environ, "GH_TOKEN": pat})
    return r.returncode == 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("mode", choices=["setup"])
    p.add_argument("--apply", action="store_true", help="create playlists and add videos (default: dry run, reads only)")
    p.add_argument("--max-adds", type=int, default=100, help="most videos added in one run (each add costs 50 of YouTube's 10,000 daily units)")
    p.add_argument("--out", type=pathlib.Path, default=pathlib.Path("youtube_playlists.json"))
    a = p.parse_args(argv)
    sys.path.insert(0, str(HERE))
    import publish, youtube_signin
    access, granted = youtube_signin.access_now()
    title, handle = youtube_signin.channel_of(access)
    if handle != youtube_signin.CHANNEL_HANDLE:
        raise SystemExit(f"The saved sign-in is for '{title or 'unknown'}', not the GoldCandle channel; nothing was changed.")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    labels = []
    if repo:
        r = subprocess.run(["gh", "api", "--paginate", f"repos/{repo}/labels?per_page=100", "--jq", ".[] | {name, description}"],
                           capture_output=True, text=True, encoding="utf-8")
        if r.returncode == 0: labels = [json.loads(line) for line in r.stdout.splitlines() if line.strip()]
        else: print("Could not read the post-once records; sorting by title only.")
    res = setup(YouTube(access, publish.http), granted, a.apply, a.max_adds, ids(), labels)
    a.out.write_text(json.dumps(res["ids"], indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Playlist ids ({a.out}): {json.dumps(res['ids'], sort_keys=True)}")
    print(f"{'Added' if a.apply else 'Would add'}: {len(res['added'])}; already in place: {res['already']}; "
          f"unsorted: {len(res['unsorted'])}; created: {', '.join(res['created']) or 'none'}")
    if a.apply and res["ids"]:
        if save_ids(res["ids"], os.environ.get("GOLDCANDLE_SECRETS_PAT", ""), repo):
            print(f"Saved the ids as the goldcandle-publish variable {ENV}; new videos go into them from the next post.")
        else:
            print(f"::warning::The ids were not saved as {ENV}. Save the line above as that variable, or commit it as "
                  f"media/youtube_playlists.json; until then new videos post outside the playlists.")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(f"## GoldCandle playlists ({'applied' if a.apply else 'dry run'})\n\n```json\n{json.dumps(res, indent=2, ensure_ascii=False)}\n```\n")


if __name__ == "__main__":
    main()
