#!/usr/bin/env bash
# Shared runner setup for the studio workflows: system packages, official free tools, MPFB.
# Usage: bash studio3d/ci/setup.sh [--no-mpfb]   (exports BLENDER and RHUBARB to GITHUB_ENV)
set -euo pipefail
PKGS="ffmpeg fonts-inter fonts-dejavu-core libxi6 libxxf86vm1 libxfixes3 libxrender1 libgl1 libegl1 libsm6 libxkbcommon0"
# Kevin's PC runner keeps its packages between jobs, so skip apt when they're all there already. Otherwise wait up to
# 5 minutes for another apt (an updater, or a cancelled job's leftover apt-get) instead of failing on the dpkg lock.
if ! dpkg-query -W -f='${Status}\n' $PKGS 2>/dev/null | grep -vq 'install ok installed' && [[ $(dpkg-query -W $PKGS 2>/dev/null | wc -l) -eq $(wc -w <<<"$PKGS") ]]; then
  echo "System packages already installed"
else
  # A list GitHub's runner image adds that we don't use (packages.microsoft.com) can refuse a fetch: on Dec 21 its 403
  # failed a daily render part. Try the update three times, then go on: Ubuntu's own lists are what the install needs,
  # and the install itself still fails the job if a package can't be had.
  for try in 1 2 3; do
    sudo timeout 240 apt-get -o DPkg::Lock::Timeout=300 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 update -qq && break
    echo "apt-get update failed (try $try of 3)"; [[ $try -lt 3 ]] && sleep $((try * 15))
  done
  for try in 1 2; do
    sudo timeout 420 apt-get -o DPkg::Lock::Timeout=300 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 install -y -qq $PKGS >/dev/null && break
    [[ $try -eq 2 ]] && { echo "apt-get install failed twice"; exit 1; }
    echo "apt-get install failed, trying again"; sleep 20
  done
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
