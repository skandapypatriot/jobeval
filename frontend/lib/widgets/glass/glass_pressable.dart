import 'package:flutter/material.dart';

import '../../theme/liquid_glass.dart';

/// Adds tactile, accessibility-aware press feedback to any child widget.
///
/// The visual scale intentionally settles at 0.985 rather than a larger value:
/// it should feel responsive without shifting dense engineering tables or
/// controls by a perceptible amount.
class GlassPressable extends StatefulWidget {
  const GlassPressable({
    super.key,
    required this.child,
    this.onTap,
    this.onLongPress,
    this.enabled = true,
    this.semanticLabel,
    this.semanticHint,
    this.semanticValue,
    this.pressScale = LiquidGlassMotion.pressScale,
    this.duration = LiquidGlassMotion.pressDuration,
    this.curve = LiquidGlassMotion.press,
    this.behavior = HitTestBehavior.opaque,
  });

  /// Content to render. It is normally a control, icon, or compact label.
  final Widget child;

  /// Called when the widget is tapped while [enabled].
  final VoidCallback? onTap;

  /// Called when the widget is long-pressed while [enabled].
  final VoidCallback? onLongPress;

  /// Whether pointer and semantic interactions are accepted.
  final bool enabled;

  /// Accessible name. When omitted, the child's own semantics are retained.
  final String? semanticLabel;

  /// Optional accessible action hint.
  final String? semanticHint;

  /// Optional accessible value, useful for a compact toggle or status pill.
  final String? semanticValue;

  /// Scale used while pressed. Defaults to `0.985`.
  final double pressScale;

  /// Duration of the press scale transition.
  final Duration duration;

  /// Curve used for the press scale transition.
  final Curve curve;

  /// How the gesture detector participates in hit testing.
  final HitTestBehavior behavior;

  @override
  State<GlassPressable> createState() => _GlassPressableState();
}

class _GlassPressableState extends State<GlassPressable> {
  bool _pressed = false;

  void _setPressed(bool pressed) {
    if (!widget.enabled || _pressed == pressed) return;
    setState(() => _pressed = pressed);
  }

  @override
  Widget build(BuildContext context) {
    final hasAction = widget.onTap != null || widget.onLongPress != null;
    final semantic = Semantics(
      container: true,
      button: hasAction,
      enabled: widget.enabled,
      label: widget.semanticLabel,
      hint: widget.semanticHint,
      value: widget.semanticValue,
      onTap: widget.enabled && widget.onTap != null ? widget.onTap : null,
      onLongPress: widget.enabled && widget.onLongPress != null
          ? widget.onLongPress
          : null,
      child: MouseRegion(
        cursor: widget.enabled && hasAction
            ? SystemMouseCursors.click
            : MouseCursor.defer,
        child: GestureDetector(
          behavior: widget.behavior,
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
            scale: _pressed ? widget.pressScale : 1,
            duration: widget.duration,
            curve: widget.curve,
            child: widget.child,
          ),
        ),
      ),
    );

    return semantic;
  }
}
