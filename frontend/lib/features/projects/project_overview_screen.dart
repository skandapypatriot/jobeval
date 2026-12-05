import 'dart:async';
import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';
import 'package:jobeval/core/api/api_client.dart';
import 'package:jobeval/core/models/json_data.dart';
import 'package:jobeval/core/models/mesh_model.dart';
import 'package:jobeval/core/models/project_models.dart';
import 'package:jobeval/core/providers.dart';
import 'package:jobeval/shared/widgets/common_widgets.dart';
import 'package:jobeval/shared/widgets/mesh_viewer.dart';
import 'package:jobeval/shared/widgets/pdf_viewer.dart';
import 'package:pdfrx/pdfrx.dart' as pdfrx;

class ProjectOverviewScreen extends ConsumerStatefulWidget {
  const ProjectOverviewScreen({super.key, required this.projectId});

  final String projectId;

  @override
  ConsumerState<ProjectOverviewScreen> createState() => _ProjectOverviewScreenState();
}

class _ProjectOverviewScreenState extends ConsumerState<ProjectOverviewScreen> {
  // Locally tracked include/exclude checkbox state for pricing line items.
  // Keyed by line id; defaults to true (included in total).
  final Map<String, bool> _lineChecked = {};

  // Server-log filters (plan 2.7): level chips + free-text search.
  String? _logLevelFilter;
  String _logQuery = '';

  @override
  void initState() {
    super.initState();
  }

  /// Recompute the grand total from only the checked line items.
  double _checkedTotal(List<PricingLineItem> lines) {
    return lines.fold<double>(
      0.0,
      (sum, line) {
        if (_lineChecked[line.id] ?? line.checked) {
          return sum + (line.subtotal ?? 0.0);
        }
        return sum;
      },
    );
  }

  /// Build a TriMesh from the CAD analysis so the mesh viewer can render it.
  TriMesh? _meshFromAnalysis(JsonMap? analysis) {
    if (analysis == null) return null;
    final mesh = TriMesh.fromAnalysis(analysis);
    if (mesh.isEmpty) {
      // Fallback: flatten the per-face tessellation stored by the CAD service.
      final faces = JsonData.firstMaps(analysis, const ['faces']);
      if (faces.isNotEmpty) {
        final vertices = <Vec3>[];
        final meshFaces = <MeshFace>[];
        var offset = 0;
        for (final face in faces) {
          final fmesh = JsonData.map(face['mesh'] ?? {});
          final rawVerts = fmesh['vertices'];
          final rawTris = fmesh['triangles'];
          if (rawVerts is! List || rawTris is! List) continue;
          final faceVerts = <Vec3>[];
          for (final raw in rawVerts) {
            final v = Vec3.fromJson(raw);
            if (v != null) {
              vertices.add(v);
              faceVerts.add(v);
            }
          }
          final triIndices = <int>[];
          for (final raw in rawTris) {
            if (raw is List && raw.length >= 3) {
              for (final index in raw.take(3)) {
                triIndices.add(JsonData.integer(index));
              }
            }
          }
          // Rebase triangle indices onto the flattened vertex buffer.
          for (var t = 0; t + 2 < triIndices.length; t += 3) {
            meshFaces.add(MeshFace(
              indices: [
                triIndices[t] + offset,
                triIndices[t + 1] + offset,
                triIndices[t + 2] + offset,
              ],
              faceId: JsonData.text(face['face_id']),
            ));
          }
          offset += faceVerts.length;
        }
        if (vertices.isNotEmpty && meshFaces.isNotEmpty) {
          return TriMesh(vertices: vertices, faces: meshFaces, units: 'mm');
        }
      }
    }
    return mesh.isEmpty ? null : mesh;
  }

  /// Average confidence (0-100) from the analysis / estimate summary.
  double _confidencePercent(JsonMap? analysis, JsonMap? estimate) {
    if (estimate != null) {
      final summary = JsonData.map(estimate['manufacturing_summary']);
      final double? conf = JsonData.number(summary['average_confidence']);
      if (conf != null) return conf.clamp(0.0, 100.0);
    }
    if (analysis != null) {
      final features = JsonData.firstMaps(analysis, const ['features']);
      if (features.isNotEmpty) {
        final values = features
            .map((f) => JsonData.number(f['confidence'], fallback: 0.0))
            .where((v) => v != 0.0)
            .cast<double>();
        if (values.isNotEmpty) {
          return (values.reduce((a, b) => a + b) / values.length) * 100.0;
        }
      }
    }
    return 0.0;
  }

