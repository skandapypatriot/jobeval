import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:jobeval/core/api/api_client.dart';
import 'package:jobeval/core/api/api_config.dart';
import 'package:jobeval/core/models/material.dart';
import 'package:jobeval/core/models/quote.dart';
import 'package:jobeval/core/models/workspace.dart';
import 'package:jobeval/core/state/material_library.dart';
import 'package:jobeval/core/state/workspace_controller.dart';
import 'package:jobeval/features/workspace/widgets/material_picker_sheet.dart';
import 'package:jobeval/features/workspace/widgets/quote_panel.dart';

void main() {
  testWidgets('material picker switches to a library material', (tester) async {
    MaterialPreset? applied;
    final saved = <MaterialPreset>[];
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: Builder(
            builder: (context) => Center(
              child: FilledButton(
                key: const Key('open-material-picker'),
                onPressed: () async {
                  applied = await showModalBottomSheet<MaterialPreset>(
                    context: context,
                    isScrollControlled: true,
                    backgroundColor: Colors.transparent,
                    builder: (_) => MaterialPickerSheet(
                      initialName: 'Aluminum 6061',
                      initialDensity: 2700,
                      initialPrice: 420,
                      materials: defaultMaterialCatalog,
                      onSaveMaterial: saved.add,
                    ),
                  );
                },
                child: const Text('Open material picker'),
              ),
            ),
          ),
        ),
      ),
    );

    await tester.tap(find.byKey(const Key('open-material-picker')));
    await tester.pumpAndSettle();

    expect(find.text('Material & stock rate'), findsOneWidget);
    final brass = find.byKey(const Key('material-preset-brass'));
    expect(brass, findsOneWidget);
    await tester.ensureVisible(brass);
    await tester.tap(brass);
    await tester.pumpAndSettle();

    final nameField = tester.widget<TextField>(
      find.byKey(const Key('material-name-input')),
    );
    final densityField = tester.widget<TextField>(
      find.byKey(const Key('material-density-input')),
    );
    final priceField = tester.widget<TextField>(
      find.byKey(const Key('material-price-input')),
    );
    expect(nameField.controller?.text, 'Brass');
    expect(densityField.controller?.text, '8500');
    expect(priceField.controller?.text, '650');

    await tester.tap(find.byKey(const Key('spec-dialog-confirm')));
    await tester.pumpAndSettle();

    expect(applied?.name, 'Brass');
    expect(applied?.densityKgM3, 8500);
    expect(applied?.pricePerKg, 650);
    expect(saved, isEmpty);
  });

  testWidgets('material picker adds a custom material to the library', (
    tester,
  ) async {
    MaterialPreset? applied;
    final saved = <MaterialPreset>[];
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: Builder(
            builder: (context) => Center(
              child: FilledButton(
                key: const Key('open-material-picker'),
                onPressed: () async {
                  applied = await showModalBottomSheet<MaterialPreset>(
                    context: context,
                    isScrollControlled: true,
                    backgroundColor: Colors.transparent,
                    builder: (_) => MaterialPickerSheet(
                      initialName: 'Aluminum 6061',
                      initialDensity: 2700,
                      initialPrice: 420,
                      materials: defaultMaterialCatalog,
                      onSaveMaterial: saved.add,
                    ),
                  );
                },
                child: const Text('Open material picker'),
              ),
            ),
          ),
        ),
      ),
    );

    await tester.tap(find.byKey(const Key('open-material-picker')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('material-add-custom')));
    await tester.pumpAndSettle();

    expect(find.text('Add & apply'), findsOneWidget);
    await tester.tap(find.byKey(const Key('spec-dialog-confirm')));
    await tester.pumpAndSettle();
    expect(find.text('Enter a material name'), findsOneWidget);
    expect(applied, isNull);

    await tester.enterText(
      find.byKey(const Key('material-name-input')),
      'Inconel 718',
    );
    await tester.enterText(
      find.byKey(const Key('material-density-input')),
      '8190',
    );
    await tester.enterText(
      find.byKey(const Key('material-price-input')),
      '2400',
    );
    await tester.pump();
    await tester.tap(find.byKey(const Key('spec-dialog-confirm')));
    await tester.pumpAndSettle();

    expect(applied?.name, 'Inconel 718');
    expect(applied?.densityKgM3, 8190);
    expect(applied?.pricePerKg, 2400);
    expect(saved, hasLength(1));
    expect(saved.single.name, 'Inconel 718');
    expect(saved.single.isCustom, isTrue);
  });

  testWidgets('material picker fits a narrow mobile viewport', (tester) async {
    await tester.binding.setSurfaceSize(const Size(320, 640));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(
          body: MaterialPickerSheet(
            initialName: 'Aluminum 6061',
            initialDensity: 2700,
            initialPrice: 420,
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(tester.takeException(), isNull);
    expect(find.text('Material & stock rate'), findsOneWidget);
    expect(find.text('Add material'), findsOneWidget);
  });

  test('material library saves custom materials and upserts by name', () {
    final controller = MaterialLibraryController(
      initial: [...defaultMaterialCatalog],
    );
    expect(controller.state, hasLength(defaultMaterialCatalog.length));

    controller.save(
      const MaterialPreset(
        name: 'Inconel 718',
        densityKgM3: 8190,
        pricePerKg: 2400,
      ),
    );
    expect(controller.state, hasLength(defaultMaterialCatalog.length + 1));
    expect(controller.state.last.name, 'Inconel 718');
    expect(controller.state.last.isCustom, isTrue);

    controller.save(
      const MaterialPreset(
        name: 'inconel 718',
        densityKgM3: 8200,
        pricePerKg: 2500,
      ),
    );
    expect(controller.state, hasLength(defaultMaterialCatalog.length + 1));
    expect(controller.state.last.name, 'inconel 718');
    expect(controller.state.last.densityKgM3, 8200);
    expect(controller.state.last.pricePerKg, 2500);
    controller.dispose();
  });

  test(
    'updateMaterial exposes active material and recalcs with override',
    () async {
      final api = _MaterialFakeApi();
      final controller = WorkspaceController(api);
      await controller.bootstrap(projectId: 'project-1');

      await controller.updateMaterial(
        const MaterialOverride(
          name: 'Brass',
          densityKgM3: 8500,
          pricePerKg: 650,
        ),
      );

      expect(controller.state.materialOverride?.name, 'Brass');
      expect(controller.state.materialOverride?.densityKgM3, 8500);
      expect(controller.state.materialOverride?.pricePerKg, 650);
      final sent = api.lastOverrides?.material;
      expect(sent?.name, 'Brass');
      expect(sent?.densityKgM3, 8500);
      expect(sent?.pricePerKg, 650);
      controller.dispose();
    },
  );

  testWidgets('spec pill reflects the active material override rate', (
    tester,
  ) async {
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SizedBox(
            width: 820,
            height: 400,
            child: QuotePanel(
              estimate: _minimalQuote(),
              activeMaterial: const MaterialOverride(
                name: 'Brass',
                densityKgM3: 8500,
                pricePerKg: 650,
              ),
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

    expect(find.text('Brass · ₹650/kg'), findsOneWidget);
  });
}

QuoteDoc _minimalQuote() {
  return const QuoteDoc(
    basis: 'cad+drawing',
    currency: 'INR',
    quantity: 1,
    total: 1000,
    subtotal: 800,
    confidence: 0.8,
    lines: [],
    totals: QuoteTotals(
      base: 800,
      overhead: 80,
      margin: 80,
      contingency: 40,
      tax: 0,
      total: 1000,
    ),
    warnings: [],
    historyCount: 1,
  );
}

class _MaterialFakeApi extends ApiClient {
  _MaterialFakeApi()
    : super(config: const ApiConfig(baseUrl: 'http://localhost'));

  QuoteOverrides? lastOverrides;

  @override
  Future<WorkspaceSnapshot> workspace({
    required String projectId,
    String? runId,
  }) async {
    return WorkspaceSnapshot(
      project: ProjectSummary(id: projectId, name: 'Bracket', status: 'ready'),
      assets: const [],
    );
  }

  @override
  Future<ReestimateResponse> reestimate({
    required String projectId,
    required int quantity,
    List<String>? includedLineIds,
    List<String>? includedOperationIds,
    QuoteOverrides? overrides,
  }) async {
    lastOverrides = overrides;
    return ReestimateResponse(estimate: _minimalQuote());
  }
}
