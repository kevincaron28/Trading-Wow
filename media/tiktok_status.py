"""Checks one TikTok upload and the connected TikTok account, posting nothing (Kevin, Dec 18: the raid prep draft
was not in his TikTok inbox).

Prints the upload's status from TikTok (for example SEND_TO_USER_INBOX, PUBLISH_COMPLETE or FAILED with its reason)
and the display name of the account the saved sign-in belongs to. Never prints a token or key.
Usage: python media/tiktok_status.py <publish_id>   (env TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET, TIKTOK_REFRESH_TOKEN)
"""
import json, os, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import publish

STATUS = "https://open.tiktokapis.com/v2/post/publish/status/fetch/"
USER = "https://open.tiktokapis.com/v2/user/info/?fields=open_id,display_name"


def check(publish_id, send=publish.http):
    key, secret, refresh = publish.need("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_REFRESH_TOKEN")
    s, _, b = send("POST", publish.TT_TOKEN, {"Content-Type": "application/x-www-form-urlencoded"},
                   publish.form({"client_key": key, "client_secret": secret, "refresh_token": refresh, "grant_type": "refresh_token"}))
    if s != 200: return {"error": f"TikTok sign-in refresh failed ({s})"}
    tok = json.loads(b)
    auth = {"Authorization": "Bearer " + tok["access_token"]}
    out = {"scopes": tok.get("scope", "")}
    s, _, b = send("GET", USER, auth, None)
    u = (json.loads(b) if b else {}).get("data", {}).get("user", {})
    out["account"] = u.get("display_name") or f"unknown (HTTP {s})"
    if publish_id:
        s, _, b = send("POST", STATUS, {**auth, "Content-Type": "application/json; charset=UTF-8"},
                       json.dumps({"publish_id": publish_id}).encode())
        d = json.loads(b) if b else {}
        data, err = d.get("data", {}), d.get("error", {})
        out.update({"status": data.get("status"), "fail_reason": data.get("fail_reason"),
                    "error": None if err.get("code") in (None, "ok") else f"{err.get('code')}: {err.get('message')}"})
    return out


if __name__ == "__main__":
    print(json.dumps(check(sys.argv[1] if len(sys.argv) > 1 else ""), indent=2))
