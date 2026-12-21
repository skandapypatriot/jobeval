import 'package:flutter/material.dart';
import 'package:jobeval/core/models/drawing.dart';

class TitleBlockCard extends StatelessWidget {
  final TitleBlock titleBlock;
  const TitleBlockCard({super.key, required this.titleBlock});

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(10),
        child: Row(
          children: [
            _cell('Part', titleBlock.partNumber ?? '—'),
            _cell('Rev', titleBlock.revision ?? '—'),
            _cell('Material', titleBlock.material ?? '—'),
            _cell('Scale', titleBlock.scale ?? '—'),
          ],
        ),
      ),
    );
  }

  Widget _cell(String label, String value) => Expanded(
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          label,
          style: const TextStyle(fontSize: 10, color: Color(0xFF4A5568)),
        ),
        Text(
          value,
          style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
        ),
      ],
    ),
  );
}
