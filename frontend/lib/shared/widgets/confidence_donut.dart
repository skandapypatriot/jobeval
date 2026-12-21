import 'package:flutter/material.dart';

class ConfidenceDonut extends StatelessWidget {
  final int score;
  const ConfidenceDonut({super.key, required this.score});

  Color _color(int s) {
    if (s >= 80) return const Color(0xFF0E7C57);
    if (s >= 60) return const Color(0xFFB8860B);
    return const Color(0xFFB3261E);
  }

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: 64,
      height: 64,
      child: Stack(
        children: [
          SizedBox.expand(
            child: CircularProgressIndicator(
              value: score / 100,
              strokeWidth: 8,
              backgroundColor: const Color(0xFFE5E7EB),
              color: _color(score),
            ),
          ),
          Center(
            child: Text(
              '$score',
              style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 18),
            ),
          ),
        ],
      ),
    );
  }
}
