#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# run_jetson.sh  —  Jetson only: backend + detection pipeline
#
# Frontend runs on your LAPTOP — see run_frontend.sh / run_frontend.bat
#
# Usage:
#   chmod +x run_jetson.sh
#   ./run_jetson.sh
#   CROWD_CONFIG=config.yaml ./run_jetson.sh   # override to CPU config
# ─────────────────────────────────────────────────────────────────────────────
set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

CONFIG="${CROWD_CONFIG:-config.jetson.yaml}"
BACKEND_PORT=8000

echo "=== Crowd Monitor — Jetson startup ==="
echo "Config : $CONFIG"
echo "Backend: http://0.0.0.0:$BACKEND_PORT"
echo ""

# ── Activate venv if it exists ─────────────────────────────────────────────
if [ -d "venv" ]; then
  source venv/bin/activate
  echo "[venv] activated"
fi

# ── Start backend ───────────────────────────────────────────────────────────
echo "[backend] Starting FastAPI on :$BACKEND_PORT ..."
uvicorn backend.main:app \
  --host 0.0.0.0 \
  --port "$BACKEND_PORT" \
  --log-level warning &
BACKEND_PID=$!
echo "[backend] PID $BACKEND_PID"

sleep 2

# ── Start detection pipeline ────────────────────────────────────────────────
echo "[pipeline] Starting (config: $CONFIG)..."
echo "           Set display: false in config if running headless."
echo "           Press Ctrl+C to stop both services."
echo ""
CROWD_CONFIG="$CONFIG" python detection/pipeline.py

# ── Cleanup ─────────────────────────────────────────────────────────────────
echo ""
echo "[shutdown] Stopping backend PID $BACKEND_PID..."
kill "$BACKEND_PID" 2>/dev/null || true
echo "Done."
