import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;

const navy = Color(0xFF173B57);
const teal = Color(0xFF1FA6A0);
const pageBackground = Color(0xFFF5F8FA);
const success = Color(0xFF2E9B65);
const warning = Color(0xFFF2A33A);
const danger = Color(0xFFD84A4A);

void main() => runApp(const PillboxApp());

class PillboxApp extends StatelessWidget {
  const PillboxApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      debugShowCheckedModeBanner: false,
      title: '스마트 약통',
      theme: ThemeData(
        useMaterial3: true,
        colorScheme: ColorScheme.fromSeed(
          seedColor: teal,
          primary: navy,
          secondary: teal,
          surface: Colors.white,
        ),
        scaffoldBackgroundColor: pageBackground,
        cardTheme: const CardThemeData(
          color: Colors.white,
          elevation: 0,
          margin: EdgeInsets.zero,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.all(Radius.circular(16)),
            side: BorderSide(color: Color(0xFFE2E8EC)),
          ),
        ),
      ),
      home: const DashboardPage(),
    );
  }
}

class ApiClient {
  static const baseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: '',
  );
  Uri _uri(String path) => Uri.parse('$baseUrl$path');

  Future<Map<String, dynamic>> getJson(String path) async {
    final response = await http
        .get(_uri(path))
        .timeout(const Duration(seconds: 8));
    if (response.statusCode != 200) {
      throw Exception('서버 응답 오류: ${response.statusCode}');
    }
    return jsonDecode(utf8.decode(response.bodyBytes)) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> postJson(
    String path, {
    Map<String, dynamic>? body,
  }) async {
    final response = await http
        .post(
          _uri(path),
          headers: body == null ? null : {'Content-Type': 'application/json'},
          body: body == null ? null : jsonEncode(body),
        )
        .timeout(const Duration(seconds: 30));
    if (response.statusCode != 200) {
      final payload = jsonDecode(utf8.decode(response.bodyBytes));
      throw Exception(payload['detail'] ?? '서버 응답 오류: ${response.statusCode}');
    }
    return jsonDecode(utf8.decode(response.bodyBytes)) as Map<String, dynamic>;
  }
}

class DashboardData {
  const DashboardData({
    required this.device,
    required this.today,
    required this.inventory,
    required this.camera,
  });

  final Map<String, dynamic> device;
  final Map<String, dynamic>? today;
  final List<Map<String, dynamic>> inventory;
  final Map<String, dynamic> camera;
}

class DashboardPage extends StatefulWidget {
  const DashboardPage({super.key});

  @override
  State<DashboardPage> createState() => _DashboardPageState();
}

class _DashboardPageState extends State<DashboardPage> {
  final _api = ApiClient();
  DashboardData? _data;
  Object? _error;
  bool _loading = true;
  bool _capturing = false;
  Map<String, dynamic>? _lastInspection;
  String? _datasetMessage;
  int _selectedIndex = 0;

  @override
  void initState() {
    super.initState();
    _refresh();
  }

