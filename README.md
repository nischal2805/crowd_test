# Crowd Monitor

Real-time crowd monitoring — YOLOv8n-pose + ByteTrack + fall detection.

## Architecture

```
┌─────────────────────────────────────┐
│   RPi or Jetson  (streaming only)   │
│                                     │
│   stream_rpi.sh / stream_jetson.sh  │
│   mediamtx  (RTSP server)           │
│   libcamera-vid / ffmpeg / GStreamer │
│   → rtsp://DEVICE_IP:8554/stream    │
└─────────────────────────────────────┘
                   │  RTSP
                   ▼
┌─────────────────────────────────────┐
│          Laptop  (everything)       │
│                                     │
│  detection/pipeline.py              │
│    reads RTSP stream                │
│    YOLOv8n-pose + ByteTrack         │
│    fall detector (3-condition gate) │
│         ↓  HTTP POST                │
│  backend/main.py  (FastAPI :8000)   │
│         ↓  poll every 2 s           │
│  frontend/  (React :5173)           │
└─────────────────────────────────────┘
```

RPi/Jetson only streams raw video. All detection, backend, and dashboard run on the laptop.

---

## Quick start

### Step 1 — Start the stream on RPi or Jetson

#### Raspberry Pi

Install prerequisites:

```bash
sudo apt install ffmpeg libcamera-apps
```

Download mediamtx (single binary, no deps) from https://github.com/bluenviron/mediamtx/releases and place it in the `crowd-monitor/` directory:

- RPi 4/5 (64-bit OS): `mediamtx_linux_arm64v8.tar.gz`
- RPi 3/Zero (32-bit OS): `mediamtx_linux_armv7.tar.gz`

```bash
chmod +x mediamtx stream_rpi.sh

# Pi Camera Module (default)
./stream_rpi.sh

# USB webcam instead
CAMERA_MODE=usb ./stream_rpi.sh

# Custom resolution/fps
WIDTH=640 HEIGHT=480 FPS=10 ./stream_rpi.sh
```

#### Jetson

```bash
sudo apt install ffmpeg    # USB mode only; CSI uses GStreamer from JetPack
```

Download `mediamtx_linux_arm64v8.tar.gz` and place `mediamtx` in `crowd-monitor/`:

```bash
chmod +x mediamtx stream_jetson.sh

# USB webcam (default)
./stream_jetson.sh

# CSI camera (requires GStreamer + nvarguscamerasrc from JetPack)
CAMERA_MODE=csi ./stream_jetson.sh
```

Both scripts print the stream URL at startup:

```
URL:  rtsp://192.168.1.100:8554/stream

Set in config.yaml on the laptop:
  stream:
    source: "rtsp://192.168.1.100:8554/stream"
```

Note this URL.

---

### Step 2 — Set up the laptop

**Prerequisites:** Python 3.10+, Node 18+, pip.

```bash
cd crowd-monitor
pip install -r requirements.txt
```

Edit `config.yaml` — set `stream.source` to the URL from Step 1:

```yaml
stream:
  source: "rtsp://192.168.1.100:8554/stream"   # ← your RPi/Jetson IP here
```

#### Linux / Mac

```bash
chmod +x run_local.sh
./run_local.sh
```

#### Windows

```bat
run_local.bat
```

This starts all three services:

| Service | Port | What it does |
|---------|------|--------------|
| FastAPI backend | 8000 | stores crowd data and alerts |
| Detection pipeline | — | reads RTSP, runs YOLO + ByteTrack + fall detection, posts to backend |
| React frontend | 5173 | live dashboard (crowd count, heatmap, alert feed) |

Open `http://localhost:5173`.

---

## Running manually (three terminals)

### Terminal 1 — backend

