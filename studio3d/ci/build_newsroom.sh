#!/usr/bin/env bash
# Grix (ChatGPT's MPFB build + goblin stage) seated in ChatGPT's newsroom, showing the episode's
# verified headline on the video wall. Output: $WORK/newsroom/grix-newsroom.blend
set -euo pipefail
S="$(cd "$(dirname "$0")/.." && pwd)"; EP="${1:?episode.json}"
mkdir -p "$WORK/logs" "$WORK/grix"
# News team (Dec 18, Kevin approved v4): each episode kind has its own anchor (news_team.DESK): Grix for
# daily and weekly, Zip for alerts, Mags for raid prep, Fenwick for Blizzard news. GC_ANCHOR overrides.
ID="${GC_ANCHOR:-$(python3 "$S/news_team.py" for "$EP" 2>/dev/null || echo grix)}"
if [ "$ID" != "grix" ]; then
  # The styled file is saved straight into $WORK/newsroom: Blender keeps texture paths relative to the file, so
  # copying it from another folder depth left perform_grix.py unable to pack the MPFB textures.
  export GC_ANCHOR="$ID"; A="$WORK/newsroom"; mkdir -p "$A"
  "$BLENDER" -b --python "$S/create_anchor_mpfb.py" -- --out "$WORK/$ID/model" > "$WORK/logs/create.log" 2>&1 || { tail -80 "$WORK/logs/create.log"; exit 1; }
  "$BLENDER" -b "$WORK/$ID/model/grix-mpfb-face-base.blend" --python "$S/build_studio.py" -- --out "$WORK/set" --keep-host --no-render --cpu --episode "$EP" > "$WORK/logs/set.log" 2>&1 || { tail -60 "$WORK/logs/set.log"; exit 1; }
  "$BLENDER" -b "$WORK/set/goldcandle-studio-alpha.blend" --python "$S/newsroom_grix.py" -- --out "$WORK/$ID/newsroom" > "$WORK/logs/newsroom.log" 2>&1 || { tail -60 "$WORK/logs/newsroom.log"; exit 1; }
  "$BLENDER" -b "$WORK/$ID/newsroom/grix-newsroom.blend" --python "$S/anchor_style.py" -- --out "$A" --no-render > "$WORK/logs/style.log" 2>&1 || { tail -60 "$WORK/logs/style.log"; exit 1; }
  # Blender exits 0 even when a --python script raises, so check the file and show the logs when it is missing.
  if [ ! -f "$A/$ID-newsroom.blend" ]; then
    for l in set newsroom style; do echo "== $l.log"; tail -30 "$WORK/logs/$l.log" 2>&1 | cut -c1-300 || true; done
    ls -la "$WORK/set" "$WORK/$ID/newsroom" "$A" 2>&1 || true; echo "News team anchor $ID was not built"; exit 1
  fi
  mv "$A/$ID-newsroom.blend" "$WORK/newsroom/grix-newsroom.blend"
  grep -E "ANCHOR (chin|POSE)|NEWSROOM|STYLE" "$WORK/logs/"*.log | cut -c1-300
  echo "NEWS TEAM anchor $ID for this episode"; exit 0
fi
"$BLENDER" -b --python "$S/create_grix_mpfb.py" -- --out "$WORK/grix" > "$WORK/logs/create.log" 2>&1 || { tail -80 "$WORK/logs/create.log"; exit 1; }
"$BLENDER" -b "$WORK/grix/grix-mpfb-face-base.blend" --python "$S/build_studio.py" -- --out "$WORK/set" --keep-host --no-render --cpu --episode "$EP" > "$WORK/logs/set.log" 2>&1 || { tail -60 "$WORK/logs/set.log"; exit 1; }
"$BLENDER" -b "$WORK/set/goldcandle-studio-alpha.blend" --python "$S/newsroom_grix.py" -- --out "$WORK/newsroom" > "$WORK/logs/newsroom.log" 2>&1 || { tail -60 "$WORK/logs/newsroom.log"; exit 1; }
grep -E "GOBLIN shape|NEWSROOM" "$WORK/logs/"*.log | cut -c1-300
