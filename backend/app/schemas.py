"""Pydantic request/response models shared across routers."""
from __future__ import annotations

import datetime as dt
from typing import Any, Optional

from pydantic import BaseModel, Field


# ---------- Zones ----------
class ZoneCreate(BaseModel):
    name: str
    points: list[tuple[float, float]] = Field(..., min_length=3)
    camera_source: str = "default"


class ZoneOut(BaseModel):
    id: int
    name: str
    points: list[tuple[float, float]]
    camera_source: str
    is_active: bool
    created_at: dt.datetime

    class Config:
        from_attributes = True


# ---------- Events ----------
class EventOut(BaseModel):
    id: int
    module: str
    event_type: str
    severity: str
    message: str
    zone_id: Optional[int] = None
    source: Optional[str] = None
    snapshot_path: Optional[str] = None
    created_at: dt.datetime

    class Config:
        from_attributes = True


# ---------- Frame analysis (generic request body for REST frame endpoints) ----------
class FrameRequest(BaseModel):
    image_base64: str
    source: str = "webcam-0"


class GestureFrameResult(BaseModel):
    hand_index: int
    handedness: str
    gesture_key: str
    gesture_label: str
    confidence: float
    landmarks: list[list[float]]


class GestureResponse(BaseModel):
    results: list[GestureFrameResult]


class PersonBoxResult(BaseModel):
    box_xyxy: tuple[float, float, float, float]
    confidence: float
    foot_point: tuple[float, float]
    zone_ids_violated: list[int]


class DetectionResponse(BaseModel):
    people: list[PersonBoxResult]
    zones_checked: list[int]


class FaceBoxResult(BaseModel):
    box_xywh: tuple[int, int, int, int]
    label_id: Optional[int]
    name: Optional[str]
    confidence: float
    is_authorized: bool


class PersonnelIdentifyResponse(BaseModel):
    faces: list[FaceBoxResult]


# ---------- Personnel ----------
class PersonnelOut(BaseModel):
    id: int
    name: str
    role: Optional[str]
    badge_id: Optional[str]
    label_id: int
    photo_count: int
    is_active: bool
    created_at: dt.datetime

    class Config:
        from_attributes = True


# ---------- Video jobs ----------
class VideoJobOut(BaseModel):
    id: int
    original_filename: str
    status: str
    progress: float
    total_frames: int
    processed_frames: int
    fps: float
    duration_seconds: float
    summary_json: Optional[str]
    processed_video_path: Optional[str]
    error_message: Optional[str]
    created_at: dt.datetime
    completed_at: Optional[dt.datetime]

    class Config:
        from_attributes = True


# ---------- Coverage reliability (module 5) ----------
class CoverageCellResult(BaseModel):
    row: int
    col: int
    score: float
    state: str
    persistent: bool
    since_s: float


class CoverageZoneReliability(BaseModel):
    zone_id: int
    name: str
    reliability: float
    state: str


class CoverageMotionRegion(BaseModel):
    box_xyxy: tuple[float, float, float, float]
    classification: str
    reason: str


class CoverageMetrics(BaseModel):
    blur_variance: float
    brightness: float
    contrast: float
    edge_density: float
    entropy: float
    frame_delta: float
    scene_change: float
    frozen: bool


class CoverageResponse(BaseModel):
    score: float
    state: str
    metrics: CoverageMetrics
    grid: dict[str, int]
    cells: list[CoverageCellResult]
    zone_reliability: list[CoverageZoneReliability]
    motion_regions: list[CoverageMotionRegion]
    note: str


# ---------- Dashboard ----------
class DashboardSummary(BaseModel):
    total_events_today: int
    active_zones: int
    enrolled_personnel: int
    recent_critical_events: list[EventOut]
    modules_status: dict[str, Any]