  Future<void> _refresh() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final values = await Future.wait([
        _api.getJson('/api/v1/dashboard/today'),
        _api.getJson('/api/v1/inventory'),
        _api.getJson('/api/v1/camera/status'),
        _api
            .getJson('/api/v1/inspections/latest')
            .then<Map<String, dynamic>?>(
              (value) => value,
              onError: (Object error) => null,
            ),
      ]);
      final dashboard = values[0]!;
      final inventoryPayload = values[1]!;
      if (!mounted) return;
      setState(() {
        _data = DashboardData(
          device: dashboard['device'] as Map<String, dynamic>,
          today: dashboard['today'] as Map<String, dynamic>?,
          inventory: (inventoryPayload['items'] as List<dynamic>)
              .cast<Map<String, dynamic>>(),
          camera: values[2]!,
        );
        _lastInspection ??= values[3];
      });
    } catch (error) {
      if (mounted) setState(() => _error = error);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _capture() async {
    setState(() {
      _capturing = true;
      _error = null;
    });
    try {
      final result = await _api.postJson('/api/v1/vision/capture');
      if (!mounted) return;
      setState(() => _lastInspection = result);
    } catch (error) {
      if (mounted) setState(() => _error = error);
    } finally {
      if (mounted) setState(() => _capturing = false);
    }
  }

  Future<void> _captureDataset() async {
    setState(() {
      _capturing = true;
      _error = null;
    });
    try {
      final result = await _api.postJson(
        '/api/v1/dataset/capture?scene=pillbox_training',
      );
      if (!mounted) return;
      setState(() {
        _datasetMessage = '학습 사진 저장: ${result['filename']}';
      });
    } catch (error) {
      if (mounted) setState(() => _error = error);
    } finally {
      if (mounted) setState(() => _capturing = false);
    }
  }

  Future<void> _alignTray() async {
    final inspection = _lastInspection;
    if (inspection == null) return;
    final alignment = await showDialog<Map<String, dynamic>>(
      context: context,
      builder: (_) => _TrayAlignmentDialog(inspection: inspection),
    );
    if (!mounted || alignment == null) return;
    try {
      final result = await _api.postJson(
        '/api/v1/inspections/${inspection['inspection_id']}/align-tray',
        body: alignment,
      );
      if (!mounted || !identical(inspection, _lastInspection)) return;
      setState(() => _lastInspection = {...inspection, ...result});
    } catch (error) {
      if (!mounted) return;
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(error.toString())));
    }
  }

  @override
  Widget build(BuildContext context) {
    final isDesktop = MediaQuery.sizeOf(context).width >= 900;
    return Scaffold(
      appBar: isDesktop
          ? null
          : AppBar(
              backgroundColor: navy,
              foregroundColor: Colors.white,
              title: const Text('스마트 약통'),
              actions: [
                IconButton(
                  onPressed: _refresh,
                  icon: const Icon(Icons.refresh),
                ),
              ],
            ),
      body: Row(
        children: [
          if (isDesktop)
            _DesktopNavigation(
              selectedIndex: _selectedIndex,
              onSelected: (index) => setState(() => _selectedIndex = index),
            ),
          Expanded(
            child: RefreshIndicator(
              onRefresh: _refresh,
              child: SingleChildScrollView(
                physics: const AlwaysScrollableScrollPhysics(),
                padding: EdgeInsets.all(isDesktop ? 28 : 16),
                child: Align(
                  alignment: Alignment.topCenter,
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 1280),
                    child: _buildContent(isDesktop),
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
      bottomNavigationBar: isDesktop
          ? null
          : NavigationBar(
              selectedIndex: _selectedIndex,
              onDestinationSelected: (index) =>
                  setState(() => _selectedIndex = index),
              destinations: const [
                NavigationDestination(
                  icon: Icon(Icons.home_outlined),
                  label: '홈',
                ),
                NavigationDestination(icon: Icon(Icons.history), label: '기록'),
                NavigationDestination(
                  icon: Icon(Icons.medication_outlined),
                  label: '잔량',
                ),
                NavigationDestination(
                  icon: Icon(Icons.settings_outlined),
                  label: '설정',
                ),
              ],
            ),
    );
  }

  Widget _buildContent(bool isDesktop) {
    if (_loading && _data == null) {
      return const SizedBox(
        height: 500,
        child: Center(child: CircularProgressIndicator()),
      );
    }
    if (_data == null) {
      return _ErrorCard(
        message: '서버에 연결할 수 없습니다.\n${_error ?? ''}',
        onRetry: _refresh,
      );
    }

    final data = _data!;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _Header(data: data, onRefresh: _refresh, desktop: isDesktop),
        const SizedBox(height: 22),
        if (_error != null) ...[
          _InlineMessage(
            icon: Icons.error_outline,
            color: danger,
            text: _error.toString(),
          ),
          const SizedBox(height: 16),
        ],
        LayoutBuilder(
          builder: (context, constraints) {
            final wide = constraints.maxWidth >= 760;
            if (wide) {
              return IntrinsicHeight(
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Expanded(flex: 2, child: _TodayCard(today: data.today)),
                    const SizedBox(width: 14),
                    Expanded(
                      child: _CameraCard(
                        camera: data.camera,
                        capturing: _capturing,
                        onCapture: _capture,
                        onDatasetCapture: _captureDataset,
                      ),
                    ),
                    const SizedBox(width: 14),
                    const Expanded(child: _RateCard()),
                  ],
                ),
              );
            }
            return Column(
              children: [
                _TodayCard(today: data.today),
                const SizedBox(height: 12),
                _CameraCard(
                  camera: data.camera,
                  capturing: _capturing,
                  onCapture: _capture,
                  onDatasetCapture: _captureDataset,
                ),
                const SizedBox(height: 12),
                const _RateCard(),
              ],
            );
          },
        ),
        const SizedBox(height: 18),
        _RemainingDaysCard(
          inspection: _lastInspection,
          onAlign: _capturing ? null : _alignTray,
        ),
        const SizedBox(height: 18),
        _InspectionCard(result: _lastInspection),
        if (_datasetMessage != null) ...[
          const SizedBox(height: 12),
          _InlineMessage(
            icon: Icons.save_outlined,
            color: teal,
            text: _datasetMessage!,
          ),
        ],
        const SizedBox(height: 18),
        const _SafetyNotice(),
      ],
    );
  }
}

