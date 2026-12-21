import 'dart:typed_data';

import 'package:desktop_drop/desktop_drop.dart';
import 'package:dio/dio.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jobeval/core/models/material.dart';
import 'package:jobeval/core/models/quote.dart';
import 'package:jobeval/core/models/settings.dart';
import 'package:jobeval/core/models/workspace.dart';
import 'package:jobeval/core/state/material_library.dart';
import 'package:jobeval/core/state/providers.dart';
import 'package:jobeval/core/state/workspace_controller.dart';
import 'package:jobeval/core/utils/report_download.dart';
import 'package:jobeval/features/projects/widgets/projects_sidebar.dart';
import 'package:jobeval/features/settings/settings_drawer.dart';
import 'package:jobeval/features/workspace/widgets/drop_zone.dart';
import 'package:jobeval/features/workspace/widgets/operation_evidence_panel.dart';
import 'package:jobeval/features/workspace/widgets/quote_panel.dart';
import 'package:jobeval/features/workspace/widgets/run_strip.dart';
import 'package:jobeval/features/workspace/widgets/spec_pill_bar.dart';
import 'package:jobeval/features/workspace/widgets/workspace_header.dart';
import 'package:jobeval/features/workspace/widgets/workspace_viewport.dart';
import 'package:jobeval/theme/workspace_tokens.dart';

class WorkspaceScreen extends ConsumerStatefulWidget {
  final String? projectId;
  final String? runId;

  const WorkspaceScreen({super.key, this.projectId, this.runId});

  @override
  ConsumerState<WorkspaceScreen> createState() => _WorkspaceScreenState();
}

