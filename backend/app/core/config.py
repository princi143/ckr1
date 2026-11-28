"""Central configuration for CHAKRAVYUH backend.

All paths are resolved relative to this file so the app works no matter
what directory it's launched from (important for the PowerShell /
VS Code "Run" button workflow on Windows).
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# backend/app/core/config.py -> backend/app -> backend
BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_DIR / ".env")  # no-op if the file doesn't exist
APP_DIR = BACKEND_DIR / "app"
STATIC_DIR = APP_DIR / "static"
UPLOADS_DIR = STATIC_DIR / "uploads"
VIDEO_UPLOADS_DIR = UPLOADS_DIR / "videos"
FACE_UPLOADS_DIR = UPLOADS_DIR / "faces"
PROCESSED_DIR = STATIC_DIR / "processed"
MODELS_DIR = APP_DIR / "models"
DB_PATH = BACKEND_DIR / "chakravyuh.db"

for d in (STATIC_DIR, UPLOADS_DIR, VIDEO_UPLOADS_DIR, FACE_UPLOADS_DIR, PROCESSED_DIR, MODELS_DIR):
    d.mkdir(parents=True, exist_ok=True)

DATABASE_URL = f"sqlite:///{DB_PATH}"

# Model assets (downloaded on first run if missing — see core/model_assets.py)
HAND_LANDMARKER_MODEL_PATH = MODELS_DIR / "hand_landmarker.task"
HAND_LANDMARKER_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/latest/hand_landmarker.task"
)
YOLO_MODEL_NAME = "yolov8n.pt"  # auto-downloaded by ultralytics on first use

# As of opencv-python/opencv-contrib-python 5.x, Haar cascade XML files are
# NO LONGER bundled inside the pip wheel (cv2.data.haarcascades now points at
# an empty directory). We fetch the standard frontal-face cascade from
# OpenCV's own GitHub repo on first run and cache it locally instead.
FACE_CASCADE_PATH = MODELS_DIR / "haarcascade_frontalface_default.xml"
FACE_CASCADE_URL = (
    "https://raw.githubusercontent.com/opencv/opencv/4.x/data/haarcascades/"
    "haarcascade_frontalface_default.xml"
)

# CORS — the Vite dev server defaults to 5173; add 3000 as a fallback.
ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

# Detection tuning
PERSON_CONFIDENCE_THRESHOLD = float(os.environ.get("CKR_PERSON_CONF", "0.45"))
FACE_MATCH_CONFIDENCE_THRESHOLD = float(os.environ.get("CKR_FACE_CONF", "70.0"))  # LBPH: lower = better match
GESTURE_MIN_DETECTION_CONFIDENCE = float(os.environ.get("CKR_GESTURE_CONF", "0.6"))
VIDEO_ANALYSIS_SAMPLE_EVERY_N_FRAMES = int(os.environ.get("CKR_VIDEO_SAMPLE_N", "5"))

APP_NAME = "CHAKRAVYUH"
APP_VERSION = "2.0.0"
