import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:jobeval/core/api/api_client.dart';
import 'package:jobeval/core/api/api_config.dart';
import 'package:jobeval/core/models/quote.dart';
import 'package:jobeval/core/models/workspace.dart';
import 'package:jobeval/core/state/workspace_controller.dart';
import 'package:jobeval/features/projects/widgets/projects_sidebar.dart';
import 'package:jobeval/features/workspace/widgets/operation_evidence_panel.dart';
import 'package:jobeval/features/workspace/widgets/workspace_header.dart';

void main() {
  testWidgets('sidebar filters quote cards and collapses the rail', (
    tester,
  ) async {
    var newQuoteCount = 0;
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SizedBox(
            width: 760,
            height: 620,
            child: ProjectsSidebar(
              projects: [
                ProjectListItem(
                  id: 'p1',
                  name: 'Bracket rev A',
                  status: 'ready',
                  partNumber: 'P-100',
                  quantity: 4,
                  assetNames: const ['bracket.step', 'bracket.pdf'],
                ),
                ProjectListItem(
                  id: 'p2',
                  name: 'Housing rev B',
                  status: 'running',
                  partNumber: 'P-200',
                  quantity: 2,
                  assetNames: const ['housing.step'],
                ),
              ],
              selectedProjectId: 'p1',
              loading: false,
              onNewProject: () => newQuoteCount++,
              onSelect: (_) {},
            ),
          ),
        ),
      ),
    );

    expect(find.text('P-100'), findsOneWidget);
    expect(find.text('P-200'), findsOneWidget);
    expect(find.byKey(const Key('project-p1')), findsOneWidget);
    expect(find.byKey(const Key('project-p2')), findsOneWidget);
    expect(find.text('Active'), findsOneWidget);
    expect(find.text('Processing'), findsOneWidget);

    await tester.tap(find.byKey(const Key('new-quote-button')));
    expect(newQuoteCount, 1);

    await tester.enterText(
      find.byKey(const Key('quote-search-field')),
      'P-200',
    );
    await tester.pump();
    expect(find.byKey(const Key('project-p1')), findsNothing);
    expect(find.byKey(const Key('project-p2')), findsOneWidget);

    await tester.tap(find.byKey(const Key('collapse-project-rail')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('quote-search-field')), findsNothing);

    await tester.tap(find.byKey(const Key('expand-project-rail')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('quote-search-field')), findsOneWidget);
  });

  testWidgets('operation evidence panel includes suggested operations', (
    tester,
  ) async {
    String? includedOperation;
    final estimate = QuoteDoc(
      basis: 'cad+drawing',
      currency: 'INR',
      quantity: 2,
      total: 1000,
      subtotal: 800,
      confidence: 0.8,
      lines: const [
        QuoteLine(
          id: 'operation:op-1',
          group: 'Machining',
          label: 'Face mill',
          quantity: 4,
          unit: 'min',
          rate: 50,
          subtotal: 200,
          checked: true,
          editable: false,
          formula: 'face area / MRR',
        ),
      ],
      totals: const QuoteTotals(
        base: 800,
        overhead: 80,
        margin: 80,
        contingency: 40,
        tax: 0,
        total: 1000,
      ),
      warnings: const [],
      historyCount: 1,
      actionItems: [
        QuoteActionItem(
          id: 'action-1',
          kind: 'include_operation',
          title: 'Deburr edges',
          message: 'Edge break noted on drawing.',
          severity: 'medium',
          operationId: 'op-9',
          actionLabel: 'Include',
          actionable: true,
          details: const {'confidence': 0.82, 'suggested_unit_inr': 42.5},
        ),
      ],
    );

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SizedBox(
            width: 720,
            height: 240,
            child: OperationEvidencePanel(
              estimate: estimate,
              cad: null,
              onIncludeOperation: (id) => includedOperation = id,
            ),
          ),
        ),
      ),
    );

    expect(
      find.text('Suggested Manufacturing Operations & Evidence'),
      findsOneWidget,
    );
    expect(find.text('Face mill'), findsOneWidget);
    expect(find.text('Deburr edges'), findsOneWidget);

    await tester.tap(find.text('Include'));
    expect(includedOperation, 'op-9');

    await tester.tap(find.byKey(const Key('toggle-operation-evidence')));
    await tester.pump();
    expect(find.text('Face mill'), findsNothing);
  });

  testWidgets('workspace header wires primary quote actions', (tester) async {
    var rerun = 0;
    var export = 0;
    var settings = 0;

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SizedBox(
            width: 960,
            height: 320,
            child: WorkspaceHeader(
              project: ProjectSummary(
                id: 'project-1',
                name: 'R2W P4113 bracket',
                status: 'ready',
              ),
              partNumber: 'P4113',
              run: RunState(
                id: 'run-1',
                status: 'completed',
                stage: 'done',
                progress: 1,
              ),
              confidenceScore: 91,
              operationCount: 3,
              countLabel: 'Operations',
              total: '12500.0',
              currency: 'INR',
              onReRun: () => rerun++,
              onDownload: () => export++,
              onSettings: () => settings++,
            ),
          ),
        ),
      ),
    );

    expect(find.text('P4113'), findsOneWidget);
    expect(find.text('R2W P4113 bracket'), findsOneWidget);
    expect(find.text('COMPLETED'), findsOneWidget);
    expect(find.text('INR 12,500.00'), findsOneWidget);
    expect(find.text('3'), findsOneWidget);

    await tester.tap(find.byKey(const Key('rerun-estimate-button')));
    await tester.tap(find.byKey(const Key('export-report-button')));
    await tester.tap(find.byKey(const Key('workspace-settings-button')));

    expect(rerun, 1);
    expect(export, 1);
    expect(settings, 1);
  });

  test(
    'rerun loads the new run and refreshes the workspace snapshot',
    () async {
      final api = _FakeApiClient();
      final controller = WorkspaceController(api);

      await controller.rerun('project-1');

      expect(api.requestedRunId, 'run-2');
      expect(controller.state.snapshot?.activeRun?.id, 'run-2');
      expect(controller.state.snapshot?.project.status, 'processing');
      expect(controller.state.isLoading, isFalse);
      expect(controller.state.error, isNull);

      controller.dispose();
    },
  );

  test(
    'toggleLines toggles a whole cost category in one recalculation',
    () async {
      final api = _ToggleApiClient();
      final controller = WorkspaceController(api);
      await controller.bootstrap(projectId: 'project-1');

      await controller.toggleLines(const ['setup', 'labor'], false);

      expect(api.reestimateCalls, 1);
      expect(
        api.lastIncludedLineIds,
        containsAll(<String>['material', 'operation:op-1', 'overhead']),
      );
      expect(api.lastIncludedLineIds, isNot(contains('setup')));
      expect(api.lastIncludedLineIds, isNot(contains('labor')));
      final checkedAfterExclude = controller.state.snapshot!.estimate!.lines
          .where((line) => line.checked)
          .map((line) => line.id)
          .toSet();
      expect(checkedAfterExclude, {'material', 'operation:op-1', 'overhead'});

      await controller.toggleLines(const ['setup', 'labor'], true);

      expect(api.reestimateCalls, 2);
      expect(
        api.lastIncludedLineIds,
        containsAll(<String>[
          'material',
          'operation:op-1',
          'setup',
          'labor',
          'overhead',
        ]),
      );
      controller.dispose();
    },
  );
}

