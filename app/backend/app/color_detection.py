from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

import cv2
import numpy as np

ENGINE = "opencv_color"
PROFILE = "red_beige_v1"
COLOR_LABELS = {"red": "빨강 알약", "beige": "베이지 알약"}


@dataclass(frozen=True)
class Detection:
    color: str
    x1: int
    y1: int
    x2: int
    y2: int
    center: tuple[float, float]

    def as_dict(self) -> dict:
        return {
            "class_id": 0 if self.color == "red" else 1,
            "class_name": self.color,
            "confidence": None,
            "box": [self.x1, self.y1, self.x2, self.y2],
            "center": list(self.center),
            "appearance_group": self.color,
            "display_name": COLOR_LABELS[self.color],
        }


def find_tray(frame: np.ndarray) -> tuple[float, float, float] | None:
    height, width = frame.shape[:2]
    side = min(height, width)
    gray = cv2.medianBlur(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), 5)
    circles = cv2.HoughCircles(
        gray, cv2.HOUGH_GRADIENT, dp=1.2, minDist=side / 4,
        param1=110, param2=35, minRadius=round(side * 0.27),
        maxRadius=round(side * 0.49),
    )
    if circles is None:
        return None
    return tuple(float(value) for value in circles[0, 0])


def detect_colors(
    frame: np.ndarray, geometry: tuple[float, float, float]
) -> list[Detection]:
    cx, cy, radius = geometry
    height, width = frame.shape[:2]
    y, x = np.ogrid[:height, :width]
    distance_sq = (x - cx) ** 2 + (y - cy) ** 2
    tray = ((radius * 0.18) ** 2 < distance_sq) & (distance_sq < (radius * 0.9) ** 2)

    lightness, a, b = cv2.split(cv2.cvtColor(frame, cv2.COLOR_BGR2LAB))
    masks = {
        "red": (a > 142) & (b > 126),
        "beige": (130 <= b) & (124 <= a) & (a <= 141) & (85 < lightness) & (lightness < 215),
    }
    opening = np.ones((3, 3), np.uint8)
    closing = np.ones((5, 5), np.uint8)
    minimum_area = radius ** 2 * 0.01
    detections = []
    for color, mask in masks.items():
        cleaned = cv2.morphologyEx((mask & tray).astype(np.uint8), cv2.MORPH_OPEN, opening)
        cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, closing)
        _, _, stats, centers = cv2.connectedComponentsWithStats(cleaned)
        for (left, top, w, h, area), center in zip(stats[1:], centers[1:]):
            if minimum_area <= area <= radius ** 2 * 0.22:
                detections.append(Detection(
                    color, int(left), int(top), int(left + w), int(top + h),
                    (float(center[0]), float(center[1])),
                ))
    return detections


def summarize(detections: list[Detection]) -> list[dict]:
    counts = Counter(item.color for item in detections)
    return [
        {"group_id": color, "display_name": COLOR_LABELS[color], "count": counts[color]}
        for color in COLOR_LABELS if counts[color]
    ]
