"""Puts the episode's thumbnail.jpg on a video that just posted to YouTube. Since Dec 23 that picture is the show's own
title card (media/thumbnail.py), so YouTube shows the same per-show cover as TikTok and Instagram; before, it was the
same Grix portrait for every show.

YouTube takes a custom picture on a Short through the API (since Nov 3 2026), but only once the video has finished
processing, and our sign-in may upload and nothing else, so it can't ask. This waits a fixed time instead. The video is
already public by then: whatever goes wrong here is a note in the log, never a failed or repeated post.

Usage:  python media/set_thumbnail.py <episode folder> [--wait 10]
Reads publish-result.json (the video id publish.py got back) and thumbnail.jpg (media/thumbnail.py).
"""
import argparse, json, pathlib, sys, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import publish

URL = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set?uploadType=media&videoId="


def set_thumbnail(video_id, data, send=publish.http, sleep=time.sleep, tries=3):
    """None when YouTube took the picture, otherwise why not."""
    why = "not tried"
    for k in range(tries):
        if k: sleep(120)
        cid, secret, refresh = publish.need("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")
        s, _, b = send("POST", publish.YT_TOKEN, {"Content-Type": "application/x-www-form-urlencoded"},
                       publish.form({"client_id": cid, "client_secret": secret, "refresh_token": refresh, "grant_type": "refresh_token"}))
        if s != 200: why = f"YouTube sign-in failed ({s})"; continue
        s, _, b = send("POST", URL + video_id, {"Authorization": "Bearer " + json.loads(b)["access_token"], "Content-Type": "image/jpeg"}, data)
        if s == 200: return None
        try: reason = json.loads(b)["error"]["errors"][0]["reason"]
        except (ValueError, KeyError, IndexError, TypeError): reason = ""
        why = f"YouTube said no ({s} {reason})".strip()
        if s == 403: return why + "; custom thumbnails need a verified channel: https://www.youtube.com/verify"
        if s == 400: return why
    return why


def main():
    p = argparse.ArgumentParser(); p.add_argument("folder", type=pathlib.Path); p.add_argument("--wait", type=float, default=10); a = p.parse_args()
    result, pic = a.folder / "publish-result.json", a.folder / "thumbnail.jpg"
    vid = json.loads(result.read_text()).get("posted", {}).get("youtube", {}).get("video_id") if result.exists() else None
    if not vid or not pic.exists(): print("No new YouTube video or no picture; nothing to do."); return
    time.sleep(a.wait * 60)
    try: why = set_thumbnail(vid, pic.read_bytes())
    except Exception as e: why = type(e).__name__ if not isinstance(e, publish.Refused) else str(e)
    print(f"::warning::Thumbnail not set on https://youtu.be/{vid}: {why}" if why else f"Thumbnail set on https://youtu.be/{vid}")


if __name__ == "__main__":
    main()
