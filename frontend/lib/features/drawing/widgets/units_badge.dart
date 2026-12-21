import 'package:flutter/material.dart';

class UnitsBadge extends StatelessWidget {
  final String units;
  final String unitsSource;
  const UnitsBadge({super.key, required this.units, required this.unitsSource});

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(Icons.straighten, size: 16, color: AppTheme.primary),
            const SizedBox(width: 6),
            Text(
              'Units: $units',
              style: const TextStyle(fontWeight: FontWeight.w600),
            ),
            const SizedBox(width: 6),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
              decoration: BoxDecoration(
                color: AppTheme.primary.withValues(alpha: 26),
                borderRadius: BorderRadius.circular(4),
              ),
              child: Text(
                unitsSource.toUpperCase(),
                style: const TextStyle(
                  fontSize: 10,
                  color: AppTheme.primary,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class AppTheme {
  static const Color primary = Color(0xFF0F62FE);
}
