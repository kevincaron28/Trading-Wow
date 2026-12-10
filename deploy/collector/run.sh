#!/usr/bin/env bash
# One collection on the Oracle VM, started by goblin-collector.timer (about :00 and :30 every hour).
#   - updates the collector code from GitHub (GOBLIN_APP_REF, default main), as the GitHub Actions job did;
#   - runs collector/publish.sh, which collects from Blizzard, rebuilds the indexes and the weekly recap, and
#     publishes the data branch (and Cloudflare R2 when configured).
# Secrets come from /etc/goblin-ledger/collector.env (EnvironmentFile in goblin-collector.service) and are never
# printed. A snapshot that is already stored is skipped, so of the two runs an hour only the one
# after Blizzard's refresh (about :23 or :53, it has moved) does the work.
set -euo pipefail

APP="${GOBLIN_APP_DIR:-/opt/goblin-ledger/app}"
DATA="${GOBLIN_DATA_DIR:-/opt/goblin-ledger/data}"
REF="${GOBLIN_APP_REF:-main}"

: "${BNET_CLIENT_ID:?BNET_CLIENT_ID missing in /etc/goblin-ledger/collector.env}"
: "${BNET_CLIENT_SECRET:?BNET_CLIENT_SECRET missing in /etc/goblin-ledger/collector.env}"
: "${GITHUB_TOKEN:?GITHUB_TOKEN missing in /etc/goblin-ledger/collector.env}"

# Git reads the token from the environment through a one-line credential helper: it is never written to a file
# or a remote URL, and never shown in logs.
export GIT_CONFIG_COUNT=2
export GIT_CONFIG_KEY_0=credential.helper GIT_CONFIG_VALUE_0=""
export GIT_CONFIG_KEY_1=credential.helper
export GIT_CONFIG_VALUE_1='!f() { echo username=x-access-token; echo "password=${GITHUB_TOKEN}"; }; f'
export GIT_TERMINAL_PROMPT=0

# Latest collector code.
git -C "$APP" fetch -q origin "$REF"
git -C "$APP" reset -q --hard FETCH_HEAD
echo "collector code $(git -C "$APP" rev-parse --short HEAD) ($REF)"

config_data() {
  git -C "$DATA" config user.name "goldline-collector"
  git -C "$DATA" config user.email "goldline-collector@users.noreply.github.com"
  # The data checkout is about 600 MB: keep git's packing small for this 1 GB VM (GitHub runners had 7 GB).
  git -C "$DATA" config pack.threads 1
  git -C "$DATA" config pack.windowMemory 64m
  git -C "$DATA" config pack.deltaCacheSize 32m
  git -C "$DATA" config core.bigFileThreshold 16m
  # The data branch is one commit, amended and force-pushed every run. Git's defaults keep every amended commit for 30
  # days (reflog) and every dropped object two more weeks (cruft packs): on 8 Dec 2026 the checkout's .git held about
  # 34 GB of old snapshots (240 MB is live), the disk was 95% full, and `git gc --auto` repacked it inside the collector's
  # memory limit at the end of runs. The slow disk and swap pushed the prices step to 26 minutes, so the indexes and
  # recaps ran out of time two runs in a row. No reflog, no automatic gc: compact_data (below) drops the old snapshots.
  git -C "$DATA" config core.logAllRefUpdates false
  git -C "$DATA" config gc.auto 0
  git -C "$DATA" config maintenance.auto false
}
config_data

# Drop every object the published commit no longer uses: reflog gone, one pack of the live objects (no delta search:
# --window=0 reuses the deltas it has), then unreachable loose objects. Once a UTC day, or at once while .git is over
# DATA_GIT_MAX_MB (default 3072); a run that times out or fails tries again next run. Never a reason to fail the run.
compact_data() {
  local marker="$DATA/state/git-compacted" today size_mb budget
  today=$(date -u +%F)
  size_mb=$( (du -sm "$DATA/.git" 2>/dev/null || true) | cut -f1)
  if [ "$(cat "$marker" 2>/dev/null || true)" = "$today" ] && [ "${size_mb:-0}" -le "${DATA_GIT_MAX_MB:-3072}" ]; then return 0; fi
  budget=$((SERVICE_LIMIT_S - 60 - SECONDS))
  [ "$budget" -gt "${COMPACT_MAX_S:-600}" ] && budget="${COMPACT_MAX_S:-600}"
  if [ "$budget" -lt 120 ]; then echo "data git: compaction skipped, ${budget} s left (.git ${size_mb} MB)"; return 0; fi
  # Far too big to repack on this VM (a 34 GB .git did not finish in 10 minutes on 9 Dec 2026): swap in a fresh
  # one-commit clone of the published data branch (about 240 MB) instead. Only when the checkout's commit is the one
  # GitHub has, so nothing unpublished is lost; the working tree and state/ are not touched.
  if [ "${size_mb:-0}" -gt "${DATA_GIT_MAX_MB:-3072}" ]; then
    rebuild_data_git "$budget" "$size_mb" && mkdir -p "$DATA/state" && echo "$today" > "$marker"
    return 0
  fi
  if timeout "$budget" nice -n 19 bash -c '
      set -e
      git -C "$1" reflog expire --expire=now --all
      git -C "$1" repack -a -d -q --window=0
      git -C "$1" prune --expire=now
    ' _ "$DATA"; then
    mkdir -p "$DATA/state" && echo "$today" > "$marker"
    echo "data git: compacted, .git ${size_mb} MB -> $(du -sm "$DATA/.git" | cut -f1) MB"
  else
    echo "data git: compaction failed or timed out after ${budget} s (.git ${size_mb} MB, tried again next run)"
  fi
}

