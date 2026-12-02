# Pill detector models

The deployed detector is the YOLO11 pill detector published at
<https://huggingface.co/piky/yolo11> under the MIT license.

- `pill_yolo.onnx`: active model used by the Raspberry Pi API
- `pill_yolo_n.onnx`: optional nano fallback (lower latency)
- `pill_yolo_m.onnx`: medium model (better detection in the current camera test)

The public model detects pill-like objects as `pill`, `capsule`, or `tablet`.
It does not identify a medicine, manufacturer, ingredient, or dosage. The API
therefore assigns temporary appearance groups (`알약 A`, `알약 B`, ...) only
within each inspection image.

Observed on Raspberry Pi 5 at 640 px input:

- YOLO11n: about 1.4 seconds per captured frame
- YOLO11m: about 2.6 seconds per captured frame and more candidates found in
  the current pillbox view

These figures are a single-scene engineering check, not an accuracy guarantee.
