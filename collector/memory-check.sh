#!/usr/bin/env bash
# Run the collector's extras (indexes, then recaps) on a copy of the published data, one house at a time with the
# collector VM's heap limits, and check each process's peak memory (RSS) against the budget.
#   collector/memory-check.sh <data-branch-copy>        (Linux: GNU time; .github/workflows/collector-memory.yml)
# Fails when a house fails or goes over budget. The copy is changed (its index/ and recap/ files are rebuilt).
set -euo pipefail
DATA_DIR="${1:?usage: collector/memory-check.sh <data-branch-copy>}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# The VM service throttles the whole collector above 450 MB and shares 1 GB with a database: the budgets keep each
# step well under it, with room for growth.
INDEXES_BUDGET_MB="${INDEXES_BUDGET_MB:-256}"
RECAPS_BUDGET_MB="${RECAPS_BUDGET_MB:-400}"
HOUSES=$(node -e 'console.log(require(process.argv[1]).houses.map((h) => h.id).join(" "))' "$DATA_DIR/meta.json")
# Recaps rebuild only missing periods: remove the newest ones so every house builds its weekly and a daily.
for house in $HOUSES; do
  node -e '
    const fs = require("fs"), dir = process.argv[1];
    const list = fs.existsSync(dir + "/list.json") ? JSON.parse(fs.readFileSync(dir + "/list.json", "utf8")) : null;
    for (const kind of ["daily", "weekly", "monthly"]) { const k = list?.[kind]?.[0]?.[0]; if (k) fs.rmSync(`${dir}/${kind}-${k}.json`, { force: true }); }
  ' "$DATA_DIR/recap/$house"
done
status=0
measure() { # step budget house command...
  local step=$1 budget=$2 house=$3; shift 3
  local out
  out=$(mktemp)
  if ! /usr/bin/time -f "%M %e" -o "$out" "$@" > /dev/null; then echo "$step $house: FAILED"; status=1; return; fi
  read -r kb secs < "$out"
  local mb=$((kb / 1024))
  echo "$step $house: peak ${mb} MB, ${secs} s (budget ${budget} MB)"
  if [ "$mb" -gt "$budget" ]; then echo "::error::$step $house peaked at ${mb} MB, over the ${budget} MB budget"; status=1; fi
}
for house in $HOUSES; do
  measure indexes "$INDEXES_BUDGET_MB" "$house" env NODE_OPTIONS=--max-old-space-size=160 node "$ROOT/collector/indexes.ts" "$DATA_DIR" --house "$house"
done
for house in $HOUSES; do
  measure recaps "$RECAPS_BUDGET_MB" "$house" env NODE_OPTIONS=--max-old-space-size=256 node "$ROOT/collector/recaps.ts" "$DATA_DIR" --if-due --house "$house"
done
exit $status
