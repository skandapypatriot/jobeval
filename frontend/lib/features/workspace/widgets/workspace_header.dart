import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:jobeval/core/models/workspace.dart';
import 'package:jobeval/theme/workspace_tokens.dart';

class WorkspaceHeader extends StatelessWidget {
  final ProjectSummary project;
  final String partNumber;
  final RunState? run;
  final int confidenceScore;
  final int operationCount;
  final String countLabel;
  final String total;
  final String currency;
  final VoidCallback onReRun;
  final VoidCallback onDownload;
  final VoidCallback onSettings;

  const WorkspaceHeader({
    super.key,
    required this.project,
    required this.partNumber,
    required this.run,
    required this.confidenceScore,
    required this.operationCount,
    required this.countLabel,
    required this.total,
    required this.currency,
    required this.onReRun,
    required this.onDownload,
    required this.onSettings,
  });

  @override
  Widget build(BuildContext context) {
    final isRunning = run != null && !run!.isTerminal;
    final runProgress = run == null || run!.isTerminal ? 1.0 : run!.progress;
    final progressText = run == null
        ? 'Quote ready'
        : run!.isTerminal
        ? 'Quote ready  ·  100% extracted'
        : '${run!.stage.replaceAll('_', ' ')}  ·  ${(run!.progress * 100).round()}% extracted';

    return Material(
      color: WorkspaceColors.surface,
      child: Column(
        children: [
          Container(
            padding: const EdgeInsets.fromLTRB(18, 9, 18, 8),
            decoration: const BoxDecoration(
              border: Border(bottom: BorderSide(color: WorkspaceColors.border)),
            ),
            child: LayoutBuilder(
              builder: (context, constraints) {
                final actions = Wrap(
                  alignment: WrapAlignment.end,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    FilledButton.icon(
                      key: const Key('rerun-estimate-button'),
                      onPressed: isRunning ? null : onReRun,
                      icon: const Icon(Icons.refresh_rounded, size: 16),
                      label: const Text('Re-run Estimate'),
                      style: FilledButton.styleFrom(
                        backgroundColor: WorkspaceColors.blueDeep,
                        foregroundColor: Colors.white,
                        disabledBackgroundColor: WorkspaceColors.border,
                        disabledForegroundColor: WorkspaceColors.muted,
                        padding: const EdgeInsets.symmetric(
                          horizontal: 13,
                          vertical: 10,
                        ),
                        minimumSize: const Size(0, 38),
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(8),
                        ),
                        textStyle: const TextStyle(
                          fontSize: 11,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                    OutlinedButton.icon(
                      key: const Key('export-report-button'),
                      onPressed: onDownload,
                      icon: const Icon(Icons.file_download_outlined, size: 16),
                      label: const Text('Export Report'),
                      style: _secondaryButtonStyle,
                    ),
                    OutlinedButton.icon(
                      key: const Key('workspace-settings-button'),
                      onPressed: onSettings,
                      icon: const Icon(Icons.settings_outlined, size: 16),
                      label: const Text('Settings'),
                      style: _secondaryButtonStyle,
                    ),
                    PopupMenuButton<String>(
                      tooltip: 'Workspace options',
                      onSelected: (value) {
                        if (value == 'settings') onSettings();
                      },
                      itemBuilder: (context) => const [
                        PopupMenuItem<String>(
                          enabled: false,
                          value: 'current',
                          child: Text('Local workspace · current'),
                        ),
                        PopupMenuDivider(),
                        PopupMenuItem<String>(
                          value: 'settings',
                          child: Text('Estimating settings'),
                        ),
                      ],
                      child: Container(
                        constraints: const BoxConstraints(minWidth: 162),
                        padding: const EdgeInsets.symmetric(
                          horizontal: 9,
                          vertical: 5,
                        ),
                        decoration: BoxDecoration(
                          color: WorkspaceColors.surface,
                          borderRadius: BorderRadius.circular(9),
                          border: Border.all(color: WorkspaceColors.border),
                        ),
                        child: const Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            CircleAvatar(
                              radius: 15,
                              backgroundColor: WorkspaceColors.blueSoft,
                              child: Icon(
                                Icons.person_outline_rounded,
                                color: WorkspaceColors.blueDeep,
                                size: 17,
                              ),
                            ),
                            SizedBox(width: 8),
                            Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                Text(
                                  'Local workspace',
                                  style: TextStyle(
                                    color: WorkspaceColors.ink,
                                    fontSize: 10,
                                    fontWeight: FontWeight.w700,
                                  ),
                                ),
                                Text(
                                  'Estimating profile',
                                  style: TextStyle(
                                    color: WorkspaceColors.muted,
                                    fontSize: 9,
                                  ),
                                ),
                              ],
                            ),
                            SizedBox(width: 5),
                            Icon(
                              Icons.keyboard_arrow_down_rounded,
                              color: WorkspaceColors.muted,
                              size: 17,
                            ),
                          ],
                        ),
                      ),
                    ),
                  ],
                );
                return Align(alignment: Alignment.centerRight, child: actions);
              },
            ),
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(20, 12, 20, 13),
            child: LayoutBuilder(
              builder: (context, constraints) {
                final compact = constraints.maxWidth < 740;
                final identity = Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        const Text(
                          'Quotes',
                          style: TextStyle(
                            color: WorkspaceColors.muted,
                            fontSize: 10,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        const Padding(
                          padding: EdgeInsets.symmetric(horizontal: 6),
                          child: Icon(
                            Icons.chevron_right_rounded,
                            size: 14,
                            color: WorkspaceColors.faint,
                          ),
                        ),
                        Expanded(
                          child: Text(
                            partNumber,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: const TextStyle(
                              color: WorkspaceColors.muted,
                              fontSize: 10,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 4),
                    Row(
                      children: [
                        Flexible(
                          child: Text(
                            project.name,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: TextStyle(
                              color: WorkspaceColors.ink,
                              fontSize: compact ? 17 : 20,
                              fontWeight: FontWeight.w800,
                              letterSpacing: -0.5,
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 4),
                    Wrap(
                      crossAxisAlignment: WrapCrossAlignment.center,
                      spacing: 8,
                      runSpacing: 5,
                      children: [
                        _RunStatusBadge(status: run?.status ?? project.status),
                        Text(
                          progressText,
                          style: const TextStyle(
                            color: WorkspaceColors.muted,
                            fontSize: 10,
                          ),
                        ),
                        if (run?.message?.isNotEmpty == true)
                          Text(
                            run!.message!,
                            style: const TextStyle(
                              color: WorkspaceColors.muted,
                              fontSize: 10,
                            ),
                          ),
                      ],
                    ),
                  ],
                );

                final summary = Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    _OperationGauge(
                      count: operationCount,
                      label: countLabel,
                      progress: runProgress,
                    ),
                    const SizedBox(width: 16),
                    Container(
                      width: 1,
                      height: 48,
                      color: WorkspaceColors.border,
                    ),
                    const SizedBox(width: 16),
                    Column(
                      crossAxisAlignment: CrossAxisAlignment.end,
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        const Text(
                          'TOTAL ESTIMATE',
                          style: WorkspaceText.eyebrow,
                        ),
                        const SizedBox(height: 2),
                        Text(
                          '${currency.toUpperCase()} ${_formatTotal(total)}',
                          style: TextStyle(
                            color: WorkspaceColors.ink,
                            fontSize: compact ? 19 : 23,
                            fontWeight: FontWeight.w800,
                            letterSpacing: -0.6,
                            fontFeatures: const [FontFeature.tabularFigures()],
                          ),
                        ),
                      ],
                    ),
                  ],
                );

                if (compact) {
                  return Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      identity,
                      const SizedBox(height: 12),
                      Align(alignment: Alignment.centerRight, child: summary),
                    ],
                  );
                }
                return Row(
                  crossAxisAlignment: CrossAxisAlignment.center,
                  children: [
                    Expanded(child: identity),
                    const SizedBox(width: 16),
                    summary,
                  ],
                );
              },
            ),
          ),
        ],
      ),
    );
  }

  ButtonStyle get _secondaryButtonStyle => OutlinedButton.styleFrom(
    foregroundColor: WorkspaceColors.inkSecondary,
    backgroundColor: WorkspaceColors.surface,
    side: const BorderSide(color: WorkspaceColors.border),
    padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
    minimumSize: const Size(0, 38),
    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
    textStyle: const TextStyle(fontSize: 11, fontWeight: FontWeight.w700),
  );
}

