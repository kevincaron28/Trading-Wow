#!/usr/bin/env bash
# Hand and gesture review: build Grix at his desk, then check, still and film every gesture.
# PART=i/n renders one share. Private preview only; nothing here posts.
set -euo pipefail
S="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$WORK/grix" "$WORK/previews/motion"; L="$WORK/previews"
"$BLENDER" -b --python "$S/create_grix_mpfb.py" -- --out "$WORK/grix" > "$L/create.log" 2>&1 || { tail -80 "$L/create.log"; exit 1; }
"$BLENDER" -b "$WORK/grix/grix-mpfb-face-base.blend" --python "$S/build_studio.py" -- --out "$WORK/set" --keep-host --no-render --cpu > "$L/set.log" 2>&1 || { tail -60 "$L/set.log"; exit 1; }
"$BLENDER" -b "$WORK/set/goldcandle-studio-alpha.blend" --python "$S/newsroom_grix.py" -- --out "$WORK/newsroom" > "$L/newsroom.log" 2>&1 || { tail -60 "$L/newsroom.log"; exit 1; }
"$BLENDER" -b "$WORK/newsroom/grix-newsroom.blend" --python "$S/motion_stills.py" -- --out "$L/motion" --size 360 --samples 8 --part "${PART:-0/1}" --clip > "$L/motion.log" 2>&1 || { tail -60 "$L/motion.log"; exit 1; }
grep -E "^MOTION|Error|Traceback" "$L/motion.log" || true
