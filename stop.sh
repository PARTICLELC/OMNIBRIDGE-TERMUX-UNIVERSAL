#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
BASE="$(cd "$(dirname "$0")" && pwd)"
PIDFILE="$BASE/run/supervisor.pid"
if [ -f "$PIDFILE" ]; then
  PID="$(cat "$PIDFILE")"
  kill "$PID" 2>/dev/null || true
  rm -f "$PIDFILE"
  echo "Stop signal sent to supervisor $PID"
else
  echo "No supervisor PID file found."
fi
