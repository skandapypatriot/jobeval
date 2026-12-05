import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:web_socket_channel/web_socket_channel.dart';
import 'package:jobeval/core/api/api_client.dart';
import 'package:jobeval/core/api/api_config.dart';
import 'package:jobeval/core/models/json_data.dart';

final apiConfigProvider = StateProvider<String>((ref) => ApiConfig.baseUrl);

final apiClientProvider = Provider<ApiClient>((ref) {
  final baseUrl = ref.watch(apiConfigProvider);
  return ApiClient(baseUrl: baseUrl);
});

enum BackendState { checking, online, degraded, offline }

class HealthSnapshot {
  const HealthSnapshot({
    required this.state,
    required this.status,
    required this.version,
    required this.service,
    required this.details,
  });

  factory HealthSnapshot.fromJson(JsonMap json) {
    final status = JsonData.text(json['status'], fallback: 'unknown');
    final normalized = status.toLowerCase();
    final state = switch (normalized) {
      'healthy' || 'ok' || 'ready' || 'up' => BackendState.online,
      'degraded' || 'warning' => BackendState.degraded,
      _ => BackendState.offline,
    };
    return HealthSnapshot(
      state: state,
      status: status,
      version: JsonData.text(json['version'] ?? json['app_version']),
      service: JsonData.text(json['service'] ?? json['name']),
      details: json,
    );
  }

  final BackendState state;
  final String status;
  final String version;
  final String service;
  final JsonMap details;
}

final healthProvider = FutureProvider.autoDispose<HealthSnapshot>((ref) async {
  final response = await ref.watch(apiClientProvider).getHealth();
  return HealthSnapshot.fromJson(response);
});

final projectsProvider = FutureProvider.autoDispose<List<JsonMap>>((ref) async {
  return ref.watch(apiClientProvider).listProjects();
});

final recentJobsProvider =
    FutureProvider.autoDispose<List<JsonMap>>((ref) async {
  return ref.watch(apiClientProvider).listRecentJobs();
});

final projectProvider = FutureProvider.autoDispose.family<JsonMap, String>(
  (ref, projectId) async {
    return ref.watch(apiClientProvider).getProject(projectId);
  },
);

final filesProvider = FutureProvider.autoDispose.family<List<JsonMap>, String>(
  (ref, projectId) async {
    return ref.watch(apiClientProvider).listFiles(projectId);
  },
);

final analysisProvider = FutureProvider.autoDispose.family<JsonMap, String>(
  (ref, projectId) async {
    return ref.watch(apiClientProvider).getAnalysis(projectId);
  },
);

final featuresProvider =
    FutureProvider.autoDispose.family<List<JsonMap>, String>(
  (ref, projectId) async {
    return ref.watch(apiClientProvider).getFeatures(projectId);
  },
);

final drawingsProvider =
    FutureProvider.autoDispose.family<List<JsonMap>, String>(
  (ref, projectId) async {
    return ref.watch(apiClientProvider).getDrawings(projectId);
  },
);

final crossValidationProvider = FutureProvider.autoDispose
    .family<List<JsonMap>, String>((ref, projectId) async {
  return ref.watch(apiClientProvider).getCrossValidation(projectId);
});

final manufacturingPlanProvider =
    FutureProvider.autoDispose.family<JsonMap, String>((ref, projectId) async {
  return ref.watch(apiClientProvider).getManufacturingPlan(projectId);
});

final projectPricingProvider =
    FutureProvider.autoDispose.family<JsonMap, String>((ref, projectId) async {
  return ref.watch(apiClientProvider).getPricing(projectId);
});

final estimateProvider =
    FutureProvider.autoDispose.family<JsonMap, String>((ref, projectId) async {
  return ref.watch(apiClientProvider).getEstimate(projectId);
});

final globalPricingProvider = FutureProvider.autoDispose<JsonMap>((ref) async {
  return ref.watch(apiClientProvider).getGlobalPricing();
});

// ---------------------------------------------------------------------------
// Chat providers
// ---------------------------------------------------------------------------

final chatHistoryProvider =
    FutureProvider.autoDispose.family<List<JsonMap>, String>((ref, projectId) async {
  return ref.watch(apiClientProvider).getChatHistory(projectId);
});

// ---------------------------------------------------------------------------
// Config providers (backend /api/v1/config)
// ---------------------------------------------------------------------------

final configProvider = FutureProvider.autoDispose<JsonMap>((ref) async {
  return ref.watch(apiClientProvider).getConfig();
});

final configUpdateProvider = StateProvider.autoDispose<JsonMap?>((ref) => null);

