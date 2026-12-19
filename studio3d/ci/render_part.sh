#!/usr/bin/env bash
# Renders one part of a live show and fails unless every frame of it is there.
# Usage: bash studio3d/ci/render_part.sh <out folder> --ranges FILE --share all|github|pc --slice N --shard N --shards N
set -euo pipefail
out=$1; shift
"$BLENDER" -b "$WORK/a/performed.blend" --python studio3d/render_ranges.py -- "$@" --size "$SIZE" --samples "$RSAMPLES" --out "$out" 2>&1 | grep -E "RANGES|Error|rror" | tail -200 || true
got=$(find "$out" -name 'frame-*.png' | wc -l); want=$(python studio3d/render_split.py count "$@")
echo "$got of $want frames"; [[ "$got" == "$want" ]]