QuoteDoc _toggleEstimate() {
  return const QuoteDoc(
    basis: 'cad+drawing',
    currency: 'INR',
    quantity: 1,
    total: 13000,
    subtotal: 10000,
    confidence: 0.9,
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
      total: 13000,
    ),
    warnings: [],
    historyCount: 1,
  );
}

class _ToggleApiClient extends ApiClient {
  _ToggleApiClient()
    : super(config: const ApiConfig(baseUrl: 'http://localhost'));

  QuoteDoc estimate = _toggleEstimate();
  int reestimateCalls = 0;
  List<String>? lastIncludedLineIds;

  @override
  Future<WorkspaceSnapshot> workspace({
    required String projectId,
    String? runId,
  }) async {
    return WorkspaceSnapshot(
      project: ProjectSummary(id: projectId, name: 'Bracket', status: 'ready'),
      assets: const [],
      estimate: estimate,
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
    reestimateCalls++;
    lastIncludedLineIds = includedLineIds == null
        ? null
        : List<String>.of(includedLineIds);
    final included = includedLineIds?.toSet();
    final lines = [
      for (final line in estimate.lines)
        QuoteLine(
          id: line.id,
          group: line.group,
          label: line.label,
          quantity: line.quantity,
          unit: line.unit,
          rate: line.rate,
          subtotal: line.subtotal,
          checked: included == null ? line.checked : included.contains(line.id),
          editable: line.editable,
          formula: line.formula,
          provenance: line.provenance,
        ),
    ];
    estimate = QuoteDoc(
      id: estimate.id,
      basis: estimate.basis,
      currency: estimate.currency,
      quantity: quantity,
      total: estimate.total,
      subtotal: estimate.subtotal,
      confidence: estimate.confidence,
      lines: lines,
      totals: estimate.totals,
      warnings: estimate.warnings,
      configHash: estimate.configHash,
      historyCount: estimate.historyCount,
      itemized: estimate.itemized,
      perUnit: estimate.perUnit,
      batch: estimate.batch,
      actionItems: estimate.actionItems,
    );
    return ReestimateResponse(estimate: estimate);
  }
}

class _FakeApiClient extends ApiClient {
  _FakeApiClient()
    : super(config: const ApiConfig(baseUrl: 'http://localhost'));

  String? requestedRunId;

  @override
  Future<RunView> rerunProject(String projectId) async {
    return RunView(
      id: 'run-2',
      projectId: projectId,
      status: 'queued',
      stage: 'queued',
      progress: 0,
    );
  }

  @override
  Future<WorkspaceSnapshot> workspace({
    required String projectId,
    String? runId,
  }) async {
    requestedRunId = runId;
    return WorkspaceSnapshot(
      project: ProjectSummary(
        id: projectId,
        name: 'Bracket',
        status: 'processing',
      ),
      assets: const [],
      activeRun: RunState(
        id: runId ?? 'run-1',
        status: 'queued',
        stage: 'queued',
        progress: 0,
      ),
    );
  }
}
