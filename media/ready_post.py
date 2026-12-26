"""Kevin's "ready to post" notice for one rendered GoldCandle episode (free, no extra keys).

With the repository variable GOLDCANDLE_YT_MODE=tap, the publish jobs send only the TikTok inbox draft
and then open a GitHub issue assigned to Kevin. GitHub notifies him (phone app, e-mail, github.com
dashboard). Closing the issue is his one tap: .github/workflows/goldcandle-tap-to-post.yml then uploads
that exact video (sha256 checked) to YouTube. "Close as not planned" posts nothing.

Usage: python media/ready_post.py <episode dir>   (env: ARTIFACT, OWNER, RUN_URL, WATCH_URL optional)
Prints JSON {"title": ..., "body": ...}.
"""
import datetime as dt, json, os, pathlib, re, sys
from zoneinfo import ZoneInfo

ARTIFACT_RE = re.compile(r"^goldcandle-(113|3d|live)-(daily|weekly|raid|alert|news|gap)-\d{4}-\d{2}-\d{2}(-w\d{1,9})?$")  # -w<id>: a Wowhead story Short
MARKER_RE = re.compile(r"<!-- goldcandle-tap artifact=(goldcandle-(?:113|3d|live)-(?:daily|weekly|raid|alert|news|gap)-\d{4}-\d{2}-\d{2}(?:-w\d{1,9})?) "
                       r"sha256=([0-9a-f]{64}) -->")
KIND_NAME = {"daily": "daily market update", "weekly": "weekly recap", "raid": "raid prep show", "alert": "breaking news alert",
             "news": "Blizzard news update (patch notes, hotfixes, blue posts)", "gap": "faction gap show"}

def post_by(md, kind):
    """When the episode's data was meant to go out by (publish.deadline); late episodes still post."""
    from publish import deadline
    return deadline(md, kind).astimezone(ZoneInfo("America/Toronto"))

def notice(folder, artifact, owner, run_url="", watch_url=""):
    if not ARTIFACT_RE.match(artifact): raise ValueError("bad artifact name")
    folder = pathlib.Path(folder)
    md = json.loads((folder / "publication.json").read_text())
    sha = md["sha256"].lower()
    if not re.fullmatch(r"[0-9a-f]{64}", sha): raise ValueError("bad sha256")
    kind, day = artifact.split("-")[2], re.search(r"\d{4}-\d{2}-\d{2}", artifact).group(0)
    player = bool(md.get("player_news"))
    result_file = folder / "publish-result.json"
    result = json.loads(result_file.read_text()) if result_file.exists() else {}
    tt_done = result.get("posted", {}).get("tiktok", {})
    tt_failed = result.get("failed", {}).get("tiktok")
    if tt_done.get("inbox"):
        tiktok = "**TikTok:** the draft is in the GoldCandle TikTok inbox. Open TikTok, tap the notification, paste the caption below and tap Post."
    elif tt_done:
        tiktok = "**TikTok:** posted (private until TikTok audits the app)."
    elif tt_failed:
        tiktok = f"**TikTok:** the draft didn't go through ({tt_failed})."
    else:
        tiktok = "**TikTok:** not sent (no TikTok sign-in saved yet)."
    if player: tiktok = "**Everywhere else:** not sent. The first three Player News videos wait for your OK and go to YouTube only."
    lines = [f"@{owner} the GoldCandle {'Player News video' if player else KIND_NAME[kind]} for {day} is ready to post.", "",
             "**YouTube:** close this issue to post it publicly. Choose \"Close as not planned\" to skip it.",
             tiktok, "",
             f"**Title:** {md['youtube']['title']}"]
    if watch_url: lines.append(f"**Watch first:** {watch_url}")
    if run_url: lines.append(f"**Render run:** {run_url}")
    caption = md.get("tiktok", {}).get("caption", "")
    if caption: lines += ["", "TikTok caption:", "", "```", caption, "```"]
    lines += ["", f"<!-- goldcandle-tap artifact={artifact} sha256={sha} -->"]
    return {"title": f"Ready to post: GoldCandle {'Player News' if player else kind} {day}", "body": "\n".join(lines)}

def parse(body):
    """(artifact, sha256) from an issue body written by notice(), or None."""
    m = MARKER_RE.search(body or "")
    return (m.group(1), m.group(2)) if m else None

if __name__ == "__main__":
    print(json.dumps(notice(sys.argv[1], os.environ["ARTIFACT"], os.environ.get("OWNER", "kevincaron28"),
                            os.environ.get("RUN_URL", ""), os.environ.get("WATCH_URL", ""))))