class _DesktopNavigation extends StatelessWidget {
  const _DesktopNavigation({
    required this.selectedIndex,
    required this.onSelected,
  });
  final int selectedIndex;
  final ValueChanged<int> onSelected;

  @override
  Widget build(BuildContext context) {
    const destinations = [
      (Icons.home_outlined, '홈'),
      (Icons.history, '복용 기록'),
      (Icons.medication_outlined, '약 잔량'),
      (Icons.bar_chart_outlined, '주간 분석'),
      (Icons.settings_outlined, '설정'),
    ];
    return Container(
      width: 220,
      color: navy,
      padding: const EdgeInsets.fromLTRB(18, 28, 18, 20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Row(
            children: [
              Icon(
                Icons.medication_liquid_outlined,
                color: Colors.white,
                size: 30,
              ),
              SizedBox(width: 10),
              Text(
                '스마트 약통',
                style: TextStyle(
                  color: Colors.white,
                  fontSize: 22,
                  fontWeight: FontWeight.w800,
                ),
              ),
            ],
          ),
          const SizedBox(height: 34),
          for (var index = 0; index < destinations.length; index++)
            Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: _NavButton(
                icon: destinations[index].$1,
                label: destinations[index].$2,
                selected: selectedIndex == index,
                onTap: () => onSelected(index),
              ),
            ),
          const Spacer(),
          const Text(
            '학술제 시제품\n실제 복용을 보증하지 않습니다.',
            style: TextStyle(color: Color(0xFFB9CBD7), height: 1.5),
          ),
        ],
      ),
    );
  }
}

