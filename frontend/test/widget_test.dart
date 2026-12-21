import 'package:flutter_test/flutter_test.dart';
import 'package:jobeval/core/models/workspace.dart';
import 'package:jobeval/core/models/quote.dart';

void main() {
  test('WorkspaceSnapshot parses a minimal workspace payload', () {
    final snapshot = WorkspaceSnapshot.fromJson({
      'schema_version': 1,
      'project': {
        'id': 'p1',
        'name': 'Bracket',
        'status': 'ready',
        'created_at': '2026-12-06T00:00:00Z',
      },
      'assets': [
        {
          'id': 'a1',
          'kind': 'drawing_pdf',
          'original_name': 'x.pdf',
          'size_bytes': 123,
          'sha256': 'abc',
        },
      ],
      'active_run': {
        'id': 'r1',
        'status': 'completed',
        'stage': 'done',
        'progress': 1.0,
      },
      'estimate': {
        'id': 'e1',
        'basis': 'drawing',
        'currency': 'INR',
        'quantity': 2,
        'total': 42300.0,
        'subtotal': 30100.0,
        'confidence': 0.87,
        'lines': [
          {
            'id': 'material',
            'group': 'Material',
            'label': 'Material',
            'quantity': 1.0,
            'unit': 'kg',
            'rate': 420.0,
            'subtotal': 1240.0,
            'checked': true,
            'editable': true,
            'formula': 'mass x price',
            'provenance': 'material.price_per_kg',
          },
        ],
        'totals': {
          'base': 30100.0,
          'overhead': 3010.0,
          'margin': 4966.0,
          'contingency': 2403.0,
          'tax': 0.0,
          'total': 42300.0,
        },
        'warnings': [],
        'config_hash': 'h',
        'history_count': 1,
      },
    });

    expect(snapshot.project.name, 'Bracket');
    expect(snapshot.assets.length, 1);
    expect(snapshot.activeRun?.status, 'completed');
    expect(snapshot.estimate?.total, 42300.0);
    expect(snapshot.estimate?.lines.first.label, 'Material');
    expect(snapshot.estimate?.totals.total, 42300.0);
  });

  test('Null-tolerant parsing does not throw on missing optional strings', () {
    final quote = QuoteDoc.fromJson({
      'id': null,
      'basis': 'drawing',
      'currency': 'INR',
      'quantity': 1,
      'total': null,
      'subtotal': null,
      'confidence': 0.5,
      'lines': [],
      'totals': {
        'base': 0.0,
        'overhead': 0.0,
        'margin': 0.0,
        'contingency': 0.0,
        'tax': 0.0,
        'total': 0.0,
      },
      'warnings': [],
      'config_hash': null,
      'history_count': 0,
    });
    expect(quote.total, isNull);
    expect(quote.basis, 'drawing');
  });
}
