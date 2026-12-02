# 회전식 스마트 약통 — 제작 설계 v0.1

작성일: 2026-11-19. **모형 알약을 사용하는 대학 학술제용 시제품 설계**. 약의 신원·실제 복용·의료기기 안전성을 보증하지 않는다.

## 확정한 설계 기준

- Ø180 mm, 7칸, 깊이 12 mm 트레이. 하루 1회, 한 칸에 한 회차분. 더 많은 복용 횟수는 별도 사양 변경이다.
- NEMA17 스테퍼 **1개**, 1:1 직결, 1/16 마이크로스텝. 원점 센서 + 7위치 인덱스 센서.
- 고정 덮개에 38° 인출 창. **수동 슬라이드 셔터 + 무전원 잠김 솔레노이드 1개 + 회전 위치 고정핀 솔레노이드 1개**. 회전만으로 잠금을 대체하지 않는다.
- 카메라 1개는 외부 바닥 프레임의 2020 프로파일 거치대에 고정. 덮개를 제거해도 위치 유지.
- 모터·베어링·트레이 전체를 하나의 로드셀 계량대 위에 설치. 외부 케이스·덮개·카메라는 계량대와 분리.
- 전체 계량은 인출 전후 변화만 측정한다. 7칸의 독립 무게를 얻지 못한다. **0.05g 감지는 미검증 도전 목표**이며 실패 시 그 무게의 인출 판정은 영상/사용자 확인으로 낮춘다.
- ESP32가 일정·인터록·모터를 담당하고 Raspberry Pi가 영상·DB·웹·텔레그램을 담당한다. Wi-Fi 장애가 로컬 일정 실행을 막지 않는다.

## 먼저 읽을 문서

1. [설계 충돌과 전체 구조](docs/system_architecture.md)
2. [치수·하중 경로·잠금·조립 설계](docs/mechanical_design.md)
3. [카메라 검사](docs/vision_design.md)
4. [계량 방식 비교와 0.05g 실험](docs/weighing.md)
5. [전자회로와 핀맵](docs/electronics.md)
6. [BOM·예산](docs/bom.md)
7. [상태 머신·통신·펌웨어 범위](docs/control.md)
8. [조립·10주 일정](docs/build_plan.md)
9. [검증 계획](docs/test_plan.md)
10. [공식 사양 출처](docs/sources.md)
11. [실행한 검증과 남은 검증](docs/validation.md)

## 파일 사용

![상단·단면·측면 구조](docs/figures/mechanical_views.png)

[전자 연결도](docs/figures/wiring.svg) · [CAD 조립 미리보기](docs/figures/cad_assembly.png)

`CAD/assembly.scad`는 조립 확인용이다. `CAD/tray.scad`, `case.scad`, `lid.scad`, `shutter.scad`, `shaft_hub.scad` 등 개별 파일을 OpenSCAD에서 F6 렌더 후 STL로 내보낸다. 부품별 출력 방향과 하드웨어 실측 항목은 [CAD 안내](CAD/README.md)를 따른다. 상용 모터·로드셀·잠금장치의 표시 형상은 구매품 외형 참조이며 출력하지 않는다.

`firmware/`에는 PlatformIO 설정과 ESP32 제어 초안, 하드웨어와 독립적인 인터록 핵심 코드 및 호스트 테스트가 있다. **기본값은 구동 미승인**이다. 실측 교정·인터록 검증 전 구동 승인 값을 바꾸지 않는다. 서버와 영상 인식 모델은 완제품으로 구현하지 않았으며 계약과 알고리즘을 문서화했다.

```powershell
python scripts/check_design.py
g++ -std=c++17 -Wall -Wextra -pedantic firmware/test/core_test.cpp -o firmware/test/core_test.exe
./firmware/test/core_test.exe
# PlatformIO 설치 환경에서:
# pio run -d firmware
```

## 제작 승인 게이트

G1 구매품 도면/실측 및 끼워맞춤 시편 → G2 빈 트레이 100회 정렬·인터록 → G3 하중 경로와 검출 한계 → G4 모형 알약 영상 검사 → G5 통합 시연.

CAD는 파라미터 기반 **초기 제작도**다. 실제 부품 공차, 출력 수축, 잠금핀 스트로크, 센서 스위칭 위치는 아직 실물 검증되지 않았다. 완성된 양산도면으로 간주하지 않는다. 이전 일정의 2026-12-18 마감까지는 약 4주만 남았으므로, 새 10주 계획과 그 마감은 동시에 만족하지 않는다. 단축안은 build_plan을 참고한다.
