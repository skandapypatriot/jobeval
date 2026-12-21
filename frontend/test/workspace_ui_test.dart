import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:jobeval/core/api/api_client.dart';
import 'package:jobeval/core/api/api_config.dart';
import 'package:jobeval/core/models/quote.dart';
import 'package:jobeval/core/models/workspace.dart';
import 'package:jobeval/features/workspace/widgets/drop_zone.dart';
import 'package:jobeval/features/workspace/widgets/quote_panel.dart';
import 'package:jobeval/features/workspace/widgets/spec_pill_bar.dart';
import 'package:jobeval/features/workspace/widgets/workspace_viewport.dart';

void main() {
  testWidgets('new quote drop zone makes drag and browse actions clear', (
    tester,
  ) async {
    var pickCount = 0;
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SizedBox(
            width: 1000,
            height: 760,
            child: DropZone(onPick: () => pickCount++, onFilesDropped: (_) {}),
          ),
        ),
      ),
    );

    expect(find.text('Drop your CAD model and drawing here'), findsOneWidget);
    expect(find.text('CAD  ·  STEP / IGES / STL'), findsOneWidget);
    expect(find.text('DRAWING  ·  PDF / DXF'), findsOneWidget);
    await tester.ensureVisible(find.byKey(const Key('choose-files-button')));
    await tester.tap(find.byKey(const Key('choose-files-button')));
    expect(pickCount, 1);
  });

  testWidgets('new quote drop zone remains usable on a narrow viewport', (
    tester,
  ) async {
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SizedBox(
            width: 280,
            height: 560,
            child: DropZone(onPick: () {}, onFilesDropped: (_) {}),
          ),
        ),
      ),
    );

    expect(tester.takeException(), isNull);
    expect(find.text('Drop your CAD model and drawing here'), findsOneWidget);
  });

  testWidgets('no-CAD project defaults to the explicit 2D drawing fallback', (
    tester,
  ) async {
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SizedBox(
            width: 820,
            height: 620,
            child: WorkspaceViewport(snapshot: _snapshot(), hasCadModel: false),
          ),
        ),
      ),
    );
    await tester.pump();

    expect(
      find.textContaining('2D drawing only / no CAD model'),
      findsOneWidget,
    );
    expect(find.text('[2D Drawing PDF]'), findsOneWidget);

    await tester.tap(find.byKey(const Key('viewport-mode-3d')));
    await tester.pumpAndSettle();

    expect(find.text('No CAD model available'), findsOneWidget);
  });

  test('3D GLB URL uses payload URL and falls back to project endpoint', () {
    final client = ApiClient(
      config: const ApiConfig(baseUrl: 'http://127.0.0.1:8000'),
    );

    expect(
      client.modelGlbUrl(
        projectId: 'project-42',
        payloadUrl: '/api/projects/project-42/model.glb?v=3',
      ),
      'http://127.0.0.1:8000/api/projects/project-42/model.glb?v=3',
    );
    expect(
      client.modelGlbUrl(projectId: 'project-42'),
      'http://127.0.0.1:8000/api/projects/project-42/model.glb',
    );
  });

  testWidgets('material spec pill emits the live recalculation payload', (
    tester,
  ) async {
    MaterialOverride? submitted;
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SizedBox(
            width: 820,
            height: 620,
            child: SpecPillBar(
              estimate: _quote(),
              onQuantityChanged: (_) async {},
              onMaterialChanged: (value) async {
                submitted = value;
              },
              onEnvelopeChanged: (_) async {},
              onToleranceChanged: (_) async {},
            ),
          ),
        ),
      ),
    );

    await tester.tap(find.byKey(const Key('spec-pill-material')));
    await tester.pumpAndSettle();
    await tester.enterText(
      find.byKey(const Key('material-name-input')),
      'Aluminum 7075',
    );
    await tester.enterText(
      find.byKey(const Key('material-density-input')),
      '2810',
    );
    await tester.enterText(
      find.byKey(const Key('material-price-input')),
      '510',
    );
    await tester.tap(find.byKey(const Key('spec-dialog-confirm')));
    await tester.pumpAndSettle();

    expect(submitted, isNotNull);
    final request = EstimateRequest(
      quantity: 4,
      includedLineIds: const ['material'],
      includedOperationIds: const ['op-2'],
      overrides: QuoteOverrides(material: submitted),
    ).toJson();

    expect(request['quantity'], 4);
    expect(request['included_line_ids'], ['material']);
    expect(request['included_operation_ids'], ['op-2']);
    expect(request['overrides'], {
      'material': {
        'name': 'Aluminum 7075',
        'density_kg_m3': 2810.0,
        'price_per_kg': 510.0,
      },
    });
  });

  testWidgets('quote inspector displays itemized values and animated total', (
    tester,
  ) async {
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SizedBox(
            width: 390,
            height: 760,
            child: QuotePanel(
              estimate: _quote(),
              onQuantityChanged: (_) async {},
              onMaterialChanged: (_) async {},
              onEnvelopeChanged: (_) async {},
              onToleranceChanged: (_) async {},
              onToggleLines: (_, _) {},
              onOpenSettings: () {},
            ),
          ),
        ),
      ),
    );
    await tester.pump(const Duration(milliseconds: 500));

    expect(find.text('ITEMIZED COST ESTIMATE (INR)'), findsOneWidget);
    expect(find.text('Editable estimate'), findsOneWidget);
    expect(find.text('Material'), findsWidgets);
    expect(find.text('Machining Ops'), findsOneWidget);
    expect(find.text('TOTAL ESTIMATE'), findsOneWidget);
    expect(find.textContaining('12,500.00'), findsWidgets);
  });

  testWidgets('quote category switches toggle material, operation, and labor', (
    tester,
  ) async {
    final toggles = <(List<String>, bool)>[];
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SizedBox(
            width: 390,
            height: 760,
            child: QuotePanel(
              estimate: _quote(),
              onQuantityChanged: (_) async {},
              onMaterialChanged: (_) async {},
              onEnvelopeChanged: (_) async {},
              onToleranceChanged: (_) async {},
              onToggleLines: (lineIds, checked) =>
                  toggles.add((List<String>.of(lineIds), checked)),
              onOpenSettings: () {},
            ),
          ),
        ),
      ),
    );
    await tester.pump(const Duration(milliseconds: 500));

    expect(find.text('COST CATEGORY INCLUSIONS'), findsOneWidget);
    expect(find.byKey(const Key('quote-line-switch-material')), findsNothing);

    final materialSwitch = find.byKey(
      const Key('quote-category-switch-material'),
    );
    final operationSwitch = find.byKey(
      const Key('quote-category-switch-operation'),
    );
    final laborSwitch = find.byKey(const Key('quote-category-switch-labor'));
    expect(materialSwitch, findsOneWidget);
    expect(operationSwitch, findsOneWidget);
    expect(laborSwitch, findsOneWidget);

    await tester.ensureVisible(materialSwitch);
    await tester.tap(materialSwitch);
    await tester.pump();
    await tester.ensureVisible(operationSwitch);
    await tester.tap(operationSwitch);
    await tester.pump();
    await tester.ensureVisible(laborSwitch);
    await tester.tap(laborSwitch);
    await tester.pump();

    expect(toggles, hasLength(3));
    expect(toggles[0].$1, ['material']);
    expect(toggles[0].$2, isFalse);
    expect(toggles[1].$1, ['operation:op-1']);
    expect(toggles[1].$2, isFalse);
    expect(toggles[2].$1, ['setup', 'labor']);
    expect(toggles[2].$2, isFalse);
  });
}