class _NavButton extends StatelessWidget {
  const _NavButton({
    required this.icon,
    required this.label,
    required this.selected,
    required this.onTap,
  });
  final IconData icon;
  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: selected ? teal : Colors.transparent,
      borderRadius: BorderRadius.circular(12),
      child: InkWell(
        borderRadius: BorderRadius.circular(12),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
          child: Row(
            children: [
              Icon(icon, color: Colors.white),
              const SizedBox(width: 12),
              Text(
                label,
                style: const TextStyle(
                  color: Colors.white,
                  fontWeight: FontWeight.w700,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _Header extends StatelessWidget {
  const _Header({
    required this.data,
    required this.onRefresh,
    required this.desktop,
  });
  final DashboardData data;
  final VoidCallback onRefresh;
  final bool desktop;

  @override
  Widget build(BuildContext context) {
    final online = data.device['online'] == true;
    return Row(
      children: [
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                '보호자 대시보드',
                style: Theme.of(context).textTheme.headlineSmall
                    ?.copyWith(fontWeight: FontWeight.w800, color: navy),
              ),
              const SizedBox(height: 5),
              Text(
                '약 인출 여부와 추정 잔량을 확인합니다.',
                style: TextStyle(color: Colors.blueGrey.shade600),
              ),
            ],
          ),
        ),
        _StatusChip(
          icon: online ? Icons.wifi : Icons.wifi_off,
          label: online ? '온라인' : '연결 끊김',
          color: online ? success : danger,
        ),
        if (desktop) ...[
          const SizedBox(width: 8),
          IconButton(
            onPressed: onRefresh,
            tooltip: '새로고침',
            icon: const Icon(Icons.refresh),
          ),
        ],
      ],
    );
  }
}

class _TodayCard extends StatelessWidget {
  const _TodayCard({required this.today});
  final Map<String, dynamic>? today;

  @override
  Widget build(BuildContext context) {
    final state = today?['state'] as String? ?? 'pending';
    final confirmed = state == 'confirmed';
    final label = confirmed ? '인출 확인' : '예정 대기';
    final color = confirmed ? success : warning;
    final time = today?['confirmed_at'] as String?;
    return _Panel(
      title: '오늘의 복용',
      icon: Icons.event_available_outlined,
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.all(18),
        decoration: BoxDecoration(
          color: color.withValues(alpha: 0.12),
          borderRadius: BorderRadius.circular(14),
        ),
        child: Row(
          children: [
            CircleAvatar(
              backgroundColor: color,
              foregroundColor: Colors.white,
              child: Icon(confirmed ? Icons.check : Icons.schedule),
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    label,
                    style: TextStyle(
                      color: color,
                      fontSize: 24,
                      fontWeight: FontWeight.w900,
                    ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    time == null
                        ? '등록된 인출 기록이 없습니다.'
                        : '확인 시각 ${_timeOnly(time)}',
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _CameraCard extends StatelessWidget {
  const _CameraCard({
    required this.camera,
    required this.capturing,
    required this.onCapture,
    required this.onDatasetCapture,
  });
  final Map<String, dynamic> camera;
  final bool capturing;
  final VoidCallback onCapture;
  final VoidCallback onDatasetCapture;

  @override
  Widget build(BuildContext context) {
    final opened = camera['opened'] == true;
    final modelReady = camera['model_ready'] == true;
    return _Panel(
      title: '카메라',
      icon: Icons.videocam_outlined,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          _StatusChip(
            icon: opened ? Icons.check_circle_outline : Icons.error_outline,
            label: opened
                ? '연결됨 · ${camera['width']}×${camera['height']}'
                : '연결 안 됨',
            color: opened ? success : danger,
          ),
          const SizedBox(height: 8),
          _StatusChip(
            icon: modelReady ? Icons.memory : Icons.model_training,
            label: modelReady ? 'OpenCV · 빨강·베이지 검출' : '검출기 준비 안 됨',
            color: modelReady ? success : warning,
          ),
          ...[
            const SizedBox(height: 14),
            ClipRRect(
              borderRadius: BorderRadius.circular(12),
              child: AspectRatio(
                aspectRatio: 4 / 3,
                child: const _CameraPreview(),
              ),
            ),
            const SizedBox(height: 6),
            const Text(
              '약통 전체가 화면 안에 들어오고 알약끼리 겹치지 않도록 카메라를 맞춰주세요.',
              style: TextStyle(fontSize: 12, color: Color(0xFF607D8B)),
            ),
          ],
          const SizedBox(height: 14),
          FilledButton.icon(
            onPressed: modelReady && !capturing ? onCapture : null,
            icon: capturing
                ? const SizedBox.square(
                    dimension: 18,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  )
                : const Icon(Icons.camera_alt_outlined),
            label: Text(capturing ? '검사 중' : '알약 검사'),
          ),
          const SizedBox(height: 8),
          OutlinedButton.icon(
            onPressed: opened && !capturing ? onDatasetCapture : null,
            icon: const Icon(Icons.add_a_photo_outlined),
            label: const Text('학습 사진 저장'),
          ),
        ],
      ),
    );
  }
}

class _CameraPreview extends StatefulWidget {
  const _CameraPreview();

  @override
  State<_CameraPreview> createState() => _CameraPreviewState();
}

class _CameraPreviewState extends State<_CameraPreview> {
  final _client = http.Client();
  Timer? _timer;
  Uint8List? _frame;
  bool _failed = false;

  @override
  void initState() {
    super.initState();
    _refreshFrame();
  }

  Future<void> _refreshFrame() async {
    try {
      final uri = Uri.parse('${ApiClient.baseUrl}/api/v1/camera/preview.jpg');
      final response = await _client
          .get(uri)
          .timeout(const Duration(seconds: 5));
      if (response.statusCode != 200) {
        throw StateError('HTTP ${response.statusCode}');
      }
      if (!mounted) return;
      setState(() {
        _frame = response.bodyBytes;
        _failed = false;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() => _failed = true);
    }
    _timer = Timer(Duration(milliseconds: _failed ? 1800 : 450), _refreshFrame);
  }

  @override
  void dispose() {
    _timer?.cancel();
    _client.close();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final frame = _frame;
    if (!_failed && frame != null) {
      return Image.memory(frame, fit: BoxFit.contain, gaplessPlayback: true);
    }
    return ColoredBox(
      color: const Color(0xFFE8EEF1),
      child: Center(child: Text(_failed ? '카메라 연결 재시도 중' : '카메라 연결 중')),
    );
  }
}

class _RateCard extends StatelessWidget {
  const _RateCard();
  @override
  Widget build(BuildContext context) {
    return const _Panel(
      title: '주간 확인율',
      icon: Icons.bar_chart,
      child: Center(
        child: Column(
          children: [
            Text(
              '—',
              style: TextStyle(
                fontSize: 44,
                fontWeight: FontWeight.w900,
                color: teal,
              ),
            ),
            Text('확정 회차 데이터 수집 중', textAlign: TextAlign.center),
          ],
        ),
      ),
    );
  }
}

class _RemainingDaysCard extends StatelessWidget {
  const _RemainingDaysCard({required this.inspection, required this.onAlign});
  final Map<String, dynamic>? inspection;
  final VoidCallback? onAlign;

  @override
  Widget build(BuildContext context) {
    final days = (inspection?['remaining_days'] as List?) ?? const [];
    final captured = DateTime.tryParse('${inspection?['captured_at']}');
    const koreaOffset = Duration(hours: 9);
    final now = DateTime.now().toUtc().add(koreaOffset);
    final recorded = captured?.toUtc().add(koreaOffset);
    final elapsed = recorded == null
        ? 0
        : DateTime.utc(now.year, now.month, now.day)
              .difference(
                DateTime.utc(recorded.year, recorded.month, recorded.day),
              )
              .inDays;
    return _Panel(
      title: '복용 예정 · 추정 잔량',
      icon: Icons.medication_outlined,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (days.isEmpty)
            Text(
              inspection?['width'] == null
                  ? '알약 검사를 실행해 주세요.'
                  : '검사 사진에서 뚜껑이 열린 칸을 오늘로 지정해 주세요.',
            ),
          if (days.isNotEmpty && elapsed >= 7)
            const Text('이전 검사 기록입니다. 현재 잔량은 다시 검사해 주세요.'),
          for (final day in days)
            if ((day['day_offset'] as int) >= elapsed)
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: Text(
                  day['day_offset'] == elapsed
                      ? '오늘'
                      : '${day['day_offset'] - elapsed}일 뒤',
                ),
                trailing: Text('${day['detected_count']}개 검출'),
                subtitle: Text(
                  [
                    if (day['needs_review'] == true) '칸 경계 확인 필요',
                    if ((day['types'] as List).isEmpty) '검출된 알약 없음',
                    for (final type in day['types'])
                      '${type['display_name']} ${type['count']}개',
                  ].join(' · '),
                ),
              ),
          if (inspection?['width'] != null)
            OutlinedButton(
              onPressed: onAlign,
              child: Text(days.isEmpty ? '열린 칸을 오늘로 지정' : '칸 위치 다시 지정'),
            ),
          if (days.isNotEmpty)
            const Text('마지막 촬영 기준 추정치입니다. 잔량이 바뀌면 다시 검사해 주세요.'),
        ],
      ),
    );
  }
}

class _TrayAlignmentDialog extends StatefulWidget {
  const _TrayAlignmentDialog({required this.inspection});
  final Map<String, dynamic> inspection;

  @override
  State<_TrayAlignmentDialog> createState() => _TrayAlignmentDialogState();
}

class _TrayAlignmentDialogState extends State<_TrayAlignmentDialog> {
  final _points = <Offset>[];
  bool _clockwise = true;
  static const _steps = [
    '약통의 가운데 축을 눌러주세요.',
    '뚜껑이 열린 칸의 가운데를 눌러주세요.',
    '둥근 약통의 바깥 테두리를 눌러주세요.',
    '다음 칸으로 넘어가는 방향을 확인해 주세요.',
  ];

  @override
  Widget build(BuildContext context) {
    final inspection = widget.inspection;
    return AlertDialog(
      title: const Text('열린 칸을 오늘로 지정'),
      content: SizedBox(
        width: 560,
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(_steps[_points.length]),
              const SizedBox(height: 8),
              AspectRatio(
                aspectRatio:
                    (inspection['width'] as num) /
                    (inspection['height'] as num),
                child: LayoutBuilder(
                  builder: (context, bounds) => GestureDetector(
                    behavior: HitTestBehavior.opaque,
                    onTapUp: (event) {
                      if (_points.length == 3) return;
                      setState(
                        () => _points.add(
                          Offset(
                            event.localPosition.dx / bounds.maxWidth,
                            event.localPosition.dy / bounds.maxHeight,
                          ),
                        ),
                      );
                    },
                    child: Stack(
                      fit: StackFit.expand,
                      children: [
                        Image.network(
                          '${ApiClient.baseUrl}${inspection['image_url']}',
                          fit: BoxFit.fill,
                        ),
                        for (var i = 0; i < _points.length; i++)
                          Positioned(
                            left: _points[i].dx * bounds.maxWidth - 10,
                            top: _points[i].dy * bounds.maxHeight - 10,
                            child: CircleAvatar(
                              radius: 10,
                              backgroundColor: navy,
                              child: Text(
                                '${i + 1}',
                                style: const TextStyle(color: Colors.white),
                              ),
                            ),
                          ),
                      ],
                    ),
                  ),
                ),
              ),
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: Text(_clockwise ? '다음 칸은 시계 방향' : '다음 칸은 반시계 방향'),
                value: _clockwise,
                onChanged: (value) => setState(() => _clockwise = value),
              ),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('취소'),
        ),
        TextButton(
          onPressed: _points.isEmpty ? null : () => setState(_points.clear),
          child: const Text('다시 지정'),
        ),
        FilledButton(
          onPressed: _points.length != 3
              ? null
              : () => Navigator.pop(context, <String, dynamic>{
                  'center': {'x': _points[0].dx, 'y': _points[0].dy},
                  'today': {'x': _points[1].dx, 'y': _points[1].dy},
                  'rim': {'x': _points[2].dx, 'y': _points[2].dy},
                  'clockwise': _clockwise,
                }),
          child: const Text('잔량 저장'),
        ),
      ],
    );
  }
}

class _InspectionCard extends StatelessWidget {
  const _InspectionCard({required this.result});
  final Map<String, dynamic>? result;

  @override
  Widget build(BuildContext context) {
    if (result == null) {
      return const _Panel(
        title: '최근 카메라 검사',
        icon: Icons.image_search_outlined,
        child: Text('아직 이 화면에서 실행한 검사가 없습니다. 카메라 카드의 알약 검사를 눌러주세요.'),
      );
    }
    final needsReview = result!['result'] == 'review_required';
    final overallMode = result!['mode'] == 'overall';
    final trayFound = result!['tray_found'] != false;
    final slots = (result!['slots'] as List<dynamic>)
        .cast<Map<String, dynamic>>();
    final pillTypes = ((result!['pill_types'] as List<dynamic>?) ?? const [])
        .cast<Map<String, dynamic>>();
    return _Panel(
      title: '최근 카메라 검사',
      icon: Icons.image_search_outlined,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _InlineMessage(
            icon: needsReview
                ? Icons.warning_amber_rounded
                : Icons.check_circle_outline,
            color: needsReview ? warning : success,
            text: !trayFound
                ? '약통 테두리를 찾지 못했습니다. 열린 칸을 지정해 다시 계산하세요.'
                : needsReview
                ? '예상 수량과 다른 칸이 있습니다. 사용자 확인이 필요합니다.'
                : overallMode
                ? '현재 카메라 화면의 알약 후보를 검사했습니다.'
                : '7개 칸이 등록된 예상 수량과 일치합니다.',
          ),
          const SizedBox(height: 12),
          Text(
            trayFound
                ? '전체 ${result!['total_count'] ?? 0}개 · 외형 ${pillTypes.length}종'
                : '수량 판정 보류',
            style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w800),
          ),
          if (pillTypes.isNotEmpty) ...[
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                for (final type in pillTypes)
                  Chip(
                    avatar: const Icon(Icons.medication_outlined, size: 17),
                    label: Text('${type['display_name']} · ${type['count']}개'),
                  ),
              ],
            ),
          ],
          const SizedBox(height: 12),
          if (!overallMode)
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                for (final slot in slots)
                  Chip(
                    avatar: Icon(
                      slot['matches_expected'] == true
                          ? Icons.check
                          : Icons.close,
                      size: 17,
                      color: slot['matches_expected'] == true
                          ? success
                          : danger,
                    ),
                    label: Text(
                      '${slot['weekday']} · ${slot['detected_count']}/${slot['expected_count']}개'
                      '${slot['is_empty'] == true ? ' · 비어 있음' : _slotTypeLabel(slot)}',
                    ),
                  ),
              ],
            ),
          if (result!['annotated_url'] != null) ...[
            const SizedBox(height: 14),
            ClipRRect(
              borderRadius: BorderRadius.circular(12),
              child: Image.network(
                '${ApiClient.baseUrl}${result!['annotated_url']}',
                fit: BoxFit.contain,
                errorBuilder: (context, error, stackTrace) =>
                    const SizedBox.shrink(),
              ),
            ),
          ],
        ],
      ),
    );
  }

  static String _slotTypeLabel(Map<String, dynamic> slot) {
    final types = ((slot['types'] as List<dynamic>?) ?? const [])
        .cast<Map<String, dynamic>>();
    if (types.isEmpty) return '';
    final summary = types
        .map((type) => '${type['group_id']} ${type['count']}')
        .join(' · ');
    return ' · $summary';
  }
}

