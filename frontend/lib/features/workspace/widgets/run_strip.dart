import 'package:flutter/material.dart';
import 'package:jobeval/core/models/workspace.dart';
import 'package:jobeval/theme/workspace_tokens.dart';

/// Compact run status pill. The expanded log area is intentionally separate
/// from the 30 px status row so progress/cancellation never becomes a card.
class RunStrip extends StatelessWidget {
  final RunState? run;
  final VoidCallback onCancel;
  final VoidCallback onToggleLogs;
  final bool logsExpanded;

  const RunStrip({
    super.key,
    required this.run,
    required this.onCancel,
    required this.onToggleLogs,
    required this.logsExpanded,
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          height: 30,
          padding: const EdgeInsets.symmetric(horizontal: 10),
          decoration: const BoxDecoration(
            color: WorkspaceColors.surface,
            border: Border(top: BorderSide(color: WorkspaceColors.border)),
          ),
          child: Row(
            children: [
              _StatusDot(status: run?.status ?? 'idle'),
              const SizedBox(width: 7),
              Flexible(
                child: Text(
                  _statusText(),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(
                    color: WorkspaceColors.inkSecondary,
                    fontSize: 10,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
              if (_isRunning) ...[
                const SizedBox(width: 12),
                SizedBox(
                  width: 86,
                  child: ClipRRect(
                    borderRadius: BorderRadius.circular(3),
                    child: LinearProgressIndicator(
                      value: run?.progress,
                      minHeight: 4,
                      backgroundColor: WorkspaceColors.blueSoft,
                      valueColor: const AlwaysStoppedAnimation(
                        WorkspaceColors.blue,
                      ),
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                Text(
                  '${((run?.progress ?? 0) * 100).round()}%',
                  style: const TextStyle(
                    color: WorkspaceColors.muted,
                    fontSize: 9,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ],
              const Spacer(),
              if (_isRunning)
                TextButton.icon(
                  onPressed: onCancel,
                  icon: const Icon(Icons.close, size: 13),
                  label: const Text('Cancel'),
                  style: TextButton.styleFrom(
                    foregroundColor: WorkspaceColors.danger,
                    padding: const EdgeInsets.symmetric(horizontal: 5),
                    minimumSize: const Size(0, 24),
                    tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                    textStyle: const TextStyle(
                      fontSize: 9,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
              TextButton.icon(
                onPressed: onToggleLogs,
                icon: const Icon(Icons.list_alt, size: 13),
                label: Text(logsExpanded ? 'Hide Logs' : 'View Logs'),
                style: TextButton.styleFrom(
                  foregroundColor: WorkspaceColors.blue,
                  padding: const EdgeInsets.symmetric(horizontal: 5),
                  minimumSize: const Size(0, 24),
                  tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                  textStyle: const TextStyle(
                    fontSize: 9,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
            ],
          ),
        ),
        if (logsExpanded)
          Container(
            height: 116,
            width: double.infinity,
            padding: const EdgeInsets.all(10),
            decoration: const BoxDecoration(color: WorkspaceColors.sidebar),
            child: const Center(
              child: Text(
                'Run log stream is available from the live socket connection.',
                style: TextStyle(color: Color(0xFFB4C0CD), fontSize: 10),
              ),
            ),
          ),
      ],
    );
  }

  bool get _isRunning {
    final status = run?.status;
    return status == 'running' || status == 'queued' || status == 'processing';
  }

  String _statusText() {
    final value = run;
    if (value == null) return 'No active run';
    final id = value.id.length > 8 ? value.id.substring(0, 8) : value.id;
    if (value.isTerminal) {
      final duration = _duration(value);
      return 'Run $id  •  ${_titleCase(value.status)} in $duration';
    }
    return 'Run $id  •  ${_titleCase(value.stage)}  •  ${_titleCase(value.status)}';
  }

  String _duration(RunState value) {
    final started = value.startedAt;
    final finished = value.finishedAt;
    if (started == null) return '—';
    final end = finished ?? DateTime.now().toUtc();
    final milliseconds = end.difference(started).inMilliseconds.abs();
    if (milliseconds < 1000) return '${milliseconds}ms';
    final seconds = milliseconds / 1000;
    if (seconds < 60) return '${seconds.toStringAsFixed(1)}s';
    final minutes = seconds ~/ 60;
    final remaining = (seconds % 60).round();
    return '${minutes}m ${remaining}s';
  }

  String _titleCase(String value) {
    if (value.isEmpty) return value;
    return value[0].toUpperCase() + value.substring(1);
  }
}

class _StatusDot extends StatelessWidget {
  final String status;

  const _StatusDot({required this.status});

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 7,
      height: 7,
      decoration: BoxDecoration(color: _color(status), shape: BoxShape.circle),
    );
  }

  Color _color(String value) {
    switch (value) {
      case 'completed':
      case 'ready':
        return WorkspaceColors.green;
      case 'partial':
        return WorkspaceColors.amber;
      case 'failed':
        return WorkspaceColors.danger;
      case 'running':
      case 'processing':
        return WorkspaceColors.blue;
      default:
        return WorkspaceColors.faint;
    }
  }
}