  @override
  Widget build(BuildContext context) {
    final projectId = widget.projectId;
    final project = ref.watch(projectProvider(projectId));
    final files = ref.watch(filesProvider(projectId));
    final analysis = ref.watch(analysisProvider(projectId));
    final estimate = ref.watch(estimateProvider(projectId));
    final linesAsync = ref.watch(pricingBreakdownProvider(projectId));
    final logsAsync = ref.watch(webSocketLogsProvider);
    // Keep the project socket alive for the lifetime of this screen.
    ref.watch(projectSocketProvider(projectId));

    return project.when(
      loading: () => const LoadingPanel(label: 'Loading project…'),
      error: (error, _) => ErrorPanel(
        title: 'Project could not be loaded',
        message: apiErrorMessage(error),
        onRetry: () => ref.invalidate(projectProvider(projectId)),
      ),
      data: (data) {
        final summary = ProjectSummary.fromJson(data);
        final fileItems = files.valueOrNull ?? const <JsonMap>[];
        final analysisData = analysis.valueOrNull;
        final estimateData = estimate.valueOrNull;
        final lines = linesAsync.valueOrNull ?? const <PricingLineItem>[];
        final logs = logsAsync.valueOrNull ?? const <LogEntry>[];
        final normalizedQuery = _logQuery.trim().toLowerCase();
        final filteredLogs = logs.where((entry) {
          final levelMatches = _logLevelFilter == null ||
              entry.level.toUpperCase() == _logLevelFilter;
          final queryMatches = normalizedQuery.isEmpty ||
              entry.message.toLowerCase().contains(normalizedQuery);
          return levelMatches && queryMatches;
        }).toList();
        final estimateWarnings = (estimateData?['warnings'] as List<dynamic>?)
                ?.map((warning) => warning.toString())
                .where((warning) => warning.isNotEmpty)
                .toList() ??
            const <String>[];

        // Seed checkbox state for any new lines.
        for (final line in lines) {
          _lineChecked.putIfAbsent(line.id, () => line.checked);
        }

        final checkedTotal = _checkedTotal(lines);
        final confidence = _confidencePercent(analysisData, estimateData);
        final mesh = _meshFromAnalysis(analysisData);

        final geometryMap = analysisData != null
            ? JsonData.firstMap(analysisData, const ['geometry', 'geometry_summary'])
            : null;
        final geometry = geometryMap ?? <String, dynamic>{};
        final bbox = JsonData.map(geometry['bbox'] as Map? ?? {});
        final low = JsonData.map(bbox['min'] ?? {});
        final high = JsonData.map(bbox['max'] ?? {});
        final finishedX = ((high['x'] as num?)?.toDouble() ?? 0.0) - ((low['x'] as num?)?.toDouble() ?? 0.0);
        final finishedY = ((high['y'] as num?)?.toDouble() ?? 0.0) - ((low['y'] as num?)?.toDouble() ?? 0.0);
        final finishedZ = ((high['z'] as num?)?.toDouble() ?? 0.0) - ((low['z'] as num?)?.toDouble() ?? 0.0);
        final hasDimensions = finishedX > 0 || finishedY > 0 || finishedZ > 0;

        final currency = JsonData.text(
          estimateData?['currency'] ?? 'INR',
          fallback: 'INR',
        );
        final formatter = NumberFormat.simpleCurrency(name: currency);

        return ResponsiveBody(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // ------------------------------------------------------------------
              // Header
              // ------------------------------------------------------------------
              PageHeader(
                title: summary.name,
                subtitle:
                    summary.description.isEmpty ? 'Project $projectId' : summary.description,
                actions: [
                  FilledButton.icon(
                    onPressed: analysis.isLoading ? null : () async {
                      try {
                        final result =
                            await ref.read(apiClientProvider).startAnalysis(projectId);
                        ref.invalidate(analysisProvider(projectId));
                        if (mounted) {
                          final alreadyRunning = result['already_running'] == true;
                          ScaffoldMessenger.of(context).showSnackBar(
                            SnackBar(
                              content: Text(
                                alreadyRunning
                                    ? 'An analysis job is already in progress.'
                                    : 'CAD analysis started.',
                              ),
                              duration: const Duration(seconds: 3),
                            ),
                          );
                        }
                      } catch (error) {
                        if (mounted) {
                          showApiError(context, error);
                        }
                      }
                    },
                    icon: analysis.isLoading
                        ? const SizedBox(
                            width: 16,
                            height: 16,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Icon(Icons.analytics),
                    label: Text(
                      analysis.isLoading ? 'Analyzing…' : 'Run CAD analysis',
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 20),

              // ------------------------------------------------------------------
              // Upload Drop Zone (when no files or on demand)
              // ------------------------------------------------------------------
              _UploadDropZone(
                projectId: projectId,
                apiClient: ref.read(apiClientProvider),
                onUploadComplete: () {
                  ref.invalidate(filesProvider(projectId));
                  ref.invalidate(projectProvider(projectId));
                },
                onAnalysisComplete: () {
                  ref.invalidate(analysisProvider(projectId));
                  ref.invalidate(estimateProvider(projectId));
                  ref.invalidate(pricingBreakdownProvider(projectId));
                  ref.invalidate(projectProvider(projectId));
                },
              ),
              const SizedBox(height: 20),

              // ------------------------------------------------------------------
              // Top: Confidence donut + summary metrics
              // ------------------------------------------------------------------
              SectionCard(
                title: 'Analysis confidence',
                subtitle:
                    'Nemotron confidence in the extracted geometry and features. Click a segment for details.',
                leading: const Icon(Icons.analytics_outlined),
                child: LayoutBuilder(
                  builder: (context, constraints) {
                    final wide = constraints.maxWidth >= 700;
                    final donut = _ConfidenceDonut(
                      percent: confidence,
                      size: wide ? 140.0 : 100.0,
                    );
                    final metrics = <Widget>[
                      MetricCard(
                        label: 'Confidence',
                        value: '${confidence.toStringAsFixed(0)}%',
                        icon: Icons.circle,
                        tone: confidence >= 80
                            ? Colors.green
                            : confidence >= 50
                                ? Colors.orange
                                : Colors.red,
                      ),
                      if (hasDimensions) ...[
                        MetricCard(
                          label: 'Finished X',
                          value: finishedX.toStringAsFixed(1),
                          detail: 'mm',
                          icon: Icons.straighten_outlined,
                        ),
                        MetricCard(
                          label: 'Finished Y',
                          value: finishedY.toStringAsFixed(1),
                          detail: 'mm',
                          icon: Icons.straighten_outlined,
                        ),
                        MetricCard(
                          label: 'Finished Z',
                          value: finishedZ.toStringAsFixed(1),
                          detail: 'mm',
                          icon: Icons.straighten_outlined,
                        ),
                      ] else ...[
                        const MetricCard(
                          label: 'Dimensions',
                          value: '—',
                          detail: 'Run CAD analysis to detect',
                          icon: Icons.info_outline,
                          tone: Colors.grey,
                        ),
                      ],
                      MetricCard(
                        label: 'Files',
                        value: '${fileItems.length}',
                        icon: Icons.insert_drive_file_outlined,
                      ),
                    ];
                    if (wide) {
                      return Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          SizedBox(width: 160, child: donut),
                          const SizedBox(width: 24),
                          Expanded(
                            child: Wrap(
                              spacing: 12,
                              runSpacing: 12,
                              children: metrics,
                            ),
                          ),
                        ],
                      );
                    }
                    return Column(
                      children: [
                        Row(
                          children: [
                            SizedBox(width: 110, child: donut),
                            const SizedBox(width: 16),
                            Expanded(
                              child: Wrap(
                                spacing: 12,
                                runSpacing: 12,
                                children: metrics.take(3).toList(),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 16),
                        Wrap(
                          spacing: 12,
                          runSpacing: 12,
                          children: metrics.skip(3).toList(),
                        ),
                      ],
                    );
                  },
                ),
              ),
              const SizedBox(height: 20),

              // Zero-dimension warning: analysis completed but geometry has no
              // extent, which usually means the drawing units or the model
              // export needs attention.
              if (analysisData != null && !hasDimensions) ...[
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: Colors.orange.withValues(alpha: 0.12),
                    borderRadius: BorderRadius.circular(8),
                    border: Border.all(color: Colors.orange.withValues(alpha: 0.4)),
                  ),
                  child: Row(
                    children: [
                      const Icon(Icons.warning_amber_rounded, color: Colors.orange),
                      const SizedBox(width: 10),
                      const Expanded(
                        child: Text(
                          'The CAD analysis returned zero-sized geometry. Check that the '
                          'drawing specifies units, or re-export the STEP model before estimating.',
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 20),
              ],

              // Estimate warnings: missing material/rates or other pricing gaps.
              if (estimateWarnings.isNotEmpty) ...[
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: Colors.blue.withValues(alpha: 0.08),
                    borderRadius: BorderRadius.circular(8),
                    border: Border.all(color: Colors.blue.withValues(alpha: 0.3)),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          const Icon(Icons.info_outline, color: Colors.blue, size: 18),
                          const SizedBox(width: 8),
                          Text(
                            'Pricing warnings',
                            style: Theme.of(context).textTheme.titleSmall?.copyWith(
                                  fontWeight: FontWeight.w700,
                                ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 6),
                      for (final warning in estimateWarnings.take(5))
                        Padding(
                          padding: const EdgeInsets.only(bottom: 2),
                          child: Text('• $warning'),
                        ),
                      if (estimateWarnings.any(
                        (warning) => warning
                            .toLowerCase()
                            .contains('material price is missing'),
                      )) ...[
                        const SizedBox(height: 10),
                        _MissingMaterialPrompt(
                          projectId: projectId,
                          currency: currency,
                          onSaved: () {
                            ref.invalidate(configProvider);
                            ref.invalidate(estimateProvider(projectId));
                            ref.invalidate(pricingBreakdownProvider(projectId));
                          },
                        ),
                      ],
                    ],
                  ),
                ),
                const SizedBox(height: 20),
              ],

              // ------------------------------------------------------------------
              // Main: CAD viewer | PDF viewer | Pricing cards with checkboxes | Config sidebar
              // ------------------------------------------------------------------
              LayoutBuilder(
                builder: (context, constraints) {
                  final wide = constraints.maxWidth >= 1400;
                  final cadPanel = _CadPanel(
                    mesh: mesh,
                    hasDimensions: hasDimensions,
                    finishedX: finishedX,
                    finishedY: finishedY,
                    finishedZ: finishedZ,
                  );
                  final pdfPanel = _PdfPanel(
                    projectId: projectId,
                    analysisData: analysisData,
                    drawingFiles: fileItems.where((f) => f['extension'] == '.pdf').toList(),
                  );
                  final pricingPanel = _PricingPanel(
                    lines: lines,
                    checkedTotal: checkedTotal,
                    checkedMap: _lineChecked,
                    currency: currency,
                    formatter: formatter,
                    onToggle: (lineId, checked) {
                      setState(() => _lineChecked[lineId] = checked);
                    },
                  );
                  final configPanel = _ConfigPanel(projectId: projectId);
                  
                  if (wide) {
                    return Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Expanded(flex: 3, child: cadPanel),
                        const SizedBox(width: 12),
                        Expanded(flex: 3, child: pdfPanel),
                        const SizedBox(width: 12),
                        Expanded(flex: 2, child: pricingPanel),
                        const SizedBox(width: 12),
                        SizedBox(width: 320, child: configPanel),
                      ],
                    );
                  }
                  return Column(
                    children: [
                      cadPanel,
                      const SizedBox(height: 16),
                      pdfPanel,
                      const SizedBox(height: 16),
                      pricingPanel,
                      const SizedBox(height: 16),
                      configPanel,
                    ],
                  );
                },
              ),
              const SizedBox(height: 20),

              // ------------------------------------------------------------------
              // Bottom: Verbose log panel (WebSocket stream)
              // ------------------------------------------------------------------
              SectionCard(
                title: 'Server log',
                subtitle: 'Real-time log stream from the backend via WebSocket.',
                leading: const Icon(Icons.list_outlined),
                trailing: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text('${filteredLogs.length}/${logs.length} entries'),
                    const SizedBox(width: 8),
                    OutlinedButton.icon(
                      onPressed: () => ref.invalidate(webSocketLogsProvider),
                      icon: const Icon(Icons.refresh),
                      label: const Text('Refresh'),
                    ),
                  ],
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Wrap(
                      spacing: 8,
                      runSpacing: 4,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      children: [
                        for (final level in const [
                          'DEBUG',
                          'INFO',
                          'WARN',
                          'ERROR',
                        ])
                          FilterChip(
                            label: Text(level),
                            selected: _logLevelFilter == level,
                            onSelected: (selected) => setState(
                              () => _logLevelFilter = selected ? level : null,
                            ),
                          ),
                        SizedBox(
                          width: 220,
                          child: TextField(
                            decoration: const InputDecoration(
                              isDense: true,
                              prefixIcon: Icon(Icons.search, size: 18),
                              hintText: 'Search log messages',
                            ),
                            onChanged: (value) => setState(() => _logQuery = value),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 8),
                    SizedBox(
                      height: 200,
                      child: filteredLogs.isEmpty
                          ? Center(
                              child: Text(
                                logs.isEmpty
                                    ? 'No log entries yet. Perform an upload or analysis to see server activity.'
                                    : 'No log entries match the current level/search filter.',
                                style: const TextStyle(color: Colors.grey),
                              ),
                            )
                          : ListView.builder(
                              itemCount: filteredLogs.length,
                              reverse: true,
                              itemBuilder: (context, index) {
                                final entry =
                                    filteredLogs[filteredLogs.length - 1 - index];
                                final color = switch (entry.level.toLowerCase()) {
                                  'error' => Colors.red,
                                  'warn' => Colors.orange,
                                  'debug' => Colors.blueGrey,
                                  _ => Colors.black54,
                                };
                                return Padding(
                                  padding:
                                      const EdgeInsets.symmetric(vertical: 2),
                                  child: Row(
                                    crossAxisAlignment:
                                        CrossAxisAlignment.start,
                                    children: [
                                      Container(
                                        width: 6,
                                        height: 6,
                                        margin: const EdgeInsets.only(
                                          top: 6,
                                          right: 8,
                                        ),
                                        decoration: BoxDecoration(
                                          color: color,
                                          shape: BoxShape.circle,
                                        ),
                                      ),
                                      Expanded(
                                        child: Text(
                                          '${entry.timestamp.isNotEmpty ? '${entry.timestamp} ' : ''}[${entry.level}] ${entry.message}',
                                          style: const TextStyle(
                                            fontSize: 11,
                                            fontFamily: 'monospace',
                                          ),
                                        ),
                                      ),
                                    ],
                                  ),
                                );
                              },
                            ),
                    ),
                  ],
                ),
              ),
            ],
          ),
        );
      },
    );
  }
}

// ---------------------------------------------------------------------------
// Config sidebar panel
// ---------------------------------------------------------------------------

class _ConfigPanel extends ConsumerStatefulWidget {
  const _ConfigPanel({required this.projectId});

