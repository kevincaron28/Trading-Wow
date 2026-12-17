#!/usr/bin/env bash
# The studio pipeline on a Linux runner. Stage 1: rebuild ChatGPT's MPFB Grix and render stills.
set -euo pipefail
S="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$WORK/grix" "$WORK/previews"
"$BLENDER" -b --python "$S/create_grix_mpfb.py" -- --out "$WORK/grix" 2>&1 | grep -v "^Fra:" | tail -60
"$BLENDER" -b "$WORK/grix/grix-mpfb-face-base.blend" --python "$S/portrait_mpfb.py" -- --out "$WORK/portrait" --cpu --size 540 2>&1 | tail -20
cp "$WORK/portrait/"*.png "$WORK/previews/" || true
