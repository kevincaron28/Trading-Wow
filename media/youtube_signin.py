"""YouTube captions sign-in (Kevin, Dec 22: "i approve the short captions you can allow them").

Captions need the youtube.force-ssl permission; the GoldCandle sign-in was made with youtube.upload only
(media/PUBLISHING_SETUP.md, Captions). This adds it with one Allow from Kevin and no copying of keys:

  link      Opens an issue for Kevin with the Google sign-in link (both permissions) and a link to the goldcandle-publish
            environment's secrets page. He picks the GoldCandle channel and presses Allow; Google sends him to the OAuth
            Playground page with a one-time code in its address. He pastes that address as the environment secret
            YOUTUBE_SIGNIN_CODE (private: the repository is public, so nothing secret goes in an issue or a run input).
            The same run then watches that secret for up to 45 minutes and starts "code" the moment it changes.
  code      Trades the code for a new sign-in, checks that it holds both permissions and belongs to the GoldCandle
            channel, saves it as the YOUTUBE_REFRESH_TOKEN secret (publish.save_secret; never printed), blanks
            YOUTUBE_SIGNIN_CODE, and adds captions to the posted Shorts listed in the issue.
  backfill  Captions for already posted Shorts: KEY=VIDEO_ID pairs, from each show's own timeline (artifact
            goldcandle-live-news-<key>, media/captions.py).

The one-time code works once, for a few minutes, and only with the client secret, which stays in GitHub.
"""
from __future__ import annotations
import json, os, pathlib, re, subprocess, sys, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import publish, captions

REDIRECT = "https://developers.google.com/oauthplayground"   # already an allowed redirect on the GoldCandle client (PUBLISHING_SETUP step 4)
# yt-analytics.readonly: views and watch time per Short for the results log (media/results_log.py, ROADMAP item 7), in the
# same one Allow as the captions so Kevin is asked once.
SCOPES = ("https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.force-ssl "
          "https://www.googleapis.com/auth/yt-analytics.readonly")
CHANNEL_HANDLE = "@grixgoldcandle"
CODE = re.compile(r"(?:code=)?(4/[0-9A-Za-z_\-]{10,200})")


def auth_link(client_id: str) -> str:
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": client_id, "redirect_uri": REDIRECT, "response_type": "code", "scope": SCOPES,
        "access_type": "offline", "prompt": "consent select_account", "include_granted_scopes": "false"})


def code_in(text: str) -> str | None:
    m = CODE.search(urllib.parse.unquote(text or ""))
    return m.group(1) if m else None


def gh(*args, body=None):
    r = subprocess.run(["gh", "api", *args], input=body, capture_output=True, text=True)
    if r.returncode != 0: raise RuntimeError(f"gh api {args[0]}: {r.stderr.strip()[:200]}")
    return json.loads(r.stdout) if r.stdout.strip() else None


def exchange(code, send=publish.http):
    """(refresh token, access token, granted scopes) for the one-time code, or raises with Google's reason."""
    cid, secret = publish.need("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET")
    s, _, b = send("POST", publish.YT_TOKEN, {"Content-Type": "application/x-www-form-urlencoded"},
                   publish.form({"code": code, "client_id": cid, "client_secret": secret, "redirect_uri": REDIRECT,
                                 "grant_type": "authorization_code"}))
    tok = json.loads(b or b"{}")
    if s != 200 or not tok.get("refresh_token"):
        raise RuntimeError(f"Google did not give a sign-in ({s} {tok.get('error', '')} {tok.get('error_description', '')})".strip())
    print("::add-mask::" + tok["refresh_token"], flush=True); print("::add-mask::" + tok.get("access_token", ""), flush=True)
    return tok["refresh_token"], tok.get("access_token", ""), tok.get("scope", "")


def channel_of(access, send=publish.http):
    s, _, b = send("GET", "https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true",
                   {"Authorization": "Bearer " + access}, None)
    items = (json.loads(b or b"{}").get("items") or []) if s == 200 else []
    sn = items[0]["snippet"] if items else {}
    return sn.get("title", ""), (sn.get("customUrl") or "").lower()