  final String projectId;

  @override
  ConsumerState<_ConfigPanel> createState() => _ConfigPanelState();
}

class _ConfigPanelState extends ConsumerState<_ConfigPanel> {
  Timer? _estimateTimer;

  @override
  void dispose() {
    _estimateTimer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final configAsync = ref.watch(configProvider);

    return SectionCard(
      title: 'Server Configuration',
      subtitle: 'All server settings editable. Changes persist to .env and take effect immediately.',
      leading: const Icon(Icons.settings_outlined),
      child: configAsync.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (error, _) => ErrorPanel(
          title: 'Failed to load config',
          message: apiErrorMessage(error),
          onRetry: () => ref.invalidate(configProvider),
        ),
        data: (config) => SingleChildScrollView(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Rates
              _ConfigSection(
                title: 'Operation Rates (per hour)',
                icon: Icons.speed_outlined,
                children: [
                  for (final entry in const [
                    ('machine', 'Machine rate'),
                    ('labor', 'Labour rate'),
                    ('setup', 'Setup rate'),
                    ('tool_change', 'Tool change rate'),
                    ('programming', 'Programming rate'),
                    ('inspection', 'Inspection rate'),
                    ('finishing', 'Finishing rate'),
                    ('deburr', 'Deburr rate'),
                  ])
                    _ConfigNumberField(
                      fieldKey: entry.$1,
                      label: entry.$2,
                      initialValue: (config['rates']?[entry.$1] as num?)?.toDouble() ?? 0.0,
                      onChanged: (value) => _updateConfig(ref, config, 'rates.${entry.$1}', value),
                    ),
                ],
              ),
              const SizedBox(height: 16),

              // Allowances
              _ConfigSection(
                title: 'Stock Allowances (mm per side)',
                icon: Icons.straighten_outlined,
                children: [
                  for (final axis in ['x', 'y', 'z'])
                    _ConfigNumberField(
                      fieldKey: 'allowance_$axis',
                      label: 'Allowance $axis',
                      initialValue: (config['allowances']?[axis] as num?)?.toDouble() ?? 2.0,
                      onChanged: (value) => _updateConfig(ref, config, 'allowances.$axis', value),
                    ),
                ],
              ),
              const SizedBox(height: 16),

              // Material
              _ConfigSection(
                title: 'Material Defaults',
                icon: Icons.inventory_2_outlined,
                children: [
                  _ConfigTextField(
                    fieldKey: 'material_name',
                    label: 'Material name',
                    initialValue: config['material']?['name'] as String? ?? '',
                    onChanged: (value) => _updateConfig(ref, config, 'material.name', value),
                  ),
                  _ConfigNumberField(
                    fieldKey: 'material_density',
                    label: 'Density (kg/m³)',
                    initialValue: (config['material']?['density_kg_m3'] as num?)?.toDouble() ?? 2700.0,
                    onChanged: (value) => _updateConfig(ref, config, 'material.density_kg_m3', value),
                  ),
                  _ConfigNumberField(
                    fieldKey: 'material_price',
                    label: 'Price per kg',
                    initialValue: (config['material']?['price_per_kg'] as num?)?.toDouble() ?? 0.0,
                    onChanged: (value) => _updateConfig(ref, config, 'material.price_per_kg', value),
                  ),
                ],
              ),
              const SizedBox(height: 16),

              // LLM Settings
              _ConfigSection(
                title: 'LLM Settings',
                icon: Icons.smart_toy_outlined,
                children: [
                  _ConfigTextField(
                    fieldKey: 'llm_provider',
                    label: 'Provider',
                    initialValue: config['llm_provider'] as String? ?? 'nvidia_nim',
                    onChanged: (value) => _updateConfig(ref, config, 'llm_provider', value),
                  ),
                  _ConfigTextField(
                    fieldKey: 'llm_model',
                    label: 'Model',
                    initialValue: config['llm']?['model'] as String? ?? '',
                    onChanged: (value) => _updateConfig(ref, config, 'llm.model', value),
                  ),
                  _ConfigTextField(
                    fieldKey: 'llm_base_url',
                    label: 'Base URL',
                    initialValue: config['llm']?['base_url'] as String? ?? '',
                    onChanged: (value) => _updateConfig(ref, config, 'llm.base_url', value),
                  ),
                ],
              ),
              const SizedBox(height: 16),

              // Commercial
              _ConfigSection(
                title: 'Commercial Settings',
                icon: Icons.calculate_outlined,
                children: [
                  _ConfigNumberField(
                    fieldKey: 'tax_percent',
                    label: 'Tax %',
                    initialValue: (config['tax_percent'] as num?)?.toDouble() ?? 0.0,
                    onChanged: (value) => _updateConfig(ref, config, 'tax_percent', value),
                  ),
                  _ConfigNumberField(
                    fieldKey: 'overhead_percent',
                    label: 'Overhead %',
                    initialValue: (config['overhead_percent'] as num?)?.toDouble() ?? 0.0,
                    onChanged: (value) => _updateConfig(ref, config, 'overhead_percent', value),
                  ),
                  _ConfigNumberField(
                    fieldKey: 'margin_percent',
                    label: 'Margin %',
                    initialValue: (config['margin_percent'] as num?)?.toDouble() ?? 0.0,
                    onChanged: (value) => _updateConfig(ref, config, 'margin_percent', value),
                  ),
                  _ConfigNumberField(
                    fieldKey: 'contingency_percent',
                    label: 'Contingency %',
                    initialValue: (config['contingency_percent'] as num?)?.toDouble() ?? 0.0,
                    onChanged: (value) => _updateConfig(ref, config, 'contingency_percent', value),
                  ),
                  _ConfigTextField(
                    fieldKey: 'currency',
                    label: 'Currency code',
                    initialValue: config['currency'] as String? ?? 'INR',
                    onChanged: (value) => _updateConfig(ref, config, 'currency', value),
                  ),
                ],
              ),
              const SizedBox(height: 16),

              // Privacy Mode
              _ConfigSection(
                title: 'Privacy',
                icon: Icons.lock_outline,
                children: [
                  _ConfigTextField(
                    fieldKey: 'privacy_mode',
                    label: 'Privacy mode (local / approved_cloud)',
                    initialValue: config['privacy_mode'] as String? ?? 'approved_cloud',
                    onChanged: (value) => _updateConfig(ref, config, 'privacy_mode', value),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  void _updateConfig(WidgetRef ref, JsonMap config, String key, dynamic value) {
    // Send to backend with properly nested JSON.
    final api = ref.read(apiClientProvider);
    final keys = key.split('.');
    final payload = <String, dynamic>{};

    if (keys.length > 1) {
      // Merge into the current section so editing one rate does not reset the
      // rest of the section to backend defaults.
      final section = Map<String, dynamic>.from(
        (config[keys.first] as Map?)?.cast<String, dynamic>() ?? const {},
      );
      section[keys.last] = value;
      payload[keys.first] = section;
    } else {
      payload[key] = value;
    }

    api.putConfig(payload).then<void>((_) {
      // Re-run the estimate shortly after the last edit so pricing reflects the
      // new rate without waiting for a manual refresh.
      _estimateTimer?.cancel();
      _estimateTimer = Timer(const Duration(milliseconds: 600), () async {
        if (!mounted) return;
        try {
          await ref
              .read(apiClientProvider)
              .postEstimate(widget.projectId, const <String, dynamic>{});
          if (!mounted) return;
          ref.invalidate(estimateProvider(widget.projectId));
          ref.invalidate(pricingBreakdownProvider(widget.projectId));
        } catch (error) {
          debugPrint('Failed to recalculate estimate after config change: $error');
        }
      });
    }).catchError((e) {
      debugPrint('Failed to update config: $e');
    });
  }
}

/// Inline prompt shown when the estimate cannot price raw material because the
/// drawing/extraction did not supply a price. Saving writes the material price
/// to the server config and the project pricing, then recomputes the estimate.
class _MissingMaterialPrompt extends ConsumerStatefulWidget {
  const _MissingMaterialPrompt({
    required this.projectId,
    required this.currency,
    required this.onSaved,
  });

  final String projectId;
  final String currency;
  final VoidCallback onSaved;

  @override
  ConsumerState<_MissingMaterialPrompt> createState() =>
      _MissingMaterialPromptState();
}

class _MissingMaterialPromptState extends ConsumerState<_MissingMaterialPrompt> {
  final TextEditingController _controller = TextEditingController();
  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final price = double.tryParse(_controller.text.trim().replaceAll(',', ''));
    if (price == null || price <= 0) {
      setState(() => _error = 'Enter a positive price per kg.');
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      final api = ref.read(apiClientProvider);
      final config = await ref.read(configProvider.future);
      final material = Map<String, dynamic>.from(
        (config['material'] as Map?)?.cast<String, dynamic>() ?? const {},
      );
      material['price_per_kg'] = price;
      await api.putConfig({'material': material});
      await api.putPricing(widget.projectId, {
        'price': price,
        'price_per_kg': price,
      });
      await api.postEstimate(widget.projectId, const <String, dynamic>{});
      widget.onSaved();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Material price saved. Estimate recalculated.'),
          ),
        );
      }
    } catch (error) {
      if (mounted) setState(() => _error = apiErrorMessage(error));
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          'Enter the material price to price the raw-material line, then re-run '
          'the estimate.',
          style: Theme.of(context).textTheme.bodySmall,
        ),
        const SizedBox(height: 8),
        Row(
          children: [
            Expanded(
              child: TextField(
                controller: _controller,
                keyboardType:
                    const TextInputType.numberWithOptions(decimal: true),
                decoration: InputDecoration(
                  isDense: true,
                  labelText: 'Material price (${widget.currency}/kg)',
                  hintText: 'e.g. 420',
                  errorText: _error,
                ),
                onSubmitted: (_) => _save(),
              ),
            ),
            const SizedBox(width: 8),
            FilledButton.icon(
              onPressed: _saving ? null : _save,
              icon: _saving
                  ? const SizedBox(
                      width: 16,
                      height: 16,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.save_outlined),
              label: const Text('Save & re-estimate'),
            ),
          ],
        ),
      ],
    );
  }
}

class _ConfigSection extends StatelessWidget {
  const _ConfigSection({
    required this.title,
    required this.icon,
    required this.children,
  });

