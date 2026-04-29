#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# run_local.sh  —  start all services on the laptop (Linux / Mac)
#
# Runs: FastAPI backend + detection pipeline + React dev server
# Stream source: set stream.source in config.yaml to your RPi/Jetson RTSP URL
# ─────────────────────────────────────────────────────────────────────────────
set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

CONFIG="${CROWD_CONFIG:-config.yaml}"
BACKEND_PORT=8000

echo "=== Crowd Monitor — laptop ==="
echo "Config:   $CONFIG"
echo "Backend:  http://localhost:$BACKEND_PORT"
echo "Frontend: http://localhost:5173"
echo ""

echo "[backend] Starting..."
CROWD_CONFIG="$CONFIG" uvicorn backend.main:app \
  --host 0.0.0.0 \
  --port "$BACKEND_PORT" \
  --log-level warning &
BACKEND_PID=$!

sleep 1

echo "[pipeline] Starting detection..."
CROWD_CONFIG="$CONFIG" python detection/pipeline.py &
PIPELINE_PID=$!

sleep 1

echo "[frontend] Starting dev server..."
cd frontend
npm install --silent 2>/dev/null
VITE_BACKEND_URL=localhost npm run dev &
FRONTEND_PID=$!
cd ..

echo ""
echo "All services up. Press Ctrl+C to stop."

cleanup() {
    echo ""
    echo "Stopping..."
    kill "$FRONTEND_PID" "$PIPELINE_PID" "$BACKEND_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

wait