// ---------------------------------------------------------------------------
// WebSocket providers
// ---------------------------------------------------------------------------

class ProgressSnapshot {
  const ProgressSnapshot({
    required this.stage,
    required this.progress,
    required this.message,
    this.details,
  });

  factory ProgressSnapshot.fromJson(JsonMap json) {
    return ProgressSnapshot(
      stage: JsonData.text(json['stage'], fallback: 'unknown'),
      progress: JsonData.number(json['progress'], fallback: 0).toInt(),
      message: JsonData.text(json['message'], fallback: ''),
      details: JsonData.map(json['details'] ?? {}),
    );
  }

  final String stage;
  final int progress;
  final String message;
  final JsonMap? details;
}

class LogEntry {
  const LogEntry({
    required this.level,
    required this.message,
    required this.source,
    required this.timestamp,
  });

  factory LogEntry.fromJson(JsonMap json) {
    return LogEntry(
      level: JsonData.text(json['level'], fallback: 'INFO'),
      message: JsonData.text(json['message'], fallback: ''),
      source: JsonData.text(json['source'], fallback: 'backend'),
      timestamp: JsonData.text(json['timestamp'], fallback: ''),
    );
  }

  final String level;
  final String message;
  final String source;
  final String timestamp;
}

class WebSocketState {
  const WebSocketState({
    this.progress,
    this.logs = const [],
    this.connected = false,
    this.error,
  });

  final ProgressSnapshot? progress;
  final List<LogEntry> logs;
  final bool connected;
  final String? error;
}

class WebSocketChannelWrapper {
  WebSocketChannelWrapper(this.projectId, WebSocketChannel channel)
      : _channel = channel,
        _controller = StreamController<WebSocketMessage>.broadcast() {
    _channel.stream.listen(
      (message) => _controller.add(WebSocketMessage.fromJson(message as String)),
      onError: (error) => _controller.addError(error),
      onDone: () => _controller.close(),
    );
  }

  final String projectId;
  final WebSocketChannel _channel;
  final StreamController<WebSocketMessage> _controller;

  Stream<WebSocketMessage> get stream => _controller.stream;

  void send(String message) {
    _channel.sink.add(message);
  }

  void close() {
    _channel.sink.close();
    _controller.close();
  }
}

class WebSocketMessage {
  const WebSocketMessage({
    required this.type,
    this.stage,
    this.progress,
    this.message,
    this.details,
    this.level,
    this.source,
    this.timestamp,
    this.event,
    this.data,
  });

  factory WebSocketMessage.fromJson(String json) {
    final map = jsonDecode(json) as Map<String, dynamic>;
    return WebSocketMessage(
      type: map['type'] as String,
      stage: map['stage'] as String?,
      progress: (map['progress'] as num?)?.toInt(),
      message: map['message'] as String?,
      details: map['details'] as Map<String, dynamic>?,
      level: map['level'] as String?,
      source: map['source'] as String?,
      timestamp: map['timestamp'] as String?,
      event: map['event'] as String?,
      data: map['data'] as Map<String, dynamic>?,
    );
  }

  final String type;
  final String? stage;
  final int? progress;
  final String? message;
  final Map<String, dynamic>? details;
  final String? level;
  final String? source;
  final String? timestamp;
  final String? event;
  final Map<String, dynamic>? data;
}

final webSocketProvider = StateProvider.autoDispose<WebSocketState>((ref) {
  return const WebSocketState();
});

final webSocketChannelProvider = StateProvider.autoDispose<WebSocketChannelWrapper?>((ref) => null);

// Stream that emits progress updates
final webSocketProgressProvider = StreamProvider.autoDispose<ProgressSnapshot?>((ref) {
  final channel = ref.watch(webSocketChannelProvider);
  if (channel == null) return const Stream.empty();
  return channel.stream
      .where((msg) => msg.type == 'progress')
      .map((msg) => ProgressSnapshot(
            stage: msg.stage ?? 'unknown',
            progress: msg.progress ?? 0,
            message: msg.message ?? '',
            details: msg.details,
          ));
});

// Stream that accumulates log entries
final webSocketLogsProvider = StreamProvider.autoDispose<List<LogEntry>>((ref) {
  final channel = ref.watch(webSocketChannelProvider);
  if (channel == null) return const Stream.empty();
  return channel.stream
      .where((msg) => msg.type == 'log')
      .map((msg) => LogEntry(
            level: msg.level ?? 'INFO',
            message: msg.message ?? '',
            source: msg.source ?? 'backend',
            timestamp: msg.timestamp ?? '',
          ))
      .transform(_LogAccumulator());
});