class _SafetyNotice extends StatelessWidget {
  const _SafetyNotice();
  @override
  Widget build(BuildContext context) {
    return const _InlineMessage(
      icon: Icons.info_outline,
      color: Color(0xFF607D8B),
      text:
          '이 화면은 약통에서의 인출과 모형 알약의 외형·개수 후보를 표시합니다. 실제 복용 또는 의약품 신원을 보증하지 않습니다.',
    );
  }
}

class _Panel extends StatelessWidget {
  const _Panel({required this.title, required this.icon, required this.child});
  final String title;
  final IconData icon;
  final Widget child;
  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(icon, color: navy),
                const SizedBox(width: 8),
                Text(
                  title,
                  style: const TextStyle(
                    fontSize: 18,
                    fontWeight: FontWeight.w800,
                    color: navy,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 16),
            child,
          ],
        ),
      ),
    );
  }
}

class _StatusChip extends StatelessWidget {
  const _StatusChip({
    required this.icon,
    required this.label,
    required this.color,
  });
  final IconData icon;
  final String label;
  final Color color;
  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(999),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 18, color: color),
          const SizedBox(width: 6),
          Text(
            label,
            style: TextStyle(color: color, fontWeight: FontWeight.w800),
          ),
        ],
      ),
    );
  }
}

