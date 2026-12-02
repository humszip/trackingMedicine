from __future__ import annotations

import argparse
from pathlib import Path

import cv2

from app.color_detection import detect_colors, find_tray, summarize


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("image", type=Path)
    parser.add_argument("--tray", nargs=3, type=float, metavar=("X", "Y", "RADIUS"))
    args = parser.parse_args()
    frame = cv2.imread(str(args.image))
    if frame is None:
        raise SystemExit(f"Cannot read {args.image}")
    tray = tuple(args.tray) if args.tray else find_tray(frame)
    if tray is None:
        raise SystemExit("Tray not found. Specify --tray X Y RADIUS.")
    detections = detect_colors(frame, tray)
    print(f"count={len(detections)}")
    print(f"boxes={[item.as_dict() for item in detections]}")
    print(f"summary={summarize(detections)}")


if __name__ == "__main__":
    main()