class _LogAccumulator extends StreamTransformerBase<LogEntry, List<LogEntry>> {
  @override
  Stream<List<LogEntry>> bind(Stream<LogEntry> stream) {
    final controller = StreamController<List<LogEntry>>();
    final buffer = <LogEntry>[];
    late StreamSubscription<LogEntry> subscription;
    subscription = stream.listen(
      (entry) {
        buffer.add(entry);
        controller.add(List.unmodifiable(buffer));
      },
      onError: controller.addError,
      onDone: controller.close,
    );
    controller.onCancel = () => subscription.cancel();
    return controller.stream;
  }
}

final webSocketEventsProvider = StreamProvider.autoDispose<WebSocketMessage>((ref) {
  final channel = ref.watch(webSocketChannelProvider);
  if (channel == null) return const Stream.empty();
  return channel.stream.where((msg) => msg.type == 'event');
});

/// Whether the project socket should connect automatically. Widget tests
/// override this to `false` so they never open a real network connection.
final webSocketAutoConnectProvider = Provider<bool>((ref) => true);

/// Owns the lifecycle of the project WebSocket: connect, auto-reconnect and
/// invalidate the data providers when the backend pushes an event.
class ProjectSocketController {
  ProjectSocketController(this._ref, this.projectId);

  final Ref _ref;
  final String projectId;
  WebSocketChannelWrapper? _channel;
  StreamSubscription<WebSocketMessage>? _subscription;
  Timer? _retryTimer;
  bool _disposed = false;

  void connect() {
    if (_disposed) return;
    final baseUrl = _ref.read(apiClientProvider).baseUrl;
    final base = Uri.parse(baseUrl);
    final wsScheme = base.scheme == 'https' ? 'wss' : 'ws';
    final wsUri = base.replace(
      scheme: wsScheme,
      path: '${base.path.replaceAll(RegExp(r'/+$'), '')}/ws/$projectId',
    );
    try {
      final raw = WebSocketChannel.connect(wsUri);
      final wrapper = WebSocketChannelWrapper(projectId, raw);
      _channel = wrapper;
      _ref.read(webSocketChannelProvider.notifier).state = wrapper;
      _subscription = wrapper.stream.listen(
        _onMessage,
        onError: (_) => _scheduleReconnect(),
        onDone: _scheduleReconnect,
        cancelOnError: true,
      );
    } catch (_) {
      _scheduleReconnect();
    }
  }

  void _onMessage(WebSocketMessage message) {
    if (_disposed) return;
    final event = message.event ?? '';
    if (event.contains('analysis') || event.contains('job')) {
      _ref.invalidate(analysisProvider(projectId));
      _ref.invalidate(projectProvider(projectId));
      _ref.invalidate(filesProvider(projectId));
    }
    if (event.contains('estimate') || event.contains('pricing')) {
      _ref.invalidate(estimateProvider(projectId));
      _ref.invalidate(pricingBreakdownProvider(projectId));
    }
    if (event.contains('config')) {
      _ref.invalidate(configProvider);
    }
    if (event.contains('file') || event.contains('upload')) {
      _ref.invalidate(filesProvider(projectId));
    }
  }

  void _scheduleReconnect() {
    if (_disposed) return;
    _subscription?.cancel();
    _subscription = null;
    _channel?.close();
    _channel = null;
    _ref.read(webSocketChannelProvider.notifier).state = null;
    _retryTimer?.cancel();
    _retryTimer = Timer(const Duration(seconds: 3), () {
      if (!_disposed) connect();
    });
  }

  void dispose() {
    _disposed = true;
    _retryTimer?.cancel();
    _retryTimer = null;
    _subscription?.cancel();
    _subscription = null;
    _channel?.close();
    _channel = null;
  }
}

final projectSocketProvider =
    Provider.autoDispose.family<ProjectSocketController, String>((ref, projectId) {
  final controller = ProjectSocketController(ref, projectId);
  ref.onDispose(controller.dispose);
  if (ref.watch(webSocketAutoConnectProvider)) {
    // Defer so we never mutate provider state during a widget build.
    Future.microtask(controller.connect);
  }
  return controller;
});

// ---------------------------------------------------------------------------
// Pricing providers (for unified Overview screen)
// ---------------------------------------------------------------------------

class PricingSummary {
  const PricingSummary({
    required this.currency,
    required this.quantity,
    required this.minimumQuantity,
    required this.chargedQuantity,
    required this.total,
    required this.currencySymbol,
    required this.lines,
    this.materialCost,
    this.labourCost,
    this.setupCost,
    this.toolCost,
    this.inspectionCost,
    this.overheadCost,
    this.marginCost,
    this.contingencyCost,
    this.taxCost,
    this.warnings = const [],
  });