  final String title;
  final IconData icon;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Icon(icon, size: 20, color: Theme.of(context).colorScheme.primary),
            const SizedBox(width: 8),
            Text(
              title,
              style: Theme.of(context).textTheme.titleSmall?.copyWith(
                    fontWeight: FontWeight.w700,
                    color: Theme.of(context).colorScheme.primary,
                  ),
            ),
          ],
        ),
        const SizedBox(height: 12),
        ...children,
      ],
    );
  }
}

class _ConfigNumberField extends StatefulWidget {
  _ConfigNumberField({
    required this.fieldKey,
    required this.label,
    required this.initialValue,
    required this.onChanged,
  }) : super(key: ValueKey(fieldKey));

  final String fieldKey;
  final String label;
  final double initialValue;
  final ValueChanged<double> onChanged;

  @override
  State<_ConfigNumberField> createState() => _ConfigNumberFieldState();
}

class _ConfigNumberFieldState extends State<_ConfigNumberField> {
  late final TextEditingController _controller;

  @override
  void initState() {
    super.initState();
    _controller = TextEditingController(text: widget.initialValue.toString());
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: TextField(
        controller: _controller,
        keyboardType: const TextInputType.numberWithOptions(decimal: true),
        decoration: InputDecoration(
          labelText: widget.label,
          isDense: true,
          border: const OutlineInputBorder(),
        ),
        onChanged: (value) {
          final parsed = double.tryParse(value);
          if (parsed != null) widget.onChanged(parsed);
        },
      ),
    );
  }
}