class _WorkspaceScreenState extends ConsumerState<WorkspaceScreen> {
  final _scaffoldKey = GlobalKey<ScaffoldState>();
  final _specEditorKey = GlobalKey<SpecPillBarState>();
  final String _quantity = '1';
  bool _logsExpanded = false;
  List<({String name, Uint8List bytes})> _lastUpload = const [];

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      ref.read(projectsControllerProvider.notifier).refresh();
      ref
          .read(workspaceControllerProvider.notifier)
          .bootstrap(projectId: widget.projectId, runId: widget.runId);
    });
  }

  @override
  void didUpdateWidget(covariant WorkspaceScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.projectId != widget.projectId ||
        oldWidget.runId != widget.runId) {
      _logsExpanded = false;
      ref
          .read(workspaceControllerProvider.notifier)
          .bootstrap(projectId: widget.projectId, runId: widget.runId);
    }
  }

  Future<void> _pickFiles() async {
    if (ref.read(workspaceControllerProvider).uploading) return;
    final pickedFiles = await FilePicker.pickFiles(
      type: FileType.custom,
      allowedExtensions: const [
        'pdf',
        'step',
        'stp',
        'iges',
        'igs',
        'dxf',
        'stl',
        'zip',
      ],
    );
    if (pickedFiles.isEmpty) return;

    final files = <({String name, Uint8List bytes})>[];
    for (final picked in pickedFiles) {
      files.add((name: picked.name, bytes: await picked.readAsBytes()));
    }
    await _submitFiles(files);
  }

  Future<void> _handleDroppedFiles(List<DropItem> droppedItems) async {
    if (ref.read(workspaceControllerProvider).uploading) return;

    const supportedExtensions = {
      'pdf',
      'step',
      'stp',
      'iges',
      'igs',
      'dxf',
      'stl',
      'zip',
    };
    final droppedFiles = <DropItem>[];
    void collectFiles(Iterable<DropItem> items) {
      for (final item in items) {
        if (item is DropItemDirectory) {
          collectFiles(item.children);
        } else {
          droppedFiles.add(item);
        }
      }
    }

    collectFiles(droppedItems);
    final accepted = droppedFiles.where((file) {
      final dot = file.name.lastIndexOf('.');
      if (dot < 0 || dot == file.name.length - 1) return false;
      return supportedExtensions.contains(
        file.name.substring(dot + 1).toLowerCase(),
      );
    }).toList();

    if (accepted.isEmpty) {
      _showUploadMessage(
        'Drop a supported CAD model, PDF/DXF drawing, or ZIP archive.',
      );
      return;
    }

    try {
      final files = <({String name, Uint8List bytes})>[];
      for (final file in accepted) {
        files.add((name: file.name, bytes: await file.readAsBytes()));
      }
      if (accepted.length != droppedFiles.length) {
        _showUploadMessage(
          'Unsupported files were skipped. Uploading supported files.',
        );
      }
      await _submitFiles(files);
    } catch (error) {
      _showUploadMessage('Could not read the dropped files: $error');
    }
  }

  Future<void> _submitFiles(
    List<({String name, Uint8List bytes})> files,
  ) async {
    if (files.isEmpty) return;
    _lastUpload = List.unmodifiable(files);
    final projectId = await _uploadFiles(_toMultipartFiles(files));
    _openProject(projectId);
  }

  Future<void> _retryUpload() async {
    if (_lastUpload.isEmpty ||
        ref.read(workspaceControllerProvider).uploading) {
      return;
    }
    final projectId = await _uploadFiles(_toMultipartFiles(_lastUpload));
    _openProject(projectId);
  }

  List<MultipartFile> _toMultipartFiles(
    List<({String name, Uint8List bytes})> files,
  ) {
    return files
        .map((file) => MultipartFile.fromBytes(file.bytes, filename: file.name))
        .toList(growable: false);
  }

  Future<String?> _uploadFiles(List<MultipartFile> files) {
    return ref
        .read(workspaceControllerProvider.notifier)
        .intakeWithFilesAndReturnProject(
          files: files,
          quantity: int.tryParse(_quantity) ?? 1,
        );
  }

  void _openProject(String? projectId) {
    if (projectId != null && mounted) context.go('/p/$projectId');
  }

  void _showUploadMessage(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  void _openSettings() {
    _scaffoldKey.currentState?.openEndDrawer();
  }

  Future<void> _handleSettingsSaved() async {
    final estimate = ref.read(workspaceControllerProvider).snapshot?.estimate;
    if (widget.projectId != null && estimate != null) {
      await ref
          .read(workspaceControllerProvider.notifier)
          .setQuantity(estimate.quantity);
    }
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(workspaceControllerProvider);
    final projectsState = ref.watch(projectsControllerProvider);
    final settings = ref.watch(settingsProvider).valueOrNull;
    final materials = ref.watch(materialLibraryProvider);

    return Scaffold(
      key: _scaffoldKey,
      backgroundColor: WorkspaceColors.canvas,
      endDrawer: SettingsDrawer(onSaved: _handleSettingsSaved),
      body: LayoutBuilder(
        builder: (context, constraints) {
          final compact = constraints.maxWidth < 1180;
          return Row(
            children: [
              ProjectsSidebar(
                projects: projectsState.items,
                selectedProjectId: widget.projectId,
                loading: projectsState.loading,
                forceCollapsed: compact,
                onNewProject: () => context.go('/'),
                onSelect: (id) => context.go('/p/$id'),
              ),
              Expanded(
                child: widget.projectId == null
                    ? _newQuoteView(state)
                    : _workspaceView(
                        state,
                        constraints.maxWidth < 1100,
                        settings,
                        materials,
                      ),
              ),
            ],
          );
        },
      ),
    );
  }

  Widget _newQuoteView(WorkspaceState state) {
    return Column(
      children: [
        Container(
          constraints: const BoxConstraints(minHeight: 54),
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
          decoration: const BoxDecoration(
            color: WorkspaceColors.surface,
            border: Border(bottom: BorderSide(color: WorkspaceColors.border)),
          ),
          child: LayoutBuilder(
            builder: (context, constraints) {
              const heading = Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(
                    Icons.request_quote_outlined,
                    color: WorkspaceColors.blueDeep,
                    size: 18,
                  ),
                  SizedBox(width: 8),
                  Text('New quote', style: WorkspaceText.title),
                ],
              );
              if (constraints.maxWidth < 460) {
                return heading;
              }
              return const Row(
                children: [heading, Spacer(), _CamDisclaimerCompact()],
              );
            },
          ),
        ),
        Expanded(
          child: DropZone(
            onPick: _pickFiles,
            onFilesDropped: _handleDroppedFiles,
            onRetry: _retryUpload,
            uploading: state.uploading,
            error: state.error,
          ),
        ),
        const _DisclaimerFooter(),
      ],
    );
  }

  Widget _workspaceView(
    WorkspaceState state,
    bool compactInspector,
    SettingsModel? settings,
    List<MaterialPreset> materials,
  ) {
    final snapshot = state.snapshot;
    if (state.isLoading && snapshot == null) {
      return const Center(child: CircularProgressIndicator());
    }
    if (snapshot == null) {
      return _ProjectLoadError(
        message: state.error?.message ?? 'Project not loaded',
      );
    }

    final hasCadModel = _hasCadModel(snapshot);
    final modelUrl = hasCadModel
        ? ref
              .read(apiClientProvider)
              .modelGlbUrl(
                projectId: snapshot.project.id,
                payloadUrl: snapshot.cad?.glbUrl,
              )
        : null;
    final operationCount = _operationCount(snapshot);
    final countLabel = operationCount > 0 ? 'Operations' : 'Features';

    return Column(
      children: [
        WorkspaceHeader(
          project: snapshot.project,
          partNumber:
              snapshot.drawing?.titleBlock.partNumber ?? snapshot.project.name,
          run: snapshot.activeRun,
          confidenceScore:
              snapshot.confidence?.score ??
              ((snapshot.estimate?.confidence ?? 0) * 100).round(),
          operationCount: operationCount > 0
              ? operationCount
              : (snapshot.cad?.featureCount ?? 0),
          countLabel: countLabel,
          total: snapshot.estimate?.total?.toStringAsFixed(2) ?? '—',
          currency: snapshot.estimate?.currency ?? 'INR',
          onReRun: () => ref
              .read(workspaceControllerProvider.notifier)
              .rerun(snapshot.project.id),
          onDownload: _downloadReport,
          onSettings: _openSettings,
        ),
        Expanded(
          child: _workspaceBody(
            snapshot,
            state,
            hasCadModel: hasCadModel,
            modelUrl: modelUrl,
            compactInspector: compactInspector,
            settings: settings,
            materials: materials,
          ),
        ),
        RunStrip(
          run: snapshot.activeRun,
          onCancel: () =>
              ref.read(workspaceControllerProvider.notifier).cancelRun(),
          onToggleLogs: () => setState(() => _logsExpanded = !_logsExpanded),
          logsExpanded: _logsExpanded,
        ),
        const _DisclaimerFooter(),
      ],
    );
  }

  Widget _workspaceBody(
    WorkspaceSnapshot snapshot,
    WorkspaceState state, {
    required bool hasCadModel,
    required String? modelUrl,
    required bool compactInspector,
    required SettingsModel? settings,
    required List<MaterialPreset> materials,
  }) {
    final viewport = _viewport(snapshot, hasCadModel, modelUrl);
    final evidence = OperationEvidencePanel(
      estimate: snapshot.estimate,
      cad: snapshot.cad,
      onIncludeOperation: (operationId) => ref
          .read(workspaceControllerProvider.notifier)
          .includeOperation(operationId),
    );
    final inspector = _quoteInspector(snapshot, state, settings, materials);

    return LayoutBuilder(
      builder: (context, constraints) {
        if (compactInspector) {
          return Padding(
            padding: const EdgeInsets.all(10),
            child: Stack(
              children: [
                Column(
                  children: [
                    Expanded(child: viewport),
                    const SizedBox(height: 8),
                    SizedBox(height: 164, child: evidence),
                  ],
                ),
                Positioned(
                  right: 12,
                  bottom: 177,
                  child: FloatingActionButton.extended(
                    key: const Key('open-mobile-quote-inspector'),
                    onPressed: () => _showMobileInspector(
                      snapshot,
                      state,
                      settings,
                      materials,
                    ),
                    icon: const Icon(Icons.receipt_long_outlined, size: 17),
                    label: const Text('Estimate'),
                    backgroundColor: WorkspaceColors.blueDeep,
                    foregroundColor: Colors.white,
                  ),
                ),
              ],
            ),
          );
        }

        final inspectorWidth = constraints.maxWidth >= 1480 ? 365.0 : 338.0;
        return Padding(
          padding: const EdgeInsets.all(12),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Expanded(
                child: Column(
                  children: [
                    Expanded(child: viewport),
                    const SizedBox(height: 10),
                    SizedBox(height: 164, child: evidence),
                  ],
                ),
              ),
              const SizedBox(width: 12),
              SizedBox(width: inspectorWidth, child: inspector),
            ],
          ),
        );
      },
    );
  }

  Widget _viewport(
    WorkspaceSnapshot snapshot,
    bool hasCadModel,
    String? modelUrl,
  ) {
    return Container(
      clipBehavior: Clip.antiAlias,
      decoration: BoxDecoration(
        color: WorkspaceColors.surface,
        borderRadius: BorderRadius.circular(WorkspaceRadius.medium),
        border: Border.all(color: WorkspaceColors.border),
      ),
      child: WorkspaceViewport(
        snapshot: snapshot,
        modelUrl: modelUrl,
        hasCadModel: hasCadModel,
      ),
    );
  }

  bool _hasCadModel(WorkspaceSnapshot snapshot) {
    final cad = snapshot.cad;
    if (cad == null || !cad.isValid) return false;
    if ((cad.glbUrl ?? '').isNotEmpty) return true;
    return (cad.assetId ?? '').isNotEmpty;
  }

  int _operationCount(WorkspaceSnapshot snapshot) {
    final estimate = snapshot.estimate;
    if (estimate == null) return 0;
    final planned = estimate.lines.where(
      (line) =>
          line.id.startsWith('operation:') &&
          line.group.toLowerCase().contains('machin'),
    );
    final review = estimate.actionItems.where(
      (action) => action.operationId != null,
    );
    return planned.length + review.length;
  }

  Widget _quoteInspector(
    WorkspaceSnapshot snapshot,
    WorkspaceState state,
    SettingsModel? settings,
    List<MaterialPreset> materials,
  ) {
    return QuotePanel(
      estimate: snapshot.estimate ?? _emptyQuote(),
      confidence: snapshot.confidence,
      drawing: snapshot.drawing,
      cad: snapshot.cad,
      settings: settings,
      activeMaterial: state.materialOverride,
      materials: materials,
      onSaveMaterial: (material) =>
          ref.read(materialLibraryProvider.notifier).save(material),
      isRecalculating: state.isRecalculating,
      specEditorKey: _specEditorKey,
      onQuantityChanged: (quantity) =>
          ref.read(workspaceControllerProvider.notifier).setQuantity(quantity),
      onMaterialChanged: (material) => ref
          .read(workspaceControllerProvider.notifier)
          .updateMaterial(material),
      onEnvelopeChanged: (envelope) => ref
          .read(workspaceControllerProvider.notifier)
          .updateEnvelope(envelope),
      onToleranceChanged: (tolerance) => ref
          .read(workspaceControllerProvider.notifier)
          .updateTolerance(tolerance),
      onToggleLines: (lineIds, checked) => ref
          .read(workspaceControllerProvider.notifier)
          .toggleLines(lineIds, checked),
      onOpenSettings: _openSettings,
    );
  }

  Future<void> _showMobileInspector(
    WorkspaceSnapshot snapshot,
    WorkspaceState state,
    SettingsModel? settings,
    List<MaterialPreset> materials,
  ) {
    return showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (context) => Container(
        height: MediaQuery.sizeOf(context).height * 0.9,
        decoration: const BoxDecoration(
          color: WorkspaceColors.canvas,
          borderRadius: BorderRadius.vertical(top: Radius.circular(18)),
        ),
        child: SafeArea(
          top: false,
          child: _quoteInspector(snapshot, state, settings, materials),
        ),
      ),
    );
  }

  Future<void> _downloadReport() async {
    final projectId = widget.projectId;
    if (projectId == null) return;
    try {
      final response = await ref
          .read(apiClientProvider)
          .report(projectId: projectId, format: 'pdf');
      final bytes = response.data as List<int>;
      _triggerDownload(
        bytes,
        'jobeval-estimate-${DateTime.now().millisecondsSinceEpoch}.pdf',
      );
    } catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text('Report export failed: $error')));
      }
    }
  }

  void _triggerDownload(List<int> bytes, String filename) {
    if (kIsWeb) {
      triggerReportDownload(Uint8List.fromList(bytes), filename);
    } else {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Report download is available in Web.')),
      );
    }
  }

  QuoteDoc _emptyQuote() {
    return const QuoteDoc(
      basis: '',
      currency: 'INR',
      quantity: 1,
      total: null,
      subtotal: null,
      confidence: 0,
      lines: [],
      totals: QuoteTotals(
        base: 0,
        overhead: 0,
        margin: 0,
        contingency: 0,
        tax: 0,
        total: 0,
      ),
      warnings: [],
      historyCount: 0,
    );
  }
}

