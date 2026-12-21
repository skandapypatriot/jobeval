import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:jobeval/core/api/api_client.dart';
import 'package:jobeval/core/api/api_error.dart';
import 'package:jobeval/core/models/quote.dart';
import 'package:jobeval/core/models/workspace.dart';

class WorkspaceState {
  final bool isEmpty;
  final bool uploading;
  final WorkspaceSnapshot? snapshot;
  final ApiException? error;
  final ConfidenceDoc? confidence;
  final String? statusMessage;
  final bool isLoading;
  final bool isRecalculating;
  final MaterialOverride? materialOverride;
  WorkspaceState({
    this.isEmpty = true,
    this.uploading = false,
    this.snapshot,
    this.error,
    this.confidence,
    this.statusMessage,
    this.isLoading = false,
    this.isRecalculating = false,
    this.materialOverride,
  });
  WorkspaceState copyWith({
    bool? isEmpty,
    bool? uploading,
    WorkspaceSnapshot? snapshot,
    ApiException? error,
    ConfidenceDoc? confidence,
    String? statusMessage,
    bool? isLoading,
    bool? isRecalculating,
    MaterialOverride? materialOverride,
    bool clearError = false,
  }) {
    return WorkspaceState(
      isEmpty: isEmpty ?? this.isEmpty,
      uploading: uploading ?? this.uploading,
      snapshot: snapshot ?? this.snapshot,
      error: clearError ? null : (error ?? this.error),
      confidence: confidence ?? this.confidence,
      statusMessage: statusMessage ?? this.statusMessage,
      isLoading: isLoading ?? this.isLoading,
      isRecalculating: isRecalculating ?? this.isRecalculating,
      materialOverride: materialOverride ?? this.materialOverride,
    );
  }
}

class WorkspaceController extends StateNotifier<WorkspaceState> {
  final ApiClient _api;
  Timer? _pollTimer;
  String? _runId;
  String? _projectId;
  bool _disposed = false;
  QuoteOverrides _overrides = const QuoteOverrides();
  final Set<String> _includedOperationIds = <String>{};

  WorkspaceController(this._api) : super(WorkspaceState());

  Future<void> bootstrap({String? projectId, String? runId}) async {
    state = state.copyWith(isLoading: true, clearError: true);
    _stopPoll();
    _projectId = projectId;
    _runId = runId;
    if (projectId == null) {
      state = WorkspaceState();
      return;
    }
    await _loadWorkspace(projectId, runId);
    _startPoll(projectId, runId);
    state = state.copyWith(isLoading: false);
  }

  Future<void> intakeWithFiles({
    required List<MultipartFile> files,
    int quantity = 1,
    String? currency,
    String? vlmPolicy,
    String? name,
    String? idempotencyKey,
  }) async {
    await intakeWithFilesAndReturnProject(
      files: files,
      quantity: quantity,
      currency: currency,
      vlmPolicy: vlmPolicy,
      name: name,
      idempotencyKey: idempotencyKey,
    );
  }

  /// Uploads files and returns the new project id (or null on failure).
  Future<String?> intakeWithFilesAndReturnProject({
    required List<MultipartFile> files,
    int quantity = 1,
    String? currency,
    String? vlmPolicy,
    String? name,
    String? idempotencyKey,
  }) async {
    state = state.copyWith(uploading: true, isLoading: true, clearError: true);
    try {
      final response = await _api.intake(
        files: files,
        name: name,
        quantity: quantity,
        currency: currency,
        vlmPolicy: vlmPolicy,
        idempotencyKey: idempotencyKey,
      );
      _projectId = response.projectId;
      _runId = response.runId;
      await _loadWorkspace(response.projectId, response.runId);
      _startPoll(response.projectId, response.runId);
      if (!_disposed) {
        state = state.copyWith(uploading: false, isLoading: false);
      }
      return response.projectId;
    } catch (e) {
      final apiException = e is ApiException
          ? e
          : ApiException(
              statusCode: 500,
              code: 'INTAKE_FAILED',
              message: e.toString(),
              retryable: true,
            );
      state = state.copyWith(
        error: apiException,
        uploading: false,
        isLoading: false,
      );
      debugPrint('Intake failed: $apiException');
      return null;
    } finally {
      if (!_disposed) state = state.copyWith(uploading: false);
    }
  }

  Future<void> _loadWorkspace(String projectId, [String? runId]) async {
    final snapshot = await _api.workspace(projectId: projectId, runId: runId);
    if (_disposed) return;
    state = state.copyWith(
      isEmpty: false,
      snapshot: snapshot,
      isLoading: false,
      statusMessage: null,
    );
  }

