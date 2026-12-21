import 'dart:async';

import 'package:flutter/material.dart';

import '../../theme/liquid_glass.dart';

/// A staggered card entrance built from [AnimatedSlide] and [AnimatedOpacity].
///
/// Use [index] to place a card in a sequence. Each card waits
/// `index * staggerInterval` before entering, creating a short cascade
/// without requiring the parent to manage several timers.
class GlassEntrance extends StatefulWidget {
  const GlassEntrance({
    super.key,
    required this.child,
    this.index = 0,
    this.staggerInterval = LiquidGlassMotion.staggerInterval,
    this.duration = LiquidGlassMotion.entranceDuration,
    this.curve = LiquidGlassMotion.entrance,
    this.offset = const Offset(0, 0.08),
    this.enabled = true,
  }) : assert(index >= 0);

  /// Card content to animate into view.
  final Widget child;

  /// Zero-based position in a staggered group.
  final int index;

  /// Delay added for every preceding card in the group.
  final Duration staggerInterval;

  /// Duration of each slide/fade transition.
  final Duration duration;

  /// Curve of the slide/fade transition.
  final Curve curve;

  /// Initial offset relative to the child's final position.
  final Offset offset;

  /// Set to false to render the child immediately without entrance motion.
  final bool enabled;

  @override
  State<GlassEntrance> createState() => _GlassEntranceState();
}

class _GlassEntranceState extends State<GlassEntrance> {
  Timer? _entranceTimer;
  bool _visible = false;

  @override
  void initState() {
    super.initState();
    _scheduleEntrance();
  }

  @override
  void didUpdateWidget(covariant GlassEntrance oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.index != widget.index ||
        oldWidget.staggerInterval != widget.staggerInterval ||
        oldWidget.enabled != widget.enabled) {
      _visible = false;
      _scheduleEntrance();
    }
  }

  @override
  void dispose() {
    _entranceTimer?.cancel();
    super.dispose();
  }

  void _scheduleEntrance() {
    _entranceTimer?.cancel();
    if (!widget.enabled) {
      _visible = true;
      return;
    }

    final delay = widget.staggerInterval * widget.index;
    if (delay == Duration.zero) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) setState(() => _visible = true);
      });
      return;
    }

    _entranceTimer = Timer(delay, () {
      if (mounted) setState(() => _visible = true);
    });
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedSlide(
      offset: _visible ? Offset.zero : widget.offset,
      duration: widget.duration,
      curve: widget.curve,
      child: AnimatedOpacity(
        opacity: _visible ? 1 : 0,
        duration: widget.duration,
        curve: widget.curve,
        child: widget.child,
      ),
    );
  }
}
