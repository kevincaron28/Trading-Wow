#!/usr/bin/env bash
# One GoldCandle news-team anchor (news_team.py) through Grix's pipeline: build (create_anchor_mpfb.py),
# ChatGPT's newsroom set (build_studio.py --keep-host), the desk placement and materials (newsroom_grix.py),
# then the anchor's colours and preview stills (anchor_style.py). Output: $WORK/team/<id>/
# Usage: GC_ANCHOR=zip bash studio3d/ci/run_team.sh [episode.json]
set -euo pipefail
S="$(cd "$(dirname "$0")/.." && pwd)"; ID="${GC_ANCHOR:?GC_ANCHOR}"; EP="${1:-}"
OUT="$WORK/team/$ID"; mkdir -p "$OUT" "$WORK/$ID"
"$BLENDER" -b --python "$S/create_anchor_mpfb.py" -- --out "$WORK/$ID/model" > "$OUT/create.log" 2>&1 || { tail -80 "$OUT/create.log"; exit 1; }
grep -E "ANCHOR|Missing target|GOBLIN shape|suit:|PREMADE|VIS:|SAVED|rror" "$OUT/create.log" | cut -c1-400 || true
EPARG=(); [ -n "$EP" ] && [ -f "$EP" ] && EPARG=(--episode "$EP")
"$BLENDER" -b "$WORK/$ID/model/grix-mpfb-face-base.blend" --python "$S/build_studio.py" -- --out "$WORK/$ID/set" --keep-host --no-render --cpu "${EPARG[@]}" > "$OUT/set.log" 2>&1 || { tail -60 "$OUT/set.log"; exit 1; }
"$BLENDER" -b "$WORK/$ID/set/goldcandle-studio-alpha.blend" --python "$S/newsroom_grix.py" -- --out "$WORK/$ID/newsroom" > "$OUT/newsroom.log" 2>&1 || { tail -60 "$OUT/newsroom.log"; exit 1; }
grep -E "NEWSROOM|rror" "$OUT/newsroom.log" | cut -c1-300 || true
"$BLENDER" -b "$WORK/$ID/newsroom/grix-newsroom.blend" --python "$S/anchor_style.py" -- --out "$OUT" --size "${SIZE:-1080}" --samples "${SAMPLES:-32}" > "$OUT/style.log" 2>&1 || { tail -60 "$OUT/style.log"; exit 1; }
grep -E "STYLE|rror" "$OUT/style.log" | cut -c1-300 || true
rm -f "$OUT"/*.blend1
