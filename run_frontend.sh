#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# run_frontend.sh  —  run React dev server on LAPTOP
#
# Proxies /api/* → Jetson backend at JETSON_IP:8000
# Set JETSON_IP env var or edit vite.config.js directly.
#
# Usage:
#   JETSON_IP=10.30.157.240 ./run_frontend.sh
#   ./run_frontend.sh                          # defaults to 10.30.157.240
# ─────────────────────────────────────────────────────────────────────────────
set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/frontend"

export VITE_BACKEND_URL="${JETSON_IP:-10.30.157.240}"

echo "=== Crowd Monitor — Frontend (laptop) ==="
echo "Proxying /api → http://$VITE_BACKEND_URL:8000"
echo "Open: http://localhost:5173"
echo ""

npm install
npm run dev
