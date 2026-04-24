from collections import deque
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.models import AlertData, CrowdData

app = FastAPI(title="Crowd Monitor API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_crowd_history: deque = deque(maxlen=100)
_alerts = []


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

