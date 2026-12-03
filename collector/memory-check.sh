#!/usr/bin/env bash
# Run the collector's steps (storing a snapshot, the filled-hours rescale, indexes, recaps) on a copy of the published data, one house at a time with the
# collector VM's heap limits, and check each process's peak memory (RSS) against the budget.
#   collector/memory-check.sh <data-branch-copy>        (.github/workflows/collector-memory.yml; also runs locally)
# Fails when a house fails or goes over budget. The copy is changed (its index/ and recap/ files are rebuilt).
set -euo pipefail
DATA_DIR="${1:?usage: collector/memory-check.sh <data-branch-copy>}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# The VM service throttles the whole collector above 450 MB and shares 1 GB with a database: the budgets keep each
# step well under it, with room for growth.
INDEXES_BUDGET_MB="${INDEXES_BUDGET_MB:-256}"
RECAPS_BUDGET_MB="${RECAPS_BUDGET_MB:-400}"
HOUSES=$(node -e 'console.log(JSON.parse(require("fs").readFileSync(process.argv[1], "utf8")).houses.map((h) => h.id).join(" "))' "$DATA_DIR/meta.json")
# Recaps rebuild only missing periods: remove the newest ones so every house builds its weekly and a daily.
for house in $HOUSES; do
  node -e '
    const fs = require("fs"), dir = process.argv[1];
    const list = fs.existsSync(dir + "/list.json") ? JSON.parse(fs.readFileSync(dir + "/list.json", "utf8")) : null;
    for (const kind of ["daily", "weekly", "monthly"]) { const k = list?.[kind]?.[0]?.[0]; if (k) fs.rmSync(`${dir}/${kind}-${k}.json`, { force: true }); }
  ' "$DATA_DIR/recap/$house"
done
# The preload path as Node reads it (Git Bash on Windows gives /c/... paths).
PRELOAD="$ROOT/collector/peak-rss.cjs"
command -v cygpath > /dev/null && PRELOAD=$(cygpath -m "$PRELOAD")
status=0
declare -A RESULTS=()
measure() { # step budget heapMB house script
  local step=$1 budget=$2 heap=$3 house=$4 script=$5
  local err start mb
  err=$(mktemp)
  start=$SECONDS
  if ! NODE_OPTIONS="--max-old-space-size=$heap --max-semi-space-size=2 --require $PRELOAD" node "$ROOT/collector/$script" "$DATA_DIR" --house "$house" ${6:-} > /dev/null 2> "$err"; then
    echo "::error::$step $house FAILED:"; grep -vE "^\s+at |^\s*[0-9]+: " "$err" | tail -5; status=1; return
  fi
  mb=$(sed -n 's/^PEAK_RSS_MB //p' "$err" | tail -1)
  echo "$step $house: peak ${mb} MB, $((SECONDS - start)) s (heap $heap MB, budget ${budget} MB)"
  # One line per step for the run's annotations (readable without the log).
  RESULTS[$step]="${RESULTS[$step]:-}$house ${mb} MB/$((SECONDS - start)) s, "
  if [ "${mb:-0}" -gt "$budget" ]; then echo "::error::$step $house peaked at ${mb} MB, over the ${budget} MB budget"; status=1; fi
}
COLLECT_BUDGET_MB="${COLLECT_BUDGET_MB:-300}"
for house in $HOUSES; do
  measure collect "$COLLECT_BUDGET_MB" 256 "$house" collect.ts --memory-test
done
# The one-time rescale of the filled hours (collector/rescale-filled.ts). The copy has no private record of the filled
# hours, so it is rebuilt from the rows' shape; each house is then queued, so the indexes step below prices its reviews
# again and the recaps step rebuilds every recap it deleted: the heaviest runs these steps will have.
RESCALE_BUDGET_MB="${RESCALE_BUDGET_MB:-300}"
node "$ROOT/collector/rescale-filled.ts" "$DATA_DIR" --record-from-shape
for house in $HOUSES; do
  measure rescale "$RESCALE_BUDGET_MB" 256 "$house" rescale-filled.ts
done
for house in $HOUSES; do
  measure indexes "$INDEXES_BUDGET_MB" "${INDEXES_HEAP_MB:-80}" "$house" indexes.ts
done
for house in $HOUSES; do
  measure recaps "$RECAPS_BUDGET_MB" "${RECAPS_HEAP_MB:-160}" "$house" recaps.ts --if-due --max-new 1
done
for step in collect rescale indexes recaps; do
  [ -n "${GITHUB_ACTIONS:-}" ] && echo "::notice title=$step peak memory per house::${RESULTS[$step]:-none}"
done
exit $status