```bash
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

### Terminal 2 — detection pipeline

```bash
CROWD_CONFIG=config.yaml python detection/pipeline.py
```

### Terminal 3 — frontend

```bash
cd frontend
npm install
VITE_BACKEND_URL=localhost npm run dev
```

---

## Configuration (`config.yaml`)

```yaml
stream:
  source: "rtsp://RPI_IP:8554/stream"  # RTSP URL from stream_rpi.sh / stream_jetson.sh
  width: 1280
  height: 720
  fps_limit: 15          # process at most N frames per second
  display: false         # true = show local debug window with bbox/ID overlays

detection:
  model_pose: yolov8n-pose.pt   # downloaded automatically on first run
  confidence: 0.4
  device: cpu            # cpu | cuda | mps
  tracker: bytetrack.yaml

fall_detection:
  aspect_ratio_threshold: 1.3   # bbox width/height ratio to flag horizontal
  vertical_angle_threshold: 60  # shoulder→hip angle from vertical (degrees)
  head_below_hip: true          # nose.y must exceed avg hip.y
  confirmation_frames: 8        # consecutive frames required before alert fires

density:
  grid_rows: 3
  grid_cols: 3

api:
  backend_url: "http://localhost:8000"
  crowd_post_interval_seconds: 2
  alert_cooldown_seconds: 10    # per-person cooldown between repeat alerts
```

Override config file at runtime:

```bash
CROWD_CONFIG=my_custom.yaml python detection/pipeline.py
```

---

## Fall detection logic

Three conditions must all hold for `confirmation_frames` (default 8) consecutive frames:

1. **Horizontal bbox** — `width / height > aspect_ratio_threshold` (1.3)
2. **Head below hips** — `nose.y > avg(left_hip.y, right_hip.y)` (y increases downward)
3. **Body angle** — shoulder→hip vector angle from vertical `> vertical_angle_threshold` (60°)

Keypoints below confidence 0.3 are ignored (the condition fails). Per-person cooldown (`alert_cooldown_seconds`, default 10 s) prevents duplicate alerts for the same tracked ID.

---

## API endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/status` | health check |
| POST | `/api/crowd-data` | ingest crowd snapshot from pipeline |
| GET | `/api/crowd-data/latest` | latest crowd snapshot |
| POST | `/api/alerts` | ingest fall alert from pipeline |
| GET | `/api/alerts?last=N` | alert history (all or last N) |

---

## Running tests

```bash
pip install pytest httpx pytest-mock
pytest tests/ -v
```

---

## File structure

```
crowd-monitor/
├── detection/
│   ├── pipeline.py        # RTSP → YOLO → ByteTrack → fall → API post
│   ├── fall_detector.py   # 3-condition gate, confirmation frames, cooldown
│   └── utils.py           # zone grid, cv2 draw helpers
├── api/
│   └── client.py          # background thread: POSTs crowd + alerts
├── backend/
│   ├── main.py            # FastAPI, 5 endpoints, in-memory storage
│   └── models.py          # Pydantic schemas (lat/lon placeholder fields)
├── frontend/
│   ├── src/
│   │   ├── App.jsx        # polling, crowd count, connection status
│   │   └── components/
│   │       ├── DensityGrid.jsx   # 3×3 heatmap
│   │       └── AlertFeed.jsx     # fall alert list
│   └── vite.config.js     # proxies /api → localhost:8000
├── tests/                 # pytest — one file per module
├── config.yaml            # laptop config — edit stream.source here
├── config.jetson.yaml     # reference only (Jetson no longer runs detection)
├── stream_rpi.sh          # RPi: start RTSP stream (picam or USB)
├── stream_jetson.sh       # Jetson: start RTSP stream (USB or CSI)
├── run_local.sh           # Laptop (Linux/Mac): backend + pipeline + frontend
└── run_local.bat          # Laptop (Windows): backend + pipeline + frontend
```

---

## Next steps

- GPS / MAVLink — `lat`/`lon` fields already in Pydantic models
- WebSocket push instead of polling
- Alert persistence (SQLite / Postgres)
- Multi-camera support
