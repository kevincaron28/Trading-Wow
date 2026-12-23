#!/usr/bin/env bash
# Installs Ubuntu packages for a show job without ever hanging it: bash media/ci/apt_install.sh ffmpeg fonts-inter ...
# Dec 23: a plain "apt-get update && apt-get install" sat for 59 minutes in one show's plan job (run 388) and for 26 in
# another (run 378), and every show behind it waited. Here each try has a time limit and a stopped one is tried again.
# Same approach as studio3d/ci/setup.sh, which the render parts use.
set -uo pipefail
TRIES=3; UPDATE_S=${APT_UPDATE_S:-90}; INSTALL_S=${APT_INSTALL_S:-240}; PAUSE_S=${APT_PAUSE_S:-10}
APT=(-o DPkg::Lock::Timeout=60 -o Acquire::http::Timeout=20 -o Acquire::https::Timeout=20 -o Acquire::Retries=2)
[[ $# -gt 0 ]] || { echo "Usage: apt_install.sh package..."; exit 2; }
for ((try = 1; try <= TRIES; try++)); do
  # A failed update isn't the end: a list we don't use can refuse a fetch, and the install below still checks.
  sudo timeout -k 10 "$UPDATE_S" apt-get "${APT[@]}" update -qq || echo "apt-get update failed or stalled (try $try of $TRIES)"
  if sudo DEBIAN_FRONTEND=noninteractive timeout -k 10 "$INSTALL_S" apt-get "${APT[@]}" install -y -qq "$@" >/dev/null; then
    echo "Installed: $*"; exit 0
  fi
  echo "apt-get install failed or stalled (try $try of $TRIES)"
  sudo timeout -k 10 60 dpkg --configure -a >/dev/null || true   # finish what a stopped install left half done
  ((try < TRIES)) && sleep "$PAUSE_S"
done
echo "::error::Could not install after $TRIES tries: $*"; exit 1
