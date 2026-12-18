#!/usr/bin/env bash
# Zip at the trading-floor screen wall (stand_wall.py), for GoldCandle Live. Builds the anchor with the news team's
# own pipeline (no desk stills), then places him at the wall, solves and checks the standing gestures and renders
# preview stills. Output: $WORK/wall/ (stills, report, sheet) and $WORK/wall/<id>-wall.blend.
# Usage: GC_ANCHOR=zip bash studio3d/ci/run_wall.sh [episode.json]
set -euo pipefail
S="$(cd "$(dirname "$0")/.." && pwd)"; ID="${GC_ANCHOR:-zip}"; EP="${1:-}"
OUT="$WORK/wall"; mkdir -p "$OUT" "$WORK/$ID" "$WORK/team/$ID"
"$BLENDER" -b --python "$S/create_anchor_mpfb.py" -- --out "$WORK/$ID/model" > "$OUT/create.log" 2>&1 || { tail -80 "$OUT/create.log"; exit 1; }
grep -E "ANCHOR|SAVED|rror" "$OUT/create.log" | cut -c1-300 || true
EPARG=(); [ -n "$EP" ] && [ -f "$EP" ] && EPARG=(--episode "$EP")
"$BLENDER" -b "$WORK/$ID/model/grix-mpfb-face-base.blend" --python "$S/build_studio.py" -- --out "$WORK/$ID/set" --keep-host --no-render --cpu "${EPARG[@]}" > "$OUT/set.log" 2>&1 || { tail -60 "$OUT/set.log"; exit 1; }
"$BLENDER" -b "$WORK/$ID/set/goldcandle-studio-alpha.blend" --python "$S/newsroom_grix.py" -- --out "$WORK/$ID/newsroom" > "$OUT/newsroom.log" 2>&1 || { tail -60 "$OUT/newsroom.log"; exit 1; }
"$BLENDER" -b "$WORK/$ID/newsroom/grix-newsroom.blend" --python "$S/anchor_style.py" -- --out "$WORK/team/$ID" --no-render > "$OUT/style.log" 2>&1 || { tail -60 "$OUT/style.log"; exit 1; }
"$BLENDER" -b "$WORK/team/$ID/$ID-newsroom.blend" --python "$S/stand_wall.py" -- place --save "$OUT/$ID-wall.blend" --stills "$OUT" --size "${SIZE:-540}" --samples "${SAMPLES:-16}" > "$OUT/wall.log" 2>&1 || { tail -80 "$OUT/wall.log"; exit 1; }
grep -E "^WALL" "$OUT/wall.log" | cut -c1-600
rm -f "$OUT"/*.blend1
# Smoke test of the gestures step the show runs after perform_grix.py: a seated-style arm key is replaced by the
# standing gestures on a small two-beat plan.
mkdir -p "$OUT/plan-test"
cat > "$OUT/plan-test/timeline.json" <<'J'
{"total": 9.0, "timeline": [{"shot": "anchor", "start": 0.0, "length": 4.5, "vstart": 0.3}, {"shot": "chart", "start": 4.5, "length": 4.5, "tone": "up"}]}
J
"$BLENDER" -b "$OUT/$ID-wall.blend" --python-expr "import bpy;r=[o for o in bpy.data.objects if o.type=='ARMATURE'][0];pb=r.pose.bones['wrist.L'];pb.rotation_mode='QUATERNION';pb.keyframe_insert('rotation_quaternion',frame=1);bpy.ops.wm.save_as_mainfile(filepath='$OUT/gtest.blend')" > "$OUT/gtest.log" 2>&1
"$BLENDER" -b "$OUT/gtest.blend" --python "$S/stand_wall.py" -- gestures --plan "$OUT/plan-test" --save "$OUT/gtest.blend" >> "$OUT/gtest.log" 2>&1 || { tail -40 "$OUT/gtest.log"; exit 1; }
grep -E "^WALL" "$OUT/gtest.log"; rm -f "$OUT"/gtest.blend*
