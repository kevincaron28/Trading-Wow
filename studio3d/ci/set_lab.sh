#!/usr/bin/env bash
# Set lab (studio3d/set_lab.py): the whole newsroom staged with clay stand-ins, then quick stills from every camera.
# Needs only Blender (no MPFB, no Rhubarb). Usage: BLENDER=... bash studio3d/ci/set_lab.sh OUT_DIR [size] [samples]
set -euo pipefail
S="$(cd "$(dirname "$0")/.." && pwd)"; L="${1:?out dir}"; SIZE="${2:-360}"; SAMP="${3:-8}"
B="${BLENDER:-blender}"; EP="${EPISODE:-$S/fixtures/sample-episode.json}"; ANCHORS="${LAB_ANCHORS:-grix,zip,mags,fenwick}"
mkdir -p "$L/logs" "$L/guests"
# REUSE=1: keep the stand-ins and Grix's newsroom from an earlier run, rebuild only the staged show (set and cameras live
# there: show_stage.py, wow_look.py, goblin_decor.py, goblin_studio.py)
if [ "${REUSE:-0}" != 1 ] || [ ! -f "$L/newsroom/grix-newsroom.blend" ]; then
"$B" -b --python "$S/set_lab.py" -- standin --id grix --out "$L/grix/face.blend" > "$L/logs/standin.log" 2>&1
for g in ${ANCHORS//,/ }; do
  [ "$g" = grix ] && continue
  if [ "$g" = zip ]; then f=--wall; else f=--seat; fi
  "$B" -b --python "$S/set_lab.py" -- standin --id "$g" $f --out "$L/guests/$g/performed.blend" >> "$L/logs/standin.log" 2>&1
done
python3 "$S/set_lab.py" plan --out "$L/plan" --anchors "$ANCHORS"
"$B" -b "$L/grix/face.blend" --python "$S/build_studio.py" -- --out "$L/set" --keep-host --no-render --cpu --episode "$EP" > "$L/logs/set.log" 2>&1
"$B" -b "$L/set/goldcandle-studio-alpha.blend" --python "$S/newsroom_grix.py" -- --out "$L/newsroom" > "$L/logs/newsroom.log" 2>&1
test -f "$L/newsroom/grix-newsroom.blend" || { tail -40 "$L/logs/newsroom.log"; exit 1; }
fi
"$B" -b "$L/newsroom/grix-newsroom.blend" --python "$S/show_stage.py" -- --guests "$L/guests" --plan "$L/plan" --out "$L/stage.blend" --shots "$L/shots.json" > "$L/logs/stage.log" 2>&1
test -f "$L/stage.blend" || { tail -60 "$L/logs/stage.log"; exit 1; }
grep -E "^(STAGE|NEWSROOM|WOW|DECOR|STUDIO)" "$L/logs/"*.log | cut -c1-240 || true
[ "${NO_STILLS:-0}" = 1 ] || "$B" -b "$L/stage.blend" --python "$S/set_lab.py" -- stills --out "$L/stills" --size "$SIZE" --samples "$SAMP" ${LAB_CAMS:+--cams "$LAB_CAMS"} > "$L/logs/stills.log" 2>&1
echo "LAB done: $L"
