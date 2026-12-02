from __future__ import annotations

import json
import math
import os
from collections import Counter
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field

from .color_detection import COLOR_LABELS, ENGINE, PROFILE, Detection, summarize
from .db import add_sensor_event, connect, init_db, now_iso, rows_as_dicts
from .vision import (
    analyse_aligned_tray,
    camera_preview,
    camera_status,
    capture_and_analyse,
    capture_training_frame,
    mjpeg_frames,
    save_annotated,
)

APP_ROOT = Path(__file__).resolve().parents[1]
CAPTURE_DIR = Path(os.getenv("PILLBOX_CAPTURE_DIR", APP_ROOT / "data" / "captures"))
WEB_DIR = Path(os.getenv("PILLBOX_WEB_DIR", APP_ROOT / "web"))
DATASET_INBOX = Path(
    os.getenv("PILLBOX_DATASET_INBOX", APP_ROOT / "data" / "dataset_inbox")
)
CAPTURE_DIR.mkdir(parents=True, exist_ok=True)
DATASET_INBOX.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Smart Pillbox API",
    version="0.1.0",
    description="학술제용 회전식 스마트 약통 로컬 API. 실제 복용 여부를 보증하지 않습니다.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("PILLBOX_CORS_ORIGINS", "http://localhost:3000,http://localhost:8080").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SensorEventIn(BaseModel):
    device_id: str = "pillbox-01"
    boot_id: str = Field(min_length=1, max_length=80)
    seq: int = Field(ge=0)
    event_type: str = Field(min_length=1, max_length=80)
    occurred_at: str | None = None
    payload: dict = Field(default_factory=dict)


class InspectionReviewIn(BaseModel):
    reviewer: str = Field(default="local-user", min_length=1, max_length=80)
    counts: dict[str, int] | None = None


class ImagePoint(BaseModel):
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)


class TrayAlignment(BaseModel):
    center: ImagePoint
    today: ImagePoint
    rim: ImagePoint
    clockwise: bool = True


@app.get("/api/v1/health")
def health() -> dict:
    with connect() as connection:
        connection.execute("SELECT 1").fetchone()
    return {"status": "ok", "time": now_iso(), "notifications": "disabled"}


@app.get("/api/v1/camera/status")
def get_camera_status() -> dict:
    return camera_status()


