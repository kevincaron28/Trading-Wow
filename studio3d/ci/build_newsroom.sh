#!/usr/bin/env bash
# Grix (ChatGPT's MPFB build + goblin stage) seated in ChatGPT's newsroom, showing the episode's
# verified headline on the video wall. Output: $WORK/newsroom/grix-newsroom.blend
set -euo pipefail
S="$(cd "$(dirname "$0")/.." && pwd)"; EP="${1:?episode.json}"
mkdir -p "$WORK/logs" "$WORK/grix"
"$BLENDER" -b --python "$S/create_grix_mpfb.py" -- --out "$WORK/grix" > "$WORK/logs/create.log" 2>&1 || { tail -80 "$WORK/logs/create.log"; exit 1; }
"$BLENDER" -b "$WORK/grix/grix-mpfb-face-base.blend" --python "$S/build_studio.py" -- --out "$WORK/set" --keep-host --no-render --cpu --episode "$EP" > "$WORK/logs/set.log" 2>&1 || { tail -60 "$WORK/logs/set.log"; exit 1; }
"$BLENDER" -b "$WORK/set/goldcandle-studio-alpha.blend" --python "$S/newsroom_grix.py" -- --out "$WORK/newsroom" > "$WORK/logs/newsroom.log" 2>&1 || { tail -60 "$WORK/logs/newsroom.log"; exit 1; }
grep -E "GOBLIN shape|NEWSROOM" "$WORK/logs/"*.log | cut -c1-300
