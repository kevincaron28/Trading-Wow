#!/usr/bin/env bash
# Practical-RIFE for the smoother-movement step (studio3d/rife_frames.py, media/ROADMAP.md item 15). Free: code MIT,
# model files under the same MIT licence (the project's README). Code at the pinned commit, model 4.26 from the
# README's own Google Drive link; the zip's sha256 is checked once it is pinned (RIFE_SHA256 below).
# Usage: bash studio3d/ci/get_rife.sh DIR   -> DIR/train_log/{RIFE_HDv3.py,IFNet_HDv3.py,flownet.pkl}
set -euo pipefail
dir="$1"; mkdir -p "$dir"; cd "$dir"
commit=$(python3 -c "import sys; sys.path.insert(0, '$GITHUB_WORKSPACE/studio3d'); import rife_frames as r; print(r.RIFE_COMMIT)")
gid=$(python3 -c "import sys; sys.path.insert(0, '$GITHUB_WORKSPACE/studio3d'); import rife_frames as r; print(r.WEIGHTS['4.26'])")
want=$(python3 -c "import sys; sys.path.insert(0, '$GITHUB_WORKSPACE/studio3d'); import rife_frames as r; print(r.WEIGHTS_SHA256.get('4.26', ''))")
if [ ! -d code/.git ]; then
  git init -q code && git -C code remote add origin https://github.com/hzwer/Practical-RIFE
  git -C code fetch -q --depth 1 origin "$commit" && git -C code checkout -q FETCH_HEAD
fi
cp -r code/model . 2>/dev/null || true
if [ ! -f train_log/flownet.pkl ]; then
  [ -f rife.zip ] || curl -fsSL --retry 3 -o rife.zip "https://drive.usercontent.google.com/download?id=${gid}&export=download&confirm=t"
  got=$(sha256sum rife.zip | cut -d' ' -f1); echo "RIFE model zip sha256 $got"
  if [ -n "$want" ] && [ "$got" != "$want" ]; then echo "RIFE model zip is not the pinned file"; exit 1; fi
  rm -rf unz && mkdir unz && (cd unz && unzip -q ../rife.zip)
  f=$(find unz -name flownet.pkl | head -1); [ -n "$f" ] || { echo "no flownet.pkl in the zip"; exit 1; }
  rm -rf train_log && mkdir train_log && cp "$(dirname "$f")"/*.py "$(dirname "$f")"/flownet.pkl train_log/
fi
ls -la train_log
