import 'dart:ui' show ImageFilter;

import 'package:flutter/material.dart';

import '../../theme/liquid_glass.dart';

/// A layered, obsidian/slate glass surface with a blurred backdrop.
///
/// The surface is intentionally darker than a conventional Material card. It
/// works well over technical drawings and 3D previews because the blurred
/// backdrop remains legible while controls retain enough contrast.
///
/// Parameters are intentionally composable: [tint] can recolor the second
/// glass layer, [blurSigma] can be tuned for dense content, and [expanded] can
/// drive a smooth size transition from a collapsed representation.
class LiquidGlassContainer extends StatefulWidget {
  const LiquidGlassContainer({
    super.key,
    this.child,
    this.padding = const EdgeInsets.all(16),
    this.margin,
    this.radius = LiquidGlassRadius.medium,
    this.tint = LiquidGlassColors.slate,
    this.tintOpacity = LiquidGlassOpacity.surfaceSubtle,
    this.baseOpacity = LiquidGlassOpacity.surface,
    this.blurSigma = LiquidGlassBlur.sigma,
    this.onTap,
    this.onLongPress,
    this.enabled = true,
    this.semanticLabel,
    this.semanticHint,
    this.semanticValue,
    this.excludeFromSemantics = false,
    this.expanded = true,
    this.collapsedChild,
    this.expansionDuration = LiquidGlassMotion.expansionDuration,
    this.expansionCurve = LiquidGlassMotion.expansion,
    this.pressDuration = LiquidGlassMotion.pressDuration,
    this.pressCurve = LiquidGlassMotion.press,
    this.showShadow = true,
  }) : assert(baseOpacity >= 0 && baseOpacity <= 1),
       assert(tintOpacity >= 0 && tintOpacity <= 1),
       assert(blurSigma >= 0);

  /// Main content displayed while this surface is expanded.
  final Widget? child;

  /// Space between the glass boundary and [child].
  final EdgeInsetsGeometry padding;

  /// Optional space outside the glass surface.
  final EdgeInsetsGeometry? margin;

  /// Corner radius in logical pixels.
  final double radius;

  /// Color mixed into the upper glass layer. Set to [Colors.transparent] to
  /// remove the tint while retaining the obsidian base.
  final Color tint;

  /// Opacity of [tint], from 0 to 1.
  final double tintOpacity;

  /// Opacity of the `#0D1117` obsidian base, from 0 to 1.
  ///
  /// The default (`0.62`) sits in the intended glass-surface range while
  /// allowing the blurred backdrop to remain visible.
  final double baseOpacity;

  /// Standard deviation of the X/Y backdrop blur.
  final double blurSigma;

  /// Called after a normal tap while [enabled] is true.
  final VoidCallback? onTap;

  /// Called after a long press while [enabled] is true.
  final VoidCallback? onLongPress;

  /// Whether pointer and semantic interactions are accepted.
  final bool enabled;

  /// Accessible name for the glass surface.
  final String? semanticLabel;

  /// Optional accessible interaction hint.
  final String? semanticHint;

  /// Optional accessible value for the glass surface.
  final String? semanticValue;

  /// Whether descendants should be hidden from accessibility services.
  final bool excludeFromSemantics;

  /// Whether [child] is shown. When false, [collapsedChild] is shown instead.
  ///
  /// The surface resizes smoothly using [expansionDuration] and
  /// [expansionCurve]. Supply [collapsedChild] to keep a useful summary
  /// visible while collapsed; otherwise the content collapses completely.
  final bool expanded;

  /// Content shown while [expanded] is false.
  final Widget? collapsedChild;

  /// Duration of the expansion size transition.
  final Duration expansionDuration;

  /// Curve of the expansion size transition.
  final Curve expansionCurve;

  /// Duration of the tactile press scale transition.
  final Duration pressDuration;

  /// Curve of the tactile press scale transition.
  final Curve pressCurve;

  /// Whether to paint the soft ambient elevation shadow.
  final bool showShadow;

  @override
  State<LiquidGlassContainer> createState() => _LiquidGlassContainerState();
}

class _LiquidGlassContainerState extends State<LiquidGlassContainer> {
  bool _pressed = false;

  void _setPressed(bool pressed) {
    if (!widget.enabled || _pressed == pressed) return;
    setState(() => _pressed = pressed);
  }

