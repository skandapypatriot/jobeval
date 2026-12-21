import 'package:flutter/material.dart';

/// Shared visual tokens for the estimating workspace.
///
/// Keep the app chrome navy, the working surface cool and light, and reserve
/// saturated color for active controls and high-confidence status.
abstract final class WorkspaceColors {
  static const canvas = Color(0xFFF2F5F9);
  static const surface = Color(0xFFFFFFFF);
  static const surfaceSoft = Color(0xFFF8FAFC);
  static const surfaceBlue = Color(0xFFF0F6FF);
  static const sidebar = Color(0xFF142238);
  static const sidebarRaised = Color(0xFF1D3049);
  static const sidebarBorder = Color(0xFF2D4058);
  static const ink = Color(0xFF17212B);
  static const inkSecondary = Color(0xFF445365);
  static const muted = Color(0xFF718092);
  static const faint = Color(0xFF96A2AE);
  static const border = Color(0xFFDCE3EB);
  static const borderStrong = Color(0xFFC9D3DE);
  static const blue = Color(0xFF2463C5);
  static const blueDeep = Color(0xFF1D3D63);
  static const blueSoft = Color(0xFFE7F0FF);
  static const green = Color(0xFF16815F);
  static const greenSoft = Color(0xFFE8F6EF);
  static const amber = Color(0xFFAA6B13);
  static const amberSoft = Color(0xFFFFF5E5);
  static const cyan = Color(0xFF268C9B);
  static const cyanSoft = Color(0xFFE6F7F9);
  static const teal = Color(0xFF26886B);
  static const tealSoft = Color(0xFFE8F6F1);
  static const danger = Color(0xFFB63B40);
  static const dangerSoft = Color(0xFFFFEEEE);
  static const white = Colors.white;
}

abstract final class WorkspaceSpace {
  static const xxs = 4.0;
  static const xs = 8.0;
  static const sm = 12.0;
  static const md = 16.0;
  static const lg = 20.0;
  static const xl = 24.0;
  static const xxl = 32.0;
}

abstract final class WorkspaceRadius {
  static const small = 8.0;
  static const medium = 12.0;
  static const large = 16.0;
  static const pill = 999.0;
}

abstract final class WorkspaceText {
  static const eyebrow = TextStyle(
    color: WorkspaceColors.muted,
    fontSize: 10,
    fontWeight: FontWeight.w800,
    letterSpacing: 0.75,
  );
  static const title = TextStyle(
    color: WorkspaceColors.ink,
    fontSize: 18,
    fontWeight: FontWeight.w700,
    letterSpacing: -0.25,
  );
  static const body = TextStyle(
    color: WorkspaceColors.inkSecondary,
    fontSize: 12,
    height: 1.4,
  );
  static const caption = TextStyle(
    color: WorkspaceColors.muted,
    fontSize: 10,
    height: 1.35,
  );
}
