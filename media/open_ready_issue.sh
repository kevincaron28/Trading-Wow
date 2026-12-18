#!/usr/bin/env bash
# Opens Kevin's "ready to post" issue for one episode (once). Needs GH_TOKEN with issues: write,
# ARTIFACT, OWNER, RUN_URL, and optionally WATCH_URL. Usage: media/open_ready_issue.sh <episode dir>
set -euo pipefail
dir="$1"
[[ -f "$dir/publication.json" ]] || { echo "No episode files; no notice."; exit 0; }
note=$(python media/ready_post.py "$dir")
title=$(jq -r .title <<<"$note")
# One notice per episode, even if the job is re-run.
if gh api "repos/$GITHUB_REPOSITORY/issues?labels=goldcandle-ready&state=all&per_page=50" --jq '.[].body' | grep -qF "artifact=$ARTIFACT "; then
  echo "A ready-to-post notice for $ARTIFACT already exists."; exit 0
fi
gh api "repos/$GITHUB_REPOSITORY/labels" -f name=goldcandle-ready -f color=f2c94c \
  -f description="GoldCandle episode waiting for Kevin's tap" >/dev/null 2>&1 || true
url=$(jq -n --arg t "$title" --arg b "$(jq -r .body <<<"$note")" --arg o "$OWNER" \
  '{title:$t, body:$b, labels:["goldcandle-ready"], assignees:[$o]}' \
  | gh api "repos/$GITHUB_REPOSITORY/issues" --input - --jq .html_url)
echo "Ready-to-post notice: $url"
[[ -n "${GITHUB_STEP_SUMMARY:-}" ]] && printf '### Ready to post\nKevin was notified: %s (close it to post on YouTube)\n' "$url" >> "$GITHUB_STEP_SUMMARY"
exit 0
