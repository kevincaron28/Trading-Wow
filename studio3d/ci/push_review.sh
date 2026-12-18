#!/usr/bin/env bash
# Copies review files (stills, the show MP4, script) into one folder of the studio3d-episodes branch, replacing that
# folder only. One commit with no history, so the branch never grows; other folders are kept. Nothing is posted.
# Usage: bash studio3d/ci/push_review.sh SRC_DIR DEST_FOLDER "message"   (needs GH_TOKEN with contents: write)
set -euo pipefail
src="$(cd "$1" && pwd)"; dest="$2"; msg="$3"
url="https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"
for attempt in 1 2 3 4 5; do
  rm -rf "$RUNNER_TEMP/review" && mkdir -p "$RUNNER_TEMP/review" && cd "$RUNNER_TEMP/review"
  git init -q && git checkout -q -b studio3d-episodes
  lease="studio3d-episodes:"
  if git fetch -q --depth 1 "$url" studio3d-episodes 2>/dev/null; then
    git read-tree FETCH_HEAD && git checkout-index -a -q; lease="studio3d-episodes:$(git rev-parse FETCH_HEAD)"
  fi
  git rm -r -q --cached --ignore-unmatch "$dest" >/dev/null; rm -rf "$dest"; mkdir -p "$dest"
  cp -r "$src"/. "$dest/"
  git add -A; tree=$(git write-tree)
  c=$(git -c user.name=goldcandle-studio -c user.email=studio@users.noreply.github.com commit-tree "$tree" -m "$msg")
  if git push -q --force-with-lease="$lease" "$url" "$c:refs/heads/studio3d-episodes"; then echo "review copy: studio3d-episodes/$dest"; exit 0; fi
  sleep $((attempt*15))
done
exit 1
