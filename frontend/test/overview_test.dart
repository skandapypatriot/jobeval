import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:jobeval/core/api/api_client.dart';
import 'package:jobeval/core/providers.dart';
import 'package:jobeval/features/projects/project_overview_screen.dart';

import 'support/mock_api.dart';

const _project = {
  'id': 'p1',
  'name': 'Test bracket',
  'status': 'ready',
  'created_at': '2026-01-01T10:00:00Z',
};

const _config = {
  'rates': {
    'machine': 600,
    'labor': 400,
    'setup': 500,
    'tool_change': 150,
    'programming': 300,
    'inspection': 200,
    'finishing': 250,
    'deburr': 100,
  },
  'allowances': {'x': 2.0, 'y': 2.0, 'z': 2.0},
  'material': {
    'name': 'Aluminum 6061',
    'density_kg_m3': 2700,
    'price_per_kg': 420,
    'price_basis': 'kg',
  },
  'llm': {
    'provider': 'nvidia_nim',
    'model': 'nvidia/nemotron',
    'base_url': 'https://integrate.api.nvidia.com/v1',
  },
  'tax_percent': 18,
  'overhead_percent': 10,
  'margin_percent': 5,
  'contingency_percent': 2,
  'currency': 'INR',
  'privacy_mode': 'approved_cloud',
  'llm_provider': 'nvidia_nim',
  'app_version': '2.4.1',
};

const _estimate = {
  'currency': 'INR',
  'total': 1000,
  'lines': [
    {
      'id': 'machine',
      'label': 'Machine time',
      'quantity': 2,
      'unit': 'hour',
      'rate': 300,
      'basis': 'per_hour',
      'formula': '2 × 300',
      'subtotal': 600,
      'source': 'calculated',
    },
    {
      'id': 'material',
      'label': 'Material',
      'quantity': 1,
      'unit': 'kg',
      'rate': 400,
      'basis': 'kg',
      'formula': '1 × 400',
      'subtotal': 400,
      'source': 'calculated',
    },
  ],
};

MockApiAdapter _overviewAdapter() {
  return MockApiAdapter((options) {
    if (options.method == 'GET' && options.path == '/projects/p1') {
      return const MockResponse(200, _project);
    }
    if (options.method == 'GET' && options.path == '/projects/p1/files') {
      return const MockResponse(200, {'items': <Object>[]});
    }
    if (options.method == 'GET' && options.path == '/projects/p1/analysis') {
      return const MockResponse(200, {
        'geometry': {
          'bbox': {
            'min': {'x': 0, 'y': 0, 'z': 0},
            'max': {'x': 100, 'y': 50, 'z': 25},
          },
        },
        'features': <Object>[],
      });
    }
    if (options.method == 'GET' && options.path == '/projects/p1/estimate') {
      return const MockResponse(200, _estimate);
    }
    if (options.method == 'GET' && options.path == '/config') {
      return const MockResponse(200, _config);
    }
    if (options.method == 'PUT' && options.path == '/config') {
      return const MockResponse(200, _config);
    }
    return const MockResponse(404, {'detail': 'not found'});
  });
}

Widget _overviewApp(ApiClient api) {
  return ProviderScope(
    overrides: [
      apiClientProvider.overrideWithValue(api),
      webSocketAutoConnectProvider.overrideWithValue(false),
    ],
    child: const MaterialApp(
      home: ProjectOverviewScreen(projectId: 'p1'),
    ),
  );
}

void main() {
  testWidgets('overview pricing checkboxes recalculate the grand total',
      (tester) async {
    final adapter = _overviewAdapter();
    final api = ApiClient(dio: mockDio(adapter));

    await tester.pumpWidget(_overviewApp(api));
    await tester.pumpAndSettle();

    // Both line items are included initially: 600 + 400 = 1,000.
    expect(find.textContaining('1,000'), findsWidgets);
    final checkboxes = find.byType(Checkbox);
    expect(checkboxes, findsNWidgets(2));

    // Excluding the material line leaves only the machine time.
    await tester.ensureVisible(checkboxes.at(1));
    await tester.pumpAndSettle();
    await tester.tap(checkboxes.at(1));
    await tester.pump();

    expect(find.textContaining('1,000'), findsNothing);
    expect(find.textContaining('600'), findsWidgets);
  });

  testWidgets('editing a rate in the config sidebar PUTs a merged section',
      (tester) async {
    final adapter = _overviewAdapter();
    final api = ApiClient(dio: mockDio(adapter));

    await tester.pumpWidget(_overviewApp(api));
    await tester.pumpAndSettle();

    final machineRate = find.byWidgetPredicate(
      (widget) =>
          widget is TextField && widget.decoration?.labelText == 'Machine rate',
    );
    expect(machineRate, findsOneWidget);

    await tester.enterText(machineRate, '150');
    await tester.pumpAndSettle();

    final putIndex = adapter.requests.indexWhere(
      (request) => request.method == 'PUT' && request.path == '/config',
    );
    expect(putIndex, isNonNegative);

    final payload = adapter.requests[putIndex].data as Map<String, dynamic>;
    final rates = payload['rates'] as Map<String, dynamic>;
    expect(rates['machine'], 150);
    // Unedited rates must survive the partial update.
    expect(rates['labor'], 400);
  });

  testWidgets('overview shows a zero-size geometry warning when bbox is empty',
      (tester) async {
    final adapter = MockApiAdapter((options) {
      if (options.path == '/projects/p1') {
        return const MockResponse(200, _project);
      }
      if (options.path == '/projects/p1/files') {
        return const MockResponse(200, {'items': <Object>[]});
      }
      if (options.path == '/projects/p1/analysis') {
        return const MockResponse(200, {
          'geometry': {
            'bbox': {
              'min': {'x': 0, 'y': 0, 'z': 0},
              'max': {'x': 0, 'y': 0, 'z': 0},
            },
          },
          'features': <Object>[],
        });
      }
      if (options.path == '/projects/p1/estimate') {
        return const MockResponse(200, _estimate);
      }
      if (options.path == '/config') {
        return const MockResponse(200, _config);
      }
      return const MockResponse(404, {'detail': 'not found'});
    });
    final api = ApiClient(dio: mockDio(adapter));

    await tester.pumpWidget(_overviewApp(api));
    await tester.pumpAndSettle();

    expect(find.textContaining('zero-sized geometry'), findsOneWidget);
  });
}
