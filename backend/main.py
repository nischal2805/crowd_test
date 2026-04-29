import os
from collections import deque
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.models import AlertData, CrowdData, StreamSourceBody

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

