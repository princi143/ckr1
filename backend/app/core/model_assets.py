"""Ensures large model assets exist locally, downloading them on first run.

Both assets are free, public, non-API-key model files:
  - hand_landmarker.task  (Google MediaPipe model zoo)
  - yolov8n.pt            (auto-downloaded by the `ultralytics` package itself
                            the first time YOLO("yolov8n.pt") is instantiated)

This module only has to worry about the MediaPipe one; ultralytics handles
its own download + local cache.
"""
from __future__ import annotations

import logging
import urllib.request
from pathlib import Path

from app.core.config import (
    FACE_CASCADE_PATH,
    FACE_CASCADE_URL,
    HAND_LANDMARKER_MODEL_PATH,
    HAND_LANDMARKER_MODEL_URL,
)

logger = logging.getLogger("chakravyuh.model_assets")


def _download(url: str, dest: Path, label: str) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    logger.info("Downloading %s (one-time)...", label)
    tmp_path = dest.with_suffix(dest.suffix + ".tmp")
    try:
        urllib.request.urlretrieve(url, tmp_path)
        tmp_path.rename(dest)
        logger.info("%s downloaded to %s", label, dest)
    except Exception as exc:  # noqa: BLE001
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise RuntimeError(
            f"Could not download {label} from {url}. Check your internet "
            f"connection, or manually download the file and place it at {dest}."
        ) from exc
    return dest


def ensure_face_cascade() -> Path:
    """Download the OpenCV Haar frontal-face cascade (no longer bundled in
    opencv-python/opencv-contrib-python 5.x wheels) if not already cached."""
    return _download(FACE_CASCADE_URL, FACE_CASCADE_PATH, "haarcascade_frontalface_default.xml")


def ensure_hand_landmarker_model() -> Path:
    """Download the MediaPipe HandLandmarker task bundle if not already cached."""
    return _download(HAND_LANDMARKER_MODEL_URL, HAND_LANDMARKER_MODEL_PATH, "hand_landmarker.task")
