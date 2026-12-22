#!/usr/bin/env bash
# Shared runner setup for the studio workflows: system packages, official free tools, MPFB.
# Usage: bash studio3d/ci/setup.sh [--no-mpfb]   (exports BLENDER and RHUBARB to GITHUB_ENV)
set -euo pipefail
PKGS="ffmpeg fonts-inter fonts-dejavu-core libxi6 libxxf86vm1 libxfixes3 libxrender1 libgl1 libegl1 libsm6 libxkbcommon0"
# A render part (render-setup, SETUP_FRAMES_ONLY=1) only renders PNG frames: no ffmpeg, which is most of the download. On
# Dec 21 an install that hung on a slow mirror failed part 1 of the evening show.
[[ "${SETUP_FRAMES_ONLY:-}" == 1 ]] && PKGS="${PKGS/ffmpeg /}"
# Only what this machine lacks is installed (GitHub's image already has most of these).
PKGS_ALL="$PKGS"; PKGS=$(for p in $PKGS_ALL; do dpkg-query -W -f='${Status}' "$p" 2>/dev/null | grep -q 'install ok installed' || echo "$p"; done | xargs)
missing() { for p in $PKGS_ALL; do dpkg-query -W -f='${Status}' "$p" 2>/dev/null | grep -q 'install ok installed' || echo "$p"; done | xargs; }
# Packages kept from an earlier job on the same machine image (render-setup's cache): installed with no download at all.
# On Dec 21 and Dec 22 Ubuntu's mirror hung or refused a fetch and failed render parts; a cached copy can't do that.
DEBS="${TOOLS:-${RUNNER_TEMP:-/tmp}/studio-tools}/debs"
if [[ -n "$PKGS" ]] && compgen -G "$DEBS/*.deb" > /dev/null; then
  for try in 1 2 3; do
    sudo timeout 120 dpkg -i --skip-same-version "$DEBS"/*.deb > "$RUNNER_TEMP/dpkg.log" 2>&1 && break
    echo "Installing the kept packages failed (try $try of 3)"; tail -5 "$RUNNER_TEMP/dpkg.log"; sleep 15
  done
  PKGS=$(missing)
  [[ -z "$PKGS" ]] && echo "System packages installed from the kept copies"
fi
# Kevin's PC runner keeps its packages between jobs, so skip apt when they're all there already. Otherwise wait up to
# 2 minutes for another apt (an updater, or a cancelled job's leftover apt-get) instead of failing on the dpkg lock.
if [[ -z "$PKGS" ]]; then
  echo "System packages already installed"
else
  echo "Installing from Ubuntu's mirror: $PKGS"
  # The whole apt part stays well under render-setup's 10-minute limit, so a part that can't get its packages says so
  # and ends (it is then rendered again on another machine) instead of being cut off mid-install.
  # A list GitHub's runner image adds that we don't use (packages.microsoft.com) can refuse a fetch: on Dec 21 its 403
  # failed a daily render part. Try the update twice, then go on: Ubuntu's own lists are what the install needs,
  # and the install itself still fails the job if a package can't be had.
  APT=(-o DPkg::Lock::Timeout=120 -o Acquire::http::Timeout=20 -o Acquire::https::Timeout=20 -o Acquire::Retries=2)
  for try in 1 2; do
    sudo timeout 90 apt-get "${APT[@]}" update -qq && break
    echo "apt-get update failed (try $try of 2)"; [[ $try -lt 2 ]] && sleep 5
  done
  # Downloads go to the kept folder, so the next job on this image installs them from the cache.
  # made as the runner user: a root-owned studio-tools folder would stop fetch_tools.py below (Dec 22 test show)
  mkdir -p "$DEBS/partial" && APT+=(-o "Dir::Cache::archives=$DEBS")
  for try in 1 2; do
    sudo timeout 150 apt-get "${APT[@]}" install -y -qq $PKGS >/dev/null && break
    [[ $try -eq 2 ]] && { echo "apt-get install failed twice"; exit 1; }
    echo "apt-get install failed, trying again"; sleep 10
  done
  sudo rm -rf "$DEBS/partial" "$DEBS/lock" 2>/dev/null || true
  sudo chmod -R a+rX "$DEBS" 2>/dev/null || true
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
