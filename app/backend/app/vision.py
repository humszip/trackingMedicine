from __future__ import annotations

import math
import os
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from collections.abc import Iterator

import cv2
import numpy as np

from .color_detection import (
    ENGINE, PROFILE, Detection, detect_colors, find_tray, summarize,
)

WEEKDAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
_frame_lock = threading.Lock()
_latest_frame: np.ndarray | None = None
_latest_frame_at = 0.0


@dataclass(frozen=True)
class CaptureResult:
    image_path: str
    annotated_path: str
    width: int
    height: int
    slot_results: list[dict]
    pill_types: list[dict]
    total_count: int
    mode: str
    detections: list[dict]
    tray_found: bool


def _camera_source() -> int | str:
    value = os.getenv("PILLBOX_CAMERA_DEVICE", "/dev/video0")
    if value.isdigit():
        return int(value)
    return value


def camera_status() -> dict:
    try:
        height, width = _capture_frame().shape[:2]
        opened = True
    except RuntimeError:
        height = width = 0
        opened = False
    return {
        "device": str(_camera_source()),
        "opened": opened,
        "width": width,
        "height": height,
        "engine": ENGINE,
        "model_ready": True,
        "model_version": PROFILE,
    }


def camera_preview() -> bytes:
    encoded, buffer = cv2.imencode(
        ".jpg", _capture_frame(), [int(cv2.IMWRITE_JPEG_QUALITY), 75]
    )
    if not encoded:
        raise RuntimeError("카메라 프레임을 인코딩하지 못했습니다")
    return buffer.tobytes()


def mjpeg_frames() -> Iterator[bytes]:
    while True:
        try:
            jpeg = camera_preview()
        except RuntimeError:
            return
        yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n"
        time.sleep(0.3)


def _capture_frame() -> np.ndarray:
    global _latest_frame, _latest_frame_at
    with _frame_lock:
        if _latest_frame is not None and time.monotonic() - _latest_frame_at < 0.3:
            return _latest_frame.copy()
        source = _camera_source()
        cap = cv2.VideoCapture(source, cv2.CAP_V4L2)
        try:
            if not cap.isOpened():
                raise RuntimeError(f"카메라를 열 수 없습니다: {source}")
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, int(os.getenv("PILLBOX_CAMERA_WIDTH", "640")))
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, int(os.getenv("PILLBOX_CAMERA_HEIGHT", "480")))
            frame = None
            for _ in range(5):
                ok, candidate = cap.read()
                if ok:
                    frame = candidate
            if frame is None:
                raise RuntimeError("카메라 프레임을 읽지 못했습니다")
            _latest_frame = frame
            _latest_frame_at = time.monotonic()
            return frame.copy()
        finally:
            cap.release()


def capture_training_frame(output_dir: Path, scene: str = "pillbox") -> Path:
    frame = _capture_frame()
    output_dir.mkdir(parents=True, exist_ok=True)
    safe_scene = "".join(
        character for character in scene.lower() if character.isalnum() or character in "-_"
    )[:40] or "pillbox"
    timestamp = datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%f%z")
    path = output_dir / f"{safe_scene}_{timestamp}.jpg"
    if not cv2.imwrite(str(path), frame):
        raise RuntimeError("학습용 카메라 이미지를 저장하지 못했습니다")
    return path


def _tray_geometry(frame: np.ndarray) -> tuple[int, int, int, int]:
    height, width = frame.shape[:2]
    center_x = int(float(os.getenv("PILLBOX_CENTER_X", str(width / 2))))
    center_y = int(float(os.getenv("PILLBOX_CENTER_Y", str(height / 2))))
    outer = int(float(os.getenv("PILLBOX_OUTER_RADIUS", str(min(width, height) * 0.43))))
    inner = int(float(os.getenv("PILLBOX_INNER_RADIUS", str(outer * 0.20))))
    return center_x, center_y, inner, outer


def _slot_mask(
    shape: tuple[int, int],
    center: tuple[int, int],
    inner: int,
    outer: int,
    slot_index: int,
) -> np.ndarray:
    height, width = shape
    yy, xx = np.ogrid[:height, :width]
    dx = xx - center[0]
    dy = yy - center[1]
    radius = np.sqrt(dx * dx + dy * dy)
    angle = (np.degrees(np.arctan2(dy, dx)) + 90 + 360) % 360
    half = (360 / 7) * 0.44
    slot_center = slot_index * (360 / 7)
    angular_distance = np.abs((angle - slot_center + 180) % 360 - 180)
    mask = (radius >= inner) & (radius <= outer) & (angular_distance <= half)
    return (mask.astype(np.uint8) * 255)