class _RunStatusBadge extends StatelessWidget {
  final String status;

  const _RunStatusBadge({required this.status});

  @override
  Widget build(BuildContext context) {
    final normalized = status.toLowerCase();
    final completed = normalized == 'completed' || normalized == 'ready';
    final failed = normalized == 'failed';
    final color = completed
        ? WorkspaceColors.green
        : failed
        ? WorkspaceColors.danger
        : WorkspaceColors.amber;
    final background = completed
        ? WorkspaceColors.greenSoft
        : failed
        ? WorkspaceColors.dangerSoft
        : WorkspaceColors.amberSoft;
    final label = completed
        ? 'COMPLETED'
        : normalized == 'running' ||
              normalized == 'processing' ||
              normalized == 'queued'
        ? 'PROCESSING'
        : normalized.isEmpty
        ? 'READY'
        : normalized.toUpperCase();

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(WorkspaceRadius.pill),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(
            completed ? Icons.check_circle_rounded : Icons.circle,
            size: 11,
            color: color,
          ),
          const SizedBox(width: 5),
          Text(
            label,
            style: TextStyle(
              color: color,
              fontSize: 9,
              fontWeight: FontWeight.w800,
              letterSpacing: 0.35,
            ),
          ),
        ],
      ),
    );
  }
}

class _OperationGauge extends StatelessWidget {
  final int count;
  final String label;
  final double? progress;

  const _OperationGauge({
    required this.count,
    required this.label,
    required this.progress,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        SizedBox(
          width: 52,
          height: 52,
          child: Stack(
            alignment: Alignment.center,
            children: [
              SizedBox.expand(
                child: CircularProgressIndicator(
                  value: progress,
                  strokeWidth: 5,
                  backgroundColor: WorkspaceColors.blueSoft,
                  valueColor: const AlwaysStoppedAnimation(
                    WorkspaceColors.blue,
                  ),
                ),
              ),
              Text(
                '$count',
                style: const TextStyle(
                  color: WorkspaceColors.ink,
                  fontSize: 14,
                  fontWeight: FontWeight.w800,
                  fontFeatures: [FontFeature.tabularFigures()],
                ),
              ),
            ],
          ),
        ),
        const SizedBox(width: 8),
        Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(
              label,
              style: const TextStyle(
                color: WorkspaceColors.inkSecondary,
                fontSize: 10,
                fontWeight: FontWeight.w700,
              ),
            ),
            Text(
              '${((progress ?? 1) * 100).round()}% extracted',
              style: const TextStyle(color: WorkspaceColors.muted, fontSize: 9),
            ),
          ],
        ),
      ],
    );
  }
}

String _formatTotal(String value) {
  final parsed = double.tryParse(value);
  if (parsed == null) return value;
  return NumberFormat('#,##,##0.00', 'en_IN').format(parsed);
}
