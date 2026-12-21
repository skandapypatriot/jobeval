import 'package:flutter/material.dart';
import 'package:jobeval/core/models/cad.dart';
import 'package:jobeval/features/cad/cad3d_viewer.dart';
import 'package:jobeval/theme/workspace_tokens.dart';

class CadPane extends StatelessWidget {
  final CadDoc? cad;
  final String? modelUrl;

  const CadPane({super.key, this.cad, this.modelUrl});

  @override
  Widget build(BuildContext context) {
    if (cad == null || modelUrl == null || modelUrl!.isEmpty) {
      return const _NoCadState();
    }

    return Cad3DViewer(
      src: modelUrl!,
      alt: 'Interactive 3D CAD model for ${cad!.assetId ?? 'this estimate'}',
    );
  }
}

class _NoCadState extends StatelessWidget {
  const _NoCadState();

  @override
  Widget build(BuildContext context) {
    return ColoredBox(
      color: WorkspaceColors.surfaceSoft,
      child: Center(
        child: Container(
          constraints: const BoxConstraints(maxWidth: 360),
          margin: const EdgeInsets.all(24),
          padding: const EdgeInsets.all(24),
          decoration: BoxDecoration(
            color: WorkspaceColors.surface,
            borderRadius: BorderRadius.circular(WorkspaceRadius.large),
            border: Border.all(color: WorkspaceColors.border),
          ),
          child: const Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(
                Icons.view_in_ar_outlined,
                size: 44,
                color: WorkspaceColors.muted,
              ),
              SizedBox(height: 12),
              Text(
                'No CAD model available',
                textAlign: TextAlign.center,
                style: TextStyle(
                  color: WorkspaceColors.ink,
                  fontSize: 16,
                  fontWeight: FontWeight.w800,
                ),
              ),
              SizedBox(height: 7),
              Text(
                'You can still prepare a drawing-based estimate. Upload STEP, IGES, or STL to add a 3D model.',
                textAlign: TextAlign.center,
                style: TextStyle(
                  height: 1.45,
                  color: WorkspaceColors.muted,
                  fontSize: 11,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
