#!/bin/sh
# Run a command, show its output and append it to nodes/HOST/logs/NAME.log.
# Usage: with-log.sh HOST NAME command [args...]
[ $# -ge 3 ] || { echo "Usage: $0 HOST NAME command [args...]"; exit 1; }
HOST=$1
# Mininet replaces a bare "h3" in a command with 10.0.0.3; turn it back.
case "$HOST" in 10.0.0.*) HOST="h${HOST##*.}" ;; esac
LAB=$(cd "$(dirname "$0")" && pwd)
DIR="$LAB/nodes/$HOST/logs"
LOG="$DIR/$2.log"
shift 2
mkdir -p "$DIR"
echo "===== $(date '+%F %T') =====" >> "$LOG"
# Python would otherwise hold output back when writing to a pipe.
export PYTHONUNBUFFERED=1
"$@" 2>&1 | tee -a "$LOG"
