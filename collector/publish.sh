#!/usr/bin/env bash
# Collect one snapshot into the data branch checkout and publish it as a single force-pushed commit
# (the branch keeps no history of its own: the files hold the price history).
#   collector/publish.sh <data-branch-checkout>
#
# Order (since 2 Dec 2026): prices first, then the extras. On the collector VM (1 GB, shared with a database) the run
# outgrew its memory budget as the 14 days of hourly history filled up: each step crawled in swap until the service's
# 40-minute limit killed the run, and a killed run published nothing. Now:
# 1. collect, on a small heap (the auction list is freed before the history is loaded);
# 2. nothing new from Blizzard (it refreshes every few hours, not hourly): stop, nothing to publish;
# 3. publish the prices (GitHub, then R2): from here a slow extra can no longer cost the prices;
# 4. the extras, each with a time limit: indexes, then the recaps only when one is due; publish again.
set -euo pipefail
DATA_DIR="${1:?usage: collector/publish.sh <data-branch-checkout>}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ENV_FILE=()
[ -f "$ROOT/.env" ] && ENV_FILE=(--env-file="$ROOT/.env")
# Heap limits (MB), measured on 2 Dec 2026 data: collect peaks at about 430 MB of memory with 256, indexes about 410
# with 256, recaps need about 400 (only when due). The VM service throttles above 450 MB and stops at 650 MB.
# A small young generation too: V8 otherwise lets each process grow well past its live data before collecting.
heap() { NODE_OPTIONS="--max-old-space-size=$1 --max-semi-space-size=2" "${@:2}"; }

# The whole run must end before the service's 40-minute limit (TimeoutStartSec): a killed run publishes nothing more.
# The extras start no new house after RUN_DEADLINE_S, leaving the rest for publishing them (git and R2: about 7 minutes
# on the VM on 3 Dec 2026).
RUN_DEADLINE_S="${RUN_DEADLINE_S:-1800}"
left() { echo $((RUN_DEADLINE_S - SECONDS)); }
# Every run, a killed one included, ends by starting the Collector watchdog (collector/notify-watchdog.ts).
notify_watchdog() { [ "${DISCORD_RECAP_DISPATCH:-}" = "1" ] && timeout 20 node "$ROOT/collector/notify-watchdog.ts" || true; }
trap notify_watchdog EXIT
trap 'echo "collector run stopped (SIGTERM)"; exit 143' TERM

# Start from the newest published data, so two collectors (this PC and GitHub Actions) never undo each other.
if git -C "$DATA_DIR" fetch -q origin data 2>/dev/null; then
  git -C "$DATA_DIR" reset -q --hard FETCH_HEAD
fi
# What a run changes in the private state/ for the next runs (the auction state that sales are counted against, done
# markers) waits in state/pending/ until its prices are published, then moves to state/ (promote_state, below). This
# run starts again from the published data, so whatever an earlier run left pending was never published: dropped.
rm -rf "$DATA_DIR/state/pending"

# Once a day, before this run changes anything: a dated copy of the published data and the private state/, outside the
# checkout (collector/backup.sh, 7 kept; audit W6). Never a reason to stop the prices. Off the VM (GitHub Actions, a PC)
# only when GOBLIN_BACKUP_DIR is set.
BACKUP_DIR="${GOBLIN_BACKUP_DIR:-}"
if [ -z "$BACKUP_DIR" ] && [ "${GITHUB_ACTIONS:-}" != "true" ] && [ "$(cd "$DATA_DIR" && pwd)" = "/opt/goblin-ledger/data" ]; then
  BACKUP_DIR=/opt/goblin-ledger/backups
fi
if [ -n "$BACKUP_DIR" ]; then
  timeout "${BACKUP_TIMEOUT_S:-240}" bash "$ROOT/collector/backup.sh" "$DATA_DIR" "$BACKUP_DIR" || echo "daily backup failed or timed out (next try tomorrow)"
fi

