import 'package:flutter/material.dart';
import 'package:jobeval/core/models/drawing.dart';
import 'package:jobeval/features/drawing/widgets/page_canvas.dart';
import 'package:jobeval/theme/workspace_tokens.dart';

class DrawingPane extends StatelessWidget {
  final DrawingDoc? drawing;

  const DrawingPane({super.key, this.drawing});

  @override
  Widget build(BuildContext context) {
    if (drawing == null) {
      return const Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              Icons.description_outlined,
              size: 46,
              color: WorkspaceColors.muted,
            ),
            SizedBox(height: 10),
            Text(
              '2D drawing unavailable',
              style: TextStyle(
                color: WorkspaceColors.ink,
                fontSize: 16,
                fontWeight: FontWeight.w700,
              ),
            ),
            SizedBox(height: 5),
            Text(
              'Upload a PDF drawing to create a quote.',
              style: WorkspaceText.caption,
            ),
          ],
        ),
      );
    }

    return Column(
      children: [
        _DrawingHeader(drawing: drawing!),
        Expanded(child: PageCanvas(drawing: drawing!)),
      ],
    );
  }
}

class _DrawingHeader extends StatelessWidget {
  final DrawingDoc drawing;

  const _DrawingHeader({required this.drawing});

  @override
  Widget build(BuildContext context) {
    final partNumber = drawing.titleBlock.partNumber;
    final material =
        drawing.titleBlock.material ??
        (drawing.materials.isNotEmpty ? drawing.materials.first : null);
    return Container(
      height: 44,
      padding: const EdgeInsets.symmetric(horizontal: 12),
      decoration: const BoxDecoration(
        color: WorkspaceColors.surfaceSoft,
        border: Border(bottom: BorderSide(color: WorkspaceColors.border)),
      ),
      child: Row(
        children: [
          const Icon(
            Icons.description_outlined,
            size: 18,
            color: WorkspaceColors.inkSecondary,
          ),
          const SizedBox(width: 8),
          if (partNumber != null)
            Text(
              partNumber,
              style: const TextStyle(
                color: WorkspaceColors.ink,
                fontSize: 12,
                fontWeight: FontWeight.w700,
              ),
            ),
          if (partNumber != null && material != null)
            const Text('  •  ', style: TextStyle(color: WorkspaceColors.faint)),
          if (material != null)
            Expanded(
              child: Text(
                material,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(
                  fontSize: 12,
                  color: WorkspaceColors.inkSecondary,
                  fontWeight: FontWeight.w500,
                ),
              ),
            )
          else
            const Spacer(),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 3),
            decoration: BoxDecoration(
              color: WorkspaceColors.blueSoft,
              borderRadius: BorderRadius.circular(6),
            ),
            child: Text(
              drawing.units.toUpperCase(),
              style: const TextStyle(
                color: WorkspaceColors.blue,
                fontSize: 10,
                fontWeight: FontWeight.w700,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
