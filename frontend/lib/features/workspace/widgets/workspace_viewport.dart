import 'package:flutter/material.dart';
import 'package:jobeval/core/models/workspace.dart';
import 'package:jobeval/features/cad/cad_pane.dart';
import 'package:jobeval/features/drawing/drawing_pane.dart';
import 'package:jobeval/theme/workspace_tokens.dart';

enum WorkspaceViewportMode { cad, drawing }

/// Shared CAD/drawing canvas with source metadata and an accessible mode switch.
class WorkspaceViewport extends StatefulWidget {
  final WorkspaceSnapshot snapshot;
  final String? modelUrl;
  final bool hasCadModel;
  final ValueChanged<WorkspaceViewportMode>? onModeChanged;

  const WorkspaceViewport({
    super.key,
    required this.snapshot,
    this.modelUrl,
    this.hasCadModel = false,
    this.onModeChanged,
  });

  @override
  State<WorkspaceViewport> createState() => _WorkspaceViewportState();
}

class _WorkspaceViewportState extends State<WorkspaceViewport> {
  WorkspaceViewportMode? _selectedMode;

  @override
  void didUpdateWidget(covariant WorkspaceViewport oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.hasCadModel != widget.hasCadModel ||
        oldWidget.snapshot.project.id != widget.snapshot.project.id) {
      _selectedMode = null;
    }
  }

  WorkspaceViewportMode get _mode {
    if (_selectedMode != null) return _selectedMode!;
    return widget.hasCadModel
        ? WorkspaceViewportMode.cad
        : WorkspaceViewportMode.drawing;
  }

  void _setMode(WorkspaceViewportMode mode) {
    setState(() => _selectedMode = mode);
    widget.onModeChanged?.call(mode);
  }

  @override
  Widget build(BuildContext context) {
    final drawingOnly = !widget.hasCadModel;
    return Column(
      children: [
        _ViewportToolbar(mode: _mode, onChanged: _setMode),
        _ModelMetadataStrip(snapshot: widget.snapshot),
        if (drawingOnly && _mode == WorkspaceViewportMode.drawing)
          const _DrawingOnlyBanner(),
        Expanded(
          child: switch (_mode) {
            WorkspaceViewportMode.cad => CadPane(
              cad: widget.snapshot.cad,
              modelUrl: widget.modelUrl,
            ),
            WorkspaceViewportMode.drawing => DrawingPane(
              drawing: widget.snapshot.drawing,
            ),
          },
        ),
      ],
    );
  }
}

class _ViewportToolbar extends StatelessWidget {
  final WorkspaceViewportMode mode;
  final ValueChanged<WorkspaceViewportMode> onChanged;

  const _ViewportToolbar({required this.mode, required this.onChanged});

  @override
  Widget build(BuildContext context) {
    return Container(
      constraints: const BoxConstraints(minHeight: 48),
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 7),
      decoration: const BoxDecoration(
        color: WorkspaceColors.surface,
        border: Border(bottom: BorderSide(color: WorkspaceColors.border)),
      ),
      child: LayoutBuilder(
        builder: (context, constraints) {
          final compact = constraints.maxWidth < 480;
          final title = Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(
                Icons.view_in_ar_outlined,
                size: 17,
                color: WorkspaceColors.blueDeep,
              ),
              const SizedBox(width: 7),
              Text(
                compact ? 'MODEL' : 'MODEL WORKSPACE',
                style: const TextStyle(
                  color: WorkspaceColors.inkSecondary,
                  fontSize: 9,
                  fontWeight: FontWeight.w800,
                  letterSpacing: 0.75,
                ),
              ),
            ],
          );
          final tabs = _ModeSegment(mode: mode, onChanged: onChanged);

          if (compact) {
            return Wrap(
              alignment: WrapAlignment.spaceBetween,
              crossAxisAlignment: WrapCrossAlignment.center,
              runSpacing: 8,
              children: [title, tabs],
            );
          }
          return Row(children: [title, const Spacer(), tabs]);
        },
      ),
    );
  }
}

class _ModeSegment extends StatelessWidget {
  final WorkspaceViewportMode mode;
  final ValueChanged<WorkspaceViewportMode> onChanged;

