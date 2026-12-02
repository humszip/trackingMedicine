from __future__ import annotations

import ast
import os
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort


class ModelUnavailableError(RuntimeError):
    pass


@dataclass(frozen=True)
class Detection:
    class_id: int
    class_name: str
    confidence: float
    x1: int
    y1: int
    x2: int
    y2: int

    @property
    def center(self) -> tuple[float, float]:
        return ((self.x1 + self.x2) / 2, (self.y1 + self.y2) / 2)

    def as_dict(self) -> dict:
        return {
            "class_id": self.class_id,
            "class_name": self.class_name,
            "confidence": round(self.confidence, 4),
            "box": [self.x1, self.y1, self.x2, self.y2],
        }


def _letterbox(image: np.ndarray, size: int) -> tuple[np.ndarray, float, int, int]:
    height, width = image.shape[:2]
    scale = min(size / width, size / height)
    resized_width = int(round(width * scale))
    resized_height = int(round(height * scale))
    resized = cv2.resize(image, (resized_width, resized_height), interpolation=cv2.INTER_LINEAR)
    pad_x = (size - resized_width) // 2
    pad_y = (size - resized_height) // 2
    canvas = np.full((size, size, 3), 114, dtype=np.uint8)
    canvas[pad_y : pad_y + resized_height, pad_x : pad_x + resized_width] = resized
    return canvas, scale, pad_x, pad_y


def _xywh_to_xyxy(boxes: np.ndarray) -> np.ndarray:
    converted = boxes.copy()
    converted[:, 0] = boxes[:, 0] - boxes[:, 2] / 2
    converted[:, 1] = boxes[:, 1] - boxes[:, 3] / 2
    converted[:, 2] = boxes[:, 0] + boxes[:, 2] / 2
    converted[:, 3] = boxes[:, 1] + boxes[:, 3] / 2
    return converted


class YoloOnnxDetector:
    """Small YOLO detector using ONNX Runtime CPU without PyTorch on the Pi."""

    def __init__(self) -> None:
        self.model_path = Path(
            os.getenv(
                "PILLBOX_YOLO_MODEL",
                "/home/pi/workspace/smart-pillbox/app/backend/models/pill_yolo.onnx",
            )
        )
        self.image_size = int(os.getenv("PILLBOX_YOLO_IMGSZ", "640"))
        self.confidence = float(os.getenv("PILLBOX_YOLO_CONF", "0.20"))
        self.iou = float(os.getenv("PILLBOX_YOLO_IOU", "0.45"))
        self._session: ort.InferenceSession | None = None
        self._input_name = ""
        self.names: dict[int, str] = {0: "pill"}

    @property
    def ready(self) -> bool:
        return self.model_path.is_file()

    @property
    def model_version(self) -> str:
        return self.model_path.stem if self.ready else "model-not-installed"

    def _load(self) -> None:
        if self._session is not None:
            return
        if not self.ready:
            raise ModelUnavailableError(
                f"커스텀 알약 YOLO 모델이 없습니다: {self.model_path}. "
                "학습 후 ONNX 파일을 이 경로에 배포해야 합니다."
            )
        options = ort.SessionOptions()
        options.intra_op_num_threads = max(
            1, int(os.getenv("PILLBOX_YOLO_THREADS", "4"))
        )
        options.inter_op_num_threads = 1
        options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        self._session = ort.InferenceSession(
            str(self.model_path),
            sess_options=options,
            providers=["CPUExecutionProvider"],
        )
        self._input_name = self._session.get_inputs()[0].name
        raw_names = self._session.get_modelmeta().custom_metadata_map.get("names")
        if raw_names:
            try:
                parsed = ast.literal_eval(raw_names)
                if isinstance(parsed, dict):
                    self.names = {int(key): str(value) for key, value in parsed.items()}
                elif isinstance(parsed, list):
                    self.names = {
                        index: str(value) for index, value in enumerate(parsed)
                    }
            except (ValueError, SyntaxError):
                pass

    def detect(self, frame: np.ndarray) -> list[Detection]:
        self._load()
        assert self._session is not None
        prepared, scale, pad_x, pad_y = _letterbox(frame, self.image_size)
        tensor = cv2.cvtColor(prepared, cv2.COLOR_BGR2RGB)
        tensor = tensor.transpose(2, 0, 1).astype(np.float32) / 255.0
        tensor = np.expand_dims(tensor, axis=0)
        output = self._session.run(None, {self._input_name: tensor})[0]
        rows, already_nms = self._normalise_output(output)
        if rows.size == 0:
            return []

        if already_nms:
            boxes = rows[:, :4]
            scores = rows[:, 4]
            class_ids = rows[:, 5].astype(int)
        else:
            boxes = _xywh_to_xyxy(rows[:, :4])
            class_scores = rows[:, 4:]
            class_ids = np.argmax(class_scores, axis=1)
            scores = class_scores[np.arange(len(rows)), class_ids]

        keep = scores >= self.confidence
        boxes, scores, class_ids = boxes[keep], scores[keep], class_ids[keep]
        if len(boxes) == 0:
            return []

        boxes[:, [0, 2]] = (boxes[:, [0, 2]] - pad_x) / scale
        boxes[:, [1, 3]] = (boxes[:, [1, 3]] - pad_y) / scale
        height, width = frame.shape[:2]
        boxes[:, [0, 2]] = boxes[:, [0, 2]].clip(0, width - 1)
        boxes[:, [1, 3]] = boxes[:, [1, 3]].clip(0, height - 1)

        # Apply a final class-agnostic NMS even when the export reports Nx6.
        # Some community exports contain overlapping low-confidence boxes that
        # otherwise count the same physical pill more than once.
        xywh = [
            [float(x1), float(y1), float(x2 - x1), float(y2 - y1)]
            for x1, y1, x2, y2 in boxes
        ]
        indices = cv2.dnn.NMSBoxes(
            xywh, scores.tolist(), self.confidence, self.iou
        )
        selected = np.array(indices).reshape(-1).tolist() if len(indices) else []

        detections: list[Detection] = []
        for index in selected:
            x1, y1, x2, y2 = boxes[index].astype(int).tolist()
            class_id = int(class_ids[index])
            detections.append(
                Detection(
                    class_id=class_id,
                    class_name=self.names.get(class_id, f"class_{class_id}"),
                    confidence=float(scores[index]),
                    x1=x1,
                    y1=y1,
                    x2=x2,
                    y2=y2,
                )
            )
        return detections

    @staticmethod
    def _normalise_output(output: np.ndarray) -> tuple[np.ndarray, bool]:
        rows = np.squeeze(np.asarray(output))
        if rows.ndim == 1:
            rows = np.expand_dims(rows, axis=0)
        if rows.ndim != 2:
            raise RuntimeError(f"지원하지 않는 YOLO 출력 shape: {output.shape}")
        if rows.shape[1] == 6:
            return rows.astype(np.float32), True
        if rows.shape[0] < rows.shape[1]:
            rows = rows.T
        if rows.shape[1] < 5:
            raise RuntimeError(f"지원하지 않는 YOLO 출력 shape: {output.shape}")
        return rows.astype(np.float32), False


detector = YoloOnnxDetector()