@app.get("/api/v1/camera/stream")
def camera_stream() -> StreamingResponse:
    return StreamingResponse(
        mjpeg_frames(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
    )


@app.get("/api/v1/camera/preview.jpg")
def get_camera_preview() -> Response:
    try:
        jpeg = camera_preview()
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return Response(jpeg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@app.post("/api/v1/dataset/capture")
def dataset_capture(scene: str = Query("pillbox", min_length=1, max_length=40)) -> dict:
    try:
        path = capture_training_frame(DATASET_INBOX, scene)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {
        "saved": True,
        "filename": path.name,
        "image_url": f"/dataset-images/{path.name}",
        "label_status": "unlabeled",
    }


@app.get("/api/v1/dataset/status")
def dataset_status() -> dict:
    images = sorted(DATASET_INBOX.glob("*.jpg"))
    return {
        "unlabeled_images": len(images),
        "latest": images[-1].name if images else None,
    }


@app.post("/api/v1/vision/capture")
def capture() -> dict:
    try:
        result = capture_and_analyse(CAPTURE_DIR)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    expected_by_weekday: dict[str, int] = {}
    with connect() as connection:
        expected_rows = connection.execute(
            "SELECT weekday, expected_count FROM slots WHERE device_id = 'pillbox-01'"
        ).fetchall()
        expected_by_weekday = {row["weekday"]: row["expected_count"] for row in expected_rows}
        requires_review = False
        enriched_results = []
        for slot in result.slot_results:
            expected = expected_by_weekday.get(slot["weekday"], 0)
            slot_result = dict(slot)
            slot_result["expected_count"] = expected
            slot_result["matches_expected"] = slot["detected_count"] == expected
            if not slot_result["matches_expected"]:
                requires_review = True
                slot_result["status"] = "count_mismatch"
            enriched_results.append(slot_result)

        inspection_result = (
            ("pass" if result.tray_found else "review_required")
            if result.mode == "overall"
            else ("review_required" if requires_review else "pass")
        )
        inspection_data = {
            "slots": enriched_results,
            "detections": result.detections,
            "width": result.width,
            "height": result.height,
            "total_count": result.total_count,
            "pill_types": result.pill_types,
            "mode": result.mode,
            "tray_found": result.tray_found,
            "engine": ENGINE,
        }
        captured_at = now_iso()
        cursor = connection.execute(
            """
            INSERT INTO inspections
                (device_id, image_path, annotated_path, result,
                 slot_results_json, model_version, captured_at)
            VALUES ('pillbox-01', ?, ?, ?, ?, ?, ?)
            """,
            (
                result.image_path,
                result.annotated_path,
                inspection_result,
                json.dumps(inspection_data, ensure_ascii=False),
                PROFILE,
                captured_at,
            ),
        )
        inspection_id = cursor.lastrowid

    return {
        "inspection_id": inspection_id,
        "captured_at": captured_at,
        "result": inspection_result,
        "image_path": result.image_path,
        "annotated_path": result.annotated_path,
        "image_url": f"/captures/{Path(result.image_path).name}",
        "annotated_url": f"/captures/{Path(result.annotated_path).name}",
        "width": result.width,
        "height": result.height,
        "slots": enriched_results,
        "total_count": result.total_count,
        "pill_types": result.pill_types,
        "mode": result.mode,
        "tray_found": result.tray_found,
        "engine": ENGINE,
        "warning": "등록된 빨강과 베이지 모형 알약의 색상과 추정 수량을 표시합니다.",
    }


@app.get("/api/v1/inspections/latest")
def latest_inspection() -> dict:
    with connect() as connection:
        row = connection.execute(
            """
            SELECT id, image_path, annotated_path, result, slot_results_json,
                   model_version, captured_at
            FROM inspections WHERE device_id = 'pillbox-01'
            ORDER BY captured_at DESC, id DESC LIMIT 1
            """
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="검사 기록이 없습니다")
    item = dict(row)
    stored = json.loads(item.pop("slot_results_json"))
    item.update(stored if isinstance(stored, dict) else {"slots": stored})
    item["inspection_id"] = item["id"]
    item["image_url"] = f"/captures/{Path(item['image_path']).name}"
    item["annotated_url"] = f"/captures/{Path(item['annotated_path']).name}"
    return item


def _estimate_days(
    stored: dict, alignment: TrayAlignment, image_path: str
) -> tuple[list[dict], Path, list[Detection]]:
    width, height = stored["width"], stored["height"]
    cx, cy = alignment.center.x * width, alignment.center.y * height
    dx, dy = alignment.today.x * width - cx, alignment.today.y * height - cy
    radius = math.hypot(alignment.rim.x * width - cx, alignment.rim.y * height - cy)
    if radius < 30 or not 0.25 * radius < math.hypot(dx, dy) < radius:
        raise HTTPException(422, "약통 중심, 열린 칸 중앙, 약통 바깥 테두리를 다시 지정하세요.")
    if radius > min(cx, cy, width - cx, height - cy):
        raise HTTPException(422, "약통 전체가 화면 안에 들어오게 맞춘 뒤 다시 검사하세요.")

    today_angle = math.atan2(dy, dx)
    original = Path(image_path)
    annotated = original.with_name(f"{original.stem}_aligned.jpg")
    try:
        frame, detections = analyse_aligned_tray(image_path, cx, cy, radius)
        save_annotated(annotated, frame, detections)
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    step = math.tau / 7
    direction = 1 if alignment.clockwise else -1
    groups = [Counter() for _ in range(7)]
    uncertain = set()
    for item in detections:
        x, y = item.center
        x, y = x - cx, y - cy
        relative = ((math.atan2(y, x) - today_angle) * direction) % math.tau
        sector = relative / step
        nearest = math.floor(sector + 0.5)
        day = nearest % 7
        groups[day][item.color] += 1
        if abs(sector - nearest) > 0.40:
            uncertain.update((day, (nearest + (1 if sector > nearest else -1)) % 7))
    days = [
        {
            "day_offset": day,
            "detected_count": sum(group.values()),
            "types": [
                {"display_name": COLOR_LABELS[name], "count": count}
                for name, count in sorted(group.items())
            ],
            "needs_review": day in uncertain,
        }
        for day, group in enumerate(groups)
    ]
    return days, annotated, detections


@app.post("/api/v1/inspections/{inspection_id}/align-tray")
def align_tray(inspection_id: int, alignment: TrayAlignment) -> dict:
    with connect() as connection:
        row = connection.execute(
            "SELECT slot_results_json, image_path FROM inspections WHERE id = ?", (inspection_id,)
        ).fetchone()
        if row is None:
            raise HTTPException(404, "검사 기록을 찾을 수 없습니다.")
        stored = json.loads(row["slot_results_json"])
        if not isinstance(stored, dict) or "detections" not in stored:
            raise HTTPException(422, "알약 검사를 새로 실행해 주세요.")
        days, annotated, detections = _estimate_days(stored, alignment, row["image_path"])
        results = {
            "remaining_days": days,
            "tray_found": True,
            "engine": ENGINE,
            "total_count": len(detections),
            "pill_types": summarize(detections),
            "detections": [item.as_dict() for item in detections],
        }
        stored.update(results)
        connection.execute(
            "UPDATE inspections SET slot_results_json = ?, annotated_path = ?, model_version = ?, result = ? WHERE id = ?",
            (json.dumps(stored, ensure_ascii=False), str(annotated), PROFILE, "pass", inspection_id),
        )
    return {**results, "result": "pass", "annotated_url": f"/captures/{annotated.name}"}


@app.post("/api/v1/inspections/{inspection_id}/confirm")
def confirm_inspection(inspection_id: int, review: InspectionReviewIn) -> dict:
    with connect() as connection:
        inspection = connection.execute(
            "SELECT slot_results_json FROM inspections WHERE id = ?",
            (inspection_id,),
        ).fetchone()
        if inspection is None:
            raise HTTPException(status_code=404, detail="검사 기록을 찾을 수 없습니다")
        if connection.execute(
            "SELECT 1 FROM inspection_reviews WHERE inspection_id = ?",
            (inspection_id,),
        ).fetchone():
            raise HTTPException(status_code=409, detail="이미 반영된 검사입니다")

        slot_results = json.loads(inspection["slot_results_json"])
        if isinstance(slot_results, dict):
            slot_results = slot_results["slots"]
        detected = {item["weekday"]: int(item["detected_count"]) for item in slot_results}
        counts = review.counts or detected
        invalid = set(counts) - {"MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"}
        if invalid or any(value < 0 or value > 100 for value in counts.values()):
            raise HTTPException(status_code=422, detail="요일 또는 수량 값이 잘못되었습니다")
        if set(counts) != {"MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"}:
            raise HTTPException(status_code=422, detail="7개 요일 수량이 모두 필요합니다")

        measured_at = now_iso()
        connection.execute(
            """
            INSERT INTO inspection_reviews
                (inspection_id, reviewer, counts_json, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (inspection_id, review.reviewer, json.dumps(counts), measured_at),
        )
        slots = connection.execute(
            "SELECT id, weekday FROM slots WHERE device_id = 'pillbox-01'"
        ).fetchall()
        for slot in slots:
            count = counts[slot["weekday"]]
            connection.execute(
                """
                INSERT INTO inventory_estimates
                    (slot_id, exact_count, min_count, max_count, needs_review,
                     confidence, source, measured_at)
                VALUES (?, ?, ?, ?, 0, NULL, ?, ?)
                """,
                (slot["id"], count, count, count,
                 f"inspection:{inspection_id}:user_confirmed", measured_at),
            )
    return {"confirmed": True, "inspection_id": inspection_id, "counts": counts}


@app.get("/api/v1/inventory")
def inventory() -> dict:
    with connect() as connection:
        rows = connection.execute(
            """
            SELECT s.weekday, s.expected_count,
                   ie.exact_count, ie.min_count, ie.max_count,
                   ie.needs_review, ie.confidence, ie.source, ie.measured_at
            FROM slots s
            LEFT JOIN inventory_estimates ie ON ie.id = (
                SELECT latest.id FROM inventory_estimates latest
                WHERE latest.slot_id = s.id
                ORDER BY latest.measured_at DESC, latest.id DESC LIMIT 1
            )
            WHERE s.device_id = 'pillbox-01'
            ORDER BY CASE s.weekday
                WHEN 'MON' THEN 1 WHEN 'TUE' THEN 2 WHEN 'WED' THEN 3
                WHEN 'THU' THEN 4 WHEN 'FRI' THEN 5 WHEN 'SAT' THEN 6 ELSE 7 END
            """
        ).fetchall()
    return {"items": rows_as_dicts(rows), "count_is_estimate": True}


@app.get("/api/v1/occurrences")
def occurrences(limit: int = Query(50, ge=1, le=500)) -> dict:
    with connect() as connection:
        rows = connection.execute(
            """
            SELECT id, due_at, state, confirmed_at, delay_minutes, evidence_json
            FROM occurrences
            WHERE device_id = 'pillbox-01'
            ORDER BY due_at DESC LIMIT ?
            """,
            (limit,),
        ).fetchall()
    items = rows_as_dicts(rows)
    for item in items:
        item["evidence"] = json.loads(item.pop("evidence_json"))
    return {"items": items}


@app.get("/api/v1/dashboard/today")
def dashboard_today() -> dict:
    today = datetime.now().astimezone().date().isoformat()
    with connect() as connection:
        device = dict(
            connection.execute(
                "SELECT id, display_name, online, last_seen, camera_device FROM devices WHERE id = 'pillbox-01'"
            ).fetchone()
        )
        occurrence = connection.execute(
            """
            SELECT id, due_at, state, confirmed_at, delay_minutes
            FROM occurrences
            WHERE device_id = 'pillbox-01' AND substr(due_at, 1, 10) = ?
            ORDER BY due_at LIMIT 1
            """,
            (today,),
        ).fetchone()
        recent = connection.execute(
            """
            SELECT id, result, captured_at FROM inspections
            WHERE device_id = 'pillbox-01'
            ORDER BY captured_at DESC LIMIT 5
            """
        ).fetchall()
    device["online"] = bool(device["online"])
    return {
        "device": device,
        "today": dict(occurrence) if occurrence else None,
        "recent_inspections": rows_as_dicts(recent),
        "terminology": "약 인출 확인",
        "notifications_enabled": False,
    }


@app.post("/api/v1/device-events")
def device_event(event: SensorEventIn) -> dict:
    inserted = add_sensor_event(
        event.device_id,
        event.boot_id,
        event.seq,
        event.event_type,
        event.occurred_at,
        event.payload,
    )
    return {"accepted": True, "inserted": inserted, "duplicate": not inserted}


app.mount("/captures", StaticFiles(directory=CAPTURE_DIR), name="captures")
app.mount(
    "/dataset-images", StaticFiles(directory=DATASET_INBOX), name="dataset-images"
)

# Register the single-page web app last so every /api route keeps precedence.
if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")