def _slot_for_detection(
    detection: Detection,
    center_x: int,
    center_y: int,
    inner: int,
    outer: int,
) -> int | None:
    x, y = detection.center
    dx, dy = x - center_x, y - center_y
    radius = math.sqrt(dx * dx + dy * dy)
    if radius < inner or radius > outer:
        return None
    angle = (math.degrees(math.atan2(dy, dx)) + 90 + 360) % 360
    return int((angle + (360 / 14)) // (360 / 7)) % 7


def analyse_aligned_tray(
    image_path: str, cx: float, cy: float, radius: float
) -> tuple[np.ndarray, list[Detection]]:
    frame = cv2.imread(image_path)
    if frame is None:
        raise RuntimeError("저장된 검사 사진을 열 수 없습니다.")
    return frame, detect_colors(frame, (cx, cy, radius))


def save_annotated(path: Path, frame: np.ndarray, detections: list[Detection]) -> None:
    colors = {"red": (55, 80, 240), "beige": (30, 190, 80)}
    for item in detections:
        color = colors[item.color]
        cv2.rectangle(frame, (item.x1, item.y1), (item.x2, item.y2), color, 2)
        cv2.putText(
            frame, item.color, (item.x1, max(18, item.y1 - 6)),
            cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2, cv2.LINE_AA,
        )
    if not cv2.imwrite(str(path), frame):
        raise RuntimeError("검사 결과 이미지를 저장하지 못했습니다.")


def capture_and_analyse(output_dir: Path) -> CaptureResult:
    frame = _capture_frame()
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%f%z")
    image_path = output_dir / f"capture_{timestamp}.jpg"
    annotated_path = output_dir / f"capture_{timestamp}_annotated.jpg"
    if not cv2.imwrite(str(image_path), frame):
        raise RuntimeError("카메라 이미지를 저장하지 못했습니다.")

    geometry = find_tray(frame)
    assign_slots = os.getenv("PILLBOX_ASSIGN_WEEKDAY_SLOTS", "false").lower() in {
        "1",
        "true",
        "yes",
    }
    center_x, center_y, inner, outer = _tray_geometry(frame)
    if assign_slots:
        geometry = (center_x, center_y, outer)
    detections = detect_colors(frame, geometry) if geometry is not None else []
    annotated = frame.copy()
    detections_by_slot: dict[int, list[Detection]] = {index: [] for index in range(7)}
    if assign_slots:
        for detection in detections:
            slot_index = _slot_for_detection(
                detection, center_x, center_y, inner, outer
            )
            if slot_index is not None:
                detections_by_slot[slot_index].append(detection)

    assigned_detections = (
        [item for slot_items in detections_by_slot.values() for item in slot_items]
        if assign_slots
        else detections
    )
    pill_types = summarize(assigned_detections)

    slot_results: list[dict] = []
    for index, weekday in enumerate(WEEKDAYS if assign_slots else ()):
        mask = _slot_mask(
            frame.shape[:2], (center_x, center_y), inner, outer, index
        )
        slot_detections = detections_by_slot[index]
        slot_results.append(
            {
                "weekday": weekday,
                "detected_count": len(slot_detections),
                "detections": [item.as_dict() for item in slot_detections],
                "types": summarize(slot_detections),
                "is_empty": len(slot_detections) == 0,
                "status": "empty" if not slot_detections else "observed",
                "method": ENGINE,
            }
        )
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(annotated, contours, -1, (30, 190, 80), 2)
        theta = math.radians(index * (360 / 7) - 90)
        label_radius = int((inner + outer) / 2)
        label_x = int(center_x + label_radius * math.cos(theta))
        label_y = int(center_y + label_radius * math.sin(theta))
        cv2.putText(
            annotated,
            f"{weekday} {len(slot_detections)}",
            (label_x - 35, label_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (10, 20, 230),
            2,
            cv2.LINE_AA,
        )
    save_annotated(annotated_path, annotated, assigned_detections)
    height, width = frame.shape[:2]
    return CaptureResult(
        image_path=str(image_path),
        annotated_path=str(annotated_path),
        width=width,
        height=height,
        slot_results=slot_results,
        pill_types=pill_types,
        total_count=len(assigned_detections),
        mode="weekday_slots" if assign_slots else "overall",
        detections=[item.as_dict() for item in assigned_detections],
        tray_found=geometry is not None,
    )

