import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:jobeval/core/models/cad.dart';
import 'package:jobeval/core/models/drawing.dart';
import 'package:jobeval/core/models/material.dart';
import 'package:jobeval/core/models/quote.dart';
import 'package:jobeval/core/models/settings.dart';
import 'package:jobeval/core/models/workspace.dart';
import 'package:jobeval/features/workspace/widgets/spec_pill_bar.dart';
import 'package:jobeval/theme/workspace_tokens.dart';
import 'package:jobeval/widgets/glass/glass_widgets.dart';

/// Called when a whole cost category is included or excluded.
typedef QuoteLinesToggle = void Function(List<String> lineIds, bool checked);

class QuotePanel extends StatelessWidget {
  final QuoteDoc estimate;
  final ConfidenceDoc? confidence;
  final DrawingDoc? drawing;
  final CadDoc? cad;
  final SettingsModel? settings;
  final MaterialOverride? activeMaterial;
  final List<MaterialPreset> materials;
  final ValueChanged<MaterialPreset>? onSaveMaterial;
  final bool isRecalculating;
  final GlobalKey<SpecPillBarState>? specEditorKey;
  final Future<void> Function(int quantity) onQuantityChanged;
  final Future<void> Function(MaterialOverride material) onMaterialChanged;
  final Future<void> Function(EnvelopeOverride envelope) onEnvelopeChanged;
  final Future<void> Function(ToleranceOverride tolerance) onToleranceChanged;
  final QuoteLinesToggle onToggleLines;
  final VoidCallback onOpenSettings;

  const QuotePanel({
    super.key,
    required this.estimate,
    this.confidence,
    this.drawing,
    this.cad,
    this.settings,
    this.activeMaterial,
    this.materials = defaultMaterialCatalog,
    this.onSaveMaterial,
    this.isRecalculating = false,
    this.specEditorKey,
    required this.onQuantityChanged,
    required this.onMaterialChanged,
    required this.onEnvelopeChanged,
    required this.onToleranceChanged,
    required this.onToggleLines,
    required this.onOpenSettings,
  });

  NumberFormat _currency() => NumberFormat.currency(
    locale: 'en_IN',
    name: estimate.currency,
    decimalDigits: 2,
  );

  @override
  Widget build(BuildContext context) {
    final currency = _currency();
    return Container(
      color: WorkspaceColors.canvas,
      child: Column(
        children: [
          Expanded(
            child: SingleChildScrollView(
              padding: const EdgeInsets.fromLTRB(12, 12, 12, 14),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  _RecalculatingBar(isRecalculating: isRecalculating),
                  _InspectorTitle(
                    estimate: estimate,
                    confidence: confidence,
                    isRecalculating: isRecalculating,
                    onOpenSettings: onOpenSettings,
                  ),
                  const SizedBox(height: 10),
                  _CadEnvelopeCard(cad: cad),
                  const SizedBox(height: 9),
                  _SpecPillBarSection(
                    estimate: estimate,
                    drawing: drawing,
                    cad: cad,
                    settings: settings,
                    activeMaterial: activeMaterial,
                    materials: materials,
                    onSaveMaterial: onSaveMaterial,
                    editorKey: specEditorKey,
                    onQuantityChanged: onQuantityChanged,
                    onMaterialChanged: onMaterialChanged,
                    onEnvelopeChanged: onEnvelopeChanged,
                    onToleranceChanged: onToleranceChanged,
                  ),
                  const SizedBox(height: 10),
                  if (_hasEstimate)
                    _ItemizedCostCard(
                      estimate: estimate,
                      currency: currency,
                      specEditorKey: specEditorKey,
                      onOpenSettings: onOpenSettings,
                    )
                  else
                    _PendingEstimateCard(isRecalculating: isRecalculating),
                  const SizedBox(height: 9),
                  _CostSummaryCards(estimate: estimate, currency: currency),
                  if (estimate.lines.isNotEmpty) ...[
                    const SizedBox(height: 10),
                    _QuoteCategorySwitches(
                      estimate: estimate,
                      currency: currency,
                      onToggleLines: onToggleLines,
                    ),
                  ],
                  if (_hasAuditInfo) ...[
                    const SizedBox(height: 10),
                    _AuditNotice(
                      estimate: estimate,
                      drawing: drawing,
                      cad: cad,
                    ),
                  ],
                ],
              ),
            ),
          ),
          _TotalFooter(estimate: estimate, currency: currency),
        ],
      ),
    );
  }

  bool get _hasEstimate =>
      estimate.total != null ||
      estimate.lines.isNotEmpty ||
      !estimate.itemized.isEmpty;

  bool get _hasAuditInfo =>
      estimate.warnings.isNotEmpty ||
      cad?.warnings.isNotEmpty == true ||
      drawing?.qtyConflict != null;
}

