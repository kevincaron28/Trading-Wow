#!/usr/bin/env bash
# Shared runner setup for the studio workflows: system packages, official free tools, MPFB.
# Usage: bash studio3d/ci/setup.sh [--no-mpfb]   (exports BLENDER and RHUBARB to GITHUB_ENV)
set -euo pipefail
PKGS="ffmpeg fonts-inter fonts-dejavu-core libxi6 libxxf86vm1 libxfixes3 libxrender1 libgl1 libegl1 libsm6 libxkbcommon0"
# Kevin's PC runner (WSL) keeps its packages between jobs and may hold the apt lock at boot: wait for the lock, and
# when apt still fails but everything is already installed, carry on (GitHub's runners behave as before).
APT=(-o DPkg::Lock::Timeout=240)
sudo apt-get "${APT[@]}" update -qq || echo "apt-get update failed (exit $?), checking installed packages"
if ! sudo apt-get "${APT[@]}" install -y -qq $PKGS >/dev/null; then
  dpkg -s $PKGS >/dev/null 2>&1 || { echo "apt-get install failed and packages are missing"; exit 100; }
  echo "apt-get install failed, but every package is already installed"
fi
EXTRA=""; [[ "${1:-}" == "--no-mpfb" ]] && EXTRA="--render-only"
python studio3d/ci/fetch_tools.py --dest "$TOOLS" $EXTRA > "$RUNNER_TEMP/fetch.log" 2>&1 || { tail -40 "$RUNNER_TEMP/fetch.log"; exit 1; }
B=$(python -c "import json;print(json.load(open('$TOOLS/tools.json'))['blender'])")
R=$(python -c "import json;print(json.load(open('$TOOLS/tools.json'))['rhubarb'])")
echo "BLENDER=$B" >> "$GITHUB_ENV"; echo "RHUBARB=$R" >> "$GITHUB_ENV"
if [[ "${1:-}" != "--no-mpfb" ]]; then
  "$B" -b --python studio3d/ci/install_mpfb.py -- --tools "$TOOLS/tools.json" > "$RUNNER_TEMP/install.log" 2>&1 || { tail -40 "$RUNNER_TEMP/install.log"; exit 1; }
fi
echo "Tools ready: $B"
