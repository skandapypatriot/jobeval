import 'package:flutter/material.dart';

/// Adds OpenType tabular-number glyphs without discarding features that are
/// already present on [fontFeatures].
extension LiquidGlassTabularTextStyle on TextStyle {
  TextStyle withTabularFigures() {
    final features = <FontFeature>[...?fontFeatures];
    if (!features.any((feature) => feature.feature == 'tnum')) {
      features.add(const FontFeature.tabularFigures());
    }
    return copyWith(fontFeatures: features);
  }
}

/// Returns a style whose numeric glyphs all occupy the same width.
///
/// Use this for counters, percentages, quantities, confidence scores, and any
/// value that is updated in place. Existing style properties are preserved.
TextStyle liquidGlassTabularTextStyle({TextStyle? base}) {
  return (base ?? const TextStyle()).withTabularFigures();
}

/// Numeric readout style with optional common overrides.
///
/// This intentionally does not impose a font size or weight; pass a `base`
/// style or override the desired properties at the call site.
TextStyle liquidGlassNumericTextStyle({
  TextStyle? base,
  double? fontSize,
  FontWeight? fontWeight,
  FontStyle? fontStyle,
  Color? color,
  double? letterSpacing,
  double? height,
}) {
  final style = (base ?? const TextStyle()).copyWith(
    fontSize: fontSize,
    fontWeight: fontWeight,
    fontStyle: fontStyle,
    color: color,
    letterSpacing: letterSpacing,
    height: height,
  );
  return style.withTabularFigures();
}

/// Currency readout style with stable-width digits.
///
/// The currency symbol itself is supplied by [AnimatedCurrencyValue]; this
/// helper only styles the text and guarantees tabular figures.
TextStyle liquidGlassCurrencyTextStyle({
  TextStyle? base,
  double? fontSize,
  FontWeight? fontWeight,
  FontStyle? fontStyle,
  Color? color,
  double? letterSpacing,
  double? height,
}) {
  final style = (base ?? const TextStyle()).copyWith(
    fontSize: fontSize,
    fontWeight: fontWeight,
    fontStyle: fontStyle,
    color: color,
    letterSpacing: letterSpacing,
    height: height,
  );
  return style.withTabularFigures();
}

/// Short alias for [liquidGlassTabularTextStyle].
TextStyle tabularFiguresTextStyle({TextStyle? base}) {
  return liquidGlassTabularTextStyle(base: base);
}

/// Short alias for [liquidGlassNumericTextStyle].
TextStyle numericTextStyle({
  TextStyle? base,
  double? fontSize,
  FontWeight? fontWeight,
  FontStyle? fontStyle,
  Color? color,
  double? letterSpacing,
  double? height,
}) {
  return liquidGlassNumericTextStyle(
    base: base,
    fontSize: fontSize,
    fontWeight: fontWeight,
    fontStyle: fontStyle,
    color: color,
    letterSpacing: letterSpacing,
    height: height,
  );
}

/// Short alias for [liquidGlassCurrencyTextStyle].
TextStyle currencyTextStyle({
  TextStyle? base,
  double? fontSize,
  FontWeight? fontWeight,
  FontStyle? fontStyle,
  Color? color,
  double? letterSpacing,
  double? height,
}) {
  return liquidGlassCurrencyTextStyle(
    base: base,
    fontSize: fontSize,
    fontWeight: fontWeight,
    fontStyle: fontStyle,
    color: color,
    letterSpacing: letterSpacing,
    height: height,
  );
}