class _RecalculatingBar extends StatelessWidget {
  final bool isRecalculating;

  const _RecalculatingBar({required this.isRecalculating});

  @override
  Widget build(BuildContext context) {
    return AnimatedSize(
      duration: const Duration(milliseconds: 190),
      curve: Curves.easeOutCubic,
      alignment: Alignment.topCenter,
      child: isRecalculating
          ? Padding(
              padding: const EdgeInsets.only(bottom: 10),
              child: ClipRRect(
                borderRadius: BorderRadius.circular(WorkspaceRadius.pill),
                child: const LinearProgressIndicator(
                  minHeight: 3,
                  backgroundColor: WorkspaceColors.blueSoft,
                  valueColor: AlwaysStoppedAnimation(WorkspaceColors.blue),
                ),
              ),
            )
          : const SizedBox(width: double.infinity, height: 0),
    );
  }
}

class _InspectorTitle extends StatelessWidget {
  final QuoteDoc estimate;
  final ConfidenceDoc? confidence;
  final bool isRecalculating;
  final VoidCallback onOpenSettings;

  const _InspectorTitle({
    required this.estimate,
    required this.confidence,
    required this.isRecalculating,
    required this.onOpenSettings,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        const Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text('Quote Inspector', style: WorkspaceText.title),
              SizedBox(height: 2),
              Text(
                'Editable itemized estimate · INR',
                style: WorkspaceText.caption,
              ),
            ],
          ),
        ),
        if (isRecalculating)
          const Padding(
            padding: EdgeInsets.only(right: 6),
            child: SizedBox(
              width: 15,
              height: 15,
              child: CircularProgressIndicator(strokeWidth: 2),
            ),
          ),
        if (confidence != null)
          _SmallStatusPill(
            label: '${confidence!.score}% confidence',
            color: WorkspaceColors.blue,
            background: WorkspaceColors.blueSoft,
          ),
        IconButton(
          key: const Key('inspector-settings-button'),
          tooltip: 'Estimating settings',
          onPressed: onOpenSettings,
          visualDensity: VisualDensity.compact,
          icon: const Icon(Icons.tune_rounded, size: 17),
        ),
      ],
    );
  }
}

class _CadEnvelopeCard extends StatelessWidget {
  final CadDoc? cad;

  const _CadEnvelopeCard({required this.cad});

  @override
  Widget build(BuildContext context) {
    final geometry = cad?.geometry;
    final hasEnvelope = geometry?.hasEnvelope == true;
    final dimensions = hasEnvelope
        ? '${geometry!.x!.toStringAsFixed(1)} × ${geometry.y!.toStringAsFixed(1)} × ${geometry.z!.toStringAsFixed(1)} mm'
        : null;

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 10),
      decoration: BoxDecoration(
        color: WorkspaceColors.surfaceBlue,
        borderRadius: BorderRadius.circular(WorkspaceRadius.small),
        border: Border.all(color: const Color(0xFFD8E6FA)),
      ),
      child: Row(
        children: [
          const Icon(
            Icons.open_in_full_rounded,
            color: WorkspaceColors.blue,
            size: 16,
          ),
          const SizedBox(width: 8),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'CAD ENVELOPE',
                  style: TextStyle(
                    color: WorkspaceColors.blueDeep,
                    fontSize: 9,
                    fontWeight: FontWeight.w800,
                    letterSpacing: 0.55,
                  ),
                ),
                const SizedBox(height: 3),
                Text(
                  dimensions ?? 'Dimensions unavailable',
                  style: const TextStyle(
                    color: WorkspaceColors.inkSecondary,
                    fontSize: 11,
                    fontWeight: FontWeight.w700,
                    fontFeatures: [FontFeature.tabularFigures()],
                  ),
                ),
              ],
            ),
          ),
          SizedBox(
            width: 56,
            height: 38,
            child: CustomPaint(painter: _EnvelopeBoxPainter()),
          ),
        ],
      ),
    );
  }
}

