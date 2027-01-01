#!/usr/bin/env bash
# Collect one snapshot of another WoW Forever region (eu, kr or tw) and publish it to Cloudflare R2 under its folder
# (eu/meta.json, eu/latest/113.json, eu/h64/...). The US stays collector/publish.sh's: this never touches its files.
#   collector/publish-region.sh <region> <data-dir>
#
# Each region has its own data directory (no git: R2 is its only copy, so the GitHub data branch does not grow) and
# its own private state/. Prices, their history and recaps (since 9 Dec 2026): indexes are US only for now.
# Started by deploy/collector/run.sh after the US run, for each region in GOBLIN_REGIONS, with what is left of the
# service's time. Never a reason to fail the US run.
set -euo pipefail
REGION="${1:?usage: collector/publish-region.sh <eu|kr|tw> <data-dir>}"
DATA_DIR="${2:?usage: collector/publish-region.sh <eu|kr|tw> <data-dir>}"
case "$REGION" in eu|kr|tw) ;; *) echo "region must be eu, kr or tw (the US is collector/publish.sh)"; exit 2;; esac
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ENV_FILE=()
[ -f "$ROOT/.env" ] && ENV_FILE=(--env-file="$ROOT/.env")
heap() { NODE_OPTIONS="--max-old-space-size=$1 --max-semi-space-size=2" "${@:2}"; }

mkdir -p "$DATA_DIR/state"
# The first run starts from the US item catalog (the same items are sold everywhere), so it does not ask Blizzard for
# 7,000 names; items only this region sells are added by the collector as usual.
if [ ! -f "$DATA_DIR/items.json" ] && [ -n "${GOBLIN_US_DATA_DIR:-}" ] && [ -f "$GOBLIN_US_DATA_DIR/items.json" ]; then
  cp "$GOBLIN_US_DATA_DIR/items.json" "$DATA_DIR/items.json"
fi
rm -rf "$DATA_DIR/state/pending"
rm -f "$DATA_DIR/state/last-collect.json"
# Europe's house (387,534 auctions on 8 Dec 2026, the US's largest 247,720) runs out of a 256 MB heap: once more with a
# larger one, as the US run does (collector/publish.sh).
if ! GOLDLINE_REGION="$REGION" heap "${COLLECT_HEAP_MB:-256}" node ${ENV_FILE[@]+"${ENV_FILE[@]}"} "$ROOT/collector/collect.ts" "$DATA_DIR"; then
  echo "$REGION: collect failed on the small heap; trying once more with a larger one"
  rm -rf "$DATA_DIR/state/pending"
  rm -f "$DATA_DIR/state/last-collect.json"
  GOLDLINE_REGION="$REGION" heap "${REGION_RETRY_HEAP_MB:-450}" node ${ENV_FILE[@]+"${ENV_FILE[@]}"} "$ROOT/collector/collect.ts" "$DATA_DIR"
fi

# Names, quality and icons of items Blizzard's API does not know, from the game tables the US run keeps
# (collector/game-apply.ts; this region keeps no tooltips). Never a reason to stop.
if [ -n "${GOBLIN_US_DATA_DIR:-}" ] && [ -f "$GOBLIN_US_DATA_DIR/state/game-items.json" ]; then
  heap 256 timeout 60 node "$ROOT/collector/game-apply.ts" "$DATA_DIR" --game "$GOBLIN_US_DATA_DIR/state/game-items.json" --catalog-only || echo "$REGION: game tables not applied"
fi

