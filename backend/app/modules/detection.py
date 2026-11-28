"""Module 2 — Human detection + restricted-zone intrusion alerts.

Uses a lightweight YOLOv8n (ultralytics) model filtered to the COCO
"person" class (class id 0). Zones are arbitrary polygons stored in
normalized (0-1) image coordinates so they stay valid across different
camera resolutions; intrusion is a point-in-polygon test on each detected
person's foot-point (bottom-center of their bounding box).
"""
from __future__ import annotations

import json
import threading
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
from ultralytics import YOLO

from app.core.config import PERSON_CONFIDENCE_THRESHOLD, YOLO_MODEL_NAME

COCO_PERSON_CLASS_ID = 0


@dataclass
class PersonDetection:
    box_xyxy: tuple[float, float, float, float]
    confidence: float
    foot_point: tuple[float, float]  # normalized (x, y)
    zone_ids_violated: list[int] = field(default_factory=list)


@dataclass
class ZoneDef:
    id: int
    name: str
    points: list[tuple[float, float]]  # normalized (x, y)


def point_in_polygon(point: tuple[float, float], polygon: list[tuple[float, float]]) -> bool:
    """Standard ray-casting point-in-polygon test."""
    x, y = point
    n = len(polygon)
    inside = False
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = polygon[i]
        xj, yj = polygon[j]
        intersects = ((yi > y) != (yj > y)) and (
            x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-9) + xi
        )
        if intersects:
            inside = not inside
        j = i
    return inside


class HumanDetector:
    """Wraps a YOLOv8n model for person detection + zone intrusion checks."""

    def __init__(self) -> None:
        self._model = YOLO(YOLO_MODEL_NAME)
        self._lock = threading.Lock()

    def detect(
        self,
        frame_bgr: np.ndarray,
        zones: Optional[list[ZoneDef]] = None,
        confidence: Optional[float] = None,
    ) -> list[PersonDetection]:
        conf_threshold = confidence if confidence is not None else PERSON_CONFIDENCE_THRESHOLD
        h, w = frame_bgr.shape[:2]
        zones = zones or []

        with self._lock:
            results = self._model.predict(
                frame_bgr,
                classes=[COCO_PERSON_CLASS_ID],
                conf=conf_threshold,
                verbose=False,
            )

        detections: list[PersonDetection] = []
        if not results:
            return detections

        boxes = results[0].boxes
        if boxes is None:
            return detections

        for box in boxes:
            xyxy = box.xyxy[0].tolist()
            conf = float(box.conf[0])
            x1, y1, x2, y2 = xyxy
            foot_x = ((x1 + x2) / 2.0) / w
            foot_y = y2 / h
            violated = [
                zone.id for zone in zones if point_in_polygon((foot_x, foot_y), zone.points)
            ]
            detections.append(
                PersonDetection(
                    box_xyxy=(x1, y1, x2, y2),
                    confidence=conf,
                    foot_point=(foot_x, foot_y),
                    zone_ids_violated=violated,
                )
            )
        return detections


_singleton: Optional[HumanDetector] = None
_singleton_lock = threading.Lock()


def get_human_detector() -> HumanDetector:
    global _singleton
    if _singleton is None:
        with _singleton_lock:
            if _singleton is None:
                _singleton = HumanDetector()
    return _singleton


def zones_from_db_rows(rows) -> list[ZoneDef]:
    out = []
    for row in rows:
        pts = [tuple(p) for p in json.loads(row.points_json)]
        out.append(ZoneDef(id=row.id, name=row.name, points=pts))
    return out