class _ConfigTextField extends StatefulWidget {
  _ConfigTextField({
    required this.fieldKey,
    required this.label,
    required this.initialValue,
    required this.onChanged,
  }) : super(key: ValueKey(fieldKey));

  final String fieldKey;
  final String label;
  final String initialValue;
  final ValueChanged<String> onChanged;

  @override
  State<_ConfigTextField> createState() => _ConfigTextFieldState();
}

class _ConfigTextFieldState extends State<_ConfigTextField> {
  late final TextEditingController _controller;

  @override
  void initState() {
    super.initState();
    _controller = TextEditingController(text: widget.initialValue);
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: TextField(
        controller: _controller,
        decoration: InputDecoration(
          labelText: widget.label,
          isDense: true,
          border: const OutlineInputBorder(),
        ),
        onChanged: widget.onChanged,
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Upload Drop Zone
// ---------------------------------------------------------------------------

class _UploadDropZone extends StatefulWidget {
  const _UploadDropZone({
    required this.projectId,
    required this.apiClient,
    required this.onUploadComplete,
    this.onAnalysisComplete,
  });

  final String projectId;
  final ApiClient apiClient;
  final VoidCallback onUploadComplete;
  final VoidCallback? onAnalysisComplete;

  @override
  State<_UploadDropZone> createState() => _UploadDropZoneState();
}

class _UploadDropZoneState extends State<_UploadDropZone> {
  final List<PlatformFile> _files = [];
  String _role = 'model_3d';
  bool _uploading = false;
  bool _analyzing = false;
  double? _progress;
  String _uploadStatus = '';
  String? _analysisStatus;
  double? _analysisProgress;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final hasFiles = _files.isNotEmpty;

    return SectionCard(
      title: 'Upload project files',
      subtitle: hasFiles
          ? '${_files.length} file(s) selected. Drop more or upload.'
          : 'Drag & drop STEP, PDF, DXF, or ZIP files here. Auto-triggers analysis after upload.',
      leading: const Icon(Icons.cloud_upload_outlined),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Drop zone
          DragTarget<List<Uint8List>>(
            builder: (context, candidateData, rejectedData) {
              final isHovering = candidateData.isNotEmpty;
              return InkWell(
                onTap: _pickFiles,
                borderRadius: BorderRadius.circular(12),
                child: Container(
                width: double.infinity,
                padding: const EdgeInsets.all(32),
                decoration: BoxDecoration(
                  color: isHovering
                      ? theme.colorScheme.primaryContainer.withValues(alpha: 0.3)
                      : theme.colorScheme.surfaceContainerHighest.withValues(alpha: 0.5),
                  border: Border.all(
                    color: isHovering
                        ? theme.colorScheme.primary
                        : theme.colorScheme.outlineVariant,
                    width: isHovering ? 2 : 1,
                    style: BorderStyle.solid,
                  ),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(
                      Icons.cloud_upload_outlined,
                      size: 48,
                      color: isHovering
                          ? theme.colorScheme.primary
                          : theme.colorScheme.onSurfaceVariant,
                    ),
                    const SizedBox(height: 12),
                    Text(
                      hasFiles ? 'Drop more files or click to browse' : 'Drag & drop files here\nor click to browse',
                      textAlign: TextAlign.center,
                      style: theme.textTheme.bodyLarge?.copyWith(
                        color: isHovering
                            ? theme.colorScheme.primary
                            : theme.colorScheme.onSurfaceVariant,
                        fontWeight: isHovering ? FontWeight.w600 : FontWeight.normal,
                      ),
                    ),
                    const SizedBox(height: 8),
                    Text(
                      'STEP, PDF, DXF, ZIP • Max 50MB per file',
                      textAlign: TextAlign.center,
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: theme.colorScheme.onSurfaceVariant,
                      ),
                    ),
                  ],
                ),
                ),
              );
            },
            onAcceptWithDetails: (details) {
              final bytesList = details.data;
              setState(() {
                for (var i = 0; i < bytesList.length; i++) {
                  final bytes = bytesList[i];
                  final name = 'dropped_file_$i';
                  if (!_files.any((f) => f.name == name)) {
                    _files.add(PlatformFile(
                      name: name,
                      size: bytes.length,
                      bytes: bytes,
                    ));
                  }
                }
              });
            },
          ),
          const SizedBox(height: 16),

          // Selected files list
          if (hasFiles) ...[
            Text(
              'Selected files (${_files.length})',
              style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 8),
            ..._files.map((file) => Card(
              margin: const EdgeInsets.only(bottom: 8),
              child: ListTile(
                leading: Icon(
                  _getFileIcon(file.extension ?? ''),
                  color: theme.colorScheme.primary,
                ),
                title: Text(file.name),
                subtitle: Text('${_formatBytes(file.size)} • ${file.extension?.toUpperCase() ?? 'UNKNOWN'}'),
                trailing: IconButton(
                  icon: const Icon(Icons.close, size: 20),
                  onPressed: () => setState(() => _files.remove(file)),
                  tooltip: 'Remove ${file.name}',
                ),
              ),
            )),
            const SizedBox(height: 16),
          ],

          // Role selector
          DropdownButtonFormField<String>(
            initialValue: _role,
            decoration: const InputDecoration(
              labelText: 'File role',
              prefixIcon: Icon(Icons.category_outlined),
            ),
            items: const [
              DropdownMenuItem(value: 'model_3d', child: Text('3D model (STEP/STL)')),
              DropdownMenuItem(value: 'drawing_2d', child: Text('2D drawing (PDF/DXF)')),
              DropdownMenuItem(value: 'reference', child: Text('Reference')),
            ],
            onChanged: (value) => setState(() => _role = value ?? _role),
          ),
          const SizedBox(height: 16),

      // Upload button
          FilledButton.icon(
            onPressed: _uploading || _analyzing || _files.isEmpty
                ? null
                : () => _uploadFiles(),
            icon: _uploading
                ? const SizedBox(
                    width: 16,
                    height: 16,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  )
                : const Icon(Icons.cloud_upload_outlined),
            label: Text(_uploading ? 'Uploading…' : 'Upload & Analyze'),
            style: FilledButton.styleFrom(
              minimumSize: const Size(double.infinity, 48),
            ),
          ),

          // Progress
          if (_uploading) ...[
            const SizedBox(height: 12),
            LinearProgressIndicator(value: _progress),
            const SizedBox(height: 8),
            Text(
              _uploadStatus.isEmpty ? 'Uploading…' : _uploadStatus,
              style: theme.textTheme.bodySmall,
            ),
          ],
          if (_analysisStatus != null) ...[
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(child: Text(_analysisStatus!)),
                if (_analysisProgress != null)
                  Text('${(_analysisProgress! * 100).round()}%'),
              ],
            ),
            const SizedBox(height: 8),
            LinearProgressIndicator(value: _analysisProgress),
          ],
        ],
      ),
    );
  }

  Future<void> _pickFiles() async {
    try {
      final result = await FilePicker.platform.pickFiles(
        allowMultiple: true,
        type: FileType.custom,
        allowedExtensions: const ['step', 'stp', 'stl', 'pdf', 'dxf', 'zip'],
      );
      if (!mounted || result == null) return;
      setState(() {
        final existing = _files.map((file) => file.name).toSet();
        _files.addAll(
          result.files.where((file) => !existing.contains(file.name)),
        );
      });
    } catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Failed to pick files: $error')),
        );
      }
    }
  }

  Future<void> _uploadFiles() async {
    final api = widget.apiClient;
    setState(() {
      _uploading = true;
      _progress = 0;
      _uploadStatus = 'Preparing upload…';
    });

    try {
      for (var index = 0; index < _files.length; index++) {
        final file = _files[index];
        setState(() {
          _progress = index / _files.length;
          _uploadStatus = 'Uploading ${file.name} (${index + 1}/${_files.length})…';
        });
        await api.uploadFile(
          projectId: widget.projectId,
          fileName: file.name,
          role: _role,
          bytes: file.bytes,
          onProgress: (sent, total) {
            if (!mounted) return;
            setState(() {
              _progress = (index + (sent / total)) / _files.length;
              _uploadStatus = 'Uploading ${file.name} — ${(sent / 1024 / 1024).toStringAsFixed(1)} MB';
            });
          },
        );
      }

      // Upload succeeded: refresh files and start the CAD analysis.
      widget.onUploadComplete();

      if (!mounted) return;
      setState(() {
        _progress = 1;
        _uploadStatus = 'Upload complete. Starting analysis…';
        _uploading = false;
        _analyzing = true;
        _analysisStatus = 'Queued for CAD analysis…';
        _analysisProgress = 0;
      });

      final job = await api.startAnalysis(widget.projectId);
      final jobId = JsonData.text(job['job_id'] ?? job['id'] ?? '');
      await _pollAnalysis(api, jobId);
    } catch (error) {
      if (mounted) {
        setState(() {
          _progress = null;
          _uploading = false;
          _analyzing = false;
          _uploadStatus = 'Upload failed: $error';
        });
      }
    } finally {
      if (mounted) setState(() => _uploading = false);
    }
  }

  /// Poll the analysis job until it finishes so the Overview refreshes even
  /// when the WebSocket connection is unavailable.
  Future<void> _pollAnalysis(ApiClient api, String jobId) async {
    if (jobId.isEmpty) {
      if (mounted) {
        setState(() {
          _analyzing = false;
          _analysisStatus = 'Analysis was not queued. Try again.';
        });
      }
      return;
    }

    for (var attempt = 0; attempt < 150; attempt++) {
      await Future<void>.delayed(const Duration(seconds: 2));
      if (!mounted) return;
      try {
        final job = await api.getJob(jobId);
        final status = JsonData.text(job['status']);
        final stage = JsonData.text(job['stage']);
        final rawProgress = JsonData.number(job['progress'], fallback: 0.0);
        final progress = rawProgress > 1 ? rawProgress / 100.0 : rawProgress;
        if (!mounted) return;
        setState(() {
          _analysisProgress = progress.clamp(0.0, 1.0);
          _analysisStatus = 'Analysis: ${stage.isEmpty ? status : stage}';
        });
        if (status == 'completed' || status == 'succeeded') {
          widget.onAnalysisComplete?.call();
          if (!mounted) return;
          setState(() {
            _analyzing = false;
            _analysisProgress = 1;
            _analysisStatus = 'Analysis complete.';
          });
          return;
        }
        if (status == 'failed' || status == 'cancelled') {
          if (!mounted) return;
          setState(() {
            _analyzing = false;
            _analysisStatus = 'Analysis $status. Check the uploaded model and retry.';
          });
          return;
        }
      } catch (_) {
        // Transient errors are expected while the worker is writing results.
      }
    }

    if (mounted) {
      setState(() {
        _analyzing = false;
        _analysisStatus = 'Analysis is taking longer than expected. Refresh to check progress.';
      });
    }
  }

  IconData _getFileIcon(String extension) {
    switch (extension.toLowerCase()) {
      case 'step':
      case 'stp':
      case 'stl':
        return Icons.view_in_ar;
      case 'pdf':
        return Icons.picture_as_pdf_outlined;
      case 'dxf':
        return Icons.description_outlined;
      case 'zip':
        return Icons.archive_outlined;
      default:
        return Icons.insert_drive_file_outlined;
    }
  }

  String _formatBytes(int bytes) {
    if (bytes < 1024) return '$bytes B';
    if (bytes < 1024 * 1024) return '${(bytes / 1024).toStringAsFixed(1)} KB';
    return '${(bytes / 1024 / 1024).toStringAsFixed(1)} MB';
  }
}

