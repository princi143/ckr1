"""Module 4 — Authorized personnel vs. unverified-person detection.

Fully offline, no cloud face-recognition API / key: uses OpenCV's built-in
LBPH (Local Binary Patterns Histograms) face recognizer, which is bundled in
opencv-contrib-python. Each enrolled person contributes a handful of face
crops; the recognizer is retrained (fast — LBPH training is near-instant for
small registries) whenever the registry changes.

Pipeline per frame: Haar-cascade face detection (bundled with OpenCV, no
extra download) -> crop + resize to a fixed size -> LBPH predict -> if the
confidence (LBPH: LOWER is a better match) is within threshold, label as the
matched person; otherwise flag as UNVERIFIED.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from app.core.config import FACE_MATCH_CONFIDENCE_THRESHOLD, FACE_UPLOADS_DIR
from app.core.model_assets import ensure_face_cascade

FACE_SIZE = (200, 200)


@dataclass
class FaceDetection:
    box_xywh: tuple[int, int, int, int]
    label_id: int | None  # None == unverified / unknown
    confidence: float  # LBPH distance; lower = better match
    is_authorized: bool


class PersonnelVerifier:
    def __init__(self) -> None:
        cascade_path = ensure_face_cascade()
        self._face_cascade = cv2.CascadeClassifier(str(cascade_path))
        if self._face_cascade.empty():
            raise RuntimeError(f"Could not load Haar cascade from {cascade_path}")
        self._recognizer = cv2.face.LBPHFaceRecognizer_create()
        self._trained = False
        self._lock = threading.Lock()
        # label_id -> name, kept in sync by the API layer after DB writes
        self.label_names: dict[int, str] = {}

    def detect_faces(self, frame_bgr: np.ndarray) -> list[tuple[int, int, int, int]]:
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        gray = cv2.equalizeHist(gray)
        faces = self._face_cascade.detectMultiScale(
            gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60)
        )
        return [tuple(f) for f in faces]

    @staticmethod
    def crop_face(frame_bgr: np.ndarray, box_xywh: tuple[int, int, int, int]) -> np.ndarray:
        x, y, w, h = box_xywh
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        face = gray[y : y + h, x : x + w]
        face = cv2.resize(face, FACE_SIZE)
        face = cv2.equalizeHist(face)
        return face

    def train(self, label_to_images: dict[int, list[np.ndarray]], label_names: dict[int, str]) -> None:
        """Retrain the recognizer from scratch given {label_id: [gray face crops]}."""
        faces: list[np.ndarray] = []
        labels: list[int] = []
        for label_id, imgs in label_to_images.items():
            for img in imgs:
                faces.append(img)
                labels.append(label_id)

        with self._lock:
            self.label_names = dict(label_names)
            if not faces:
                self._trained = False
                return
            self._recognizer.train(faces, np.array(labels))
            self._trained = True

    def identify(self, frame_bgr: np.ndarray) -> list[FaceDetection]:
        boxes = self.detect_faces(frame_bgr)
        out: list[FaceDetection] = []
        for box in boxes:
            if not self._trained:
                out.append(FaceDetection(box_xywh=box, label_id=None, confidence=999.0, is_authorized=False))
                continue
            crop = self.crop_face(frame_bgr, box)
            with self._lock:
                label_id, confidence = self._recognizer.predict(crop)
            is_authorized = confidence <= FACE_MATCH_CONFIDENCE_THRESHOLD
            out.append(
                FaceDetection(
                    box_xywh=box,
                    label_id=label_id if is_authorized else None,
                    confidence=float(confidence),
                    is_authorized=is_authorized,
                )
            )
        return out


def load_training_set_from_disk() -> dict[int, list[np.ndarray]]:
    """Each personnel gets a subfolder FACE_UPLOADS_DIR/<label_id>/*.jpg of
    enrollment photos (already-cropped-or-not; we re-detect+crop here)."""
    verifier_for_crop = PersonnelVerifier.__new__(PersonnelVerifier)
    verifier_for_crop._face_cascade = cv2.CascadeClassifier(str(ensure_face_cascade()))

    result: dict[int, list[np.ndarray]] = {}
    if not FACE_UPLOADS_DIR.exists():
        return result
    for label_dir in FACE_UPLOADS_DIR.iterdir():
        if not label_dir.is_dir():
            continue
        try:
            label_id = int(label_dir.name)
        except ValueError:
            continue
        crops: list[np.ndarray] = []
        for img_path in label_dir.glob("*.*"):
            img = cv2.imread(str(img_path))
            if img is None:
                continue
            faces = verifier_for_crop.detect_faces(img)
            if faces:
                crops.append(PersonnelVerifier.crop_face(img, faces[0]))
            else:
                # fall back to treating the whole image as the face (e.g. pre-cropped upload)
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                crops.append(cv2.equalizeHist(cv2.resize(gray, FACE_SIZE)))
        if crops:
            result[label_id] = crops
    return result


_singleton: PersonnelVerifier | None = None
_singleton_lock = threading.Lock()


def get_personnel_verifier() -> PersonnelVerifier:
    global _singleton
    if _singleton is None:
        with _singleton_lock:
            if _singleton is None:
                _singleton = PersonnelVerifier()
    return _singleton


def retrain_from_disk(label_names: dict[int, str]) -> None:
    verifier = get_personnel_verifier()
    training_set = load_training_set_from_disk()
    verifier.train(training_set, label_names)
