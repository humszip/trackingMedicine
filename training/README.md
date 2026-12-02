# 알약 YOLO 학습

Pi에서는 학습하지 않는다. 학습 PC에서 Ultralytics nano 모델을 미세조정하고 NMS가 포함된 정적 640×640 ONNX 모델로 내보낸다. Pi는 PyTorch 없이 ONNX Runtime CPU만 사용한다.

## 데이터 구조

```text
training/dataset/
├─ images/train
├─ images/val
├─ images/test
├─ labels/train
├─ labels/val
└─ labels/test
```

YOLO 라벨 한 줄은 `class_id center_x center_y width height`이며 좌표는 0~1로 정규화한다. 같은 연속 촬영 묶음을 train/val/test에 섞지 말고 촬영 세션 단위로 분리한다.

초기 목표는 모형 알약 3~5종이다. 각 종류마다 최소 200~300개의 라벨 인스턴스를 확보하고 다음 조건을 포함한다.

- 빈 약통과 알약 없음
- 각 칸과 다양한 회전 방향
- 1개, 여러 개, 부분 겹침
- 정상 조명, 약간 어두움, 반사, 그림자
- 손 가림과 등록되지 않은 물체
- 약통 바깥에 떨어진 알약

완전히 겹쳐 보이는 두 알은 영상만으로 확정하지 않고 `검사 불확실` 데이터로 별도 관리한다.

## 학습 PC

```powershell
py -3.11 -m venv .venv-yolo
.\.venv-yolo\Scripts\Activate.ps1
python -m pip install ultralytics
python training\train_and_export.py
```

GPU가 있으면 `device=0`, 없으면 CPU를 사용한다. 학습 후 생성된 `best.onnx`를 `pill_yolo.onnx`로 이름을 바꿔 Pi의 다음 경로에 배포한다.

```text
/home/pi/workspace/smart-pillbox/app/backend/models/pill_yolo.onnx
```

모델이 없을 때 서버는 색상 윤곽 방식으로 조용히 대체하지 않고 `503`과 `커스텀 모델 없음`을 반환한다.
