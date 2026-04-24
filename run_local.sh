#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# run_local.sh  —  start all services on Linux / Mac (CPU, webcam)
# ─────────────────────────────────────────────────────────────────────────────
set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

CONFIG="${CROWD_CONFIG:-config.yaml}"
BACKEND_PORT=8000

echo "=== Crowd Monitor — local startup ==="
echo "Config: $CONFIG"
echo ""

# Build frontend if needed
if [ ! -d "frontend/dist" ]; then
  echo "[frontend] Building..."
  cd frontend && npm install && npm run build && cd ..
fi

echo "[backend] Starting on port $BACKEND_PORT..."
CROWD_CONFIG="$CONFIG" uvicorn backend.main:app \
  --host 0.0.0.0 \
  --port "$BACKEND_PORT" \
  --log-level warning &
BACKEND_PID=$!
sleep 2

echo "[pipeline] Starting... (press q in window or Ctrl+C to stop)"
CROWD_CONFIG="$CONFIG" python detection/pipeline.py

kill "$BACKEND_PID" 2>/dev/null || true