# The US first, always: other regions only use the time that is left, and never fail the run.
US_STATUS=0
bash "$APP/collector/publish.sh" "$DATA" || US_STATUS=$?

SERVICE_LIMIT_S="${SERVICE_LIMIT_S:-2400}"
rebuild_data_git() {
  # Inside state/ (never published, same disk): the user that runs the collector can always write there.
  local budget="$1" size_mb="$2" fresh="$DATA/state/git-fresh" old_git="$DATA/state/git-old" url local_head remote_head
  mkdir -p "$DATA/state"
  rm -rf "$fresh" "$old_git"
  url=$(git -C "$DATA" remote get-url origin)
  local_head=$(git -C "$DATA" rev-parse HEAD)
  if ! timeout "$budget" git clone -q --bare --depth 1 --single-branch --branch data "$url" "$fresh"; then
    rm -rf "$fresh"; echo "data git: fresh clone failed or timed out (.git ${size_mb} MB, tried again next run)"; return 1
  fi
  remote_head=$(git -C "$fresh" rev-parse HEAD)
  if [ "$remote_head" != "$local_head" ]; then
    rm -rf "$fresh"; echo "data git: rebuild skipped, the checkout's commit is not the published one"; return 1
  fi
  # (errexit is off in here: compact_data is called with `|| true`, so every step is checked by hand.)
  mv "$DATA/.git" "$old_git" || { rm -rf "$fresh"; echo "data git: rebuild failed (could not move .git)"; return 1; }
  if ! mv "$fresh" "$DATA/.git"; then mv "$old_git" "$DATA/.git"; rm -rf "$fresh"; echo "data git: rebuild failed (old .git kept)"; return 1; fi
  git -C "$DATA" config core.bare false
  config_data
  # Rebuild the index from the commit (the files on disk are the commit's: nothing is checked out again).
  if ! git -C "$DATA" reset -q || [ "$(git -C "$DATA" rev-parse HEAD)" != "$local_head" ]; then
    rm -rf "$DATA/.git"; mv "$old_git" "$DATA/.git"; echo "data git: rebuild failed (old .git kept)"; return 1
  fi
  rm -rf "$old_git"
  echo "data git: rebuilt from the published commit, .git ${size_mb} MB -> $(du -sm "$DATA/.git" | cut -f1) MB"
}

# Before the other regions: a full disk slows every run, theirs included.
compact_data || true

# Other WoW Forever regions (GOBLIN_REGIONS in collector.env, for example "eu" or "eu kr tw"; empty: US only), each
# into its own data directory and onto R2 only (collector/publish-region.sh). The service stops at 40 minutes; a region
# starts only with at least REGION_MIN_LEFT_S left and gets at most REGION_MAX_S. A region skipped here is collected
# by the next run (:00 and :30) (a snapshot is never lost while Blizzard serves it, about an hour).
for region in ${GOBLIN_REGIONS:-}; do
  left=$((SERVICE_LIMIT_S - 60 - SECONDS))
  if [ "$left" -lt "${REGION_MIN_LEFT_S:-300}" ]; then echo "$region: skipped, ${left} s left in this run"; continue; fi
  cap="${REGION_MAX_S:-600}"
  GOBLIN_US_DATA_DIR="$DATA" REGION_TIME_S="$(( left < cap ? left : cap ))" timeout "$(( left < cap ? left : cap ))" bash "$APP/collector/publish-region.sh" "$region" "/opt/goblin-ledger/data-$region" \
    || echo "$region: failed or timed out (US prices unaffected)"
done
exit "$US_STATUS"
