#!/usr/bin/env bash
# Daily copy of the price data (audit 3 Dec 2026, W6/M2): the hourly series cannot be collected again, and the data
# branch is one force-pushed commit, so one bad run could otherwise overwrite every copy.
#   collector/backup.sh <data-branch-checkout> <backup-dir>
#
# Once per UTC day: <backup-dir>/goldline-data-YYYY-MM-DD.tar.gz, everything in the checkout (the private state/
# included) except .git and the frozen v1 history/ (no longer written since 2 Dec 2026, still in the git history).
# Written to a temporary name and renamed, so a run killed mid-copy leaves no half archive under the real name.
# Keeps the newest BACKUP_KEEP (default 7). Skipped when less than BACKUP_MIN_FREE_MB (default 2048) is free.
# Light on the 1 GB VM: tar and gzip stream (a few MB of memory), at the service's low CPU and disk priority.
# One try a day, cut off after BACKUP_TIMEOUT_S (publish.sh, default 240 s).
# Restore: docs/COLLECTOR_VM.md, "Daily backup and corrupt files".
set -euo pipefail
DATA_DIR="${1:?usage: collector/backup.sh <data-branch-checkout> <backup-dir>}"
DIR="${2:?usage: collector/backup.sh <data-branch-checkout> <backup-dir>}"
KEEP="${BACKUP_KEEP:-7}"
MIN_FREE_MB="${BACKUP_MIN_FREE_MB:-2048}"
DAY="${BACKUP_DAY:-$(date -u +%Y-%m-%d)}"

[ -f "$DATA_DIR/meta.json" ] || { echo "backup: no meta.json in $DATA_DIR, nothing to copy"; exit 0; }
mkdir -p "$DIR"
OUT="$DIR/goldline-data-$DAY.tar.gz"
if [ -f "$OUT" ]; then exit 0; fi

FREE_MB=$(df -Pm "$DIR" | awk 'NR == 2 { print $4 }')
if [ -n "$FREE_MB" ] && [ "$FREE_MB" -lt "$MIN_FREE_MB" ]; then
  echo "backup: skipped, only ${FREE_MB} MB free in $DIR"
  exit 0
fi

# One try a day: a copy that failed or was cut off by the time limit is not tried again by every run of that day (each
# try costs run time); the next day's run tries afresh.
TRIED="$DIR/.tried-$DAY"
if [ -f "$TRIED" ]; then echo "backup: today's copy failed earlier, next try tomorrow"; exit 0; fi
rm -f "$DIR"/.goldline-data-*.tmp "$DIR"/.tried-*
touch "$TRIED"
TMP="$DIR/.goldline-data-$DAY.tmp"
tar -C "$DATA_DIR" --exclude=./.git --exclude=./history -cf - . | gzip -1 > "$TMP"
gzip -t "$TMP"
mv -f "$TMP" "$OUT"
rm -f "$TRIED"

# Retention: the newest $KEEP daily archives (names sort by date).
ls -1 "$DIR"/goldline-data-????-??-??.tar.gz 2>/dev/null | sort | head -n "-$KEEP" | while read -r old; do rm -f "$old"; done
echo "backup: $(basename "$OUT") $(du -m "$OUT" | cut -f1) MB; $(ls -1 "$DIR"/goldline-data-*.tar.gz | wc -l) kept, $(du -sm "$DIR" | cut -f1) MB in all"
