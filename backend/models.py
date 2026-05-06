from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class CrowdData(BaseModel):
    timestamp: str
    crowd_count: int = Field(..., ge=0)
    density_grid: List[List[int]]
    frame_width: int
    frame_height: int
    detection_source: str = "yolo"
    lat: Optional[float] = None
    lon: Optional[float] = None

    @field_validator("density_grid")
    @classmethod
    def grid_must_be_valid(cls, v: List[List[int]]) -> List[List[int]]:
        if not v or not v[0]:
            raise ValueError("density_grid must be a non-empty rectangular grid")
        row_len = len(v[0])
        for row in v:
            if len(row) != row_len:
                raise ValueError("density_grid rows must all have the same length")
            if any(c < 0 for c in row):
                raise ValueError("density_grid values must be non-negative integers")
        return v


class AlertData(BaseModel):
    timestamp: str
    person_id: str
    alert_type: str
    bbox: List[float]
    confidence: float = Field(..., ge=0.0, le=1.0)
    lat: Optional[float] = None
    lon: Optional[float] = None

    @field_validator("bbox")
    @classmethod
    def bbox_must_have_four_elements(cls, v: List[float]) -> List[float]:
        if len(v) != 4:
            raise ValueError("bbox must have exactly 4 elements [x1, y1, x2, y2]")
        return v


class StreamSourceBody(BaseModel):
    source: str
