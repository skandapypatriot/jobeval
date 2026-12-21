import 'package:flutter/material.dart';
import 'package:jobeval/core/models/drawing.dart';

class AnnotationList extends StatelessWidget {
  final DrawingDoc drawing;
  const AnnotationList({super.key, required this.drawing});

  @override
  Widget build(BuildContext context) {
    final dims = drawing.pages.expand((p) => p.dimensions).toList();
    return Card(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Padding(
            padding: EdgeInsets.all(10),
            child: Text(
              'Dimensions',
              style: TextStyle(fontWeight: FontWeight.w700),
            ),
          ),
          Expanded(
            child: ListView.builder(
              itemCount: dims.length,
              itemBuilder: (_, i) => ListTile(
                title: Text(
                  dims[i].rawText,
                  style: const TextStyle(fontSize: 12),
                ),
                subtitle: Text(
                  '${dims[i].kind} ${dims[i].unit} · ${dims[i].sources.join(',')}',
                  style: const TextStyle(
                    fontSize: 10,
                    color: Color(0xFF4A5568),
                  ),
                ),
                trailing: Text(
                  dims[i].value?.toStringAsFixed(2) ?? '—',
                  style: const TextStyle(fontWeight: FontWeight.w600),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