// ---------------------------------------------------------------------------
// Confidence donut
// ---------------------------------------------------------------------------

class _ConfidenceDonut extends StatelessWidget {
  const _ConfidenceDonut({required this.percent, required this.size});

  final double percent;
  final double size;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final color = percent >= 80
        ? Colors.green
        : percent >= 50
            ? Colors.orange
            : Colors.red;
    return SizedBox(
      width: size,
      height: size,
      child: Stack(
        alignment: Alignment.center,
        children: [
          SizedBox.expand(
            child: CircularProgressIndicator(
              value: percent.clamp(0.0, 100.0) / 100.0,
              strokeWidth: 10,
              valueColor: AlwaysStoppedAnimation(color),
              backgroundColor: theme.colorScheme.surfaceContainerHighest,
            ),
          ),
          Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                '${percent.toStringAsFixed(0)}%',
                style: theme.textTheme.headlineSmall?.copyWith(
                  fontWeight: FontWeight.w800,
                  color: color,
                ),
              ),
              Text(
                'confidence',
                style: theme.textTheme.labelSmall?.copyWith(
                  color: theme.colorScheme.onSurfaceVariant,
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// CAD panel
// ---------------------------------------------------------------------------

class _CadPanel extends StatelessWidget {
  const _CadPanel({
    required this.mesh,
    required this.hasDimensions,
    required this.finishedX,
    required this.finishedY,
    required this.finishedZ,
  });

  final TriMesh? mesh;
  final bool hasDimensions;
  final double finishedX;
  final double finishedY;
  final double finishedZ;

  @override
  Widget build(BuildContext context) {
    return SectionCard(
      title: 'CAD model',
      subtitle: 'Tessellated STEP geometry from the uploaded model.',
      leading: const Icon(Icons.view_in_ar_outlined),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (mesh != null && !mesh!.isEmpty) ...[
            SizedBox(
              height: 260,
              child: ClipRRect(
                borderRadius: BorderRadius.circular(8),
                child: MeshViewer(
                  mesh: mesh!,
                  showAxes: true,
                  showBoundingBox: true,
                ),
              ),
            ),
            const SizedBox(height: 10),
            Text(
              '${mesh!.vertices.length} vertices · ${mesh!.faces.length} triangles',
              style: Theme.of(context).textTheme.bodySmall?.copyWith(
                    color: Theme.of(context).colorScheme.onSurfaceVariant,
                  ),
            ),
          ] else ...[
            SizedBox(
              height: 220,
              child: Center(
                child: hasDimensions
                    ? const Text('CAD model not yet tessellated. Run analysis.')
                    : const EmptyPanel(
                        title: 'No CAD model',
                        message: 'Upload a STEP model and run CAD analysis to view the 3D model.',
                        icon: Icons.view_in_ar,
                      ),
              ),
            ),
          ],
          const SizedBox(height: 12),
          if (hasDimensions) ...[
            Row(
              children: [
                Expanded(child: _DimensionChip(label: 'X', value: finishedX)),
                Expanded(child: _DimensionChip(label: 'Y', value: finishedY)),
                Expanded(child: _DimensionChip(label: 'Z', value: finishedZ)),
              ],
            ),
            const SizedBox(height: 6),
            Text(
              'Finished dimensions read from the CAD model bounding box (mm).',
              style: Theme.of(context).textTheme.bodySmall?.copyWith(
                    color: Theme.of(context).colorScheme.onSurfaceVariant,
                  ),
            ),
          ],
        ],
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// PDF panel
// ---------------------------------------------------------------------------

class _PdfPanel extends ConsumerWidget {
  const _PdfPanel({
    required this.projectId,
    required this.analysisData,
    required this.drawingFiles,
  });

  final String projectId;
  final JsonMap? analysisData;
  final List<JsonMap> drawingFiles;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final pdfFile = drawingFiles.isNotEmpty ? drawingFiles.first : null;
    final fileId = pdfFile?['id'] as String?;
    
    // Load PDF bytes from backend
    final pdfBytesAsync = ref.watch(_pdfBytesProvider(fileId ?? ''));
    
    return SectionCard(
      title: 'Drawing',
      subtitle: pdfFile != null 
          ? 'Engineering drawing from ${pdfFile['original_filename']}'
          : 'No PDF drawing uploaded',
      leading: const Icon(Icons.picture_as_pdf_outlined),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (fileId != null) ...[
            pdfBytesAsync.when(
              loading: () => SizedBox(
                height: 300,
                child: const Center(child: CircularProgressIndicator()),
              ),
              error: (error, _) => SizedBox(
                height: 200,
                child: ErrorPanel(
                  title: 'Failed to load PDF',
                  message: apiErrorMessage(error),
                  onRetry: () => ref.invalidate(_pdfBytesProvider(fileId)),
                ),
              ),
              data: (bytes) {
                if (bytes.isEmpty) {
                  return const SizedBox(
                    height: 200,
                    child: Center(child: Text('PDF data not available')),
                  );
                }
                final docRef = pdfrx.PdfDocumentRefData(
                  bytes,
                  sourceName: (pdfFile?['original_filename'] as String?) ?? 'drawing.pdf',
                );
                return CompactPdfViewer(
                  documentRef: docRef,
                  maxHeight: 350,
                );
              },
            ),
          ] else ...[
            SizedBox(
              height: 220,
              child: Center(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(
                      Icons.picture_as_pdf_outlined,
                      size: 48,
                      color: Theme.of(context).colorScheme.onSurfaceVariant,
                    ),
                    const SizedBox(height: 12),
                    Text(
                      'No PDF drawing',
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    const SizedBox(height: 8),
                    Text(
                      'Upload a PDF drawing to view it here alongside the CAD model.',
                      textAlign: TextAlign.center,
                      style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                            color: Theme.of(context).colorScheme.onSurfaceVariant,
                          ),
                    ),
                    const SizedBox(height: 16),
                    FilledButton.icon(
                      onPressed: () => context.go('/projects/$projectId/upload'),
                      icon: const Icon(Icons.upload_file),
                      label: const Text('Upload drawing'),
                    ),
                  ],
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }
}

final _pdfBytesProvider = FutureProvider.autoDispose.family<Uint8List, String>((ref, fileId) async {
  if (fileId.isEmpty) return Uint8List.fromList([]);
  final api = ref.read(apiClientProvider);
  return api.downloadFileBytes(fileId);
});

class _DimensionChip extends StatelessWidget {
  const _DimensionChip({required this.label, required this.value});

  final String label;
  final double value;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 10),
      decoration: BoxDecoration(
        color: Theme.of(context).colorScheme.surfaceContainerHighest,
        borderRadius: BorderRadius.circular(6),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            label,
            style: Theme.of(context).textTheme.labelSmall?.copyWith(
                  color: Theme.of(context).colorScheme.onSurfaceVariant,
                  fontWeight: FontWeight.w800,
                ),
          ),
          const SizedBox(height: 2),
          Text(
            '${value.toStringAsFixed(1)} mm',
            style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                  fontWeight: FontWeight.w700,
                ),
          ),
        ],
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Pricing panel with checkboxes (merged into Overview)
// ---------------------------------------------------------------------------

typedef PriceToggleCallback = void Function(String lineId, bool checked);

class _PricingPanel extends StatelessWidget {
  const _PricingPanel({
    required this.lines,
    required this.checkedTotal,
    required this.checkedMap,
    required this.currency,
    required this.formatter,
    required this.onToggle,
  });

  final List<PricingLineItem> lines;
  final double checkedTotal;
  final Map<String, bool> checkedMap;
  final String currency;
  final NumberFormat formatter;
  final PriceToggleCallback onToggle;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final includeCount = lines.where((l) => _isIncluded(l)).length;
    return SectionCard(
      title: 'Pricing & estimate',
      subtitle:
          'Toggle line items to include/exclude them from the grand total. Total recalculates instantly.',
      leading: const Icon(Icons.price_check_outlined),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Per-part summary strip.
          if (lines.isNotEmpty) ...[
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: scheme.primaryContainer.withValues(alpha: 0.3),
                borderRadius: BorderRadius.circular(8),
                border: Border.all(color: scheme.primary.withValues(alpha: 0.2)),
              ),
              child: Row(
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Grand total',
                          style: Theme.of(context).textTheme.labelSmall?.copyWith(
                                color: scheme.onSurfaceVariant,
                              ),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          formatter.format(checkedTotal),
                          style: Theme.of(context).textTheme.headlineSmall?.copyWith(
                                fontWeight: FontWeight.w800,
                                color: scheme.primary,
                              ),
                        ),
                      ],
                    ),
                  ),
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                    decoration: BoxDecoration(
                      color: scheme.primary.withValues(alpha: 0.1),
                      borderRadius: BorderRadius.circular(4),
                    ),
                    child: Text(
                      '$includeCount / ${lines.length} included',
                      style: Theme.of(context).textTheme.labelSmall?.copyWith(
                            fontWeight: FontWeight.w700,
                            color: scheme.primary,
                          ),
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 14),
          ],
          // Pricing line cards with checkboxes.
          if (lines.isEmpty)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 24),
              child: Center(
                child: Text(
                  'No pricing lines yet. Save pricing and calculate an estimate.',
                  style: TextStyle(color: Colors.grey),
                ),
              ),
            )
          else
            ListView.builder(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              itemCount: lines.length,
              itemBuilder: (context, index) {
                final line = lines[index];
                final included = _isIncluded(line);
                return _PricingLineCard(
                  line: line,
                  included: included,
                  onChanged: (checked) => onToggle(line.id, checked ?? false),
                  formatter: formatter,
                );
              },
            ),
        ],
      ),
    );
  }

  bool _isIncluded(PricingLineItem line) => checkedMap[line.id] ?? line.checked;
}

