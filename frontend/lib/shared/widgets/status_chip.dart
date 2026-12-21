import 'package:flutter/material.dart';

class StatusChip extends StatelessWidget {
  final String status;
  const StatusChip({super.key, required this.status});

  Color _color(String s) {
    switch (s) {
      case 'completed':
        return const Color(0xFF0E7C57);
      case 'partial':
        return const Color(0xFFB8860B);
      case 'failed':
        return const Color(0xFFB3261E);
      case 'cancelled':
        return const Color(0xFF6B7280);
      default:
        return const Color(0xFF0F62FE);
    }
  }

  @override
  Widget build(BuildContext context) {
    final color = _color(status);
    return Chip(
      label: Text(
        status.toUpperCase(),
        style: const TextStyle(
          fontSize: 11,
          fontWeight: FontWeight.bold,
          color: Colors.white,
        ),
      ),
      avatar: CircleAvatar(radius: 6, backgroundColor: color),
      backgroundColor: color.withValues(alpha: 38),
      side: BorderSide(color: color.withValues(alpha: 128)),
      visualDensity: VisualDensity.compact,
    );
  }
}
