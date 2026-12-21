import 'package:flutter/material.dart';

import '../theme/liquid_glass.dart';
import '../theme/workspace_tokens.dart';

/// Material 3 theme for JobEval's obsidian/slate design language.
///
/// The dark theme is the primary product surface. The light getter is kept
/// for source compatibility with existing applications and widgets; both
/// themes use the same restrained slate family and accessible accent colors.
class AppTheme {
  const AppTheme._();

  static const Color primary = WorkspaceColors.blue;
  static const Color surface = WorkspaceColors.canvas;
  static const Color surfaceElevated = WorkspaceColors.surface;
  static const Color onSurface = WorkspaceColors.ink;
  static const Color onSurfaceVariant = WorkspaceColors.muted;
  static const Color outline = WorkspaceColors.border;
  static const Color error = WorkspaceColors.danger;
  static const Color success = WorkspaceColors.green;
  static const Color warn = WorkspaceColors.amber;

  static ThemeData get light => _buildTheme(Brightness.light);

  static ThemeData get dark => _buildTheme(Brightness.dark);

  static ThemeData _buildTheme(Brightness brightness) {
    final isDark = brightness == Brightness.dark;
    final pageSurface = isDark
        ? LiquidGlassColors.obsidian
        : WorkspaceColors.canvas;
    final elevatedSurface = isDark
        ? LiquidGlassColors.slate
        : WorkspaceColors.surface;
    final foreground = isDark
        ? LiquidGlassColors.textPrimary
        : WorkspaceColors.ink;
    final secondaryForeground = isDark
        ? LiquidGlassColors.textSecondary
        : WorkspaceColors.muted;
    final outlineVariant = isDark
        ? LiquidGlassColors.slateLight
        : WorkspaceColors.border;
    final scheme = ColorScheme.fromSeed(
      seedColor: primary,
      brightness: brightness,
      primary: primary,
      secondary: isDark ? LiquidGlassColors.accentCyan : WorkspaceColors.cyan,
      tertiary: isDark ? LiquidGlassColors.steel : WorkspaceColors.teal,
      error: error,
      surface: pageSurface,
      onSurface: foreground,
      onSurfaceVariant: secondaryForeground,
      outline: isDark ? LiquidGlassColors.steel : WorkspaceColors.borderStrong,
      outlineVariant: outlineVariant,
    );
    final textTheme = _textThemeFor(scheme);

    return ThemeData(
      useMaterial3: true,
      brightness: brightness,
      colorScheme: scheme,
      scaffoldBackgroundColor: pageSurface,
      canvasColor: pageSurface,
      textTheme: textTheme,
      visualDensity: VisualDensity.standard,
      appBarTheme: AppBarTheme(
        elevation: 0,
        scrolledUnderElevation: 0,
        centerTitle: false,
        backgroundColor: pageSurface,
        foregroundColor: foreground,
        surfaceTintColor: Colors.transparent,
      ),
      cardTheme: CardThemeData(
        elevation: 0,
        margin: EdgeInsets.zero,
        color: elevatedSurface,
        clipBehavior: Clip.antiAlias,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(WorkspaceRadius.medium),
          side: BorderSide(
            color: isDark
                ? LiquidGlassColors.specular.withValues(
                    alpha: LiquidGlassOpacity.border,
                  )
                : WorkspaceColors.border,
          ),
        ),
      ),
      dividerTheme: DividerThemeData(
        color: outlineVariant,
        thickness: 1,
        space: 1,
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: isDark
            ? LiquidGlassColors.slate.withValues(alpha: 0.58)
            : WorkspaceColors.surfaceSoft,
        isDense: true,
        contentPadding: const EdgeInsets.symmetric(
          horizontal: 12,
          vertical: 12,
        ),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: BorderSide(color: scheme.outlineVariant),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: BorderSide(color: scheme.outlineVariant),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: primary, width: 2),
        ),
        errorBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: BorderSide(color: scheme.error),
        ),
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          elevation: 0,
          backgroundColor: primary,
          foregroundColor: Colors.white,
          minimumSize: const Size(0, 44),
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(10),
          ),
          textStyle: const TextStyle(fontWeight: FontWeight.w700),
        ),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          minimumSize: const Size(0, 44),
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(10),
          ),
          textStyle: const TextStyle(fontWeight: FontWeight.w700),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: primary,
          minimumSize: const Size(0, 44),
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
          side: BorderSide(color: scheme.outlineVariant),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(10),
          ),
          textStyle: const TextStyle(fontWeight: FontWeight.w700),
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(
          foregroundColor: primary,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
          textStyle: const TextStyle(fontWeight: FontWeight.w700),
        ),
      ),
      iconButtonTheme: IconButtonThemeData(
        style: IconButton.styleFrom(
          foregroundColor: onSurfaceVariant,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(10),
          ),
        ),
      ),
      chipTheme: ChipThemeData(
        backgroundColor: isDark
            ? LiquidGlassColors.slate.withValues(alpha: 0.5)
            : WorkspaceColors.surfaceSoft,
        selectedColor: primary.withValues(alpha: 0.12),
        side: BorderSide(color: scheme.outlineVariant),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
        labelStyle: textTheme.labelMedium,
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
      ),
      navigationRailTheme: NavigationRailThemeData(
        elevation: 0,
        backgroundColor: pageSurface,
        indicatorColor: primary.withValues(alpha: 0.12),
        selectedIconTheme: const IconThemeData(color: primary),
        unselectedIconTheme: const IconThemeData(color: onSurfaceVariant),
        selectedLabelTextStyle: textTheme.labelMedium?.copyWith(
          color: primary,
          fontWeight: FontWeight.w700,
        ),
        unselectedLabelTextStyle: textTheme.labelMedium?.copyWith(
          color: onSurfaceVariant,
        ),
      ),
      navigationBarTheme: NavigationBarThemeData(
        elevation: 0,
        backgroundColor: pageSurface,
        indicatorColor: primary.withValues(alpha: 0.12),
        height: 66,
      ),
      dialogTheme: DialogThemeData(
        backgroundColor: elevatedSurface,
        surfaceTintColor: Colors.transparent,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(WorkspaceRadius.medium),
          side: BorderSide(color: scheme.outlineVariant),
        ),
      ),
      snackBarTheme: SnackBarThemeData(
        behavior: SnackBarBehavior.floating,
        backgroundColor: isDark
            ? LiquidGlassColors.slateLight
            : WorkspaceColors.sidebar,
        contentTextStyle: textTheme.bodyMedium?.copyWith(color: onSurface),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
      ),
      tooltipTheme: TooltipThemeData(
        decoration: BoxDecoration(
          color: isDark
              ? LiquidGlassColors.slateLight
              : WorkspaceColors.sidebar,
          borderRadius: BorderRadius.circular(8),
          border: Border.all(color: scheme.outlineVariant),
        ),
        textStyle: textTheme.bodySmall?.copyWith(color: onSurface),
      ),
      progressIndicatorTheme: ProgressIndicatorThemeData(
        color: primary,
        linearTrackColor: outlineVariant,
        circularTrackColor: outlineVariant,
      ),
      dataTableTheme: DataTableThemeData(
        headingTextStyle: textTheme.labelLarge?.copyWith(
          color: onSurfaceVariant,
          fontWeight: FontWeight.w800,
        ),
        dataTextStyle: textTheme.bodySmall,
        dividerThickness: 0.6,
      ),
    );
  }

  static TextTheme _textThemeFor(ColorScheme scheme) {
    final base = Typography.material2021(platform: TargetPlatform.android)
        .white;
    return base.apply(
      bodyColor: scheme.onSurface,
      displayColor: scheme.onSurface,
    );
  }
}
