import 'dart:async';
import 'dart:convert';

import 'package:web_socket_channel/io.dart';
import 'package:jobeval/core/api/api_config.dart';

class SocketController {
  final ApiConfig config;
  final void Function(Map<String, dynamic> event) onEvent;
  final void Function(bool connected) onStatusChange;

  IOWebSocketChannel? _channel;
  Timer? _reconnectTimer;
  int _reconnectDelay = 500;
  String? _runId;
  int _lastSeq = 0;
  bool _disposed = false;
  bool get isConnected => _channel != null;

  SocketController({
    required this.config,
    required this.onEvent,
    required this.onStatusChange,
  });

  Future<void> connect(String runId, {int? afterSeq}) async {
    _disposed = false;
    _runId = runId;
    if (afterSeq != null) _lastSeq = afterSeq;
    _connect();
  }

  void _connect() {
    if (_disposed || _runId == null) return;
    final url =
        '${config.baseUrl.replaceAll('http', 'ws')}/api/v1/ws/runs/$_runId';
    _channel = IOWebSocketChannel.connect(Uri.parse(url));
    _channel!.stream.listen(
      (data) {
        try {
          final event = jsonDecode(data) as Map<String, dynamic>;
          final seq = event['seq'];
          if (seq is int && seq > _lastSeq) _lastSeq = seq;
          onEvent(event);
        } catch (_) {}
      },
      onDone: () {
        _channel = null;
        onStatusChange(false);
        _scheduleReconnect();
      },
      onError: (_) {
        _channel = null;
        onStatusChange(false);
        _scheduleReconnect();
      },
    );
    onStatusChange(true);
    _reconnectDelay = 500;
    if (_lastSeq > 0) {
      _channel!.sink.add(jsonEncode({'type': 'resume', 'after_seq': _lastSeq}));
    }
  }

  void _scheduleReconnect() {
    if (_disposed || _runId == null) return;
    _reconnectTimer?.cancel();
    _reconnectTimer = Timer(Duration(milliseconds: _reconnectDelay), () {
      _reconnectDelay = (_reconnectDelay * 2).clamp(500, 8000);
      _connect();
    });
    onStatusChange(false);
  }

  void disconnect() {
    _disposed = true;
    _reconnectTimer?.cancel();
    _channel?.sink.close();
    _channel = null;
  }
}