  @override
  Widget build(BuildContext context) {
    final radius = BorderRadius.circular(widget.radius);
    final hasAction = widget.onTap != null || widget.onLongPress != null;
    final visibleChild = widget.expanded ? widget.child : widget.collapsedChild;

    final glass = ClipRRect(
      borderRadius: radius,
      child: BackdropFilter(
        filter: ImageFilter.blur(
          sigmaX: widget.blurSigma,
          sigmaY: widget.blurSigma,
        ),
        child: Stack(
          fit: StackFit.passthrough,
          children: [
            Positioned.fill(
              child: ColoredBox(
                color: LiquidGlassColors.obsidian.withValues(
                  alpha: widget.baseOpacity,
                ),
              ),
            ),
            if (widget.tintOpacity > 0)
              Positioned.fill(
                child: ColoredBox(
                  color: widget.tint.withValues(alpha: widget.tintOpacity),
                ),
              ),
            Positioned.fill(
              child: DecoratedBox(
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                    colors: [
                      LiquidGlassColors.specular.withValues(alpha: 0.055),
                      LiquidGlassColors.specular.withValues(alpha: 0.012),
                      Colors.transparent,
                    ],
                    stops: const [0, 0.42, 1],
                  ),
                ),
              ),
            ),
            Padding(
              padding: widget.padding,
              child: visibleChild ?? const SizedBox.shrink(),
            ),
            Positioned.fill(
              child: IgnorePointer(
                child: CustomPaint(
                  painter: _GradientBorderPainter(
                    radius: widget.radius,
                    color: LiquidGlassColors.specular.withValues(
                      alpha: LiquidGlassOpacity.border,
                    ),
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );

    final surface = DecoratedBox(
      decoration: BoxDecoration(
        borderRadius: radius,
        boxShadow: widget.showShadow
            ? LiquidGlassElevation.card
            : const <BoxShadow>[],
      ),
      child: glass,
    );

    return Padding(
      padding: widget.margin ?? EdgeInsets.zero,
      child: Semantics(
        container: true,
        button: hasAction,
        enabled: widget.enabled,
        label: widget.semanticLabel,
        hint: widget.semanticHint,
        value: widget.semanticValue,
        excludeSemantics: widget.excludeFromSemantics,
        onTap: widget.enabled && widget.onTap != null ? widget.onTap : null,
        onLongPress: widget.enabled && widget.onLongPress != null
            ? widget.onLongPress
            : null,
        child: MouseRegion(
          cursor: widget.enabled && hasAction
              ? SystemMouseCursors.click
              : MouseCursor.defer,
          child: GestureDetector(
            behavior: HitTestBehavior.opaque,
            excludeFromSemantics: true,
            onTap: widget.enabled ? widget.onTap : null,
            onTapDown: widget.enabled && hasAction
                ? (_) => _setPressed(true)
                : null,
            onTapUp: widget.enabled && hasAction
                ? (_) => _setPressed(false)
                : null,
            onTapCancel: widget.enabled && hasAction
                ? () => _setPressed(false)
                : null,
            onLongPress: widget.enabled && widget.onLongPress != null
                ? () {
                    _setPressed(false);
                    widget.onLongPress!.call();
                  }
                : null,
            child: AnimatedScale(
              scale: _pressed ? LiquidGlassMotion.pressScale : 1,
              duration: widget.pressDuration,
              curve: widget.pressCurve,
              child: AnimatedSize(
                duration: widget.expansionDuration,
                curve: widget.expansionCurve,
                alignment: Alignment.topCenter,
                child: surface,
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _GradientBorderPainter extends CustomPainter {
  const _GradientBorderPainter({required this.radius, required this.color});

  final double radius;
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final rect = Offset.zero & size;
    final effectiveRadius = radius.clamp(0, size.shortestSide / 2).toDouble();
    final roundedRect = RRect.fromRectAndRadius(
      rect.deflate(0.5),
      Radius.circular(effectiveRadius),
    );
    final paint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1
      ..shader = LinearGradient(
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
        colors: [
          color.withValues(alpha: LiquidGlassOpacity.specular),
          color.withValues(alpha: LiquidGlassOpacity.border),
          color.withValues(alpha: 0.025),
        ],
        stops: const [0, 0.44, 1],
      ).createShader(rect);

    canvas.drawRRect(roundedRect, paint);
  }

  @override
  bool shouldRepaint(covariant _GradientBorderPainter oldDelegate) {
    return oldDelegate.radius != radius || oldDelegate.color != color;
  }
}