class _EnvelopeBoxPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final stroke = Paint()
      ..color = const Color(0xFF6D9BD4)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.15;
    final fill = Paint()
      ..color = const Color(0xFFBBD6F3).withValues(alpha: 0.22)
      ..style = PaintingStyle.fill;
    final top = Path()
      ..moveTo(size.width * .5, 2)
      ..lineTo(size.width * .95, size.height * .22)
      ..lineTo(size.width * .5, size.height * .45)
      ..lineTo(size.width * .05, size.height * .22)
      ..close();
    final left = Path()
      ..moveTo(size.width * .05, size.height * .22)
      ..lineTo(size.width * .5, size.height * .45)
      ..lineTo(size.width * .5, size.height * .96)
      ..lineTo(size.width * .05, size.height * .72)
      ..close();
    final right = Path()
      ..moveTo(size.width * .95, size.height * .22)
      ..lineTo(size.width * .5, size.height * .45)
      ..lineTo(size.width * .5, size.height * .96)
      ..lineTo(size.width * .95, size.height * .72)
      ..close();
    canvas.drawPath(left, fill);
    canvas.drawPath(right, fill);
    canvas.drawPath(top, fill);
    canvas.drawPath(top, stroke);
    canvas.drawPath(left, stroke);
    canvas.drawPath(right, stroke);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

class _SpecPillBarSection extends StatelessWidget {
  final QuoteDoc estimate;
  final DrawingDoc? drawing;
  final CadDoc? cad;
  final SettingsModel? settings;
  final MaterialOverride? activeMaterial;
  final List<MaterialPreset> materials;
  final ValueChanged<MaterialPreset>? onSaveMaterial;
  final GlobalKey<SpecPillBarState>? editorKey;
  final Future<void> Function(int quantity) onQuantityChanged;
  final Future<void> Function(MaterialOverride material) onMaterialChanged;
  final Future<void> Function(EnvelopeOverride envelope) onEnvelopeChanged;
  final Future<void> Function(ToleranceOverride tolerance) onToleranceChanged;

  const _SpecPillBarSection({
    required this.estimate,
    required this.drawing,
    required this.cad,
    required this.settings,
    required this.activeMaterial,
    required this.materials,
    required this.onSaveMaterial,
    required this.editorKey,
    required this.onQuantityChanged,
    required this.onMaterialChanged,
    required this.onEnvelopeChanged,
    required this.onToleranceChanged,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.fromLTRB(10, 9, 10, 10),
      decoration: BoxDecoration(
        color: WorkspaceColors.surface,
        borderRadius: BorderRadius.circular(WorkspaceRadius.small),
        border: Border.all(color: WorkspaceColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text('PART INPUTS', style: WorkspaceText.eyebrow),
          const SizedBox(height: 7),
          SpecPillBar(
            key: editorKey,
            estimate: estimate,
            drawing: drawing,
            cad: cad,
            settings: settings,
            materialOverride: activeMaterial,
            materials: materials,
            onSaveMaterial: onSaveMaterial,
            onQuantityChanged: onQuantityChanged,
            onMaterialChanged: onMaterialChanged,
            onEnvelopeChanged: onEnvelopeChanged,
            onToleranceChanged: onToleranceChanged,
          ),
        ],
      ),
    );
  }
}

class _PendingEstimateCard extends StatelessWidget {
  final bool isRecalculating;

