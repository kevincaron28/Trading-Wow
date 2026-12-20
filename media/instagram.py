"""Posts a finished GoldCandle episode as a Reel on Grix's own Instagram account (Kevin, Dec 20).

Instagram API with Instagram Login: a professional account, no Facebook Page, and no app review because the app only serves
our own account (Standard Access). Instagram fetches the video from a web address, so the file goes to our own Cloudflare R2
storage under a private link that stops working after two hours, and is deleted as soon as the Reel is up.
Needs INSTAGRAM_TOKEN (a 60-day sign-in, renewed at every post) and the collector's R2_* secrets.
Docs: https://developers.facebook.com/documentation/instagram-platform/content-publishing
"""
from __future__ import annotations
import datetime as dt, hashlib, hmac, json, os, time, urllib.parse

API = "https://graph.instagram.com"
VERSION = "v27.0"
ACCOUNT = "grix.goldcandle"          # posts go to this account and no other
LINK_SECONDS = 7200
POLL_SECONDS, POLLS = 20, 30         # Instagram usually needs a minute or two to prepare a video


def request(md):
    return {"url": f"{API}/{VERSION}/<account>/media",
            "body": {"media_type": "REELS", "caption": md["tiktok"]["caption"][:2200], "share_to_feed": "true",
                     "thumb_offset": "3000", "is_ai_generated": "true"}}


def r2_link(method, key, env, now=None, seconds=LINK_SECONDS):
    """A signed R2 address (AWS Signature V4 in the query string) that allows one method on one file until it expires."""
    now = now or dt.datetime.now(dt.timezone.utc); day, stamp = now.strftime("%Y%m%d"), now.strftime("%Y%m%dT%H%M%SZ")
    host = f"{env['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com"; scope = f"{day}/auto/s3/aws4_request"
    path = "/" + urllib.parse.quote(f"{env['R2_BUCKET']}/{key}", safe="/-_.~")
    q = {"X-Amz-Algorithm": "AWS4-HMAC-SHA256", "X-Amz-Credential": f"{env['R2_ACCESS_KEY_ID']}/{scope}", "X-Amz-Date": stamp,
         "X-Amz-Expires": str(seconds), "X-Amz-SignedHeaders": "host"}
    query = "&".join(f"{k}={urllib.parse.quote(v, safe='-_.~')}" for k, v in sorted(q.items()))
    canonical = "\n".join([method, path, query, f"host:{host}\n", "host", "UNSIGNED-PAYLOAD"])
    text = "\n".join(["AWS4-HMAC-SHA256", stamp, scope, hashlib.sha256(canonical.encode()).hexdigest()])
    k = ("AWS4" + env["R2_SECRET_ACCESS_KEY"]).encode()
    for part in (day, "auto", "s3", "aws4_request"): k = hmac.new(k, part.encode(), hashlib.sha256).digest()
    return f"https://{host}{path}?{query}&X-Amz-Signature={hmac.new(k, text.encode(), hashlib.sha256).hexdigest()}"


def upload(req, data, send, sleep=time.sleep):
    """{'media_id', 'link'}. Everything before the final publish call raises NotSent (safe to try again)."""
    from publish import NotSent, need, save_secret
    token = need("INSTAGRAM_TOKEN")[0]
    names = ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET"); env = dict(zip(names, need(*names)))

    def call(method, path, **params):
        params["access_token"] = token; body = urllib.parse.urlencode(params)
        s, _, b = (send("GET", f"{API}/{path}?{body}") if method == "GET" else
                   send("POST", f"{API}/{path}", {"Content-Type": "application/x-www-form-urlencoded"}, body.encode()))
        try: d = json.loads(b) if b else {}
        except ValueError: d = {}
        return s, d
    # Meta's own message says what is wrong in words; it never holds the token.
    why = lambda s, d: f"{s}, {str((d.get('error') or {}).get('message') or 'no reason given')[:160]}"

    s, me = call("GET", f"{VERSION}/me", fields="user_id,username")
    if s != 200 or not me.get("user_id"): raise NotSent(f"Instagram refused the saved sign-in ({why(s, me)}); reconnect Instagram")
    want = os.environ.get("GOLDCANDLE_IG_ACCOUNT") or ACCOUNT
    if me.get("username") != want: raise NotSent(f"the saved Instagram sign-in is for another account, not {want}")
    s, d = call("GET", "refresh_access_token", grant_type="ig_refresh_token")   # refused in a sign-in's first day; that is fine
    if s == 200 and d.get("access_token"):
        save_secret("INSTAGRAM_TOKEN", d["access_token"], token, "Instagram"); token = d["access_token"]

    key = f"social-temp/{hashlib.sha256(data).hexdigest()[:32]}.mp4"
    try:
        s, _, _ = send("PUT", r2_link("PUT", key, env), {"Content-Type": "video/mp4"}, data)
        if s not in (200, 201): raise NotSent(f"could not store the video for Instagram to fetch ({s})")
        s, box = call("POST", f"{VERSION}/{me['user_id']}/media", video_url=r2_link("GET", key, env), **req["body"])
        if s != 200 or not box.get("id"): raise NotSent(f"Instagram did not take the video ({why(s, box)})")
        for _ in range(POLLS):
            s, st = call("GET", f"{VERSION}/{box['id']}", fields="status_code,status"); code = st.get("status_code")
            if code == "FINISHED": break
            if code in ("ERROR", "EXPIRED"): raise NotSent(f"Instagram could not prepare the video ({str(st.get('status') or code)[:160]})")
            sleep(POLL_SECONDS)
        else: raise NotSent("Instagram was still preparing the video after 10 minutes")
        s, out = call("POST", f"{VERSION}/{me['user_id']}/media_publish", creation_id=box["id"])
        if 400 <= s < 500: raise NotSent(f"Instagram did not publish the video ({why(s, out)})")
        if s != 200 or not out.get("id"): raise RuntimeError(f"Instagram's answer to publishing was unclear ({s})")
    finally:
        try: send("DELETE", r2_link("DELETE", key, env))
        except Exception as e: print(f"::warning::Could not delete the temporary video copy: {type(e).__name__}")
    link = ""
    try: link = call("GET", f"{VERSION}/{out['id']}", fields="permalink")[1].get("permalink", "")
    except Exception: pass   # the Reel is up; only its address is missing
    return {"media_id": out["id"], "link": link}
