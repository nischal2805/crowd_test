from typing import List, Optional

from pydantic import BaseModel, Field


class CrowdData(BaseModel):
    timestamp: str
    crowd_count: int = Field(..., ge=0)
    density_grid: List[List[int]]
    frame_width: int
    frame_height: int
    detection_source: str = "yolo"
    lat: Optional[float] = None
    lon: Optional[float] = None


class AlertData(BaseModel):
    timestamp: str
    person_id: str
    alert_type: str
    bbox: List[float]
    confidence: float
    lat: Optional[float] = None
    lon: Optional[float] = None


class StreamSourceBody(BaseModel):
    source: str
