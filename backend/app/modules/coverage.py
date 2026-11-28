"""Module 5 — surveillance coverage reliability + human/background motion split.

A camera cannot monitor everything: its view can be blocked by trees, walls,
weather, dirt on the lens, or an object simply left in front of it. This module
continuously estimates — frame by frame, from pixels alone — which parts of a
camera's field of view can currently be trusted, and separates genuine human
motion from everything else that moves (foliage, shadows, vehicles, debris).

Two independent signals are produced, then correlated with the zone geometry
already used by app/modules/detection.py:

1. **Coverage grid** (``CoverageMap._grid``) — per-cell focus, exposure,
   contrast and edge detail, plus whole-frame freeze/scene-change detection,
   classify each grid cell as ok / degraded / unavailable. Hysteresis (a bad
   streak counter) means a cell has to stay bad for COVERAGE_PERSISTENCE_FRAMES
   before it is reported as a *persistent* blind spot rather than a passing
   shadow or a single noisy frame.
2. **Motion attribution** (``CoverageMap._motion_regions``) — a lagged
   frame-difference against recent history finds moving blobs, and each blob
   is checked against the YOLO person boxes the caller already computed. A
   blob that overlaps a detected person is "human"; a sufficiently large,
   non-human-shaped blob is "background" motion (wind in a tree, a passing
   vehicle, an animal, something drifting into frame); anything that merely
   *looks* person-shaped without detector confirmation is reported
   "uncertain" rather than silently guessed either way.

Restricted zones (from app/modules/detection.ZoneDef) are then scored by how
many of the grid cells underneath them are currently "ok" — a zone sitting
behind a blind spot is a zone the system can no longer vouch for, independent
of whether anyone is standing in it right now.

Everything here is an estimate from image statistics, not a claim that the
system can see through a wall or a hedge — see NOTE below, which is also
surfaced to the frontend so the dashboard never overstates what it knows.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any, Optional

import cv2
import numpy as np

from app.core.config import (
    COVERAGE_CELL_DEGRADED,
    COVERAGE_CELL_UNAVAILABLE,
    COVERAGE_GRID_COLS,
    COVERAGE_GRID_ROWS,
    COVERAGE_LAG_FRAMES,
    COVERAGE_MOTION_MIN_AREA,
    COVERAGE_PERSISTENCE_FRAMES,
    COVERAGE_ZONE_ALERT_THRESHOLD,
)
from app.modules.detection import PersonDetection, ZoneDef, point_in_polygon

ANALYSIS_WIDTH = 320
ANALYSIS_HEIGHT = 180

NOTE = (
    "Estimated visibility from image measurements (focus, exposure, contrast, "
    "edge detail). A single RGB camera cannot see through what is physically "
    "hidden — blocked or degraded regions are reported as reduced "
    "observability, not reconstructed."
)


@dataclass
class CellState:
    state: str = "ok"
    since: float = field(default_factory=time.time)
    observations: int = 0
    bad_streak: int = 0


def _overlap_fraction(
    a: tuple[float, float, float, float], b: tuple[float, float, float, float]
) -> float:
    """Intersection over the SMALLER box's area — a containment-style overlap
    that still scores well when a motion blob is larger or smaller than the
    matching person box, unlike strict IoU."""
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    area_a = max(1e-6, (ax2 - ax1) * (ay2 - ay1))
    area_b = max(1e-6, (bx2 - bx1) * (by2 - by1))
    return inter / min(area_a, area_b)


class CoverageMap:
    """Per-camera, stateful coverage + motion-attribution analyzer.

    One instance per camera `source` string (see get_coverage_map()) — the
    grid's hysteresis and the motion history only make sense held per camera,
    the same way app/modules/gesture.py and video_analysis.py keep per-session
    state rather than treating every frame as independent.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._previous_gray: Optional[np.ndarray] = None
        self._previous_hist: Optional[np.ndarray] = None
        self._history: list[np.ndarray] = []
        self._frozen_frames = 0
        self._cells: list[list[CellState]] = [
            [CellState() for _ in range(COVERAGE_GRID_COLS)] for _ in range(COVERAGE_GRID_ROWS)
        ]

    @staticmethod
    def _histogram(gray: np.ndarray) -> np.ndarray:
        hist = cv2.calcHist([gray], [0], None, [32], [0, 256]).flatten()
        total = float(hist.sum()) or 1.0
        return hist / total

    def analyse(
        self,
        frame_bgr: np.ndarray,
        people: list[PersonDetection],
        zones: Optional[list[ZoneDef]] = None,
        now: Optional[float] = None,
    ) -> dict[str, Any]:
        now = now if now is not None else time.time()
        zones = zones or []

        with self._lock:
            h, w = frame_bgr.shape[:2]
            small = cv2.resize(frame_bgr, (ANALYSIS_WIDTH, ANALYSIS_HEIGHT), interpolation=cv2.INTER_AREA)
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            gray_f = gray.astype(np.float32)

            # ---- whole-frame image-quality metrics ----
            laplacian = cv2.Laplacian(gray, cv2.CV_64F)
            blur_var = float(laplacian.var())
            brightness = float(gray_f.mean())
            contrast = float(gray_f.std())
            edges = cv2.Canny(gray, 60, 160)
            edge_density = float((edges > 0).mean())
            hist = self._histogram(gray)
            entropy = float(-(hist[hist > 0] * np.log2(hist[hist > 0])).sum())

            frozen = False
            frame_delta = 0.0
            scene_change = 0.0
            if self._previous_gray is not None:
                frame_delta = float(cv2.absdiff(gray, self._previous_gray).mean())
                self._frozen_frames = self._frozen_frames + 1 if frame_delta < 0.25 else 0
                frozen = self._frozen_frames >= 45
            if self._previous_hist is not None:
                correlation = float(cv2.compareHist(self._previous_hist, hist, cv2.HISTCMP_CORREL))
                scene_change = max(0.0, 1.0 - correlation)

            # ---- motion attribution (human vs background vs uncertain) ----
            motion_regions = self._motion_regions(gray, people, w, h)

            self._previous_gray = gray.copy()
            self._previous_hist = hist
            self._history.append(gray)
            self._history = self._history[-(COVERAGE_LAG_FRAMES + 1) :]

            # ---- per-cell blind-spot grid ----
            cells, unreliable_ratio = self._grid(gray_f, now)

            focus = min(1.0, blur_var / 220.0)
            exposure = 1.0 - min(1.0, abs(brightness - 128.0) / 96.0)
            tone = min(1.0, contrast / 46.0)
            detail = min(1.0, edge_density / 0.11)
            visibility = 1.0 - unreliable_ratio
            stability = 0.35 if frozen else 1.0
            score = (
                100.0
                * (0.24 * focus + 0.16 * exposure + 0.14 * tone + 0.16 * detail + 0.30 * visibility)
                * stability
            )
            score = round(max(0.0, min(100.0, score)), 1)

            if frozen or score < 32:
                state = "unavailable"
            elif score < 62:
                state = "degraded"
            else:
                state = "ok"

            zone_reliability = self._zone_reliability(zones, cells)

            return {
                "score": score,
                "state": state,
                "metrics": {
                    "blur_variance": round(blur_var, 1),
                    "brightness": round(brightness, 1),
                    "contrast": round(contrast, 1),
                    "edge_density": round(edge_density, 4),
                    "entropy": round(entropy, 2),
                    "frame_delta": round(frame_delta, 2),
                    "scene_change": round(scene_change, 3),
                    "frozen": frozen,
                },
                "grid": {"cols": COVERAGE_GRID_COLS, "rows": COVERAGE_GRID_ROWS},
                "cells": cells,
                "zone_reliability": zone_reliability,
                "motion_regions": motion_regions,
                "note": NOTE,
            }

    def _grid(self, gray_f: np.ndarray, now: float) -> tuple[list[dict], float]:
        h, w = gray_f.shape
        ch, cw = max(1, h // COVERAGE_GRID_ROWS), max(1, w // COVERAGE_GRID_COLS)
        out: list[dict] = []
        unavailable = 0
        for row in range(COVERAGE_GRID_ROWS):
            for col in range(COVERAGE_GRID_COLS):
                patch = gray_f[row * ch : (row + 1) * ch, col * cw : (col + 1) * cw]
                if patch.size == 0:
                    continue
                patch_u8 = patch.astype(np.uint8)
                lap = cv2.Laplacian(patch_u8, cv2.CV_32F).var()
                ed = cv2.Canny(patch_u8, 60, 160)
                local_detail = float(min(1.0, lap / 120.0) * 60.0 + (ed > 0).mean() * 240.0)

                if local_detail < COVERAGE_CELL_UNAVAILABLE:
                    level = "unavailable"
                elif local_detail < COVERAGE_CELL_DEGRADED:
                    level = "degraded"
                else:
                    level = "ok"
                if level == "unavailable":
                    unavailable += 1

                cell = self._cells[row][col]
                cell.bad_streak = 0 if level == "ok" else cell.bad_streak + 1
                if cell.state != level:
                    cell.state = level
                    cell.since = now
                cell.observations += 1

                out.append(
                    {
                        "row": row,
                        "col": col,
                        "score": round(local_detail, 1),
                        "state": level,
                        "persistent": cell.bad_streak >= COVERAGE_PERSISTENCE_FRAMES,
                        "since_s": round(max(0.0, now - cell.since), 1),
                    }
                )
        total = max(1, len(out))
        return out, unavailable / total

    def _motion_regions(
        self, gray: np.ndarray, people: list[PersonDetection], frame_w: int, frame_h: int
    ) -> list[dict]:
        if len(self._history) < COVERAGE_LAG_FRAMES:
            return []
        ref = self._history[0]
        diff = cv2.absdiff(gray, ref)
        # Adaptive threshold: scales with how noisy this particular frame pair
        # is, so a low-light/grainy feed doesn't read as permanent motion.
        threshold = max(12.0, float(np.median(diff)) * 3.0 + 6.0)
        mask = (diff > threshold).astype(np.uint8) * 255
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
        mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=2)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        # Person boxes come in full-frame pixel coords; scale into the small
        # analysis resolution so they line up with the motion mask.
        sx, sy = ANALYSIS_WIDTH / frame_w, ANALYSIS_HEIGHT / frame_h
        person_boxes_small = [
            (p.box_xyxy[0] * sx, p.box_xyxy[1] * sy, p.box_xyxy[2] * sx, p.box_xyxy[3] * sy)
            for p in people
        ]

        regions: list[dict] = []
        for contour in contours:
            area = cv2.contourArea(contour)
            if area < COVERAGE_MOTION_MIN_AREA:
                continue
            x, y, bw, bh = cv2.boundingRect(contour)
            box_small = (float(x), float(y), float(x + bw), float(y + bh))
            box_full = (x / sx, y / sy, (x + bw) / sx, (y + bh) / sy)

            best_overlap = max((_overlap_fraction(box_small, pb) for pb in person_boxes_small), default=0.0)
            aspect = bh / max(1, bw)
            coverage = area / float(ANALYSIS_WIDTH * ANALYSIS_HEIGHT)

            if best_overlap > 0.2:
                classification, reason = "human", "overlaps a detected person"
            elif 1.1 <= aspect <= 4.5 and 0.004 <= coverage <= 0.22:
                classification, reason = "uncertain", "person-shaped motion, no detector confirmation"
            else:
                classification, reason = "background", "motion outside every detected person"

            regions.append({"box_xyxy": box_full, "classification": classification, "reason": reason})

        regions.sort(key=lambda r: -(r["box_xyxy"][2] - r["box_xyxy"][0]) * (r["box_xyxy"][3] - r["box_xyxy"][1]))
        return regions[:12]

    def _zone_reliability(self, zones: list[ZoneDef], cells: list[dict]) -> list[dict]:
        if not zones:
            return []
        results: list[dict] = []
        for zone in zones:
            covered = 0
            ok = 0
            for cell in cells:
                cx = (cell["col"] + 0.5) / COVERAGE_GRID_COLS
                cy = (cell["row"] + 0.5) / COVERAGE_GRID_ROWS
                if point_in_polygon((cx, cy), zone.points):
                    covered += 1
                    if cell["state"] == "ok":
                        ok += 1
            reliability = (ok / covered) if covered else 1.0
            if reliability < COVERAGE_ZONE_ALERT_THRESHOLD:
                state = "unavailable"
            elif reliability < min(1.0, COVERAGE_ZONE_ALERT_THRESHOLD + 0.3):
                state = "degraded"
            else:
                state = "ok"
            results.append(
                {"zone_id": zone.id, "name": zone.name, "reliability": round(reliability, 3), "state": state}
            )
        return results


_analyzers: dict[str, CoverageMap] = {}
_analyzers_lock = threading.Lock()


def get_coverage_map(source: str) -> CoverageMap:
    """One CoverageMap per camera `source` string, so grid hysteresis and
    motion history aren't shared across unrelated cameras/uploads."""
    with _analyzers_lock:
        if source not in _analyzers:
            _analyzers[source] = CoverageMap()
        return _analyzers[source]