  factory PricingSummary.fromJson(JsonMap json) {
    final lines = (json['lines'] as List<dynamic>? ?? [])
        .map((e) => PricingLineItem.fromJson(e as JsonMap))
        .toList();

    return PricingSummary(
      currency: JsonData.text(json['currency'], fallback: 'INR'),
      quantity: JsonData.integer(json['quantity'], fallback: 1),
      minimumQuantity: JsonData.integer(json['minimum_quantity'], fallback: 1),
      chargedQuantity: JsonData.integer(json['charged_quantity'], fallback: 1),
      total: JsonData.number(json['total'], fallback: 0),
      currencySymbol: JsonData.text(json['currency'], fallback: '₹'),
      lines: lines,
      materialCost: JsonData.number(json['material_cost']),
      labourCost: JsonData.number(json['labour_cost']),
      setupCost: JsonData.number(json['setup_cost']),
      toolCost: JsonData.number(json['tool_cost']),
      inspectionCost: JsonData.number(json['inspection_cost']),
      overheadCost: JsonData.number(json['overhead_cost']),
      marginCost: JsonData.number(json['margin_cost']),
      contingencyCost: JsonData.number(json['contingency_cost']),
      taxCost: JsonData.number(json['tax_cost']),
      warnings: (json['warnings'] as List<dynamic>? ?? []).map((e) => e.toString()).toList(),
    );
  }

  final String currency;
  final int quantity;
  final int minimumQuantity;
  final int chargedQuantity;
  final double total;
  final String currencySymbol;
  final List<PricingLineItem> lines;
  final double? materialCost;
  final double? labourCost;
  final double? setupCost;
  final double? toolCost;
  final double? inspectionCost;
  final double? overheadCost;
  final double? marginCost;
  final double? contingencyCost;
  final double? taxCost;
  final List<String> warnings;
}

class PricingLineItem {
  PricingLineItem({
    required this.id,
    required this.label,
    required this.quantity,
    required this.unit,
    required this.rate,
    required this.basis,
    required this.formula,
    this.subtotal,
    this.isOverride = false,
    this.overrideValue,
    required this.source,
    this.note,
    this.checked = true,
  });

  factory PricingLineItem.fromJson(JsonMap json) {
    return PricingLineItem(
      id: JsonData.text(json['id'], fallback: ''),
      label: JsonData.text(json['label'], fallback: ''),
      quantity: JsonData.number(json['quantity'], fallback: 0).toDouble(),
      unit: JsonData.text(json['unit'], fallback: ''),
      rate: JsonData.number(json['rate']),
      basis: JsonData.text(json['basis'], fallback: ''),
      formula: JsonData.text(json['formula'], fallback: ''),
      subtotal: JsonData.number(json['subtotal']),
      isOverride: json['is_override'] as bool? ?? false,
      overrideValue: JsonData.number(json['override_value']),
      source: JsonData.text(json['source'], fallback: 'calculated'),
      note: JsonData.text(json['note']),
      checked: json['checked'] as bool? ?? true,
    );
  }

  final String id;
  final String label;
  final double quantity;
  final String unit;
  final double? rate;
  final String basis;
  final String formula;
  final double? subtotal;
  final bool isOverride;
  final double? overrideValue;
  final String source;
  final String? note;
  bool checked;
}

final estimateSummaryProvider = FutureProvider.autoDispose.family<PricingSummary, String>((ref, projectId) async {
  final estimate = await ref.watch(apiClientProvider).getEstimate(projectId);
  return PricingSummary.fromJson(estimate);
});

final pricingBreakdownProvider = FutureProvider.autoDispose.family<List<PricingLineItem>, String>((ref, projectId) async {
  final estimate = await ref.watch(apiClientProvider).getEstimate(projectId);
  final lines = (estimate['lines'] as List<dynamic>? ?? [])
      .map((e) => PricingLineItem.fromJson(e as JsonMap))
      .toList();
  return lines;
});

// ---------------------------------------------------------------------------
// File view providers
// ---------------------------------------------------------------------------

final fileViewProvider =
    FutureProvider.autoDispose.family<JsonMap, String>((ref, fileId) async {
  return ref.watch(apiClientProvider).getFileViewUrl(fileId);
});

final fileContentProvider = FutureProvider.autoDispose.family<Uint8List, String>((ref, fileId) async {
  return ref.watch(apiClientProvider).downloadFileBytes(fileId);
});