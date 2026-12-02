"""Run this on a training PC, not on the Raspberry Pi."""

from pathlib import Path

from ultralytics import YOLO


ROOT = Path(__file__).resolve().parent
DATASET = ROOT / "pill_dataset.yaml"


def main() -> None:
    model = YOLO("yolo26n.pt")
    model.train(
        data=str(DATASET),
        epochs=100,
        imgsz=640,
        batch=8,
        patience=20,
        project=str(ROOT / "runs"),
        name="pill_yolo26n",
        device="cpu",
    )
    best = YOLO(str(ROOT / "runs" / "pill_yolo26n" / "weights" / "best.pt"))
    best.export(
        format="onnx",
        imgsz=640,
        simplify=True,
        dynamic=False,
        nms=True,
    )


if __name__ == "__main__":
    main()