def access_now(send=publish.http):
    cid, secret, refresh = publish.need("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")
    s, _, b = send("POST", publish.YT_TOKEN, {"Content-Type": "application/x-www-form-urlencoded"},
                   publish.form({"client_id": cid, "client_secret": secret, "refresh_token": refresh, "grant_type": "refresh_token"}))
    tok = json.loads(b or b"{}")
    if s != 200: raise RuntimeError(f"YouTube sign-in refresh failed ({s})")
    print("::add-mask::" + tok["access_token"], flush=True)
    return tok["access_token"], tok.get("scope")


def backfill(pairs, repo, access, granted, send=publish.http, fetch=None):
    """Captions on posted Shorts. pairs: [(key, video_id)]. Returns {key: result}."""
    out = {}
    for key, vid in pairs:
        if not re.fullmatch(r"[\w-]{6,20}", vid) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}(-w\d{1,9})?", key):
            out[key] = "skipped: bad key or video id"; continue
        folder = (fetch or fetch_episode)(repo, f"goldcandle-live-news-{key}")
        text = captions.for_episode(folder) if folder else None
        if not text: out[key] = "skipped: no show timeline in the posted episode"; continue
        cap = {"url": publish.YT_CAPTIONS, "snippet": {"language": "en", "name": "English", "isDraft": False}, "srt": text}
        out[key] = publish.youtube_captions(cap, vid, {"Authorization": "Bearer " + access}, granted, send)
    return out


def fetch_episode(repo, name):
    runs = gh(f"repos/{repo}/actions/artifacts?name={name}&per_page=20") or {}
    arts = [a for a in runs.get("artifacts", []) if not a.get("expired") and a.get("workflow_run", {}).get("head_branch") == "main"]
    if not arts: return None
    d = pathlib.Path(os.environ.get("RUNNER_TEMP", "/tmp")) / name
    r = subprocess.run(["gh", "run", "download", str(arts[0]["workflow_run"]["id"]), "-R", repo, "-n", name, "-D", str(d)],
                       capture_output=True, text=True)
    return d if r.returncode == 0 else None


def env_secret_updated(repo, name, pat):
    """When the goldcandle-publish environment secret `name` was last set, or "" (needs the environments PAT)."""
    r = subprocess.run(["gh", "api", f"repos/{repo}/environments/goldcandle-publish/secrets/{name}", "--jq", ".updated_at"],
                       capture_output=True, text=True, env={**os.environ, "GH_TOKEN": pat})
    return r.stdout.strip() if r.returncode == 0 else ""


def env_settings_link(repo, pat):
    r = subprocess.run(["gh", "api", f"repos/{repo}/environments/goldcandle-publish", "--jq", ".id"],
                       capture_output=True, text=True, env={**os.environ, "GH_TOKEN": pat})
    eid = r.stdout.strip()
    return f"https://github.com/{repo}/settings/environments/{eid}/edit" if r.returncode == 0 and eid.isdigit() else f"https://github.com/{repo}/settings/environments"


def find_issue(repo):
    issues = gh(f"repos/{repo}/issues?labels=goldcandle-signin&state=open&per_page=5") or []
    return issues[0] if issues else None