  void _startPoll(String projectId, String? runId) {
    if (runId == null) return;
    _pollTimer = Timer.periodic(const Duration(seconds: 1), (_) async {
      if (_disposed || _runId != runId) return;
      try {
        final snapshot = await _api.workspace(
          projectId: projectId,
          runId: runId,
        );
        if (_disposed) return;
        state = state.copyWith(snapshot: snapshot);
        if (snapshot.activeRun?.isTerminal == true) {
          _stopPoll();
        }
      } catch (_) {}
    });
  }

  void _stopPoll() {
    _pollTimer?.cancel();
    _pollTimer = null;
  }

  Future<void> setQuantity(int quantity) async {
    await _recalculate(quantity: quantity);
  }

  Future<void> updateMaterial(MaterialOverride material) async {
    _overrides = _overrides.copyWith(material: material);
    if (!_disposed) {
      state = state.copyWith(materialOverride: material);
    }
    await _recalculate();
  }

  Future<void> updateEnvelope(EnvelopeOverride envelope) async {
    _overrides = _overrides.copyWith(envelope: envelope);
    await _recalculate();
  }

  Future<void> updateTolerance(ToleranceOverride tolerance) async {
    _overrides = _overrides.copyWith(tolerance: tolerance);
    await _recalculate();
  }

  Future<void> includeOperation(String operationId) async {
    if (operationId.isEmpty) return;
    _includedOperationIds.add(operationId);
    await _recalculate();
  }

  Future<void> toggleLine(String lineId, bool checked) =>
      toggleLines(<String>[lineId], checked);

  Future<void> toggleLines(Iterable<String> lineIds, bool checked) async {
    final ids = lineIds.where((id) => id.isNotEmpty).toSet();
    if (ids.isEmpty) return;
    final included = _includedIds().toSet();
    if (checked) {
      included.addAll(ids);
    } else {
      included.removeAll(ids);
    }
    await _recalculate(includedLineIds: included.toList(growable: false));
  }

  Future<void> _recalculate({
    int? quantity,
    List<String>? includedLineIds,
  }) async {
    final pid = _projectId;
    if (pid == null) return;
    state = state.copyWith(isRecalculating: true, clearError: true);
    try {
      final response = await _api.reestimate(
        projectId: pid,
        quantity: quantity ?? state.snapshot?.estimate?.quantity ?? 1,
        includedLineIds: includedLineIds ?? _includedIds(),
        includedOperationIds: _includedOperationIds.toList(growable: false),
        overrides: _overrides,
      );
      if (_disposed) return;
      state = state.copyWith(
        snapshot: state.snapshot?.copyWithEstimate(response.estimate),
        confidence: response.confidence,
        isRecalculating: false,
      );
    } on ApiException catch (e) {
      if (_disposed) return;
      state = state.copyWith(error: e, isRecalculating: false);
    } catch (e) {
      if (_disposed) return;
      state = state.copyWith(
        error: ApiException(
          statusCode: 500,
          code: 'RECALCULATION_FAILED',
          message: e.toString(),
          retryable: true,
        ),
        isRecalculating: false,
      );
    }
  }

  List<String> _includedIds() {
    final lines = state.snapshot?.estimate?.lines ?? const [];
    return lines.where((l) => l.checked).map((l) => l.id).toList();
  }

  Future<void> cancelRun() async {
    if (_runId == null) return;
    await _api.cancelRun(_runId!);
    _stopPoll();
  }

  Future<void> rerun(String projectId) async {
    state = state.copyWith(isLoading: true, clearError: true);
    try {
      final run = await _api.rerunProject(projectId);
      if (_disposed) return;
      _projectId = projectId;
      _runId = run.id;
      _stopPoll();
      await _loadWorkspace(projectId, run.id);
      _startPoll(projectId, run.id);
      if (!_disposed) state = state.copyWith(isLoading: false);
    } on ApiException catch (e) {
      if (_disposed) return;
      state = state.copyWith(error: e, isLoading: false);
    } catch (e) {
      if (_disposed) return;
      state = state.copyWith(
        error: ApiException(
          statusCode: 500,
          code: 'RERUN_FAILED',
          message: e.toString(),
          retryable: true,
        ),
        isLoading: false,
      );
    }
  }

  @override
  void dispose() {
    _disposed = true;
    _stopPoll();
    super.dispose();
  }
}

extension _SnapshotExt on WorkspaceSnapshot {
  WorkspaceSnapshot copyWithEstimate(QuoteDoc estimate) {
    return WorkspaceSnapshot(
      project: project,
      assets: assets,
      activeRun: activeRun,
      drawing: drawing,
      cad: cad,
      comparison: comparison,
      estimate: estimate,
      confidence: confidence,
      runEventsUrl: runEventsUrl,
      generatedAt: generatedAt,
    );
  }
}
