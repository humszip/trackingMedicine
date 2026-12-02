from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator

KST_OFFSET = "+09:00"
WEEKDAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def db_path() -> Path:
    path = Path(os.getenv("PILLBOX_DB_PATH", "data/pillbox.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(db_path(), timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS devices (
    id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    online INTEGER NOT NULL DEFAULT 0,
    last_seen TEXT,
    camera_device TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS slots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT NOT NULL REFERENCES devices(id),
    weekday TEXT NOT NULL,
    expected_count INTEGER NOT NULL DEFAULT 0 CHECK(expected_count >= 0),
    expected_classes_json TEXT NOT NULL DEFAULT '[]',
    UNIQUE(device_id, weekday)
);

CREATE TABLE IF NOT EXISTS schedules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT NOT NULL REFERENCES devices(id),
    weekday TEXT NOT NULL,
    local_time TEXT NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1,
    version INTEGER NOT NULL DEFAULT 1,
    applied_to_esp32 INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL,
    UNIQUE(device_id, weekday)
);

CREATE TABLE IF NOT EXISTS occurrences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT NOT NULL REFERENCES devices(id),
    schedule_id INTEGER REFERENCES schedules(id),
    due_at TEXT NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('pending','confirmed','partial','missed','uncertain')),
    confirmed_at TEXT,
    delay_minutes INTEGER,
    evidence_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    UNIQUE(device_id, due_at)
);

CREATE TABLE IF NOT EXISTS inventory_estimates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slot_id INTEGER NOT NULL REFERENCES slots(id),
    exact_count INTEGER,
    min_count INTEGER,
    max_count INTEGER,
    needs_review INTEGER NOT NULL DEFAULT 0,
    confidence REAL,
    source TEXT NOT NULL,
    measured_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS inspections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT NOT NULL REFERENCES devices(id),
    image_path TEXT NOT NULL,
    annotated_path TEXT,
    result TEXT NOT NULL CHECK(result IN ('pass','review_required','failed')),
    slot_results_json TEXT NOT NULL,
    model_version TEXT NOT NULL,
    captured_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS inspection_reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    inspection_id INTEGER NOT NULL UNIQUE REFERENCES inspections(id),
    reviewer TEXT NOT NULL,
    counts_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sensor_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT NOT NULL REFERENCES devices(id),
    boot_id TEXT NOT NULL,
    seq INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    occurred_at TEXT,
    received_at TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    UNIQUE(device_id, boot_id, seq)
);

CREATE INDEX IF NOT EXISTS idx_occurrences_due_at ON occurrences(due_at);
CREATE INDEX IF NOT EXISTS idx_inspections_captured_at ON inspections(captured_at);
"""


def init_db() -> None:
    created_at = now_iso()
    camera = os.getenv("PILLBOX_CAMERA_DEVICE", "/dev/video0")
    with connect() as connection:
        connection.executescript(SCHEMA)
        connection.execute(
            """
            INSERT OR IGNORE INTO devices
                (id, display_name, online, camera_device, created_at)
            VALUES ('pillbox-01', '회전식 스마트 약통', 1, ?, ?)
            """,
            (camera, created_at),
        )
        for weekday in WEEKDAYS:
            connection.execute(
                """
                INSERT OR IGNORE INTO slots
                    (device_id, weekday, expected_count, expected_classes_json)
                VALUES ('pillbox-01', ?, 0, '[]')
                """,
                (weekday,),
            )
            connection.execute(
                """
                INSERT OR IGNORE INTO schedules
                    (device_id, weekday, local_time, enabled, version,
                     applied_to_esp32, updated_at)
                VALUES ('pillbox-01', ?, '09:00', 1, 1, 0, ?)
                """,
                (weekday, created_at),
            )
        count = connection.execute(
            "SELECT COUNT(*) AS count FROM inventory_estimates"
        ).fetchone()["count"]
        if count == 0:
            rows = connection.execute(
                "SELECT id, weekday FROM slots WHERE device_id = 'pillbox-01'"
            ).fetchall()
            for row in rows:
                connection.execute(
                    """
                    INSERT INTO inventory_estimates
                        (slot_id, exact_count, min_count, max_count,
                         needs_review, confidence, source, measured_at)
                    VALUES (?, NULL, NULL, NULL, 1, NULL, 'not_inspected', ?)
                    """,
                    (row["id"], created_at),
                )


def rows_as_dicts(rows: list[sqlite3.Row]) -> list[dict]:
    return [dict(row) for row in rows]


def add_sensor_event(
    device_id: str,
    boot_id: str,
    seq: int,
    event_type: str,
    occurred_at: str | None,
    payload: dict,
) -> bool:
    with connect() as connection:
        cursor = connection.execute(
            """
            INSERT OR IGNORE INTO sensor_events
                (device_id, boot_id, seq, event_type, occurred_at,
                 received_at, payload_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                device_id,
                boot_id,
                seq,
                event_type,
                occurred_at,
                now_iso(),
                json.dumps(payload, ensure_ascii=False),
            ),
        )
        return cursor.rowcount == 1