// ---------------------------------------------------------------------------
// Pricing line card
// ---------------------------------------------------------------------------

class _PricingLineCard extends StatelessWidget {
  const _PricingLineCard({
    required this.line,
    required this.included,
    required this.onChanged,
    required this.formatter,
  });

  final PricingLineItem line;
  final bool included;
  final ValueChanged<bool?> onChanged;
  final NumberFormat formatter;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Card(
      margin: EdgeInsets.zero,
      child: ListTile(
        contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
        leading: Checkbox(
          value: included,
          onChanged: (value) => onChanged(value ?? false),
          activeColor: scheme.primary,
        ),
        title: Text(
          line.label,
          style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                fontWeight: included ? FontWeight.w700 : FontWeight.normal,
                color: included
                    ? null
                    : scheme.onSurfaceVariant.withValues(alpha: 0.6),
              ),
        ),
        subtitle: line.formula.isNotEmpty
            ? Text(
                line.formula,
                style: Theme.of(context).textTheme.bodySmall?.copyWith(
                      color: scheme.onSurfaceVariant,
                      fontSize: 11,
                    ),
              )
            : null,
        trailing: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.end,
          children: [
            Text(
              line.subtotal == null
                  ? 'unpriced'
                  : formatter.format(line.subtotal),
              style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                    fontWeight: FontWeight.w700,
                    color: line.subtotal == null ? Colors.grey : null,
                  ),
            ),
            if (line.rate != null)
              Text(
                '${formatter.format(line.rate)}/${line.unit}',
                style: Theme.of(context).textTheme.bodySmall?.copyWith(
                      color: scheme.onSurfaceVariant,
                      fontSize: 10,
                    ),
              ),
          ],
        ),
      ),
    );
  }
}