class _InlineMessage extends StatelessWidget {
  const _InlineMessage({
    required this.icon,
    required this.color,
    required this.text,
  });
  final IconData icon;
  final Color color;
  final String text;
  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.1),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: color.withValues(alpha: 0.25)),
      ),
      child: Row(
        children: [
          Icon(icon, color: color),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              text,
              style: TextStyle(color: color, fontWeight: FontWeight.w700),
            ),
          ),
        ],
      ),
    );
  }
}

class _ErrorCard extends StatelessWidget {
  const _ErrorCard({required this.message, required this.onRetry});
  final String message;
  final VoidCallback onRetry;
  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          children: [
            const Icon(Icons.cloud_off, size: 46, color: danger),
            const SizedBox(height: 12),
            Text(message, textAlign: TextAlign.center),
            const SizedBox(height: 16),
            FilledButton.icon(
              onPressed: onRetry,
              icon: const Icon(Icons.refresh),
              label: const Text('다시 연결'),
            ),
          ],
        ),
      ),
    );
  }
}

String _timeOnly(String iso) {
  final parsed = DateTime.tryParse(iso)?.toLocal();
  if (parsed == null) return iso;
  return '${parsed.hour.toString().padLeft(2, '0')}:${parsed.minute.toString().padLeft(2, '0')}';
}