class _ProjectLoadError extends StatelessWidget {
  final String message;

  const _ProjectLoadError({required this.message});

  @override
  Widget build(BuildContext context) {
    return ColoredBox(
      color: WorkspaceColors.canvas,
      child: Center(
        child: Container(
          constraints: const BoxConstraints(maxWidth: 430),
          margin: const EdgeInsets.all(24),
          padding: const EdgeInsets.all(20),
          decoration: BoxDecoration(
            color: WorkspaceColors.surface,
            borderRadius: BorderRadius.circular(WorkspaceRadius.medium),
            border: Border.all(color: WorkspaceColors.border),
          ),
          child: Row(
            children: [
              const Icon(
                Icons.folder_off_outlined,
                color: WorkspaceColors.muted,
                size: 22,
              ),
              const SizedBox(width: 12),
              Expanded(child: Text(message, style: WorkspaceText.body)),
            ],
          ),
        ),
      ),
    );
  }
}

class _CamDisclaimerCompact extends StatelessWidget {
  const _CamDisclaimerCompact();

  @override
  Widget build(BuildContext context) {
    return const Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(
          Icons.info_outline_rounded,
          color: WorkspaceColors.muted,
          size: 13,
        ),
        SizedBox(width: 5),
        Text(
          '3-axis CNC estimate · Not certified CAM',
          style: WorkspaceText.caption,
        ),
      ],
    );
  }
}

class _DisclaimerFooter extends StatelessWidget {
  const _DisclaimerFooter();

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
      decoration: const BoxDecoration(
        color: WorkspaceColors.surface,
        border: Border(top: BorderSide(color: WorkspaceColors.border)),
      ),
      child: const Row(
        children: [
          Icon(
            Icons.info_outline_rounded,
            size: 12,
            color: WorkspaceColors.muted,
          ),
          SizedBox(width: 6),
          Expanded(
            child: Text(
              'Non-certified CAM estimate for 3-axis CNC milling. JobEval does not generate validated toolpaths.',
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(
                color: WorkspaceColors.muted,
                fontSize: 9,
                fontWeight: FontWeight.w500,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