  const _ModeSegment({required this.mode, required this.onChanged});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(3),
      decoration: BoxDecoration(
        color: WorkspaceColors.surfaceSoft,
        borderRadius: BorderRadius.circular(9),
        border: Border.all(color: WorkspaceColors.border),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          _ModeButton(
            key: const Key('viewport-mode-3d'),
            label: '[3D CAD Model]',
            icon: Icons.view_in_ar_outlined,
            selected: mode == WorkspaceViewportMode.cad,
            onPressed: () => onChanged(WorkspaceViewportMode.cad),
          ),
          _ModeButton(
            key: const Key('viewport-mode-2d'),
            label: '[2D Drawing PDF]',
            icon: Icons.description_outlined,
            selected: mode == WorkspaceViewportMode.drawing,
            onPressed: () => onChanged(WorkspaceViewportMode.drawing),
          ),
        ],
      ),
    );
  }
}

class _ModeButton extends StatelessWidget {
  final String label;
  final IconData icon;
  final bool selected;
  final VoidCallback onPressed;

  const _ModeButton({
    super.key,
    required this.label,
    required this.icon,
    required this.selected,
    required this.onPressed,
  });

  @override
  Widget build(BuildContext context) {
    return Material(
      color: selected ? WorkspaceColors.blueSoft : Colors.transparent,
      borderRadius: BorderRadius.circular(7),
      child: InkWell(
        borderRadius: BorderRadius.circular(7),
        onTap: onPressed,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(
                icon,
                size: 13,
                color: selected ? WorkspaceColors.blue : WorkspaceColors.muted,
              ),
              const SizedBox(width: 5),
              Text(
                label,
                style: TextStyle(
                  color: selected
                      ? WorkspaceColors.blueDeep
                      : WorkspaceColors.muted,
                  fontSize: 9,
                  fontWeight: selected ? FontWeight.w800 : FontWeight.w600,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _ModelMetadataStrip extends StatelessWidget {
  final WorkspaceSnapshot snapshot;

  const _ModelMetadataStrip({required this.snapshot});

  @override
  Widget build(BuildContext context) {
    final cad = snapshot.cad;
    final geometry = cad?.geometry;
    final hasEnvelope = geometry?.hasEnvelope == true;
    final material =
        snapshot.drawing?.titleBlock.material ??
        (snapshot.drawing?.materials.isNotEmpty == true
            ? snapshot.drawing!.materials.first
            : null);
    final items = <Widget>[
      _MetaItem(
        icon: cad?.isValid == true
            ? Icons.check_circle_outline
            : Icons.info_outline,
        label: cad?.isValid == true ? 'Valid CAD' : 'Drawing-based estimate',
        color: cad?.isValid == true
            ? WorkspaceColors.green
            : WorkspaceColors.amber,
      ),
      _MetaItem(
        icon: Icons.hub_outlined,
        label: '${cad?.features.length ?? 0} features',
      ),
      if (hasEnvelope)
        _MetaItem(
          icon: Icons.open_in_full_rounded,
          label:
              '${geometry!.x!.toStringAsFixed(1)} × ${geometry.y!.toStringAsFixed(1)} × ${geometry.z!.toStringAsFixed(1)} mm',
        ),
      if (material?.trim().isNotEmpty == true)
        _MetaItem(icon: Icons.layers_outlined, label: material!.trim()),
    ];

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      decoration: const BoxDecoration(
        color: WorkspaceColors.surfaceSoft,
        border: Border(bottom: BorderSide(color: WorkspaceColors.border)),
      ),
      child: Wrap(spacing: 13, runSpacing: 6, children: items),
    );
  }
}

class _MetaItem extends StatelessWidget {
  final IconData icon;
  final String label;
  final Color? color;

  const _MetaItem({required this.icon, required this.label, this.color});

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(icon, size: 13, color: color ?? WorkspaceColors.muted),
        const SizedBox(width: 5),
        Text(
          label,
          style: TextStyle(
            color: color ?? WorkspaceColors.inkSecondary,
            fontSize: 9,
            fontWeight: FontWeight.w600,
          ),
        ),
      ],
    );
  }
}

class _DrawingOnlyBanner extends StatelessWidget {
  const _DrawingOnlyBanner();

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
      decoration: const BoxDecoration(
        color: WorkspaceColors.amberSoft,
        border: Border(bottom: BorderSide(color: Color(0xFFF0D6A9))),
      ),
      child: const Row(
        children: [
          Icon(
            Icons.info_outline_rounded,
            size: 14,
            color: WorkspaceColors.amber,
          ),
          SizedBox(width: 7),
          Expanded(
            child: Text(
              '2D drawing only / no CAD model — estimate suggestions use drawing evidence.',
              style: TextStyle(
                color: Color(0xFF795112),
                fontSize: 9,
                fontWeight: FontWeight.w600,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
