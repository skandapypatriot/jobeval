import 'package:flutter/material.dart';
import 'package:jobeval/core/models/cad.dart';

class ComparePane extends StatelessWidget {
  final ComparisonDoc? comparison;
  const ComparePane({super.key, this.comparison});

  @override
  Widget build(BuildContext context) {
    if (comparison == null) {
      return const Center(child: Text('No CAD↔drawing comparison available'));
    }
    final c = comparison!;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'CAD ↔ Drawing Comparison',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                _stat('Matched', c.matched.toString(), Colors.green),
                _stat('Mismatched', c.mismatched.toString(), Colors.red),
                _stat('Drawing only', c.drawingOnly.toString(), Colors.orange),
                _stat('Model only', c.modelOnly.toString(), Colors.blue),
              ],
            ),
            const SizedBox(height: 16),
            Expanded(
              child: c.discrepancies.isEmpty
                  ? const Center(child: Text('No discrepancies found'))
                  : ListView.builder(
                      itemCount: c.discrepancies.length,
                      itemBuilder: (_, i) => ListTile(
                        title: Text(
                          '${c.discrepancies[i].kind}  ·  ${c.discrepancies[i].status}',
                          style: const TextStyle(fontSize: 12),
                        ),
                        subtitle: Text(
                          c.discrepancies[i].message,
                          style: const TextStyle(
                            fontSize: 11,
                            color: Color(0xFF4A5568),
                          ),
                        ),
                        trailing: Text(
                          c.discrepancies[i].delta != null
                              ? 'Δ${c.discrepancies[i].delta!.toStringAsFixed(2)}'
                              : '—',
                          style: const TextStyle(fontWeight: FontWeight.w600),
                        ),
                      ),
                    ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _stat(String label, String value, Color color) => Expanded(
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          label,
          style: const TextStyle(fontSize: 11, color: Color(0xFF4A5568)),
        ),
        Text(
          value,
          style: TextStyle(
            fontSize: 14,
            fontWeight: FontWeight.w600,
            color: color,
          ),
        ),
      ],
    ),
  );
}
