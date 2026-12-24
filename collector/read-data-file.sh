#!/usr/bin/env bash
# Print one file of the published `data` branch, for the Collector watchdog (.github/workflows/collector-watchdog.yml).
#
#   read-data-file.sh status.json
#
# Exit 0: the file, on stdout. Exit 44: GitHub answers and the file is not there. Exit 1: GitHub could not be read, which
# says nothing about the collector. On 24 Dec 2026 a single HTTP 503 from raw.githubusercontent.com was reported to the
# owner as a missing status.json while every collector run was fine, so: retry, then ask GitHub's API for the same file.
#
# Needs REPO (owner/name); GH_TOKEN for the API. RAW_BASE, API_BASE and RETRY_DELAY are for the tests.
set -u
name=${1:?file name}
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT

# At most about 40 s for each source. curl retries timeouts, refused connections and HTTP 408, 429, 500, 502, 503 and 504.
get() {
  curl -sS -o "$tmp" -w '%{http_code}' --max-time 10 --retry 3 --retry-delay "${RETRY_DELAY:-5}" --retry-max-time 30 --retry-connrefused "$@" || true
}

raw=$(get "${RAW_BASE:-https://raw.githubusercontent.com}/$REPO/data/$name?t=$(date +%s)")
if [ "$raw" = 200 ]; then cat "$tmp"; exit 0; fi

api=$(get -H "Accept: application/vnd.github.raw+json" ${GH_TOKEN:+-H "Authorization: Bearer $GH_TOKEN"} "${API_BASE:-https://api.github.com}/repos/$REPO/contents/$name?ref=data")
if [ "$api" = 200 ]; then cat "$tmp"; exit 0; fi

echo "$name: GitHub's file server answered HTTP $raw, its API HTTP $api" >&2
# Missing only when the API, which is never cached, says so.
[ "$api" = 404 ] && exit 44
exit 1
