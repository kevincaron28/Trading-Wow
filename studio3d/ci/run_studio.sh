#!/usr/bin/env bash
# The studio pipeline on a Linux runner. Stage 1: rebuild ChatGPT's MPFB Grix (plus the goblin
# stage in grix_goblin.py) and render look-development stills. Full logs go to the previews too.
set -euo pipefail
S="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$WORK/grix" "$WORK/previews"
"$BLENDER" -b --python "$S/create_grix_mpfb.py" -- --out "$WORK/grix" > "$WORK/previews/create.log" 2>&1 || { tail -80 "$WORK/previews/create.log"; exit 1; }
grep -E "LOOK|GOBLIN|RIG|BONES|POSED|DRESS|SUIT ATLAS|suit:|VIS:|SAVED|Error|error" "$WORK/previews/create.log" | cut -c1-600 || true
[ "${QUICK:-0}" = 1 ] || "$BLENDER" -b "$WORK/grix/grix-mpfb-face-base.blend" --python "$S/preview_grix.py" -- --out "$WORK/previews" --size 540 > "$WORK/previews/preview.log" 2>&1 || { tail -60 "$WORK/previews/preview.log"; exit 1; }
grep -E "PREVIEW|Error" "$WORK/previews/preview.log" || true
# Stage 2: ChatGPT's newsroom set (build_studio.py) around the MPFB Grix, plus newsroom_grix.py.
"$BLENDER" -b "$WORK/grix/grix-mpfb-face-base.blend" --python "$S/build_studio.py" -- --out "$WORK/set" --keep-host --no-render --cpu > "$WORK/previews/set.log" 2>&1 || { tail -60 "$WORK/previews/set.log"; exit 1; }
"$BLENDER" -b "$WORK/set/goldcandle-studio-alpha.blend" --python "$S/newsroom_grix.py" -- --out "$WORK/newsroom" --stills $( [ "${QUICK:-0}" = 1 ] && echo "--size 540 --samples 8" || echo "--size 1080 --samples 20" ) > "$WORK/previews/newsroom.log" 2>&1 || { tail -60 "$WORK/previews/newsroom.log"; exit 1; }
grep -E "NEWSROOM|Error" "$WORK/previews/newsroom.log" || true
cp "$WORK/newsroom/"*.png "$WORK/previews/" || true
# Stage 3 (v11, Dec 18): look sheet for matching ChatGPT's character sheet: front, side, 3/4, five expressions.
"$BLENDER" -b "$WORK/newsroom/grix-newsroom.blend" --python "$S/look_sheet.py" -- --out "$WORK/previews" --size $( [ "${QUICK:-0}" = 1 ] && echo 540 || echo 720 ) --samples $( [ "${QUICK:-0}" = 1 ] && echo 10 || echo 20 ) > "$WORK/previews/look.log" 2>&1 || { tail -60 "$WORK/previews/look.log"; true; }
grep -E "LOOK|Error" "$WORK/previews/look.log" || true
# Stage 3 (motion + set session): hand gestures, breathing and sway at gesture peaks on a fixed test layout.
"$BLENDER" -b "$WORK/newsroom/grix-newsroom.blend" --python "$S/motion_stills.py" -- --out "$WORK/previews/motion" --size 540 --samples 12 > "$WORK/previews/motion.log" 2>&1 || { tail -40 "$WORK/previews/motion.log"; echo "motion stills failed (look-dev continues)"; }
grep -E "MOTION|Error" "$WORK/previews/motion.log" || true