  const _PendingEstimateCard({required this.isRecalculating});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: WorkspaceColors.surface,
        borderRadius: BorderRadius.circular(WorkspaceRadius.medium),
        border: Border.all(color: WorkspaceColors.border),
      ),
      child: Row(
        children: [
          if (isRecalculating)
            const SizedBox(
              width: 15,
              height: 15,
              child: CircularProgressIndicator(strokeWidth: 2),
            )
          else
            const Icon(
              Icons.hourglass_empty_rounded,
              size: 16,
              color: WorkspaceColors.muted,
            ),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              isRecalculating
                  ? 'Recalculating from the current inputs…'
                  : 'No itemized estimate is available for this run yet.',
              style: WorkspaceText.body,
            ),
          ),
        ],
      ),
    );
  }
}

class _ItemizedCostCard extends StatelessWidget {
  final QuoteDoc estimate;
  final NumberFormat currency;
  final GlobalKey<SpecPillBarState>? specEditorKey;
  final VoidCallback onOpenSettings;

  const _ItemizedCostCard({
    required this.estimate,
    required this.currency,
    required this.specEditorKey,
    required this.onOpenSettings,
  });

  @override
  Widget build(BuildContext context) {
    final amounts = _CostAmounts(estimate);
    final rows = <(String, double, String)>[
      ('Material', amounts.material, 'material'),
      ('Setup', amounts.setup, 'setup'),
      ('Machining Ops', amounts.machining, 'machining'),
      ('Labor', amounts.labor, 'labor'),
      ('Overhead', amounts.overhead, 'overhead'),
      ('Margin', amounts.margin, 'margin'),
      ('Contingency', amounts.contingency, 'contingency'),
      ('Tax', amounts.tax, 'tax'),
    ];

    return Container(
      decoration: BoxDecoration(
        color: WorkspaceColors.surface,
        borderRadius: BorderRadius.circular(WorkspaceRadius.medium),
        border: Border.all(color: WorkspaceColors.border),
      ),
      child: Column(
        children: [
          const Padding(
            padding: EdgeInsets.fromLTRB(11, 10, 9, 7),
            child: Row(
              children: [
                Icon(
                  Icons.receipt_long_outlined,
                  color: WorkspaceColors.inkSecondary,
                  size: 15,
                ),
                SizedBox(width: 6),
                Expanded(
                  child: Text(
                    'ITEMIZED COST ESTIMATE (INR)',
                    style: TextStyle(
                      color: WorkspaceColors.inkSecondary,
                      fontSize: 9,
                      fontWeight: FontWeight.w800,
                      letterSpacing: 0.45,
                    ),
                  ),
                ),
                _SmallStatusPill(
                  label: 'Editable estimate',
                  color: WorkspaceColors.blue,
                  background: WorkspaceColors.blueSoft,
                ),
              ],
            ),
          ),
          const Divider(height: 1, color: WorkspaceColors.border),
          for (var index = 0; index < rows.length; index++)
            _CostLine(
              label: rows[index].$1,
              formattedAmount: currency.format(rows[index].$2),
              editTooltip: rows[index].$3 == 'material'
                  ? 'Edit material assumption'
                  : 'Edit shop pricing settings',
              onEdit: rows[index].$3 == 'material'
                  ? () => specEditorKey?.currentState?.editMaterial()
                  : onOpenSettings,
              showDivider: index < rows.length - 1,
            ),
          Container(
            padding: const EdgeInsets.fromLTRB(11, 8, 10, 9),
            decoration: const BoxDecoration(
              color: WorkspaceColors.surfaceSoft,
              borderRadius: BorderRadius.vertical(
                bottom: Radius.circular(WorkspaceRadius.medium),
              ),
              border: Border(top: BorderSide(color: WorkspaceColors.border)),
            ),
            child: Row(
              children: [
                const Expanded(
                  child: Text(
                    'TOTAL',
                    style: TextStyle(
                      color: WorkspaceColors.ink,
                      fontSize: 11,
                      fontWeight: FontWeight.w900,
                      letterSpacing: 0.4,
                    ),
                  ),
                ),
                Text(
                  amounts.total == null ? '—' : currency.format(amounts.total),
                  style: const TextStyle(
                    color: WorkspaceColors.ink,
                    fontSize: 13,
                    fontWeight: FontWeight.w900,
                    fontFeatures: [FontFeature.tabularFigures()],
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _CostAmounts {
  final double material;
  final double setup;
  final double machining;
  final double labor;
  final double overhead;
  final double margin;
  final double contingency;
  final double tax;
  final double? total;

  _CostAmounts(QuoteDoc estimate)
    : material = estimate.itemized.isEmpty
          ? _sumLines(estimate.lines, const {'material'})
          : estimate.itemized.material,
      setup = estimate.itemized.isEmpty
          ? _sumLines(estimate.lines, const {'setup'})
          : estimate.itemized.setup,
      machining = estimate.itemized.isEmpty
          ? _sumLines(estimate.lines, const {'machining', 'machining ops'})
          : estimate.itemized.machiningOps,
      labor = estimate.itemized.isEmpty
          ? _sumLines(estimate.lines, const {'labor', 'labour'})
          : estimate.itemized.labor,
      overhead = estimate.itemized.isEmpty
          ? estimate.totals.overhead
          : estimate.itemized.overhead,
      margin = estimate.itemized.isEmpty
          ? estimate.totals.margin
          : estimate.itemized.margin,
      contingency = estimate.itemized.isEmpty
          ? estimate.totals.contingency
          : estimate.itemized.contingency,
      tax = estimate.itemized.isEmpty
          ? estimate.totals.tax
          : estimate.itemized.tax,
      total =
          estimate.total ??
          (estimate.itemized.isEmpty
              ? (estimate.lines.isNotEmpty ? estimate.totals.total : null)
              : estimate.itemized.total);

  static double _sumLines(List<QuoteLine> lines, Set<String> groups) => lines
      .where((line) => groups.contains(line.group.toLowerCase()))
      .where((line) => line.checked)
      .fold<double>(0, (total, line) => total + (line.subtotal ?? 0));
}

class _CostLine extends StatelessWidget {
  final String label;
  final String formattedAmount;
  final String editTooltip;
  final VoidCallback onEdit;
  final bool showDivider;

  const _CostLine({
    required this.label,
    required this.formattedAmount,
    required this.editTooltip,
    required this.onEdit,
    required this.showDivider,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      height: 32,
      padding: const EdgeInsets.only(left: 11, right: 6),
      decoration: BoxDecoration(
        border: showDivider
            ? const Border(bottom: BorderSide(color: WorkspaceColors.border))
            : null,
      ),
      child: Row(
        children: [
          Expanded(
            child: Text(
              label,
              style: const TextStyle(
                color: WorkspaceColors.inkSecondary,
                fontSize: 10,
                fontWeight: FontWeight.w600,
              ),
            ),
          ),
          Text(
            formattedAmount,
            style: const TextStyle(
              color: WorkspaceColors.ink,
              fontSize: 10,
              fontWeight: FontWeight.w700,
              fontFeatures: [FontFeature.tabularFigures()],
            ),
          ),
          IconButton(
            tooltip: editTooltip,
            onPressed: onEdit,
            visualDensity: VisualDensity.compact,
            padding: EdgeInsets.zero,
            constraints: const BoxConstraints.tightFor(width: 29, height: 29),
            icon: const Icon(Icons.edit_outlined, size: 13),
          ),
        ],
      ),
    );
  }
}

class _CostSummaryCards extends StatelessWidget {
  final QuoteDoc estimate;
  final NumberFormat currency;

  const _CostSummaryCards({required this.estimate, required this.currency});

  @override
  Widget build(BuildContext context) {
    final total =
        estimate.total ??
        (estimate.lines.isEmpty ? null : estimate.totals.total);
    final unit =
        estimate.perUnit?.total ??
        (total != null && estimate.quantity > 0
            ? total / estimate.quantity
            : null);
    final batch = estimate.batch?.total ?? total;
    if (unit == null && batch == null) return const SizedBox.shrink();

    return Row(
      children: [
        if (unit != null)
          Expanded(
            child: _SummaryCard(
              label: 'UNIT PRICE',
              detail: 'Per finished part',
              value: currency.format(unit),
            ),
          ),
        if (unit != null && batch != null) const SizedBox(width: 8),
        if (batch != null)
          Expanded(
            child: _SummaryCard(
              label: 'BATCH · QTY ${estimate.quantity}',
              detail: 'Current order quantity',
              value: currency.format(batch),
            ),
          ),
      ],
    );
  }
}

class _SummaryCard extends StatelessWidget {
  final String label;
  final String detail;
  final String value;

  const _SummaryCard({
    required this.label,
    required this.detail,
    required this.value,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(9),
      decoration: BoxDecoration(
        color: WorkspaceColors.surface,
        borderRadius: BorderRadius.circular(WorkspaceRadius.small),
        border: Border.all(color: WorkspaceColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(label, style: WorkspaceText.eyebrow),
          const SizedBox(height: 2),
          Text(
            value,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: const TextStyle(
              color: WorkspaceColors.ink,
              fontSize: 12,
              fontWeight: FontWeight.w800,
              fontFeatures: [FontFeature.tabularFigures()],
            ),
          ),
          const SizedBox(height: 2),
          Text(detail, style: WorkspaceText.caption),
        ],
      ),
    );
  }
}

enum _QuoteCostCategory { material, operation, labor }

extension on _QuoteCostCategory {
  String get key => switch (this) {
    _QuoteCostCategory.material => 'material',
    _QuoteCostCategory.operation => 'operation',
    _QuoteCostCategory.labor => 'labor',
  };

  String get label => switch (this) {
    _QuoteCostCategory.material => 'Material',
    _QuoteCostCategory.operation => 'Operation',
    _QuoteCostCategory.labor => 'Labor',
  };

  IconData get icon => switch (this) {
    _QuoteCostCategory.material => Icons.inventory_2_outlined,
    _QuoteCostCategory.operation => Icons.precision_manufacturing_outlined,
    _QuoteCostCategory.labor => Icons.engineering_outlined,
  };

  Color get tint => switch (this) {
    _QuoteCostCategory.material => WorkspaceColors.cyan,
    _QuoteCostCategory.operation => WorkspaceColors.blue,
    _QuoteCostCategory.labor => WorkspaceColors.teal,
  };

  Color get softTint => switch (this) {
    _QuoteCostCategory.material => WorkspaceColors.cyanSoft,
    _QuoteCostCategory.operation => WorkspaceColors.blueSoft,
    _QuoteCostCategory.labor => WorkspaceColors.tealSoft,
  };
}

class _CategoryLineGroup {
  final _QuoteCostCategory category;
  final List<QuoteLine> lines;

  const _CategoryLineGroup({required this.category, required this.lines});

  bool get hasLines => lines.isNotEmpty;

  bool get included => lines.any((line) => line.checked);

  double get subtotal =>
      lines.fold<double>(0, (total, line) => total + (line.subtotal ?? 0));

  List<String> get lineIds =>
      lines.map((line) => line.id).toList(growable: false);

  String get subtitle => switch (category) {
    _QuoteCostCategory.material =>
      hasLines ? 'Raw billet & stock' : 'No material line',
    _QuoteCostCategory.operation =>
      !hasLines
          ? 'No machining operations'
          : lines.length == 1
          ? '1 machining operation'
          : '${lines.length} machining operations',
    _QuoteCostCategory.labor =>
      hasLines ? 'Setup, tooling & inspection' : 'No labor lines',
  };
}

const _nonToggleCostLineIds = {'overhead', 'margin', 'contingency', 'tax'};
const _nonToggleCostGroups = {'taxes', 'tax', 'adjustments'};

_QuoteCostCategory? _categoryForLine(QuoteLine line) {
  final id = line.id.toLowerCase();
  final group = line.group.toLowerCase();
  if (id == 'material' || group == 'material') {
    return _QuoteCostCategory.material;
  }
  if (id.startsWith('operation:') || group.contains('machin')) {
    return _QuoteCostCategory.operation;
  }
  if (_nonToggleCostLineIds.contains(id) ||
      _nonToggleCostGroups.contains(group)) {
    return null;
  }
  return _QuoteCostCategory.labor;
}

List<_CategoryLineGroup> _groupQuoteLines(List<QuoteLine> lines) {
  final buckets = <_QuoteCostCategory, List<QuoteLine>>{
    for (final category in _QuoteCostCategory.values) category: <QuoteLine>[],
  };
  for (final line in lines) {
    final category = _categoryForLine(line);
    if (category != null) buckets[category]!.add(line);
  }
  return [
    for (final category in _QuoteCostCategory.values)
      _CategoryLineGroup(category: category, lines: buckets[category]!),
  ];
}

class _QuoteCategorySwitches extends StatelessWidget {
  final QuoteDoc estimate;
  final NumberFormat currency;
  final QuoteLinesToggle onToggleLines;

  const _QuoteCategorySwitches({
    required this.estimate,
    required this.currency,
    required this.onToggleLines,
  });

  @override
  Widget build(BuildContext context) {
    final groups = _groupQuoteLines(estimate.lines);
    return Container(
      decoration: BoxDecoration(
        color: WorkspaceColors.surface,
        borderRadius: BorderRadius.circular(WorkspaceRadius.medium),
        border: Border.all(color: WorkspaceColors.border),
      ),
      child: Column(
        children: [
          const Padding(
            padding: EdgeInsets.fromLTRB(11, 10, 11, 7),
            child: Row(
              children: [
                Icon(
                  Icons.tune_rounded,
                  size: 14,
                  color: WorkspaceColors.inkSecondary,
                ),
                SizedBox(width: 6),
                Expanded(
                  child: Text(
                    'COST CATEGORY INCLUSIONS',
                    style: TextStyle(
                      color: WorkspaceColors.inkSecondary,
                      fontSize: 9,
                      fontWeight: FontWeight.w800,
                      letterSpacing: 0.45,
                    ),
                  ),
                ),
              ],
            ),
          ),
          const Divider(height: 1, color: WorkspaceColors.border),
          for (var index = 0; index < groups.length; index++) ...[
            _CategorySwitchRow(
              group: groups[index],
              currency: currency,
              onChanged: (checked) =>
                  onToggleLines(groups[index].lineIds, checked),
            ),
            if (index < groups.length - 1)
              const Divider(height: 1, color: WorkspaceColors.border),
          ],
        ],
      ),
    );
  }
}

class _CategorySwitchRow extends StatelessWidget {
  final _CategoryLineGroup group;
  final NumberFormat currency;
  final ValueChanged<bool> onChanged;

  const _CategorySwitchRow({
    required this.group,
    required this.currency,
    required this.onChanged,
  });

  @override
  Widget build(BuildContext context) {
    final active = group.hasLines && group.included;
    final category = group.category;
    return Semantics(
      label: '${category.label}, ${active ? 'included' : 'excluded'}',
      child: Padding(
        padding: const EdgeInsets.fromLTRB(10, 7, 4, 7),
        child: Row(
          children: [
            Container(
              width: 28,
              height: 28,
              decoration: BoxDecoration(
                color: active ? category.softTint : WorkspaceColors.surfaceSoft,
                borderRadius: BorderRadius.circular(WorkspaceRadius.small),
                border: Border.all(
                  color: active ? category.softTint : WorkspaceColors.border,
                ),
              ),
              child: Icon(
                category.icon,
                size: 15,
                color: active ? category.tint : WorkspaceColors.faint,
              ),
            ),
            const SizedBox(width: 9),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          category.label,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(
                            color: active
                                ? WorkspaceColors.ink
                                : WorkspaceColors.muted,
                            fontSize: 11,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                      ),
                      const SizedBox(width: 6),
                      Text(
                        group.hasLines ? currency.format(group.subtotal) : '—',
                        maxLines: 1,
                        style: TextStyle(
                          color: active
                              ? WorkspaceColors.ink
                              : WorkspaceColors.muted,
                          fontSize: 10,
                          fontWeight: FontWeight.w700,
                          fontFeatures: const [FontFeature.tabularFigures()],
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 1),
                  Text(
                    group.subtitle,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      color: WorkspaceColors.muted,
                      fontSize: 9,
                      fontWeight: FontWeight.w500,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(width: 2),
            Switch.adaptive(
              key: Key('quote-category-switch-${category.key}'),
              value: active,
              onChanged: group.hasLines ? onChanged : null,
              activeThumbColor: WorkspaceColors.blue,
              materialTapTargetSize: MaterialTapTargetSize.shrinkWrap,
            ),
          ],
        ),
      ),
    );
  }
}

class _AuditNotice extends StatelessWidget {
  final QuoteDoc estimate;
  final DrawingDoc? drawing;
  final CadDoc? cad;

  const _AuditNotice({
    required this.estimate,
    required this.drawing,
    required this.cad,
  });

  @override
  Widget build(BuildContext context) {
    final notices = <(String, String, Color)>[];
    final conflict = drawing?.qtyConflict;
    if (conflict != null) {
      notices.add((
        'Quantity conflict',
        conflict.message ?? 'Drawing and order quantities differ.',
        WorkspaceColors.amber,
      ));
    }
    for (final warning in [...estimate.warnings, ...?cad?.warnings].take(3)) {
      notices.add((
        warning.code.isEmpty ? 'Review note' : warning.code,
        warning.message,
        warning.severity == 'high'
            ? WorkspaceColors.danger
            : WorkspaceColors.amber,
      ));
    }
    if (notices.isEmpty) return const SizedBox.shrink();

    return Container(
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(
        color: WorkspaceColors.amberSoft,
        borderRadius: BorderRadius.circular(WorkspaceRadius.small),
        border: Border.all(color: const Color(0xFFF0D6A9)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text('REVIEW NOTES', style: WorkspaceText.eyebrow),
          const SizedBox(height: 5),
          for (final (title, message, color) in notices)
            Padding(
              padding: const EdgeInsets.only(top: 5),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(Icons.info_outline_rounded, size: 13, color: color),
                  const SizedBox(width: 6),
                  Expanded(
                    child: Text(
                      '$title · $message',
                      style: const TextStyle(
                        color: WorkspaceColors.inkSecondary,
                        fontSize: 9,
                        height: 1.35,
                      ),
                    ),
                  ),
                ],
              ),
            ),
        ],
      ),
    );
  }
}

class _TotalFooter extends StatelessWidget {
  final QuoteDoc estimate;
  final NumberFormat currency;

  const _TotalFooter({required this.estimate, required this.currency});

  @override
  Widget build(BuildContext context) {
    final total =
        estimate.total ??
        (estimate.itemized.isEmpty
            ? (estimate.lines.isNotEmpty ? estimate.totals.total : null)
            : estimate.itemized.total);
    return Container(
      padding: const EdgeInsets.fromLTRB(13, 9, 13, 10),
      decoration: const BoxDecoration(
        color: WorkspaceColors.surface,
        border: Border(top: BorderSide(color: WorkspaceColors.border)),
        boxShadow: [
          BoxShadow(
            color: Color(0x0C203040),
            blurRadius: 10,
            offset: Offset(0, -2),
          ),
        ],
      ),
      child: Row(
        children: [
          const Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                Text('TOTAL ESTIMATE', style: WorkspaceText.eyebrow),
                SizedBox(height: 2),
                Text('Live INR calculation', style: WorkspaceText.caption),
              ],
            ),
          ),
          if (total != null)
            AnimatedCurrencyValue(
              value: total,
              decimals: 2,
              semanticLabel: 'Total quote in Indian rupees',
              style: const TextStyle(
                color: WorkspaceColors.ink,
                fontSize: 19,
                fontWeight: FontWeight.w900,
                fontFeatures: [FontFeature.tabularFigures()],
              ),
            )
          else
            const Text('—', style: WorkspaceText.title),
        ],
      ),
    );
  }
}

class _SmallStatusPill extends StatelessWidget {
  final String label;
  final Color color;
  final Color background;

  const _SmallStatusPill({
    required this.label,
    required this.color,
    required this.background,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 4),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(WorkspaceRadius.pill),
      ),
      child: Text(
        label,
        style: TextStyle(
          color: color,
          fontSize: 8,
          fontWeight: FontWeight.w800,
        ),
      ),
    );
  }
}
