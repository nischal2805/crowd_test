#!/usr/bin/env python3
"""
Low-latency MJPEG HTTP streaming server for Raspberry Pi.

Replaces the mediamtx + ffmpeg RTSP stack with a simple HTTP multipart stream,
giving ~100-300 ms end-to-end latency instead of 10+ seconds.

Usage on the RPi
----------------
  # Pi Camera Module (default):
  python3 stream_rpi.py

  # USB webcam (index 0):
  python3 stream_rpi.py --source 0

  # Custom resolution / quality:
  python3 stream_rpi.py --width 1280 --height 720 --fps 20 --quality 70

Endpoints
---------
  http://<RPi_IP>:8080/stream    — MJPEG stream (use in img tag or cv2.VideoCapture)
  http://<RPi_IP>:8080/snapshot  — single JPEG snapshot
  http://<RPi_IP>:8080/health    — {"status":"ok"}

Laptop config.yaml
------------------
  stream:
    source: "http://<RPi_IP>:8080/stream"

Requirements on RPi
-------------------
  sudo apt install python3-picamera2 python3-opencv   # preferred (system packages)
  # OR:  pip install picamera2 opencv-python
"""

import argparse
import logging
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("mjpeg")

# ── shared latest-frame store ─────────────────────────────────────────────────
_frame: bytes = b""
_frame_lock = threading.Lock()


def _push_frame(jpeg: bytes) -> None:
    global _frame
    with _frame_lock:
        _frame = jpeg


def _latest_frame() -> bytes:
    with _frame_lock:
        return _frame


# ── HTTP handler ──────────────────────────────────────────────────────────────

BOUNDARY = b"jpgboundary"


class MJPEGHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/stream", "/video", "/mjpeg"):
            self._serve_stream()
        elif self.path == "/snapshot":
            self._serve_snapshot()
        elif self.path == "/health":
            self._send_json(b'{"status":"ok"}')
        else:
            self.send_error(404)

    # ── stream ────────────────────────────────────────────────────────────────

    def _serve_stream(self):
        self.send_response(200)
        self.send_header(
            "Content-Type",
            f"multipart/x-mixed-replace; boundary={BOUNDARY.decode()}",
        )
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Connection", "close")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        log.info("Client connected: %s", self.client_address[0])
        interval = 1.0 / self.server.fps
        try:
            while True:
                t = time.monotonic()
                jpg = _latest_frame()
                if jpg:
                    part = (
                        b"--" + BOUNDARY + b"\r\n"
                        b"Content-Type: image/jpeg\r\n"
                        b"Content-Length: " + str(len(jpg)).encode() + b"\r\n\r\n"
                        + jpg + b"\r\n"
                    )
                    self.wfile.write(part)
                    self.wfile.flush()
                elapsed = time.monotonic() - t
                spare = interval - elapsed
                if spare > 0:
                    time.sleep(spare)
        except (BrokenPipeError, ConnectionResetError, OSError):
            log.info("Client disconnected: %s", self.client_address[0])

    # ── snapshot ──────────────────────────────────────────────────────────────

    def _serve_snapshot(self):
        jpg = _latest_frame()
        if not jpg:
            self.send_error(503, "No frame available yet")
            return
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(jpg)))
        self.end_headers()
        self.wfile.write(jpg)

    # ── helpers ───────────────────────────────────────────────────────────────

    def _send_json(self, body: bytes):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass  # suppress per-request access logs


class _ThreadedServer(ThreadingMixIn, HTTPServer):
    """Handles each client in its own thread so one slow reader can't stall others."""
    daemon_threads = True


# ── capture backends ──────────────────────────────────────────────────────────

def _capture_picamera2(width: int, height: int, fps: int, quality: int):
    """Capture using the Pi Camera Module via picamera2."""
    import cv2
    from picamera2 import Picamera2

    cam = Picamera2()
    cam.configure(
        cam.create_video_configuration(
            main={"size": (width, height), "format": "RGB888"},
            controls={"FrameRate": fps},
        )
    )
    cam.start()
    log.info("picamera2: %dx%d @ %d fps  quality=%d", width, height, fps, quality)
    enc = [cv2.IMWRITE_JPEG_QUALITY, quality]
    try:
        while True:
            frame = cam.capture_array()
            ok, buf = cv2.imencode(".jpg", frame, enc)
            if ok:
                _push_frame(buf.tobytes())
    finally:
        cam.stop()


def _capture_opencv(source, width: int, height: int, fps: int, quality: int):
    """Capture using OpenCV (USB webcam, /dev/videoN, or any cv2-supported source)."""
    import cv2

    cap = cv2.VideoCapture(source)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    cap.set(cv2.CAP_PROP_FPS, fps)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open camera source: {source!r}")
    log.info("cv2 capture: src=%s  %dx%d @ %d fps  quality=%d", source, width, height, fps, quality)
    enc = [cv2.IMWRITE_JPEG_QUALITY, quality]
    interval = 1.0 / fps
    while True:
        t = time.monotonic()
        ret, frame = cap.read()
        if not ret:
            log.warning("Frame capture failed — retrying in 100 ms")
            time.sleep(0.1)
            continue
        ok, buf = cv2.imencode(".jpg", frame, enc)
        if ok:
            _push_frame(buf.tobytes())
        spare = interval - (time.monotonic() - t)
        if spare > 0:
            time.sleep(spare)


# ── entry point ───────────────────────────────────────────────────────────────

def main():
    ap = argparse.ArgumentParser(description="RPi low-latency MJPEG streaming server")
    ap.add_argument("--host", default="0.0.0.0", help="Bind address")
    ap.add_argument("--port", type=int, default=8080, help="HTTP port (default: 8080)")
    ap.add_argument("--width", type=int, default=640, help="Frame width (default: 640)")
    ap.add_argument("--height", type=int, default=480, help="Frame height (default: 480)")
    ap.add_argument("--fps", type=int, default=20, help="Target FPS (default: 20)")
    ap.add_argument(
        "--quality", type=int, default=75,
        help="JPEG quality 1-100 (default: 75 — good balance of size vs clarity)",
    )
    ap.add_argument(
        "--source", default="picamera2",
        help="Camera source: 'picamera2' (default) | USB index '0','1',... | '/dev/videoN'",
    )
    args = ap.parse_args()

    # Start capture thread
    if args.source == "picamera2":
        cap_fn = lambda: _capture_picamera2(args.width, args.height, args.fps, args.quality)
    else:
        try:
            src = int(args.source)
        except ValueError:
            src = args.source
        cap_fn = lambda: _capture_opencv(src, args.width, args.height, args.fps, args.quality)

    threading.Thread(target=cap_fn, daemon=True, name="capture").start()

    # Start HTTP server
    server = _ThreadedServer((args.host, args.port), MJPEGHandler)
    server.fps = args.fps

    rpi_ip = "<RPi_IP>"
    try:
        import socket
        # Connect a UDP socket (no data sent) to force the OS to pick the
        # correct outbound interface — far more reliable than gethostbyname()
        # which often resolves to 127.0.0.1 on Raspberry Pi OS.
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        rpi_ip = s.getsockname()[0]
        s.close()
    except Exception:
        pass

    log.info("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    log.info("MJPEG stream :  http://%s:%d/stream", rpi_ip, args.port)
    log.info("Snapshot     :  http://%s:%d/snapshot", rpi_ip, args.port)
    log.info("Set config.yaml on the laptop:")
    log.info("  stream:")
    log.info("    source: \"http://%s:%d/stream\"", rpi_ip, args.port)
    log.info("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("Shutting down")
        server.shutdown()


if __name__ == "__main__":
    main()