promote_state() {
  local f
  for f in "$DATA_DIR"/state/pending/*.json; do [ -e "$f" ] && mv -f "$f" "$DATA_DIR/state/"; done
  rmdir "$DATA_DIR/state/pending" 2>/dev/null || true
}

# New data comes only from the Blizzard API: nothing here fetches TradeSkillMaster, AHledger or any other service.
# The history before 18 Nov 2026 (early/, early-h/) is a finished, static part of GoldCandle's own series.
rm -f "$DATA_DIR/state/last-collect.json"
if ! heap "${COLLECT_HEAP_MB:-256}" node ${ENV_FILE[@]+"${ENV_FILE[@]}"} "$ROOT/collector/collect.ts" "$DATA_DIR"; then
  echo "collect failed on the small heap; trying once more with a larger one"
  heap 450 node ${ENV_FILE[@]+"${ENV_FILE[@]}"} "$ROOT/collector/collect.ts" "$DATA_DIR"
fi

# WoW Forever's own item tables (wago.tools, hotfixes applied; refreshed once a day by collector/game-items.ts) fill and
# correct the names, icons and tooltips that Blizzard's API lacks or lags (collector/game-apply.ts, 17 Dec 2026).
# Never a reason to stop the prices: both steps keep the previous files on any failure.
heap 450 timeout "${GAME_ITEMS_TIMEOUT_S:-300}" node "$ROOT/collector/game-items.ts" "$DATA_DIR" || echo "game tables not refreshed (previous ones kept)"
heap 256 timeout 120 node "$ROOT/collector/game-apply.ts" "$DATA_DIR" || echo "game tables not applied"

# Where earlier prices came from stays private (collector/private-provenance.ts; does nothing once done).
PROVENANCE=""
case "$(heap 256 node "$ROOT/collector/private-provenance.ts" "$DATA_DIR" || echo "provenance step failed")" in
  *"provenance: moved"*) PROVENANCE=1; echo "provenance moved to state/ (private)";;
esac

# Filled hours (fill/, collector/backfill-gaps.ts): added once to the history, only where we have no snapshot.
GAPS=""
if [ -f "$DATA_DIR/fill/meta.json" ]; then
  if GAP_LOG=$(heap 256 node "$ROOT/collector/merge-gaps.ts" "$DATA_DIR"); then
    echo "$GAP_LOG"
    case "$GAP_LOG" in *"fill: merged"*|*"fill: nothing"*) GAPS=1;; esac
  else
    echo "merging recovered hours failed (tried again next run)"
  fi
fi

# Filled hours' market prices rescaled to our own ratio (collector/rescale-filled.ts, audit W1; once): the candles,
# latest prices, recaps and index reviews that used them are rebuilt in this run.
RESCALED=""
if RESCALE_LOG=$(heap 256 node "$ROOT/collector/rescale-filled.ts" "$DATA_DIR"); then
  [ -n "$RESCALE_LOG" ] && echo "$RESCALE_LOG"
  case "$RESCALE_LOG" in *"rescale: changed"*) RESCALED=1;; esac
else
  echo "rescaling the filled hours failed (tried again next run)"
fi

BACKFILL_REQUEST="$DATA_DIR/state/run-index-backfill"
STORED=$(node -e 'try { console.log(require(process.argv[1]).stored ?? 0) } catch { console.log(0) }' "$DATA_DIR/state/last-collect.json")
if [ "$STORED" = "0" ] && [ -z "$GAPS" ] && [ -z "$PROVENANCE" ] && [ -z "$RESCALED" ] && [ ! -f "$BACKFILL_REQUEST" ]; then
  echo "no new snapshot from Blizzard: nothing to publish"
  # The heartbeat (status.json `run`, collector/extras-status.ts): published alone, so the outside uptime check sees a
  # live collector on nights Blizzard does not refresh, and a dead one within hours. The other files are left as
  # published (the next run resets the checkout). Never a reason to fail the run.
  if node "$ROOT/collector/extras-status.ts" "$DATA_DIR" heartbeat; then
    (
      cd "$DATA_DIR"
      git add status.json &&
        git commit -q --amend -m "GoldCandle data $(date -u +%Y-%m-%dT%H:%MZ)" -- status.json &&
        git push -q -f origin HEAD:data
    ) && echo "heartbeat published" || echo "heartbeat not published"
  else
    echo "heartbeat not written"
  fi
  promote_state
  exit 0
fi

publish() {
  (
    cd "$DATA_DIR"
    cat > README.md <<'EOF'
# GoldCandle price data

Published by the GoldCandle collector from Blizzard's WoW Forever auction house API, at each Blizzard refresh.
This branch is replaced on every update. File formats: docs/DATA.md on the main branch.
EOF
    printf "state/\n" > .gitignore
    git add -A
    if git rev-parse -q --verify HEAD >/dev/null; then
      git commit -q --amend -m "GoldCandle data $(date -u +%Y-%m-%dT%H:%MZ)"
    else
      git commit -q -m "GoldCandle data $(date -u +%Y-%m-%dT%H:%MZ)"
    fi
    # Every run rewrites all 3,072 history files (h2/, about 700 MB of JSON once 14 days are kept), and the push packs
    # them again. With git's defaults (zlib level 6, a delta window of 10) that took 49 s of CPU on a desktop, several
    # minutes on the collector VM: the price step reached 20 of the run's 30 minutes on 16 Dec 2026. Level 1 and a
    # window of 3 take 21 s for about 85 MB sent instead of 66 MB (measured on 16 Dec 2026 data, git 2.43 as on the VM).
    git -c pack.compression="${PUSH_PACK_COMPRESSION:-1}" -c pack.window="${PUSH_PACK_WINDOW:-3}" push -q -f origin HEAD:data
  )
  echo "published $1 $(date -u +%H:%M) UTC"
  # Cloudflare R2 copy (what the app reads first, docs/R2_DATA.md): only when R2 is configured, and never a reason
  # to fail the run (the GitHub copy is published either way).
  if [ -n "${R2_ACCOUNT_ID:-}" ] || grep -qs '^R2_ACCOUNT_ID=.' "$ROOT/.env"; then
    heap 256 node --env-file-if-exists="$ROOT/.env" "$ROOT/collector/r2-publish.ts" "$DATA_DIR" || echo "R2 publish failed (GitHub copy published)"
  fi
}

# 3. The prices, with status.json's new price time (collector/extras-status.ts). Once they are published (a failed push
# ends the run here), the pending state moves to state/.
node "$ROOT/collector/extras-status.ts" "$DATA_DIR" prices || echo "status.json not updated"
if [ "$STORED" != "0" ] || [ -n "$GAPS" ] || [ -n "$PROVENANCE" ] || [ -n "$RESCALED" ]; then publish prices; fi
promote_state
echo "prices done at $((SECONDS / 60)) min"
# The VM's health in status.json (collector/extras-status.ts vmProblem): how long the prices took and the .git size.
export GOBLIN_PRICES_S=$SECONDS
GOBLIN_GIT_MB=$( (du -sm "$DATA_DIR/.git" 2>/dev/null || true) | cut -f1); export GOBLIN_GIT_MB

# 4. The extras: they must never stop the prices, and must leave the run time to publish them before the service's
# 40-minute limit. One-time index backfill first (docs/COLLECTOR_VM.md, "Publish an index backfill"), only when asked
# for with a marker file; state/ is never published and survives the reset above.
BACKFILLED=""
if [ -f "$BACKFILL_REQUEST" ]; then
  if node "$ROOT/collector/backfill-indexes.ts" "$DATA_DIR"; then
    BACKFILLED=1
  else
    echo "index backfill failed (nothing replaced; tried again next run)"
  fi
fi
# Each house in its own process (since 3 Dec 2026): one process for all houses kept the previous houses' memory and ran
# out of heap from the second house on, so indexes and recaps silently stopped for 15 hours. Measured on 3 Dec data
# (collector/memory-check.sh): indexes fit a 48 MB heap and recaps a 128 MB heap per house; the limits below leave
# room for growth.
HOUSES=$(node -e 'console.log(JSON.parse(require("fs").readFileSync(process.argv[1], "utf8")).houses.map((h) => h.id).join(" "))' "$DATA_DIR/meta.json")
# Each step also has a budget for all houses, so the run always has time to publish before the service's 40-minute
# limit; a house left out counts as a failure (status.json).
INDEXES_OK=1
STEP_START=$SECONDS
for house in $HOUSES; do
  if [ $((SECONDS - STEP_START)) -gt "${INDEXES_BUDGET_S:-480}" ] || [ "$(left)" -lt 60 ]; then INDEXES_OK=""; echo "indexes $house skipped (time budget)"; continue; fi
  heap "${INDEXES_HEAP_MB:-80}" timeout "$(( $(left) < 180 ? $(left) : 180 ))" node "$ROOT/collector/indexes.ts" "$DATA_DIR" --house "$house" || { INDEXES_OK=""; echo "indexes $house failed or timed out (prices published)"; }
done
echo "indexes done at $((SECONDS / 60)) min"
# Recaps read the indexes; a house is rebuilt only when one of its recaps is due (about once every 6 hours), and builds
# at most one missing period a run (newest daily first): on the VM a recap takes minutes, and a catch-up of several
# periods per house overran the 40-minute limit on 3 Dec 2026. A run with a period missing builds only that period
# (the rolling weekly waits for the next run).
# The houses take turns: a run starts with the first house the previous run did not reach (state/recaps-start), so a
# slow house never holds back the same others every run. Each house may use up to RECAPS_HOUSE_S of the time left; its
# log gives each sub-step's wall and CPU time (collector/recaps.ts `timed`).
# Progress: at least one house that had recaps due built them (a run may leave the rest of the backlog to the next ones;
# status.json says "behind", and the watchdog alerts only after 2 runs without progress or a recap due for 48 hours).
RECAPS_PROGRESS=""
RECAPS_LOG=$(mktemp)
STEP_START=$SECONDS
RECAPS_START_FILE="$DATA_DIR/state/recaps-start"
FIRST=$(cat "$RECAPS_START_FILE" 2>/dev/null || true)
ORDERED=$(node -e 'const [first, ...h] = process.argv.slice(1); const i = Math.max(0, h.indexOf(first)); console.log([...h.slice(i), ...h.slice(0, i)].join(" "))' "$FIRST" $HOUSES)
NEXT_START=""
for house in $ORDERED; do
  if [ $((SECONDS - STEP_START)) -gt "${RECAPS_BUDGET_S:-900}" ] || [ "$(left)" -lt 60 ]; then NEXT_START="${NEXT_START:-$house}"; echo "recaps $house skipped (time budget)"; continue; fi
  CAP="${RECAPS_HOUSE_S:-600}"
  # A house queued by the filled-hours rescale rebuilds past --max-new for up to 120 s, and only with time to spare.
  if RECAPS_REBUILD_SECONDS="$(( $(left) > 900 ? 120 : 0 ))" heap "${RECAPS_HEAP_MB:-160}" timeout "$(( $(left) < CAP ? $(left) : CAP ))" node "$ROOT/collector/recaps.ts" "$DATA_DIR" --if-due --max-new 1 --house "$house" 2>&1 | tee "$RECAPS_LOG"; then
    # (pipefail: the node process's status, not tee's; its lines reach the journal as they come.)
    grep -q "nothing due" "$RECAPS_LOG" || RECAPS_PROGRESS=1
  else
    echo "recaps $house failed or timed out after $((SECONDS - STEP_START)) s into the step (prices published)"
  fi
done
mkdir -p "$DATA_DIR/state"
if [ -n "$NEXT_START" ]; then echo "$NEXT_START" > "$RECAPS_START_FILE"; else rm -f "$RECAPS_START_FILE"; fi
echo "recaps done at $((SECONDS / 60)) min"
# status.json (published, collector/extras-status.ts): the indexes' last success and failed runs; the recaps' progress
# and backlog (collector/recaps.ts --pending). The Collector watchdog reads it (extrasProblem).
rm -f "$RECAPS_LOG"
RECAPS_BACKLOG=$(node "$ROOT/collector/recaps.ts" "$DATA_DIR" --pending || echo "{}")
echo "recaps backlog: $RECAPS_BACKLOG"
node "$ROOT/collector/extras-status.ts" "$DATA_DIR" "${INDEXES_OK:-0}" "${RECAPS_PROGRESS:-0}" "$RECAPS_BACKLOG" || echo "status.json not written"
publish extras
echo "extras done at $((SECONDS / 60)) min"
if [ -n "$BACKFILLED" ]; then rm -f "$BACKFILL_REQUEST"; fi

# Daily, weekly and monthly recaps on Discord: after the R2 publish (the recap pages read R2), start the "Post recap"
# workflow on GitHub for each new recap (collector/discord-recap.ts dispatch; the workflow renders and posts). Only
# when DISCORD_RECAP_DISPATCH=1; never a reason to fail the run.
if [ "${DISCORD_RECAP_DISPATCH:-}" = "1" ]; then
  node "$ROOT/collector/discord-recap.ts" dispatch "$DATA_DIR" || echo "Discord recap not sent to GitHub (retried next run)"
fi