STORED=$(node -e 'try { console.log(require(process.argv[1]).stored ?? 0) } catch { console.log(0) }' "$DATA_DIR/state/last-collect.json")
promote_state() {
  local f
  for f in "$DATA_DIR"/state/pending/*.json; do [ -e "$f" ] && mv -f "$f" "$DATA_DIR/state/"; done
  rmdir "$DATA_DIR/state/pending" 2>/dev/null || true
}
if [ "$STORED" = "0" ]; then
  echo "$REGION: no new snapshot from Blizzard: nothing to publish"
  promote_state
  exit 0
fi
if [ -z "${R2_ACCOUNT_ID:-}" ] && ! grep -qs '^R2_ACCOUNT_ID=.' "$ROOT/.env"; then
  echo "$REGION: R2 is not configured, nothing published (another region's data lives only on R2)"
  exit 1
fi
# The item histories go up every REGION_HISTORY_EVERY_H hours (default 3): R2's free tier allows 1 million writes a
# month, and the US already uses about 590,000 (docs/R2_DATA.md). The latest prices go up every run.
heap 256 node --env-file-if-exists="$ROOT/.env" "$ROOT/collector/r2-publish.ts" "$DATA_DIR" --prefix "$REGION/" --history-every "${REGION_HISTORY_EVERY_H:-3}"
# Only once the prices are on R2: the next snapshot's sales are counted against this one.
promote_state
echo "$REGION: published $(date -u +%H:%M) UTC"

# Daily, weekly and monthly recaps and the rolling weekly (since 9 Dec 2026), as for the US but lighter: only with time
# left in this region's share of the run (REGION_TIME_S, from deploy/collector/run.sh), at most REGION_RECAPS_S for all
# its houses, one missing period per house a run, the rolling weekly every 12 hours instead of 6, the houses taking
# turns (state/recaps-start). No indexes outside the US yet: the recaps leave out their index section. What a run builds
# goes to R2 at once when there is time, otherwise with the next run's prices (r2-publish uploads recap/ and weekly/).
REGION_TIME_S="${REGION_TIME_S:-600}"
left() { echo $((REGION_TIME_S - 30 - SECONDS)); }
RECAPS_BUILT=""
STEP_START=$SECONDS
START_FILE="$DATA_DIR/state/recaps-start"
HOUSES=$(node -e 'console.log(JSON.parse(require("fs").readFileSync(process.argv[1], "utf8")).houses.map((h) => h.id).join(" "))' "$DATA_DIR/meta.json")
FIRST=$(cat "$START_FILE" 2>/dev/null || true)
ORDERED=$(node -e 'const [first, ...h] = process.argv.slice(1); const i = Math.max(0, h.indexOf(first)); console.log([...h.slice(i), ...h.slice(0, i)].join(" "))' "$FIRST" $HOUSES)
NEXT_START=""
RECAPS_LOG=$(mktemp)
for house in $ORDERED; do
  if [ $((SECONDS - STEP_START)) -gt "${REGION_RECAPS_S:-150}" ] || [ "$(left)" -lt 60 ]; then NEXT_START="${NEXT_START:-$house}"; continue; fi
  cap=$(left); [ "$cap" -gt 240 ] && cap=240
  if RECAPS_ROLLING_EVERY_H="${REGION_ROLLING_EVERY_H:-12}" heap "${REGION_RECAPS_HEAP_MB:-200}" timeout "$cap" node "$ROOT/collector/recaps.ts" "$DATA_DIR" --if-due --max-new 1 --house "$house" > "$RECAPS_LOG" 2>&1; then
    grep -q "nothing due" "$RECAPS_LOG" || { RECAPS_BUILT=1; grep -E "^recaps $house: (missing|no period|weekly)" "$RECAPS_LOG" | sed "s/^/$REGION: /" || true; }
  else
    NEXT_START="${NEXT_START:-$house}"
    echo "$REGION: recaps $house failed or timed out"
  fi
done
rm -f "$RECAPS_LOG"
if [ -n "$NEXT_START" ]; then echo "$NEXT_START" > "$START_FILE"; else rm -f "$START_FILE"; fi
if [ -n "$RECAPS_BUILT" ] && [ "$(left)" -gt 90 ]; then
  heap 256 timeout "$(left)" node --env-file-if-exists="$ROOT/.env" "$ROOT/collector/r2-publish.ts" "$DATA_DIR" --prefix "$REGION/" --history-every "${REGION_HISTORY_EVERY_H:-3}" >/dev/null \
    && echo "$REGION: recaps published" || echo "$REGION: recaps not published (with the next run's prices)"
fi
echo "$REGION: recaps $(RECAPS_ROLLING_EVERY_H="${REGION_ROLLING_EVERY_H:-12}" node "$ROOT/collector/recaps.ts" "$DATA_DIR" --pending 2>/dev/null || echo "backlog unknown")"
