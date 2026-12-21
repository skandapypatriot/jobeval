import 'package:flutter/material.dart';

/// Obsidian/slate palette used by the liquid-glass design system.
///
/// Keep the base surface dark enough for blurred material to remain legible,
/// while the brighter accents are reserved for interactive or selected states.
abstract final class LiquidGlassColors {
  static const Color obsidian = Color(0xFF0D1117);
  static const Color slate = Color(0xFF1F2937);
  static const Color slateLight = Color(0xFF334155);
  static const Color steel = Color(0xFF64748B);
  static const Color mist = Color(0xFFCBD5E1);

  static const Color textPrimary = Color(0xFFE6EDF3);
  static const Color textSecondary = Color(0xFF8B949E);
  static const Color textMuted = Color(0xFF6E7681);

  static const Color accentBlue = Color(0xFF58A6FF);
  static const Color accentCyan = Color(0xFF56D4DD);
  static const Color success = Color(0xFF3FB950);
  static const Color warning = Color(0xFFD29922);
  static const Color danger = Color(0xFFF85149);

  static const Color specular = Color(0xFFFFFFFF);
}

/// Opacity values are deliberately kept in one place so glass layers remain
/// consistent. Surface values stay in the 0.55-0.72 range.
abstract final class LiquidGlassOpacity {
  static const double base = 0.58;
  static const double surface = 0.62;
  static const double surfaceStrong = 0.72;
  static const double surfaceSubtle = 0.18;
  static const double specular = 0.38;
  static const double border = 0.12;
}

abstract final class LiquidGlassRadius {
  static const double small = 12;
  static const double medium = 20;
  static const double large = 28;
  static const double pill = 999;
}

abstract final class LiquidGlassBlur {
  /// Default blur for cards, panels, and controls.
  static const double sigma = 18;
}

abstract final class LiquidGlassMotion {
  static const Curve entrance = Curves.easeOutCubic;
  static const Curve expansion = Curves.easeOutCubic;
  static const Curve press = Curves.easeOutCubic;
  static const Curve currency = Curves.easeOutCubic;

  static const Duration entranceDuration = Duration(milliseconds: 420);
  static const Duration expansionDuration = Duration(milliseconds: 360);
  static const Duration pressDuration = Duration(milliseconds: 110);
  static const Duration currencyDuration = Duration(milliseconds: 650);
  static const Duration staggerInterval = Duration(milliseconds: 70);

  /// A deliberately small scale change gives tactile feedback without making
  /// a precision-oriented workspace feel loose.
  static const double pressScale = 0.985;
}

abstract final class LiquidGlassElevation {
  static const List<BoxShadow> card = <BoxShadow>[
    BoxShadow(
      color: Color(0x52000000),
      blurRadius: 30,
      spreadRadius: -8,
      offset: Offset(0, 12),
    ),
    BoxShadow(
      color: Color(0x24000000),
      blurRadius: 8,
      spreadRadius: -2,
      offset: Offset(0, 2),
    ),
  ];

  static const List<BoxShadow> control = <BoxShadow>[
    BoxShadow(
      color: Color(0x3D000000),
      blurRadius: 16,
      spreadRadius: -5,
      offset: Offset(0, 7),
    ),
  ];
}

/// Convenience aliases for consumers that prefer a single token namespace.
abstract final class LiquidGlassTokens {
  static const Color base = LiquidGlassColors.obsidian;
  static const double blurSigma = LiquidGlassBlur.sigma;
  static const double surfaceOpacity = LiquidGlassOpacity.surface;
  static const double baseOpacity = LiquidGlassOpacity.base;
  static const double pressScale = LiquidGlassMotion.pressScale;
  static const Curve curve = LiquidGlassMotion.entrance;
  static const List<BoxShadow> shadows = LiquidGlassElevation.card;
}
