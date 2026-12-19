#!/usr/bin/env bash
# Renders one part of a live show. If frames are missing afterwards (Blender crashed), it renders just those again, up to
# 3 tries in all, and fails only if some are still missing.
# Usage: bash studio3d/ci/render_part.sh <out folder> --ranges FILE --share all|github|pc --slice N --shard N --shards N
set -euo pipefail
out=$1; shift
want=$(python studio3d/render_split.py count "$@")
for try in 1 2 3; do
  "$BLENDER" -b "$WORK/a/performed.blend" --python studio3d/render_ranges.py -- "$@" --size "$SIZE" --samples "$RSAMPLES" --out "$out" 2>&1 | grep -E "RANGES|Error|rror" | tail -200 || true
  got=$(python studio3d/render_split.py done "$out"); echo "$got of $want frames (try $try)"
  [[ "$got" == "$want" ]] && exit 0
done
exit 1
