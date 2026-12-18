#!/usr/bin/env bash
# Runs as root inside the GoldCandleRender WSL distro: runner user with sudo (the studio setup script uses apt-get),
# systemd so the runner is a service, Linux-only PATH, and the basic packages. Safe to run again.
set -euo pipefail
id runner >/dev/null 2>&1 || useradd -m -s /bin/bash runner
echo 'runner ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/runner && chmod 440 /etc/sudoers.d/runner
cat > /etc/wsl.conf <<'EOF'
[boot]
systemd=true
[user]
default=runner
[interop]
appendWindowsPath=false
EOF
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq curl jq git tar ca-certificates python3 >/dev/null
echo "in-wsl: ready ($(. /etc/os-release; echo "$PRETTY_NAME"))"
