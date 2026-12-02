# Flutter Web UI 구현 명세

## 라우트

```text
/login
/dashboard
/history
/history/:occurrenceId
/inventory
/analytics
/alerts
/settings/schedule
/settings/device
/admin/refill
/admin/review
```

## 화면별 핵심 위젯

| 화면 | 위젯 |
|---|---|
|로그인|이메일, 비밀번호, 비밀번호 표시, 로그인 버튼|
|대시보드|DeviceStatusChip, TodayDoseCard, WeeklyAdherenceChart, SlotInventoryGrid, RecentEventList|
|기록|날짜 범위, 상태 필터, OccurrenceList, CSV 내보내기|
|회차 상세|EvidenceSummary, BeforeAfterViewer, WeightDeltaCard, ManualReviewPanel|
|잔량|SlotInventoryCard 7개, ConfidenceBadge, RefillRecommendation|
|분석|주간 확인율, 평균 지연, 요일별 미확인, 불확실 비율|
|보충|Stepper, CameraPreview, SlotInspectionGrid, ErrorResolutionPanel|
|설정|ScheduleEditor, DeviceSyncStatus, NotificationSettings|

## 상태 모델

```dart
enum WithdrawalState {
  confirmed,
  partial,
  missed,
  uncertain,
  pending,
}

class InventoryEstimate {
  final int? exactCount;
  final int? minCount;
  final int? maxCount;
  final bool needsReview;
}
```

`uncertain`을 `missed`로 변환하지 않는다. 재고가 확정되지 않으면 `exactCount`를 비워 두고 범위 또는 확인 필요 상태를 렌더링한다.

## Flutter 권장 구조

```text
lib/
├─ app/
│  ├─ router.dart
│  └─ theme.dart
├─ core/
│  ├─ api/
│  ├─ auth/
│  └─ widgets/
├─ features/
│  ├─ dashboard/
│  ├─ history/
│  ├─ inventory/
│  ├─ analytics/
│  ├─ refill/
│  └─ settings/
└─ main.dart
```

- 상태관리: Riverpod
- 라우팅: go_router
- HTTP: dio
- 모델: freezed/json_serializable 또는 수동 불변 모델
- 차트: fl_chart
- 반응형: LayoutBuilder와 명시적 breakpoint
- 실시간: SSE 우선, 필요 시 WebSocket

## 대시보드 와이어프레임

```text
┌──────────────────────────────────────────────────────────────┐
│ Smart Pillbox      온라인 · 마지막 동기화 10:31      보호자 │
├─────────────┬────────────────────────────────────────────────┤
│ 홈          │ 오늘의 복용                                   │
│ 복용 기록   │ ┌──────────────────┐ ┌─────────────────────┐ │
│ 약 잔량     │ │ 인출 확인 09:03  │ │ 다음 예정 내일 09:00│ │
│ 주간 분석   │ └──────────────────┘ └─────────────────────┘ │
│ 설정        │ 주간 확인율 86%      최근 이벤트               │
│             │ [차트]               [시간·상태 목록]          │
│             │                                                │
│             │ 요일별 추정 잔량                               │
│             │ 월 0  화 3  수 2  목 확인 필요  금 4  토 2  일 1│
└─────────────┴────────────────────────────────────────────────┘
```

## API 목업 예시

```json
{
  "device": {
    "id": "pillbox-01",
    "online": true,
    "lastSeen": "2026-12-02T10:31:20+09:00"
  },
  "today": {
    "dueAt": "2026-12-02T09:00:00+09:00",
    "state": "confirmed",
    "confirmedAt": "2026-12-02T09:03:12+09:00",
    "delayMinutes": 3
  },
  "inventory": [
    {"weekday": "MON", "exactCount": 0, "needsReview": false},
    {"weekday": "TUE", "exactCount": 3, "needsReview": false},
    {"weekday": "WED", "minCount": 1, "maxCount": 2, "needsReview": true}
  ]
}
```

## 접근성·오류 표시

- 모든 상태 배지에 텍스트와 아이콘을 함께 표시한다.
- 로딩 중 과거 상태를 최신인 것처럼 보이지 않게 `동기화 중`을 표시한다.
- API 오류 때 마지막 성공 데이터 시각을 보여준다.
- 모바일에서 표는 카드 목록으로 변환한다.
- 이미지 증거에는 촬영 시각·가림 여부·모델 버전을 함께 표시한다.
- `복용 완료` 대신 `약 인출 확인`을 사용한다.