WorkspaceSnapshot _snapshot() {
  return WorkspaceSnapshot(
    project: ProjectSummary(
      id: 'project-1',
      name: 'R2W P4113 drawing',
      status: 'ready',
    ),
    assets: const [],
  );
}

QuoteDoc _quote() {
  return const QuoteDoc(
    basis: 'cad+drawing',
    currency: 'INR',
    quantity: 4,
    total: 12500,
    subtotal: 10000,
    confidence: 0.91,
    lines: [
      QuoteLine(
        id: 'material',
        group: 'Material',
        label: 'Material',
        quantity: 1,
        unit: 'kg',
        rate: 420,
        subtotal: 4200,
        checked: true,
        editable: true,
      ),
      QuoteLine(
        id: 'operation:op-1',
        group: 'Machining',
        label: 'Face mill',
        quantity: 12,
        unit: 'min',
        rate: 450,
        subtotal: 3200,
        checked: true,
        editable: false,
      ),
      QuoteLine(
        id: 'setup',
        group: 'Setup',
        label: 'Setup',
        quantity: 8,
        unit: 'min',
        rate: 600,
        subtotal: 800,
        checked: true,
        editable: true,
      ),
      QuoteLine(
        id: 'labor',
        group: 'Labor',
        label: 'Labor',
        quantity: 12,
        unit: 'min',
        rate: 500,
        subtotal: 1800,
        checked: true,
        editable: true,
      ),
      QuoteLine(
        id: 'overhead',
        group: 'Adjustments',
        label: 'Overhead',
        quantity: 1,
        unit: 'percent',
        subtotal: 1000,
        checked: true,
        editable: false,
      ),
    ],
    totals: QuoteTotals(
      base: 10000,
      overhead: 1000,
      margin: 1500,
      contingency: 500,
      tax: 0,
      total: 12500,
    ),
    warnings: [],
    historyCount: 1,
    itemized: QuoteItemized(
      material: 4200,
      setup: 800,
      machiningOps: 3200,
      labor: 1800,
      overhead: 1000,
      margin: 1500,
      contingency: 500,
      tax: 0,
      total: 12500,
    ),
  );
}
