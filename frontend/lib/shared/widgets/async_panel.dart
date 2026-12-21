import 'package:flutter/material.dart';
import 'package:jobeval/core/api/api_error.dart';

class AsyncPanel extends StatelessWidget {
  final bool loading;
  final ApiException? error;
  final Widget? data;
  final Widget? empty;
  final VoidCallback? onRetry;
  const AsyncPanel({
    super.key,
    this.loading = false,
    this.error,
    this.data,
    this.empty,
    this.onRetry,
  });

  @override
  Widget build(BuildContext context) {
    if (loading) {
      return const Center(child: CircularProgressIndicator());
    }
    if (error != null) {
      return Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(Icons.error_outline, color: AppTheme.error, size: 48),
            const SizedBox(height: 12),
            Text(
              error!.code,
              style: const TextStyle(fontWeight: FontWeight.w600),
            ),
            const SizedBox(height: 6),
            Text(
              error!.message,
              textAlign: TextAlign.center,
              style: const TextStyle(color: AppTheme.onSurfaceVariant),
            ),
            const SizedBox(height: 12),
            if (onRetry != null)
              FilledButton.tonal(
                onPressed: onRetry,
                child: const Text('Retry'),
              ),
          ],
        ),
      );
    }
    if (data != null) return data!;
    if (empty != null) return empty!;
    return const SizedBox.shrink();
  }
}

class AppTheme {
  static const Color error = Color(0xFFB3261E);
  static const Color onSurfaceVariant = Color(0xFF4A5568);
}
