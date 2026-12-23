#!/usr/bin/env bash
# Kevin's PC renders only while he isn't playing, and never runs its graphics card hot (Kevin, Dec 22: "can we only use
# my pc if im not using it to play? do we dont burn my graphics card"). Used by goldcandle-pc-frames.yml inside WSL.
#
#   pc_guard.sh before        before each piece: stop if a game runs or the card is busy; let a hot card cool first;
#                             stop after MAX_RUN_MIN of rendering. Stopping writes PC_STOP=1 to GITHUB_ENV, the rest of
#                             the PC's pieces are skipped, and the show renders them on GitHub (render_split.py).
#   pc_guard.sh watch -- CMD  run one piece, checking every 20 s; a game starting or a card at TOO_HOT ends it at once.
#
# How a game is seen: Windows' own process list (tasklist.exe through WSL), else gaming.txt that heartbeat.ps1 writes
# every 5 minutes; and before a piece, another program keeping the card busy (a game this list doesn't name).
set -uo pipefail
HOT=${PC_GUARD_HOT:-80}          # pause before a piece at or above this many degrees C (GTX 1060 slows itself at ~83)
COOL=${PC_GUARD_COOL:-70}        # and go on once it is back down to this
TOO_HOT=${PC_GUARD_TOO_HOT:-87}  # stop a piece mid-way at this (the card's own limit is 94)
COOL_WAIT_MIN=${PC_GUARD_COOL_WAIT_MIN:-15}
MAX_RUN_MIN=${PC_GUARD_MAX_RUN_MIN:-120}   # longest a PC run renders before the rest goes to GitHub
BUSY_USE=${PC_GUARD_BUSY_USE:-30}  # before a piece: the card more than this % in use means another program is on it
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
GAMES=${PC_GUARD_GAMES:-$HERE/pc-runner/games.txt}
TASKLIST=${PC_GUARD_TASKLIST:-/mnt/c/Windows/System32/tasklist.exe}
STATE=${PC_GUARD_STATE:-/mnt/d/GoldCandleRunner/gaming.txt}
SMI=${PC_GUARD_SMI:-nvidia-smi}
START_FILE=${PC_GUARD_START:-${RUNNER_TEMP:-/tmp}/pc-guard-start}
say() { echo "PC GUARD: $*"; }
stop() { say "$1, so the rest goes to GitHub"; [[ -n "${GITHUB_ENV:-}" ]] && echo "PC_STOP=1" >> "$GITHUB_ENV"; [[ -n "${GITHUB_STEP_SUMMARY:-}" ]] && echo "Kevin's PC stopped rendering: $1." >> "$GITHUB_STEP_SUMMARY"; }

game() {  # prints the game's name and returns 0 while one runs
  local names n
  names=$(grep -v '^\s*#' "$GAMES" 2>/dev/null | sed 's/\r//; s/^\s*//; s/\s*$//' | grep -v '^$' | tr 'A-Z' 'a-z')
  if [[ -x "$TASKLIST" ]] && procs=$(timeout 20 "$TASKLIST" /FO CSV /NH 2>/dev/null) && [[ -n "$procs" ]]; then
    while IFS= read -r n; do
      grep -qiF "\"$n\"" <<<"$procs" && { echo "$n"; return 0; }
    done <<<"$names"
    return 1
  fi
  if [[ -f "$STATE" ]]; then  # "<unix time> playing <name>" or "<unix time> free", at most ~5 minutes old
    read -r t what name < <(tr -d '\r' < "$STATE")
    if [[ "$t" =~ ^[0-9]+$ ]] && (( $(date +%s) - t < 660 )) && [[ "$what" == playing ]]; then echo "${name:-a game}"; return 0; fi
  fi
  return 1
}
card() { timeout 20 "$SMI" --query-gpu="$1" --format=csv,noheader,nounits 2>/dev/null | head -1 | tr -d ' '; }
temp() { local t; t=$(card temperature.gpu); [[ "$t" =~ ^[0-9]+$ ]] && echo "$t" || echo 0; }

before() {
  [[ -f "$START_FILE" ]] || date +%s > "$START_FILE"
  local g used use t waited=0
  if g=$(game); then stop "Kevin is playing ($g)"; return 0; fi
  used=$(card memory.used); use=$(card utilization.gpu)
  if [[ "$use" =~ ^[0-9]+$ && "$use" -gt "$BUSY_USE" ]]; then
    stop "another program is using the graphics card (${used:-?} MiB, ${use:-?}%)"; return 0
  fi
  if (( ($(date +%s) - $(cat "$START_FILE")) / 60 >= MAX_RUN_MIN )); then stop "it has rendered for $MAX_RUN_MIN minutes"; return 0; fi
  t=$(temp)
  if (( t >= HOT )); then
    say "card at ${t}C, cooling to ${COOL}C before the next piece"
    while (( t > COOL )); do
      (( waited >= COOL_WAIT_MIN * 60 )) && { stop "the card stayed above ${COOL}C for $COOL_WAIT_MIN minutes"; return 0; }
      if g=$(game); then stop "Kevin is playing ($g)"; return 0; fi
      sleep 30; waited=$((waited + 30)); t=$(temp)
    done
  fi
  say "free to render (card ${t}C, ${used:-?} MiB in use)"
}

watch() {
  setsid "$@" & local pid=$! g t
  while kill -0 "$pid" 2>/dev/null; do
    sleep "${PC_GUARD_EVERY:-20}"
    kill -0 "$pid" 2>/dev/null || break
    if g=$(game); then stop "Kevin started playing ($g)"; kill -- -"$pid" 2>/dev/null; wait "$pid" 2>/dev/null; return 0; fi
    t=$(temp)
    if (( t >= TOO_HOT )); then stop "the card reached ${t}C"; kill -- -"$pid" 2>/dev/null; wait "$pid" 2>/dev/null; return 0; fi
  done
  wait "$pid"
}

case "${1:-}" in
  before) before ;;
  watch) shift; [[ "${1:-}" == -- ]] && shift; watch "$@" ;;
  game) game ;;
  *) echo "usage: pc_guard.sh before | watch -- CMD..."; exit 2 ;;
esac
