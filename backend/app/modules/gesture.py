"""Module 1 — Hand gesture recognition.

Uses MediaPipe's modern Tasks API (`HandLandmarker`) to extract the 21
standard hand landmarks per detected hand, then classifies the hand SHAPE
into a small tactical signal vocabulary using a geometric (finger-extension)
rule set — no ML classifier training required, runs in real time on CPU.

Honesty note: this classifies hand *shape* only (no arm/body pose is
available from a single webcam + hand landmarks), so it's a practical proxy
vocabulary inspired by military hand-and-arm signals, not a reproduction of
a doctrinal signals manual. The vocabulary is easy to extend — see
GESTURE_VOCABULARY below.
"""
from __future__ import annotations

import math
import threading
from dataclasses import dataclass, field
from typing import Optional

import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import BaseOptions
from mediapipe.tasks.python import vision as mp_vision

from app.core.config import GESTURE_MIN_DETECTION_CONFIDENCE, HAND_LANDMARKER_MODEL_PATH
from app.core.model_assets import ensure_hand_landmarker_model

# Landmark indices (standard MediaPipe Hands 21-point topology)
WRIST = 0
THUMB_CMC, THUMB_MCP, THUMB_IP, THUMB_TIP = 1, 2, 3, 4
INDEX_MCP, INDEX_PIP, INDEX_DIP, INDEX_TIP = 5, 6, 7, 8
MIDDLE_MCP, MIDDLE_PIP, MIDDLE_DIP, MIDDLE_TIP = 9, 10, 11, 12
RING_MCP, RING_PIP, RING_DIP, RING_TIP = 13, 14, 15, 16
PINKY_MCP, PINKY_PIP, PINKY_DIP, PINKY_TIP = 17, 18, 19, 20

GESTURE_VOCABULARY = {
    "OPEN_PALM": "STOP",
    "CLOSED_FIST": "HALT / FREEZE",
    "INDEX_POINT": "ENEMY SIGHTED / POI",
    "INDEX_MIDDLE_V": "ADVANCE",
    "THREE_FINGER": "TAKE COVER",
    "THUMB_UP": "ALL CLEAR",
    "THUMB_DOWN": "NEGATIVE",
    "PINKY_THUMB": "RALLY POINT / ASSEMBLE",
    "UNKNOWN": "NO SIGNAL",
}


def _dist(a, b) -> float:
    return math.hypot(a.x - b.x, a.y - b.y)


def _finger_extended(lm, tip_idx: int, pip_idx: int, wrist_idx: int = WRIST, ratio: float = 1.15) -> bool:
    """A finger counts as extended if its tip is notably farther from the
    wrist than its PIP joint is — robust to hand rotation/tilt, unlike a
    naive tip.y < pip.y comparison."""
    wrist = lm[wrist_idx]
    return _dist(lm[tip_idx], wrist) > _dist(lm[pip_idx], wrist) * ratio


def _thumb_extended(lm) -> bool:
    """Thumb extension is independent of up/down orientation: compare the
    tip's distance from the pinky's MCP joint against the thumb IP joint's
    distance from the same reference (works regardless of handedness or
    rotation, since it doesn't rely on x/y axis direction)."""
    ref = lm[PINKY_MCP]
    return _dist(lm[THUMB_TIP], ref) > _dist(lm[THUMB_IP], ref) * 1.1


@dataclass
class GestureResult:
    hand_index: int
    handedness: str
    gesture_key: str
    gesture_label: str
    confidence: float
    landmarks: list = field(default_factory=list)  # [[x, y, z], ...] normalized


class GestureRecognizer:
    """Thread-safe-ish wrapper (one instance per connection/session is safest;
    MediaPipe Tasks objects are not guaranteed thread-safe for concurrent
    `detect` calls)."""

    def __init__(self, num_hands: int = 2) -> None:
        model_path = ensure_hand_landmarker_model()
        base_options = BaseOptions(model_asset_path=str(model_path))
        options = mp_vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=mp_vision.RunningMode.IMAGE,
            num_hands=num_hands,
            min_hand_detection_confidence=GESTURE_MIN_DETECTION_CONFIDENCE,
            min_hand_presence_confidence=GESTURE_MIN_DETECTION_CONFIDENCE,
            min_tracking_confidence=GESTURE_MIN_DETECTION_CONFIDENCE,
        )
        self._landmarker = mp_vision.HandLandmarker.create_from_options(options)
        self._lock = threading.Lock()

    def close(self) -> None:
        self._landmarker.close()

    @staticmethod
    def _classify(lm) -> tuple[str, float]:
        index_ext = _finger_extended(lm, INDEX_TIP, INDEX_PIP)
        middle_ext = _finger_extended(lm, MIDDLE_TIP, MIDDLE_PIP)
        ring_ext = _finger_extended(lm, RING_TIP, RING_PIP)
        pinky_ext = _finger_extended(lm, PINKY_TIP, PINKY_PIP)
        thumb_ext = _thumb_extended(lm)

        extended = [thumb_ext, index_ext, middle_ext, ring_ext, pinky_ext]
        n_extended = sum(extended)

        # Thumb up/down needs a coarse vertical check relative to the wrist.
        thumb_points_up = lm[THUMB_TIP].y < lm[WRIST].y

        if n_extended == 5:
            return "OPEN_PALM", 0.9
        if n_extended == 0:
            return "CLOSED_FIST", 0.9
        if thumb_ext and not any([index_ext, middle_ext, ring_ext, pinky_ext]):
            return ("THUMB_UP", 0.85) if thumb_points_up else ("THUMB_DOWN", 0.8)
        if index_ext and not any([middle_ext, ring_ext, pinky_ext, thumb_ext]):
            return "INDEX_POINT", 0.8
        if index_ext and middle_ext and not any([ring_ext, pinky_ext, thumb_ext]):
            return "INDEX_MIDDLE_V", 0.8
        if index_ext and middle_ext and ring_ext and not any([pinky_ext, thumb_ext]):
            return "THREE_FINGER", 0.75
        if pinky_ext and thumb_ext and not any([index_ext, middle_ext, ring_ext]):
            return "PINKY_THUMB", 0.75
        return "UNKNOWN", 0.3

    def process(self, frame_rgb: np.ndarray) -> list[GestureResult]:
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
        with self._lock:
            result = self._landmarker.detect(mp_image)

        out: list[GestureResult] = []
        for i, hand_lms in enumerate(result.hand_landmarks):
            handedness = "Unknown"
            if i < len(result.handedness) and result.handedness[i]:
                handedness = result.handedness[i][0].category_name

            key, conf = self._classify(hand_lms)
            out.append(
                GestureResult(
                    hand_index=i,
                    handedness=handedness,
                    gesture_key=key,
                    gesture_label=GESTURE_VOCABULARY.get(key, "NO SIGNAL"),
                    confidence=conf,
                    landmarks=[[p.x, p.y, p.z] for p in hand_lms],
                )
            )
        return out


_singleton: Optional[GestureRecognizer] = None
_singleton_lock = threading.Lock()


def get_gesture_recognizer() -> GestureRecognizer:
    global _singleton
    if _singleton is None:
        with _singleton_lock:
            if _singleton is None:
                _singleton = GestureRecognizer()
    return _singleton
