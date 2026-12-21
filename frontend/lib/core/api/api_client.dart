import 'dart:async';

import 'package:dio/dio.dart';
import 'package:jobeval/core/api/api_config.dart';
import 'package:jobeval/core/api/api_error.dart';
import 'package:jobeval/core/models/settings.dart';
import 'package:jobeval/core/models/workspace.dart';

class ApiClient {
  final Dio _dio;
  final ApiConfig _config;

  ApiClient({ApiConfig? config})
    : _config = config ?? const ApiConfig(),
      _dio = Dio() {
    _dio.options.baseUrl = _config.baseUrl;
    _dio.options.connectTimeout = _config.connectTimeout;
    _dio.options.receiveTimeout = _config.receiveTimeout;
    _dio.options.sendTimeout = _config.sendTimeout;
    _dio.options.headers = {'Accept': 'application/json'};
    _dio.interceptors.add(
      InterceptorsWrapper(onError: (e, handler) => handler.next(e)),
    );
  }

  Future<IntakeResponse> intake({
    required List<MultipartFile> files,
    String? name,
    int? quantity,
    String? currency,
    String? vlmPolicy,
    String? idempotencyKey,
  }) async {
    try {
      final formData = FormData.fromMap({
        'files': files,
        if (name != null) 'name': name,
        if (quantity != null) 'quantity': quantity,
        if (currency != null) 'currency': currency,
        if (vlmPolicy != null) 'vlm_policy': vlmPolicy,
        if (idempotencyKey != null) 'idempotency_key': idempotencyKey,
      });
      final response = await _dio.post('/api/v1/intake', data: formData);
      return IntakeResponse.fromJson(response.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    } catch (e) {
      throw ApiException(
        statusCode: 500,
        code: 'UNKNOWN_ERROR',
        message: e.toString(),
        retryable: false,
      );
    }
  }

  Future<WorkspaceSnapshot> workspace({
    required String projectId,
    String? runId,
  }) async {
    try {
      final query = <String, dynamic>{};
      if (runId != null) query['run_id'] = runId;
      final response = await _dio.get(
        '/api/v1/projects/$projectId/workspace',
        queryParameters: query.isEmpty ? null : query,
      );
      return WorkspaceSnapshot.fromJson(response.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    } catch (e) {
      throw ApiException(
        statusCode: 500,
        code: 'UNKNOWN_ERROR',
        message: e.toString(),
        retryable: false,
      );
    }
  }

  Future<ProjectList> listProjects() async {
    try {
      final response = await _dio.get('/api/v1/projects');
      return ProjectList.fromJson(response.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    } catch (e) {
      throw ApiException(
        statusCode: 500,
        code: 'UNKNOWN_ERROR',
        message: e.toString(),
        retryable: false,
      );
    }
  }

  Future<SettingsModel> getSettings() async {
    try {
      final response = await _dio.get('/api/v1/settings');
      return SettingsModel.fromJson(response.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    } catch (e) {
      throw ApiException(
        statusCode: 500,
        code: 'UNKNOWN_ERROR',
        message: e.toString(),
        retryable: false,
      );
    }
  }

  Future<SettingsModel> updateSettings(SettingsUpdate update) async {
    try {
      final response = await _dio.put(
        '/api/v1/settings',
        data: update.toJson(),
      );
      return SettingsModel.fromJson(response.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    } catch (e) {
      throw ApiException(
        statusCode: 500,
        code: 'UNKNOWN_ERROR',
        message: e.toString(),
        retryable: false,
      );
    }
  }

  Future<ReestimateResponse> reestimate({
    required String projectId,
    required int quantity,
    List<String>? includedLineIds,
    List<String>? includedOperationIds,
    QuoteOverrides? overrides,
  }) async {
    try {
      final response = await _dio.post(
        '/api/v1/projects/$projectId/estimate',
        data: EstimateRequest(
          quantity: quantity,
          includedLineIds: includedLineIds,
          includedOperationIds: includedOperationIds,
          overrides: overrides,
        ).toJson(),
      );
      return ReestimateResponse.fromJson(response.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    } catch (e) {
      throw ApiException(
        statusCode: 500,
        code: 'UNKNOWN_ERROR',
        message: e.toString(),
        retryable: false,
      );
    }
  }

  /// Resolve an API path against the configured backend origin.
  String resolveUrl(String pathOrUrl) {
    final value = pathOrUrl.trim();
    final uri = Uri.tryParse(value);
    if (uri != null && uri.hasScheme) return uri.toString();
    final base = _config.baseUrl.endsWith('/')
        ? _config.baseUrl
        : '${_config.baseUrl}/';
    return Uri.parse(base)
        .resolve(value.startsWith('/') ? value : '/$value')
        .toString();
  }

  /// Select the payload GLB URL when supplied, otherwise use the canonical
  /// project model endpoint.
  String modelGlbUrl({required String projectId, String? payloadUrl}) {
    final selected = payloadUrl?.trim();
    if (selected != null && selected.isNotEmpty) return resolveUrl(selected);
    return resolveUrl('/api/projects/$projectId/model.glb');
  }

  Future<RunView> getRun(String runId) async {
    try {
      final response = await _dio.get('/api/v1/runs/$runId');
      return RunView.fromJson(response.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    } catch (e) {
      throw ApiException(
        statusCode: 500,
        code: 'UNKNOWN_ERROR',
        message: e.toString(),
        retryable: false,
      );
    }
  }

  Future<RunView> cancelRun(String runId) async {
    try {
      final response = await _dio.post('/api/v1/runs/$runId/cancel');
      return RunView.fromJson(response.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    } catch (e) {
      throw ApiException(
        statusCode: 500,
        code: 'UNKNOWN_ERROR',
        message: e.toString(),
        retryable: false,
      );
    }
  }

  Future<RunView> rerunProject(String projectId) async {
    try {
      final response = await _dio.post('/api/v1/projects/$projectId/runs');
      return RunView.fromJson(response.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    } catch (e) {
      throw ApiException(
        statusCode: 500,
        code: 'UNKNOWN_ERROR',
        message: e.toString(),
        retryable: false,
      );
    }
  }

  Future<List<RunEventItem>> runEvents({
    required String runId,
    int afterSeq = 0,
    int limit = 500,
  }) async {
    try {
      final response = await _dio.get(
        '/api/v1/runs/$runId/events',
        queryParameters: {'after_seq': afterSeq, 'limit': limit},
      );
      final items = (response.data['items'] as List)
          .map((e) => RunEventItem.fromJson(e as Map<String, dynamic>))
          .toList();
      return items;
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    } catch (e) {
      throw ApiException(
        statusCode: 500,
        code: 'UNKNOWN_ERROR',
        message: e.toString(),
        retryable: false,
      );
    }
  }

  Future<Response> assetContent({required String assetId}) async {
    try {
      return await _dio.get(
        '/api/v1/assets/$assetId/content',
        options: Options(responseType: ResponseType.bytes),
      );
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    } catch (e) {
      throw ApiException(
        statusCode: 500,
        code: 'UNKNOWN_ERROR',
        message: e.toString(),
        retryable: false,
      );
    }
  }

  Future<Response> pageImage({
    required String assetId,
    required int pageNo,
    int dpi = 150,
  }) async {
    try {
      return await _dio.get(
        '/api/v1/assets/$assetId/pages/$pageNo/image',
        queryParameters: {'dpi': dpi},
        options: Options(responseType: ResponseType.bytes),
      );
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    } catch (e) {
      throw ApiException(
        statusCode: 500,
        code: 'UNKNOWN_ERROR',
        message: e.toString(),
        retryable: false,
      );
    }
  }

  Future<Response> runMesh(String runId) async {
    try {
      return await _dio.get('/api/v1/runs/$runId/mesh');
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    } catch (e) {
      throw ApiException(
        statusCode: 500,
        code: 'UNKNOWN_ERROR',
        message: e.toString(),
        retryable: false,
      );
    }
  }

  Future<Response> report({
    required String projectId,
    required String format,
  }) async {
    try {
      return await _dio.get(
        '/api/v1/projects/$projectId/report.$format',
        options: Options(responseType: ResponseType.bytes),
      );
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    } catch (e) {
      throw ApiException(
        statusCode: 500,
        code: 'UNKNOWN_ERROR',
        message: e.toString(),
        retryable: false,
      );
    }
  }
}
