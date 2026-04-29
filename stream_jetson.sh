#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# stream_jetson.sh  —  start RTSP video stream from Jetson (no detection here)
#
# Prerequisites:
#   - mediamtx binary in this directory
#     Download: https://github.com/bluenviron/mediamtx/releases
#       Jetson (arm64): mediamtx_linux_arm64v8.tar.gz
#     Extract and place 'mediamtx' here.
#   - USB mode: ffmpeg  (sudo apt install ffmpeg)
#   - CSI mode: GStreamer + nvarguscamerasrc (included with JetPack)
#
# Env vars (all optional):
#   CAMERA_MODE  usb | csi     (default: usb)
#   DEVICE       /dev/video0   (usb mode only, default: /dev/video0)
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

if [ ! -f "./mediamtx" ]; then
    echo "ERROR: mediamtx not found in $(pwd)"
    echo ""
    echo "Download from: https://github.com/bluenviron/mediamtx/releases"
    echo "  Jetson (arm64): mediamtx_linux_arm64v8.tar.gz"
    echo ""
    echo "Extract and place the 'mediamtx' binary here: $(pwd)/mediamtx"
    echo "Then: chmod +x mediamtx"
    exit 1
fi

DEVICE_IP=$(hostname -I | awk '{print $1}')
STREAM_URL="rtsp://${DEVICE_IP}:${RTSP_PORT}/stream"

echo "=== Jetson Stream (video only — detection runs on laptop) ==="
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

if [ "$CAMERA_MODE" = "csi" ]; then
    echo "[stream] CSI camera → RTSP via GStreamer (nvarguscamerasrc)"
    gst-launch-1.0 -e \
        nvarguscamerasrc ! \
        "video/x-raw(memory:NVMM),width=${WIDTH},height=${HEIGHT},framerate=${FPS}/1" ! \
        nvvidconv ! "video/x-raw,format=BGRx" ! \
        videoconvert ! "video/x-raw,format=BGR" ! \
        x264enc speed-preset=ultrafast tune=zerolatency ! \
        "video/x-h264,stream-format=byte-stream" ! \
        rtspclientsink location="rtsp://localhost:${RTSP_PORT}/stream"
else
    echo "[stream] USB webcam ($DEVICE) → RTSP via ffmpeg"
    ffmpeg -f v4l2 -framerate "$FPS" -video_size "${WIDTH}x${HEIGHT}" \
        -i "$DEVICE" \
        -c:v libx264 -preset ultrafast -tune zerolatency \
        -f rtsp -rtsp_transport tcp \
        "rtsp://localhost:${RTSP_PORT}/stream"
fi
