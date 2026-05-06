import os
from collections import deque
from typing import Optional
import math

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

try:
    from backend.models import AlertData, CrowdData, StreamSourceBody
except ModuleNotFoundError:
    from models import AlertData, CrowdData, StreamSourceBody

app = FastAPI(title="Crowd Monitor API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_crowd_history: deque = deque(maxlen=100)
_alerts = []

_SOURCE_FILE = ".stream_source"
_stream_config: dict = {"source": ""}
if os.path.exists(_SOURCE_FILE):
    with open(_SOURCE_FILE) as _f:
        _stream_config["source"] = _f.read().strip()


@app.get("/api/status")
def status():
    return {"status": "ok"}


@app.post("/api/crowd-data")
def post_crowd_data(data: CrowdData):
    _crowd_history.append(data)
    return {"ok": True}


@app.get("/api/crowd-data/latest")
def get_latest_crowd_data():
    if not _crowd_history:
        raise HTTPException(status_code=404, detail="No data yet")
    return _crowd_history[-1]


@app.get("/api/analytics")
def get_analytics():
    if len(_crowd_history) < 2:
        raise HTTPException(status_code=404, detail="Not enough data")

    counts = [d.crowd_count for d in _crowd_history]
    recent = counts[-10:]
    current = counts[-1]

    # Linear regression slope over last 10 samples → persons-per-sample trend
    n = len(recent)
    xs = list(range(n))
    x_mean = sum(xs) / n
    y_mean = sum(recent) / n
    num = sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, recent))
    den = sum((x - x_mean) ** 2 for x in xs) or 1
    slope = num / den

    expected = max(0, round(current + slope * 10))

    latest = _crowd_history[-1]
    grid_flat = [c for row in latest.density_grid for c in row]
    g_mean = sum(grid_flat) / len(grid_flat) if grid_flat else 0
    g_std = (
        math.sqrt(sum((x - g_mean) ** 2 for x in grid_flat) / len(grid_flat))
        if grid_flat else 0
    )

    max_per_cell = 10
    density_score = min(100, (current / max(1, len(grid_flat))) / max_per_cell * 100)
    unevenness = min(50, g_std * 10)
    congestion = round(min(100, density_score + unevenness))

    count_risk = min(40, current * 2)
    # Use abs(slope): a rapidly dispersing crowd is also a crush risk
    # (stampede / sudden movement), so penalise large magnitude in either direction.
    trend_risk = min(30, abs(slope) * 15)
    congestion_risk = congestion * 0.3
    crush_risk = round(min(100, count_risk + trend_risk + congestion_risk))

    if crush_risk < 25:
        risk_level = "LOW"
    elif crush_risk < 55:
        risk_level = "MODERATE"
    elif crush_risk < 75:
        risk_level = "HIGH"
    else:
        risk_level = "CRITICAL"

    return {
        "current_count": current,
        "expected_count": expected,
        "trend": round(slope, 2),
        "congestion_score": congestion,
        "crush_risk_index": crush_risk,
        "risk_level": risk_level,
        "recent_counts": recent,
    }


@app.post("/api/alerts")
def post_alert(alert: AlertData):
    _alerts.append(alert)
    return {"ok": True}


@app.get("/api/alerts")
def get_alerts(last: Optional[int] = None):
    data = [a.model_dump() for a in _alerts]
    if last is not None:
        data = data[-last:]
    return data


@app.get("/api/stream-source")
def get_stream_source():
    return _stream_config


@app.post("/api/stream-source")
def set_stream_source(body: StreamSourceBody):
    _stream_config["source"] = body.source
    with open(_SOURCE_FILE, "w") as f:
        f.write(body.source)
    return _stream_config


@app.get("/api/video_feed")
async def video_feed():
    """
    Proxy the MJPEG stream from the RPi through the backend.

    Allows the browser frontend to display the stream via a same-origin URL
    (/api/video_feed) without CORS issues, even when the RPi is on a different
    network segment than the browser.

    The frontend can also use the RPi URL directly in an <img> tag — MJPEG
    images are not subject to CORS restrictions — so this proxy is optional.
    """
    source = _stream_config.get("source", "")
    if not source:
        raise HTTPException(status_code=503, detail="No stream source configured")
    if not source.startswith("http://"):
        raise HTTPException(
            status_code=400,
            detail="Stream proxy only supports HTTP MJPEG sources (http://). "
                   "Set stream source to http://<RPi_IP>:8080/stream",
        )

    async def _proxy():
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream("GET", source) as resp:
                # Forward the multipart boundary from the upstream response
                async for chunk in resp.aiter_bytes(chunk_size=8192):
                    yield chunk

    # Forward the upstream Content-Type (includes the boundary parameter)
    async with httpx.AsyncClient(timeout=5) as probe:
        try:
            head = await probe.head(source)
            content_type = head.headers.get(
                "content-type", "multipart/x-mixed-replace; boundary=jpgboundary"
            )
        except Exception:
            content_type = "multipart/x-mixed-replace; boundary=jpgboundary"

    return StreamingResponse(
        _proxy(),
        media_type=content_type,
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "X-Accel-Buffering": "no",
        },
    )
