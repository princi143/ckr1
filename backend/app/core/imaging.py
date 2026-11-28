"""Shared image encode/decode helpers used by every module."""
from __future__ import annotations

import base64
import re

import cv2
import numpy as np

_DATA_URL_RE = re.compile(r"^data:image/\w+;base64,")


def decode_base64_image(data: str) -> np.ndarray:
    """Decode a base64 (optionally data-URL prefixed) JPEG/PNG string to a BGR ndarray."""
    cleaned = _DATA_URL_RE.sub("", data)
    raw = base64.b64decode(cleaned)
    arr = np.frombuffer(raw, dtype=np.uint8)
    frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError("Could not decode image data — not a valid JPEG/PNG payload.")
    return frame


def encode_image_to_base64(frame: np.ndarray, ext: str = ".jpg", quality: int = 85) -> str:
    """Encode a BGR ndarray to a base64 data-URL string."""
    params = [cv2.IMWRITE_JPEG_QUALITY, quality] if ext == ".jpg" else []
    ok, buf = cv2.imencode(ext, frame, params)
    if not ok:
        raise ValueError("Failed to encode frame.")
    b64 = base64.b64encode(buf.tobytes()).decode("ascii")
    mime = "image/jpeg" if ext == ".jpg" else "image/png"
    return f"data:{mime};base64,{b64}"


def bgr_to_rgb(frame: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
