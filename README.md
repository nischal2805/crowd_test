# Crowd Monitor

Real-time crowd monitoring — YOLOv8n-pose + ByteTrack + fall detection.

## Architecture (what runs where)

```
┌─────────────────────────────────┐     ┌──────────────────────────────┐
│         JETSON (headless)       │     │       LAPTOP (your PC)       │
│                                 │     │                              │
│  detection/pipeline.py          │     │  frontend/  (React + Vite)   │
│    YOLOv8-pose + ByteTrack      │     │    npm run dev               │
│    fall detector                │     │    → http://localhost:5173   │
│         ↓                       │     │                              │
│  backend/main.py (FastAPI)      │◄────│  /api/* proxied to Jetson    │
│    http://10.30.157.240:8000    │     │                              │
└─────────────────────────────────┘     └──────────────────────────────┘
```

**Jetson runs:** backend API + detection pipeline (headless, no display needed)
**Laptop runs:** React dashboard (polls Jetson backend via Vite proxy)

---

## Jetson setup

### 1. Create virtual environment

```bash
cd ~/crowd-monitor

# --system-site-packages lets venv inherit system OpenCV + PyTorch (installed by JetPack)
python3 -m venv venv --system-site-packages
source venv/bin/activate
```

### 2. Install PyTorch (NVIDIA JetPack wheel — NOT pip torch)

```bash
# JetPack 5.x (Python 3.8) — get exact URL from https://developer.nvidia.com/embedded/downloads
pip install torch-1.14.0a0+44dac51c.nv23.01-cp38-cp38-linux_aarch64.whl

# JetPack 6.x (Python 3.10) — same page, different wheel
```

Skip this if JetPack already installed PyTorch at the system level (it will be visible via `--system-site-packages`).

### 3. Install OpenCV (system build — has GStreamer + V4L2)

```bash
sudo apt install python3-opencv
# Do NOT pip install opencv-python — it lacks GStreamer/hardware support on Jetson
```

### 4. Install remaining Python deps

```bash
pip install ultralytics requests fastapi "uvicorn[standard]" pyyaml numpy
```

### 5. Configure for headless + CUDA

Edit `config.jetson.yaml`:

```yaml
stream:
  source: 0          # 0 = CSI/USB cam, or "rtsp://drone-ip:port/stream"
  display: false     # headless — no monitor on Jetson

detection:
  device: cuda       # use Jetson GPU
```

### 6. Run on Jetson

```bash
source venv/bin/activate
chmod +x run_jetson.sh
./run_jetson.sh
```

This starts **only** the FastAPI backend and detection pipeline. No Node, no npm, no frontend.

---

## Laptop setup (frontend only)

```bat
REM Windows — default Jetson IP 10.30.157.240
run_frontend.bat

REM or pass a different IP
run_frontend.bat 192.168.1.50
```

```bash
# Linux / Mac
JETSON_IP=10.30.157.240 ./run_frontend.sh
```

Open `http://localhost:5173` — Vite proxies all `/api/*` calls to the Jetson.

---

## Running everything manually (three terminals)

```bash
# ── JETSON: Terminal 1 — backend ──────────────────────────────────────────
source venv/bin/activate
uvicorn backend.main:app --host 0.0.0.0 --port 8000

# ── JETSON: Terminal 2 — pipeline ─────────────────────────────────────────
source venv/bin/activate
CROWD_CONFIG=config.jetson.yaml python detection/pipeline.py

# ── LAPTOP: Terminal 3 — frontend ─────────────────────────────────────────
cd crowd-monitor/frontend
npm install
VITE_BACKEND_URL=10.30.157.240 npm run dev
```

---

## Running tests (on Jetson or laptop)

```bash
cd crowd-monitor
source venv/bin/activate          # on Jetson
pip install pytest httpx pytest-mock
pytest tests/ -v
```

---

## Configuration

| File | Use |
|------|-----|
| `config.yaml` | Local / CPU / webcam |
| `config.jetson.yaml` | Jetson / CUDA / drone stream (headless) |

Override at runtime:

```bash
CROWD_CONFIG=config.jetson.yaml python detection/pipeline.py
```

---

## Fall detection logic

Three conditions must all be true for N consecutive frames (`confirmation_frames: 8`):

1. **Horizontal bbox** — `width / height > 1.3`
2. **Head below hips** — `nose.y > avg(left_hip.y, right_hip.y)` (y↓ in image)
3. **Body angle** — shoulder→hip vector angle from vertical `> 60°`

Keypoints below confidence 0.3 are ignored. Per-person cooldown (10s) prevents duplicate alerts.

---

## API endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/status` | health check |
| POST | `/api/crowd-data` | crowd snapshot from pipeline |
| GET | `/api/crowd-data/latest` | last snapshot |
| POST | `/api/alerts` | fall alert from pipeline |
| GET | `/api/alerts?last=N` | all alerts |

---

## File structure

```
crowd-monitor/
├── detection/
│   ├── pipeline.py        # stream → YOLO → ByteTrack → fall → API post
│   ├── fall_detector.py   # 3-condition gate, confirmation frames, cooldown
│   └── utils.py           # zone grid + cv2 draw helpers
├── api/
│   └── client.py          # background thread: POSTs crowd + alerts to backend
├── backend/
│   ├── main.py            # FastAPI, 5 endpoints, in-memory storage
│   └── models.py          # Pydantic schemas (lat/lon placeholder fields)
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   └── components/
│   │       ├── DensityGrid.jsx   # 3×3 heatmap
│   │       └── AlertFeed.jsx     # fall alert list
│   ├── vite.config.js            # proxies /api → Jetson
│   └── package.json
├── tests/                 # pytest — one file per module
├── config.yaml            # local / CPU
├── config.jetson.yaml     # Jetson / CUDA / headless
├── requirements.txt       # local pip
├── requirements-jetson.txt
├── run_jetson.sh          # Jetson: backend + pipeline only
├── run_frontend.sh        # Laptop (Linux/Mac): React dev server
└── run_frontend.bat       # Laptop (Windows): React dev server
```

---

## Next steps (out of scope)

- GPS / MAVLink — schemas already have `lat`/`lon` placeholder fields
- WebSocket push instead of polling
- Alert persistence (SQLite / Postgres)
- Multi-camera support
# crowd_test
