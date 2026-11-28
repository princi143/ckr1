"""Module 3 — CCTV video upload + intelligent video analysis.

Runs the person-detector (Module 2) and, optionally, the personnel verifier
(Module 4) over a sampled subset of frames from an uploaded video file,
builds an event timeline + summary stats, and writes an annotated copy of
the video (boxes + zone outlines drawn in) to the processed/ directory.

This is CPU-bound work, so the API layer runs `analyze_video_job` in a
background thread (via FastAPI's BackgroundTasks / asyncio.to_thread) and
the frontend polls job status / progress.
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Callable, Optional

import cv2
import numpy as np

from app.core.config import VIDEO_ANALYSIS_SAMPLE_EVERY_N_FRAMES
from app.modules.detection import ZoneDef, get_human_detector, point_in_polygon
from app.modules.personnel import get_personnel_verifier

logger = logging.getLogger("chakravyuh.video_analysis")

ZONE_COLOR = (0, 140, 255)  # copper-ish, BGR
BOX_COLOR_OK = (0, 200, 0)
BOX_COLOR_ALERT = (0, 0, 255)
BOX_COLOR_UNVERIFIED = (0, 165, 255)


def _draw_zones(frame, zones: list[ZoneDef]) -> None:
    h, w = frame.shape[:2]
    for zone in zones:
        pts = [(int(x * w), int(y * h)) for x, y in zone.points]
        if len(pts) >= 2:
            cv2.polylines(frame, [np.array(pts, dtype=np.int32)], True, ZONE_COLOR, 2)
            cv2.putText(frame, zone.name, pts[0], cv2.FONT_HERSHEY_SIMPLEX, 0.6, ZONE_COLOR, 2)


def analyze_video(
    input_path: Path,
    output_path: Path,
    zones: Optional[list[ZoneDef]] = None,
    run_face_id: bool = False,
    sample_every_n: int = VIDEO_ANALYSIS_SAMPLE_EVERY_N_FRAMES,
    on_progress: Optional[Callable[[int, int], None]] = None,
) -> dict:
    """Process a video file end-to-end. Returns a summary dict:
    {fps, total_frames, duration_seconds, events: [...], counts: {...}}
    """
    zones = zones or []
    detector = get_human_detector()
    verifier = get_personnel_verifier() if run_face_id else None

    cap = cv2.VideoCapture(str(input_path))
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video file: {input_path}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(output_path), fourcc, fps, (width, height))

    events: list[dict] = []
    max_people_seen = 0
    total_intrusions = 0
    total_unverified = 0
    frame_idx = 0
    last_detections = []
    last_faces = []
    start_time = time.time()

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break

            run_this_frame = frame_idx % max(1, sample_every_n) == 0
            if run_this_frame:
                last_detections = detector.detect(frame, zones=zones)
                last_faces = verifier.identify(frame) if verifier else []

                max_people_seen = max(max_people_seen, len(last_detections))
                timestamp_s = frame_idx / fps

                for det in last_detections:
                    if det.zone_ids_violated:
                        total_intrusions += 1
                        zone_names = [z.name for z in zones if z.id in det.zone_ids_violated]
                        events.append(
                            {
                                "frame": frame_idx,
                                "timestamp_s": round(timestamp_s, 2),
                                "type": "zone_intrusion",
                                "severity": "critical",
                                "message": f"Person detected in restricted zone(s): {', '.join(zone_names)}",
                                "confidence": round(det.confidence, 3),
                            }
                        )

                for face in last_faces:
                    if not face.is_authorized:
                        total_unverified += 1
                        events.append(
                            {
                                "frame": frame_idx,
                                "timestamp_s": round(timestamp_s, 2),
                                "type": "unverified_person",
                                "severity": "warning",
                                "message": "Unverified face detected (not in personnel registry)",
                                "confidence": round(face.confidence, 2),
                            }
                        )

            # Draw the most recent detections on every output frame (so the
            # annotated video doesn't flicker boxes on/off between sampled frames)
            _draw_zones(frame, zones)
            for det in last_detections:
                x1, y1, x2, y2 = [int(v) for v in det.box_xyxy]
                color = BOX_COLOR_ALERT if det.zone_ids_violated else BOX_COLOR_OK
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                cv2.putText(
                    frame, f"PERSON {det.confidence:.2f}", (x1, max(0, y1 - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2,
                )
            for face in last_faces:
                x, y, w, h = face.box_xywh
                color = BOX_COLOR_OK if face.is_authorized else BOX_COLOR_UNVERIFIED
                label = "AUTHORIZED" if face.is_authorized else "UNVERIFIED"
                cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
                cv2.putText(frame, label, (x, max(0, y - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

            writer.write(frame)
            frame_idx += 1
            if on_progress and total_frames:
                on_progress(frame_idx, total_frames)
    finally:
        cap.release()
        writer.release()

    elapsed = time.time() - start_time
    logger.info("Video analysis of %s finished in %.1fs (%d frames)", input_path, elapsed, frame_idx)

    return {
        "fps": fps,
        "total_frames": frame_idx,
        "duration_seconds": round(frame_idx / fps, 2) if fps else 0,
        "max_people_seen": max_people_seen,
        "total_intrusion_events": total_intrusions,
        "total_unverified_events": total_unverified,
        "events": events,
        "processing_seconds": round(elapsed, 2),
    }


def summary_to_json(summary: dict) -> str:
    return json.dumps(summary)
