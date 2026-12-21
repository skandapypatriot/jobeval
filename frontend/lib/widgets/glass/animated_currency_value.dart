import 'package:flutter/material.dart';

import '../../theme/liquid_glass.dart';
import 'glass_text_styles.dart';

/// Animates a numeric currency value and renders it with tabular figures.
///
/// This widget is suitable for INR totals and quote values. It uses
/// [TweenAnimationBuilder] so the displayed number rolls smoothly whenever
/// [value] changes.
class AnimatedCurrencyValue extends StatelessWidget {
  const AnimatedCurrencyValue({
    super.key,
    required this.value,
    this.currencySymbol = '₹',
    this.decimals = 2,
    this.style,
    this.textAlign,
    this.duration = LiquidGlassMotion.currencyDuration,
    this.curve = LiquidGlassMotion.currency,
    this.semanticLabel,
    this.suffix = '',
    this.prefix = '',
  }) : assert(decimals >= 0);

  /// Current numeric value.
  final double value;

  /// Currency symbol shown before the number (for example `₹`).
  final String currencySymbol;

  /// Number of fractional digits to display.
  final int decimals;

  /// Optional base text style. Tabular figures are always applied.
  final TextStyle? style;

  /// Optional text alignment.
  final TextAlign? textAlign;

  /// Duration of the number roll-up.
  final Duration duration;

  /// Curve of the number roll-up.
  final Curve curve;

  /// Optional accessible label. The animated value is announced separately.
  final String? semanticLabel;

  /// Optional suffix placed after the formatted number.
  final String suffix;

  /// Optional prefix placed before the formatted number.
  final String prefix;

  @override
  Widget build(BuildContext context) {
    return TweenAnimationBuilder<double>(
      tween: Tween<double>(begin: 0, end: value),
      duration: duration,
      curve: curve,
      builder: (context, animatedValue, child) {
        final text = _format(animatedValue);
        final textWidget = Text(
          '$prefix$currencySymbol$text$suffix',
          textAlign: textAlign,
          style: liquidGlassCurrencyTextStyle(base: style),
        );

        if (semanticLabel == null) return textWidget;
        return Semantics(
          label: semanticLabel,
          value: text,
          child: ExcludeSemantics(child: textWidget),
        );
      },
    );
  }

  String _format(double amount) {
    final fixed = amount.toStringAsFixed(decimals);
    if (decimals == 0) return _groupInteger(fixed);

    final parts = fixed.split('.');
    return '${_groupInteger(parts.first)}.${parts.last}';
  }

  String _groupInteger(String raw) {
    final negative = raw.startsWith('-');
    final digits = negative ? raw.substring(1) : raw;
    final buffer = StringBuffer();
    final firstGroup = digits.length % 3 == 0 ? 3 : digits.length % 3;

    if (firstGroup > 0) buffer.write(digits.substring(0, firstGroup));
    for (var index = firstGroup; index < digits.length; index += 3) {
      if (buffer.isNotEmpty) buffer.write(',');
      buffer.write(digits.substring(index, index + 3));
    }

    return negative ? '-$buffer' : buffer.toString();
  }
}

/// INR-specialized shorthand for [AnimatedCurrencyValue].
class AnimatedInrValue extends StatelessWidget {
  const AnimatedInrValue({
    super.key,
    required this.value,
    this.decimals = 2,
    this.style,
    this.textAlign,
    this.duration = LiquidGlassMotion.currencyDuration,
    this.curve = LiquidGlassMotion.currency,
    this.semanticLabel,
    this.suffix = '',
    this.prefix = '',
  }) : assert(decimals >= 0);

  /// Current INR value.
  final double value;

  /// Number of fractional digits to display.
  final int decimals;

  /// Optional base text style. Tabular figures are always applied.
  final TextStyle? style;

  /// Optional text alignment.
  final TextAlign? textAlign;

  /// Duration of the number roll-up.
  final Duration duration;

  /// Curve of the number roll-up.
  final Curve curve;

  /// Optional accessible label. The animated value is announced separately.
  final String? semanticLabel;

  /// Optional suffix placed after the formatted number.
  final String suffix;

  /// Optional prefix placed before the formatted number.
  final String prefix;

  @override
  Widget build(BuildContext context) {
    return AnimatedCurrencyValue(
      value: value,
      currencySymbol: '₹',
      decimals: decimals,
      style: style,
      textAlign: textAlign,
      duration: duration,
      curve: curve,
      semanticLabel: semanticLabel,
      suffix: suffix,
      prefix: prefix,
    );
  }
}
