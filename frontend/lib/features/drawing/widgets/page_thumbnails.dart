import 'package:flutter/material.dart';
import 'package:jobeval/core/models/drawing.dart';

class PageThumbnails extends StatelessWidget {
  final DrawingDoc drawing;
  const PageThumbnails({super.key, required this.drawing});

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: 90,
      child: ListView.builder(
        scrollDirection: Axis.horizontal,
        itemCount: drawing.pages.length,
        itemBuilder: (_, i) => Container(
          width: 80,
          margin: const EdgeInsets.all(4),
          decoration: BoxDecoration(
            border: Border.all(color: const Color(0xFFD7DEE6)),
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.insert_drive_file, size: 24),
              Text(
                'p${drawing.pages[i].pageNo}',
                style: const TextStyle(fontSize: 10),
              ),
              Text(
                '${(drawing.pages[i].confidence * 100).toInt}%',
                style: const TextStyle(fontSize: 9, color: Color(0xFF4A5568)),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