def main():
    mode = sys.argv[1]; repo = os.environ["GITHUB_REPOSITORY"]; owner = repo.split("/")[0]
    pairs = [tuple(p.split("=", 1)) for p in os.environ.get("BACKFILL", "").split() if "=" in p]
    pat = os.environ.get("GOLDCANDLE_SECRETS_PAT", "")
    if mode == "link":
        import time
        cid, = publish.need("YOUTUBE_CLIENT_ID")
        if not pat: raise SystemExit("GOLDCANDLE_SECRETS_PAT is missing, so the sign-in couldn't be saved; nothing started.")
        before = env_secret_updated(repo, "YOUTUBE_SIGNIN_CODE", pat)
        body = ("Captions on the GoldCandle Shorts, and the views and watch-time log, need one more YouTube permission (Kevin approved, Dec 22).\n\n"
                f"1. Open this link and sign in with kcaronprojects@gmail.com: [Allow captions for GoldCandle]({auth_link(cid)})\n"
                "2. Pick the **GoldCandle** channel. Google says the app isn't verified: tap **Advanced**, then **Go to GoldCandle Publisher**, then **Allow**.\n"
                "3. You land on the OAuth Playground page. Copy the whole address from the address bar.\n"
                f"4. Open [the goldcandle-publish secrets page]({env_settings_link(repo, pat)}), tap **Add environment secret** "
                "(or the pencil next to it if it's already there), name it `YOUTUBE_SIGNIN_CODE`, paste the address as the value, and save.\n\n"
                "Do steps 1 to 4 within 10 minutes, because the code expires. Don't paste the address here: this repository is public. "
                "Within a minute of step 4 the new sign-in is saved and this issue says so; then the three news Shorts from Dec 22 "
                "and every Short after get captions.\n\n<!-- goldcandle-signin -->\n"
                f"<!-- backfill {' '.join(f'{k}={v}' for k, v in pairs)} -->")
        try: gh(f"repos/{repo}/labels", "-f", "name=goldcandle-signin", "-f", "color=fbca04")
        except RuntimeError: pass
        old = find_issue(repo)
        if old: gh("-X", "PATCH", f"repos/{repo}/issues/{old['number']}", "-f", "state=closed")
        url = gh(f"repos/{repo}/issues", "--input", "-", body=json.dumps({"title": "GoldCandle: one Allow to turn on YouTube captions",
                 "body": body, "labels": ["goldcandle-signin"], "assignees": [owner]}))["html_url"]
        print("Sign-in issue:", url, flush=True)
        end = time.time() + 45 * 60
        while time.time() < end:
            time.sleep(15)
            now = env_secret_updated(repo, "YOUTUBE_SIGNIN_CODE", pat)
            if now and now != before:
                gh("-X", "POST", f"repos/{repo}/actions/workflows/goldcandle-youtube-signin.yml/dispatches",
                   "-f", "ref=main", "-f", "inputs[mode]=code")
                print("The code was saved; started the sign-in run.", flush=True); return
        print("No code was saved within 45 minutes; run this again for a new link.")
        issue = find_issue(repo)
        if issue: gh(f"repos/{repo}/issues/{issue['number']}/comments", "-f", "body=This link timed out (45 minutes). I can send a new one.")
        return
    if mode == "code":
        code = code_in(os.environ.get("YOUTUBE_SIGNIN_CODE", ""))
        if code: print("::add-mask::" + code, flush=True)
        publish.save_secret("YOUTUBE_SIGNIN_CODE", "used", os.environ.get("YOUTUBE_SIGNIN_CODE"), "the sign-in code")   # blank it either way
        issue = find_issue(repo); n = issue["number"] if issue else None
        say = (lambda t: gh(f"repos/{repo}/issues/{n}/comments", "-f", "body=" + t)) if n else (lambda t: print(t))
        if not code: say("I couldn't find the sign-in code in YOUTUBE_SIGNIN_CODE. Paste the whole address of the OAuth Playground page."); sys.exit(1)
        try:
            refresh, access, granted = exchange(code)
            title, handle = channel_of(access)
            if "youtube.force-ssl" not in granted: raise RuntimeError("Google didn't grant the captions permission; tick it on the Allow page")
            if handle != CHANNEL_HANDLE: raise RuntimeError(f"that sign-in is for the channel '{title or 'unknown'}', not GoldCandle; pick GoldCandle on the channel step")
        except RuntimeError as e:
            say(f"The sign-in wasn't saved: {e}. Each code works once, so this needs a new link."); sys.exit(1)
        if not publish.save_secret("YOUTUBE_REFRESH_TOKEN", refresh, os.environ.get("YOUTUBE_REFRESH_TOKEN"), "YouTube"):
            say("Google gave the sign-in, but GitHub didn't save it, so nothing changed. The run log says why."); sys.exit(1)
        m = re.search(r"<!-- backfill ([^>]*) -->", (issue or {}).get("body", "") or "")
        pairs = [tuple(p.split("=", 1)) for p in (m.group(1).split() if m else []) if "=" in p]
        done = backfill(pairs, repo, access, granted) if pairs else {}
        lines = "\n".join(f"- {k}: {v}" for k, v in done.items())
        print("Captions sign-in saved.", lines, flush=True)
        if "yt-analytics.readonly" not in granted:
            say("Note: Google didn't include the watch-time permission, so the results log keeps public views only for now.")
        say(f"Captions are on for GoldCandle ({title}). Every Short from now on gets them." + (f"\n\nPosted Shorts:\n{lines}" if lines else ""))
        if n: gh("-X", "PATCH", f"repos/{repo}/issues/{n}", "-f", "state=closed")
        return
    if mode == "backfill":
        access, granted = access_now()
        for k, v in backfill(pairs, repo, access, granted).items(): print(k, v)


if __name__ == "__main__":
    main()
