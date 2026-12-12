#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
BASE="$(cd "$(dirname "$0")" && pwd)"
cd "$BASE"
mkdir -p logs run
if [ -f run/supervisor.pid ] && kill -0 "$(cat run/supervisor.pid)" 2>/dev/null; then
  echo "OMNIBRIDGE supervisor already running: $(cat run/supervisor.pid)"
  exit 0
fi
nohup bash omnibridge_supervisor.sh >> logs/supervisor.log 2>&1 </dev/null &
echo "$!" > run/supervisor.pid
echo "OMNIBRIDGE supervisor started: $(cat run/supervisor.pid)"
