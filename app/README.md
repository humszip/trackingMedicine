# Smart Pillbox application

현재 구현은 능동 알림 없이 Raspberry Pi 카메라, SQLite, FastAPI와 Flutter Web을 연결한 첫 수직 기능이다.

## 구성

- `backend/`: Pi에서 실행하는 FastAPI, SQLite 스키마, OpenCV 색상 검사
- `flutter_web/`: 보호자용 반응형 Flutter Web 대시보드

## 현재 Pi 배포

```text
웹 대시보드: http://Pi5-Han.local:8000/
API 문서:    http://Pi5-Han.local:8000/docs
상태 확인:   http://Pi5-Han.local:8000/api/v1/health
```

로컬 이름이 해석되지 않으면 Pi의 현재 IPv4 주소를 사용한다. 외부 인터넷에 8000번 포트를 직접 공개하지 않는다.

## Pi 서비스

```bash
sudo systemctl status smart-pillbox-api.service
sudo systemctl restart smart-pillbox-api.service
journalctl -u smart-pillbox-api.service -n 100 --no-pager
```

서비스 경로는 `/home/pi/workspace/smart-pillbox/app/backend`, Python은 `/home/pi/workspace/venv/bin/python`이다.

## 개발 빌드

Windows 경로에 한글이 있으면 Flutter의 `impellerc`가 충돌할 수 있다. 영문 드라이브 별칭을 사용한다.

```powershell
subst S: "<프로젝트 폴더>"
Set-Location S:\app\flutter_web
S:\.tools\flutter\bin\flutter.bat analyze --no-pub
S:\.tools\flutter\bin\flutter.bat test --no-pub
S:\.tools\flutter\bin\flutter.bat build web --release --no-pub
```

## 카메라 검사 주의

`red_beige_v1`은 실습용 빨강·베이지 모형 알약을 대상으로 CIELAB 색상과 연결 영역을 이용해 수량을 추정한다. 알약 검사를 실행하고 사진에서 약통 중심, 열린 칸, 바깥 테두리를 지정하면 그 칸을 오늘로 잡아 회전 방향에 따라 7일 잔량을 계산한다. 색이 비슷한 물체나 서로 붙은 같은 색 알약에서는 오차가 생길 수 있다. 카메라 미리보기에서 약통 전체가 보이도록 맞춘다.

이 시스템은 모형 알약의 외형·개수 후보와 약통에서의 인출을 관측하며 실제 의약품 신원 또는 실제 복용을 보증하지 않는다.
