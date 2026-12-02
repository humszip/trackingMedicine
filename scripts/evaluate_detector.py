from __future__ import annotations

import argparse
import os
from pathlib import Path

import cv2


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare pill detector thresholds.")
    parser.add_argument("image", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("--thresholds", default="0.10,0.15,0.20,0.25,0.30,0.35")
    parser.add_argument("--ious", default="0.45")
    parser.add_argument("--crop", help="Optional x1,y1,x2,y2 crop")
    args = parser.parse_args()

    os.environ["PILLBOX_YOLO_MODEL"] = str(args.model.resolve())
    os.environ["PILLBOX_YOLO_CONF"] = "0.10"
    from app.yolo_inference import detector

    frame = cv2.imread(str(args.image))
    if frame is None:
        raise SystemExit(f"Cannot read image: {args.image}")
    offset_x = offset_y = 0
    if args.crop:
        x1, y1, x2, y2 = (int(item) for item in args.crop.split(","))
        frame = frame[y1:y2, x1:x2]
        offset_x, offset_y = x1, y1
    for iou in (float(item) for item in args.ious.split(",")):
        detector.iou = iou
        for value in (float(item) for item in args.thresholds.split(",")):
            detector.confidence = value
            detections = detector.detect(frame)
            print(
                f"iou={iou:.2f} conf={value:.2f} count={len(detections)} "
                + " ".join(
                    f"{item.class_name}:{item.confidence:.3f}@"
                    f"({item.x1 + offset_x},{item.y1 + offset_y},"
                    f"{item.x2 + offset_x},{item.y2 + offset_y})"
                    for item in detections
                )
            )


if __name__ == "__main__":
    main()
