#!/usr/bin/env bash
# Runs as the runner user inside WSL. Reads the one-hour registration token from stdin (piped from gh on Windows),
# so it never appears on screen, in a file or in a log. Usage: configure-runner.sh OWNER/REPO RUNNER_NAME
set -euo pipefail
REPO=$1; NAME=$2
IFS= read -r TOKEN || true
# Windows PowerShell can add a byte-order mark and CRLF to what it pipes: keep only the token's own characters.
TOKEN=$(printf '%s' "$TOKEN" | LC_ALL=C tr -cd 'A-Za-z0-9_-')
cd ~ && mkdir -p actions-runner && cd actions-runner
if [[ ! -x ./config.sh ]]; then
  v=$(curl -fsSL https://api.github.com/repos/actions/runner/releases/latest | jq -r .tag_name); v=${v#v}
  curl -fsSL -o runner.tgz "https://github.com/actions/runner/releases/download/v$v/actions-runner-linux-x64-$v.tar.gz"
  tar xzf runner.tgz && rm runner.tgz
  sudo ./bin/installdependencies.sh >/dev/null
fi
if [[ ! -f .runner ]]; then
  [[ -n "${TOKEN:-}" ]] || { echo "configure-runner: no registration token on stdin" >&2; exit 1; }
  ./config.sh --unattended --url "https://github.com/$REPO" --token "$TOKEN" --name "$NAME" \
    --labels goldcandle-render --work _work --replace > /dev/null
fi
unset TOKEN
# Cycles renders on the GTX 1060 through WSL's CUDA; studio3d/render_shard.py falls back to the CPU if that fails.
grep -q '^GOLDCANDLE_CYCLES_DEVICE=' .env 2>/dev/null || echo 'GOLDCANDLE_CYCLES_DEVICE=CUDA' >> .env
sudo ./svc.sh install runner > /dev/null 2>&1 || true
sudo ./svc.sh start > /dev/null 2>&1 || true
systemctl is-active "actions.runner.${REPO/\//-}.$NAME.service"
