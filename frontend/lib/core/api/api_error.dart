import 'package:dio/dio.dart';

class ApiException implements Exception {
  final int statusCode;
  final String code;
  final String message;
  final bool retryable;
  final Map<String, dynamic> details;
  final String? requestId;

  ApiException({
    required this.statusCode,
    required this.code,
    required this.message,
    this.retryable = false,
    this.details = const {},
    this.requestId,
  });

  static String? _asString(dynamic v) {
    if (v == null) return null;
    if (v is String) return v;
    return v.toString();
  }

  static bool _asBool(dynamic v) {
    if (v == null) return false;
    if (v is bool) return v;
    return false;
  }

  static Map<String, dynamic>? _asMap(dynamic v) {
    if (v == null) return null;
    if (v is Map) return Map<String, dynamic>.from(v);
    return null;
  }

  factory ApiException.fromDio(DioException e) {
    try {
      final body = e.response?.data;
      final error = body is Map ? body['error'] : null;
      final errCode = error is Map ? error['code'] : null;
      final errMessage = error is Map ? error['message'] : null;
      final errRetryable = error is Map ? error['retryable'] : null;
      final errDetails = error is Map ? error['details'] : null;
      final errRequestId = error is Map ? error['request_id'] : null;

      return ApiException(
        statusCode: e.response?.statusCode ?? 500,
        code: _asString(errCode) ?? 'HTTP_ERROR',
        message:
            _asString(errMessage) ?? _asString(e.message) ?? 'Unknown error',
        retryable:
            _asBool(errRetryable) == true ||
            errCode == 'VLM_UNAVAILABLE' ||
            errCode == 'VLM_TIMEOUT' ||
            errCode == 'VLM_RATE_LIMITED' ||
            errCode == 'OCP_UNAVAILABLE' ||
            errCode == 'INTERNAL' ||
            e.type == DioExceptionType.connectionTimeout ||
            e.type == DioExceptionType.receiveTimeout ||
            e.type == DioExceptionType.connectionError,
        details: _asMap(errDetails) ?? {},
        requestId: _asString(errRequestId),
      );
    } catch (e) {
      return ApiException(
        statusCode: 500,
        code: 'UNKNOWN_ERROR',
        message: _asString(e) ?? 'Unknown error',
        retryable: false,
      );
    }
  }

  @override
  String toString() => 'ApiException($code: $message)';
}
