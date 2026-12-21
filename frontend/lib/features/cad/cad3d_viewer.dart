import 'package:flutter/material.dart';
import 'package:model_viewer_plus/model_viewer_plus.dart';
import 'package:pointer_interceptor/pointer_interceptor.dart';
import 'package:jobeval/theme/workspace_tokens.dart';

/// Native glTF/GLB viewport backed by Google's model-viewer component.
class Cad3DViewer extends StatefulWidget {
  final String src;
  final String alt;
  final bool showFullscreenControl;

  const Cad3DViewer({
    super.key,
    required this.src,
    this.alt = 'Interactive 3D CAD model',
    this.showFullscreenControl = true,
  });

  @override
  State<Cad3DViewer> createState() => _Cad3DViewerState();
}

class _Cad3DViewerState extends State<Cad3DViewer> {
  int _viewerGeneration = 0;
  bool _neutralLighting = true;

  void _resetCamera() {
    setState(() => _viewerGeneration++);
  }

  void _openFullscreen() {
    Navigator.of(context).push<void>(
      MaterialPageRoute<void>(
        builder: (context) => Scaffold(
          backgroundColor: WorkspaceColors.canvas,
          appBar: AppBar(
            title: const Text('3D CAD Model'),
            actions: [
              IconButton(
                tooltip: 'Close full-screen model',
                onPressed: () => Navigator.of(context).maybePop(),
                icon: const Icon(Icons.close_rounded),
              ),
            ],
          ),
          body: SafeArea(
            child: Cad3DViewer(
              src: widget.src,
              alt: widget.alt,
              showFullscreenControl: false,
            ),
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return ColoredBox(
      color: WorkspaceColors.surfaceSoft,
      child: Stack(
        fit: StackFit.expand,
        children: [
          RepaintBoundary(
            child: ModelViewer(
              key: ValueKey(
                'model-viewer-${widget.src}-$_viewerGeneration-${_neutralLighting ? 'neutral' : 'studio'}',
              ),
              src: widget.src,
              alt: widget.alt,
              backgroundColor: WorkspaceColors.surfaceSoft,
              loading: Loading.eager,
              reveal: Reveal.auto,
              cameraControls: true,
              disablePan: false,
              disableTap: false,
              disableZoom: false,
              touchAction: TouchAction.none,
              autoRotate: false,
              interactionPrompt: InteractionPrompt.none,
              environmentImage: _neutralLighting ? 'neutral' : null,
              exposure: _neutralLighting ? 1.0 : 1.12,
              shadowIntensity: _neutralLighting ? 0.8 : 1.0,
              shadowSoftness: _neutralLighting ? 1.0 : 0.7,
              ar: false,
              debugLogging: false,
            ),
          ),
          const Positioned(top: 12, left: 12, child: _OrientationIndicator()),
          Positioned(
            top: 10,
            right: 10,
            child: PointerInterceptor(
              child: _ViewerControls(
                neutralLighting: _neutralLighting,
                showFullscreen: widget.showFullscreenControl,
                onLightingChanged: (value) {
                  setState(() => _neutralLighting = value);
                },
                onResetCamera: _resetCamera,
                onFullscreen: _openFullscreen,
              ),
            ),
          ),
          Positioned(
            left: 12,
            right: 12,
            bottom: 10,
            child: IgnorePointer(
              child: Align(
                alignment: Alignment.bottomCenter,
                child: DecoratedBox(
                  decoration: BoxDecoration(
                    color: WorkspaceColors.surface.withValues(alpha: 0.95),
                    borderRadius: BorderRadius.circular(WorkspaceRadius.pill),
                    border: Border.all(color: WorkspaceColors.border),
                  ),
                  child: const Padding(
                    padding: EdgeInsets.symmetric(horizontal: 11, vertical: 6),
                    child: Text(
                      'Drag to orbit  ·  Right-drag / two-finger to pan  ·  Scroll / pinch to zoom',
                      textAlign: TextAlign.center,
                      style: TextStyle(
                        color: WorkspaceColors.inkSecondary,
                        fontSize: 9,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _OrientationIndicator extends StatelessWidget {
  const _OrientationIndicator();

  @override
  Widget build(BuildContext context) {
    return DecoratedBox(
      decoration: BoxDecoration(
        color: WorkspaceColors.surface.withValues(alpha: 0.94),
        borderRadius: BorderRadius.circular(WorkspaceRadius.small),
        border: Border.all(color: WorkspaceColors.border),
      ),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            SizedBox(
              width: 28,
              height: 24,
              child: CustomPaint(painter: _OrientationCubePainter()),
            ),
            const SizedBox(width: 6),
            const Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  'VIEW ORIENTATION',
                  style: TextStyle(
                    color: WorkspaceColors.muted,
                    fontSize: 7,
                    fontWeight: FontWeight.w800,
                    letterSpacing: 0.45,
                  ),
                ),
                Text(
                  'Isometric',
                  style: TextStyle(
                    color: WorkspaceColors.inkSecondary,
                    fontSize: 9,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _OrientationCubePainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final stroke = Paint()
      ..color = WorkspaceColors.blueDeep
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.05;
    final fill = Paint()
      ..color = WorkspaceColors.blueSoft
      ..style = PaintingStyle.fill;
    final center = Offset(size.width * .5, size.height * .45);
    final top = Path()
      ..moveTo(center.dx, 1)
      ..lineTo(size.width - 1, size.height * .25)
      ..lineTo(center.dx, size.height * .48)
      ..lineTo(1, size.height * .25)
      ..close();
    final left = Path()
      ..moveTo(1, size.height * .25)
      ..lineTo(center.dx, size.height * .48)
      ..lineTo(center.dx, size.height - 1)
      ..lineTo(1, size.height * .72)
      ..close();
    final right = Path()
      ..moveTo(size.width - 1, size.height * .25)
      ..lineTo(center.dx, size.height * .48)
      ..lineTo(center.dx, size.height - 1)
      ..lineTo(size.width - 1, size.height * .72)
      ..close();
    canvas.drawPath(top, fill);
    canvas.drawPath(left, fill);
    canvas.drawPath(right, fill);
    canvas.drawPath(top, stroke);
    canvas.drawPath(left, stroke);
    canvas.drawPath(right, stroke);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

class _ViewerControls extends StatelessWidget {
  final bool neutralLighting;
  final bool showFullscreen;
  final ValueChanged<bool> onLightingChanged;
  final VoidCallback onResetCamera;
  final VoidCallback onFullscreen;

  const _ViewerControls({
    required this.neutralLighting,
    required this.showFullscreen,
    required this.onLightingChanged,
    required this.onResetCamera,
    required this.onFullscreen,
  });

  @override
  Widget build(BuildContext context) {
    return Material(
      color: WorkspaceColors.surface.withValues(alpha: 0.96),
      borderRadius: BorderRadius.circular(WorkspaceRadius.small),
      child: Container(
        padding: const EdgeInsets.all(3),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(WorkspaceRadius.small),
          border: Border.all(color: WorkspaceColors.border),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            _ControlButton(
              tooltip: 'Studio lighting',
              icon: Icons.wb_sunny_outlined,
              selected: !neutralLighting,
              onPressed: () => onLightingChanged(false),
            ),
            _ControlButton(
              tooltip: 'Neutral lighting',
              icon: Icons.light_mode_outlined,
              selected: neutralLighting,
              onPressed: () => onLightingChanged(true),
            ),
            _ControlButton(
              tooltip: 'Reset camera to fit model',
              icon: Icons.center_focus_strong_outlined,
              onPressed: onResetCamera,
            ),
            const Tooltip(
              message:
                  'Wireframe is not available in the current glTF renderer',
              child: IconButton(
                onPressed: null,
                visualDensity: VisualDensity.compact,
                icon: Icon(Icons.polyline_rounded, size: 17),
              ),
            ),
            if (showFullscreen)
              _ControlButton(
                tooltip: 'Open full-screen model',
                icon: Icons.fullscreen_rounded,
                onPressed: onFullscreen,
              ),
          ],
        ),
      ),
    );
  }
}

class _ControlButton extends StatelessWidget {
  final String tooltip;
  final IconData icon;
  final bool selected;
  final VoidCallback onPressed;

  const _ControlButton({
    required this.tooltip,
    required this.icon,
    required this.onPressed,
    this.selected = false,
  });

  @override
  Widget build(BuildContext context) {
    return Tooltip(
      message: tooltip,
      child: IconButton(
        onPressed: onPressed,
        visualDensity: VisualDensity.compact,
        style: IconButton.styleFrom(
          backgroundColor: selected
              ? WorkspaceColors.blueSoft
              : Colors.transparent,
          foregroundColor: selected
              ? WorkspaceColors.blue
              : WorkspaceColors.inkSecondary,
          minimumSize: const Size(32, 32),
          padding: const EdgeInsets.all(7),
        ),
        icon: Icon(icon, size: 17),
      ),
    );
  }
}
