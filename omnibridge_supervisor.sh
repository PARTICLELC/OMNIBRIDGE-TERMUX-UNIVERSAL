#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
BASE="$(cd "$(dirname "$0")" && pwd)"
cd "$BASE"
mkdir -p logs run
command -v termux-wake-lock >/dev/null 2>&1 && termux-wake-lock || true
BRIDGE_PID=""
WORKER_PID=""
start_bridge() {
  python bridge_server.py >> logs/bridge.log 2>&1 &
  BRIDGE_PID=$!
  echo "Bridge started: $BRIDGE_PID"
}
start_worker() {
  python relay_worker.py >> logs/worker.log 2>&1 &
  WORKER_PID=$!
  echo "Worker started: $WORKER_PID"
}
stop_children() {
  [ -n "$BRIDGE_PID" ] && kill "$BRIDGE_PID" 2>/dev/null || true
  [ -n "$WORKER_PID" ] && kill "$WORKER_PID" 2>/dev/null || true
  command -v termux-wake-unlock >/dev/null 2>&1 && termux-wake-unlock || true
}
trap stop_children EXIT INT TERM
start_bridge
start_worker
while true; do
  if ! kill -0 "$BRIDGE_PID" 2>/dev/null; then
    echo "Bridge exited; restarting" >> logs/supervisor.log
    start_bridge
  fi
  if ! kill -0 "$WORKER_PID" 2>/dev/null; then
    echo "Worker exited; restarting" >> logs/supervisor.log
    start_worker
  fi
  sleep 5
done
