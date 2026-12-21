import 'package:flutter/material.dart';

import '../../theme/liquid_glass.dart';
import 'liquid_glass_container.dart';

/// A compact, fully rounded liquid-glass surface.
///
/// This is a convenience wrapper around [LiquidGlassContainer]. Pass any
/// compact content through [child], for example a status dot plus label, a
/// filter count, or a small action.
class LiquidGlassPill extends StatelessWidget {
  const LiquidGlassPill({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
    this.margin,
    this.radius = LiquidGlassRadius.pill,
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
    this.showShadow = true,
  }) : assert(baseOpacity >= 0 && baseOpacity <= 1),
       assert(tintOpacity >= 0 && tintOpacity <= 1),
       assert(blurSigma >= 0);

  /// Compact content displayed in the pill.
  final Widget child;

  /// Space between the pill boundary and [child].
  final EdgeInsetsGeometry padding;

  /// Optional space outside the pill.
  final EdgeInsetsGeometry? margin;

  /// Corner radius. The default produces a capsule shape.
  final double radius;

  /// Color mixed into the upper glass layer.
  final Color tint;

  /// Opacity of [tint], from 0 to 1.
  final double tintOpacity;

  /// Opacity of the `#0D1117` obsidian base, from 0 to 1.
  final double baseOpacity;

  /// Standard deviation of the X/Y backdrop blur.
  final double blurSigma;

  /// Called after a normal tap while [enabled] is true.
  final VoidCallback? onTap;

  /// Called after a long press while [enabled] is true.
  final VoidCallback? onLongPress;

  /// Whether pointer and semantic interactions are accepted.
  final bool enabled;

  /// Accessible name for the pill.
  final String? semanticLabel;

  /// Optional accessible interaction hint.
  final String? semanticHint;

  /// Optional accessible value for the pill.
  final String? semanticValue;

  /// Whether descendants should be hidden from accessibility services.
  final bool excludeFromSemantics;

  /// Whether to paint the soft ambient elevation shadow.
  final bool showShadow;

  @override
  Widget build(BuildContext context) {
    return LiquidGlassContainer(
      padding: padding,
      margin: margin,
      radius: radius,
      tint: tint,
      tintOpacity: tintOpacity,
      baseOpacity: baseOpacity,
      blurSigma: blurSigma,
      onTap: onTap,
      onLongPress: onLongPress,
      enabled: enabled,
      semanticLabel: semanticLabel,
      semanticHint: semanticHint,
      semanticValue: semanticValue,
      excludeFromSemantics: excludeFromSemantics,
      showShadow: showShadow,
      child: child,
    );
  }
}
