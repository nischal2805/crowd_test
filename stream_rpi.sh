#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# stream_rpi.sh  —  start RTSP video stream from Raspberry Pi
#
# Prerequisites:
#   - mediamtx binary in this directory (single binary, no deps)
#     Download: https://github.com/bluenviron/mediamtx/releases
#       RPi 4/5 (64-bit OS): mediamtx_linux_arm64v8.tar.gz
#       RPi 3/Zero (32-bit):  mediamtx_linux_armv7.tar.gz
#     Extract and place 'mediamtx' here.
#   - ffmpeg:  sudo apt install ffmpeg
#   - Pi Camera: libcamera-apps  (sudo apt install libcamera-apps)
#
# Env vars (all optional):
#   CAMERA_MODE  picam | usb    (default: picam)
#   DEVICE       /dev/video0    (usb mode only, default: /dev/video0)
#   WIDTH        default 1280
#   HEIGHT       default 720
#   FPS          default 15
#   RTSP_PORT    default 8554
#
# Stream URL printed at startup — use it as stream.source in config.yaml
# ─────────────────────────────────────────────────────────────────────────────
set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

CAMERA_MODE="${CAMERA_MODE:-usb}"
DEVICE="${DEVICE:-/dev/video0}"
WIDTH="${WIDTH:-1280}"
HEIGHT="${HEIGHT:-720}"
FPS="${FPS:-15}"
RTSP_PORT="${RTSP_PORT:-8554}"

if [ ! -f "./mediamtx.yml" ]; then
cat > ./mediamtx.yml <<'EOF'
paths:
    all:
        source: publisher
EOF
fi

if [ ! -f "./mediamtx" ]; then
    echo "ERROR: mediamtx not found in $(pwd)"
    echo ""
    echo "Download from: https://github.com/bluenviron/mediamtx/releases"
    echo "  RPi 4/5 (64-bit OS): mediamtx_linux_arm64v8.tar.gz"
    echo "  RPi 3/Zero (32-bit): mediamtx_linux_armv7.tar.gz"
    echo ""
    echo "Extract and place the 'mediamtx' binary here: $(pwd)/mediamtx"
    echo "Then: chmod +x mediamtx"
    exit 1
fi

DEVICE_IP=$(hostname -I | awk '{print $1}')
STREAM_URL="rtsp://${DEVICE_IP}:${RTSP_PORT}/stream"

echo "=== RPi Stream ==="
echo "Camera:  $CAMERA_MODE"
echo "Res:     ${WIDTH}x${HEIGHT} @ ${FPS} fps"
echo "URL:     $STREAM_URL"
echo ""
echo "Set in config.yaml on the laptop:"
echo "  stream:"
echo "    source: \"$STREAM_URL\""
echo ""

./mediamtx &
MTX_PID=$!
sleep 1

cleanup() {
    kill "$MTX_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

if [ "$CAMERA_MODE" = "picam" ]; then
    echo "[stream] Pi Camera → RTSP via libcamera-vid + ffmpeg"
    libcamera-vid -n -t 0 \
        --width "$WIDTH" --height "$HEIGHT" \
        --framerate "$FPS" --inline -o - | \
    ffmpeg -f h264 -r "$FPS" -i pipe: \
        -c:v copy -f rtsp -rtsp_transport tcp \
        "rtsp://localhost:${RTSP_PORT}/stream"
else
    echo "[stream] USB webcam ($DEVICE) → RTSP via ffmpeg"
    ffmpeg -f v4l2 -input_format mjpeg -framerate "$FPS" -video_size "${WIDTH}x${HEIGHT}" \
        -i "$DEVICE" \
        -c:v libx264 -preset ultrafast -tune zerolatency \
        -f rtsp -rtsp_transport tcp \
        "rtsp://localhost:${RTSP_PORT}/stream"
fi
