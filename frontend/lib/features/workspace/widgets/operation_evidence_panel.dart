import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:jobeval/core/models/cad.dart';
import 'package:jobeval/core/models/quote.dart';
import 'package:jobeval/theme/workspace_tokens.dart';

/// Reviewable operation suggestions rendered only from the current quote data.
class OperationEvidencePanel extends StatefulWidget {
  final QuoteDoc? estimate;
  final CadDoc? cad;
  final ValueChanged<String> onIncludeOperation;

  const OperationEvidencePanel({
    super.key,
    required this.estimate,
    required this.cad,
    required this.onIncludeOperation,
  });

  @override
  State<OperationEvidencePanel> createState() => _OperationEvidencePanelState();
}

class _OperationEvidencePanelState extends State<OperationEvidencePanel> {
  bool _expanded = true;

  @override
  Widget build(BuildContext context) {
    final estimate = widget.estimate;
    final operations =
        estimate?.lines
            .where(
              (line) =>
                  line.id.startsWith('operation:') &&
                  line.group.toLowerCase().contains('machin'),
            )
            .toList(growable: false) ??
        const <QuoteLine>[];
    final actions =
        estimate?.actionItems
            .where((item) => item.operationId != null && item.actionable)
            .toList(growable: false) ??
        const <QuoteActionItem>[];
    final featureCount = widget.cad?.features.length ?? 0;
    final operationCount = operations.length + actions.length;

    return Container(
      decoration: BoxDecoration(
        color: WorkspaceColors.surface,
        borderRadius: BorderRadius.circular(WorkspaceRadius.medium),
        border: Border.all(color: WorkspaceColors.border),
      ),
      child: Column(
        children: [
          InkWell(
            key: const Key('toggle-operation-evidence'),
            borderRadius: BorderRadius.circular(WorkspaceRadius.medium),
            onTap: () => setState(() => _expanded = !_expanded),
            child: Padding(
              padding: const EdgeInsets.fromLTRB(13, 11, 12, 10),
              child: Row(
                children: [
                  Container(
                    width: 25,
                    height: 25,
                    decoration: BoxDecoration(
                      color: WorkspaceColors.blueSoft,
                      borderRadius: BorderRadius.circular(7),
                    ),
                    child: const Icon(
                      Icons.construction_outlined,
                      color: WorkspaceColors.blue,
                      size: 15,
                    ),
                  ),
                  const SizedBox(width: 8),
                  const Expanded(
                    child: Text(
                      'Suggested Manufacturing Operations & Evidence',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(
                        color: WorkspaceColors.ink,
                        fontSize: 11,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                  ),
                  if (featureCount > 0) ...[
                    _CountPill(label: '$featureCount CAD features'),
                    const SizedBox(width: 7),
                  ],
                  _CountPill(label: '$operationCount operations'),
                  const SizedBox(width: 4),
                  Icon(
                    _expanded
                        ? Icons.keyboard_arrow_up_rounded
                        : Icons.keyboard_arrow_down_rounded,
                    color: WorkspaceColors.muted,
                    size: 19,
                  ),
                ],
              ),
            ),
          ),
          if (_expanded) ...[
            const Divider(height: 1, color: WorkspaceColors.border),
            if (operationCount > 0)
              SizedBox(
                height: 118,
                child: ListView(
                  scrollDirection: Axis.horizontal,
                  padding: const EdgeInsets.all(9),
                  children: [
                    for (final line in operations)
                      _PlannedOperationCard(
                        line: line,
                        quantity: estimate?.quantity ?? 1,
                      ),
                    for (final action in actions)
                      _ReviewOperationCard(
                        action: action,
                        onInclude: () =>
                            widget.onIncludeOperation(action.operationId!),
                      ),
                  ],
                ),
              )
            else if (featureCount > 0)
              SizedBox(
                height: 118,
                child: ListView(
                  scrollDirection: Axis.horizontal,
                  padding: const EdgeInsets.all(9),
                  children: [
                    for (final feature in widget.cad!.features)
                      _FeatureEvidenceCard(feature: feature),
                  ],
                ),
              )
            else
              const Padding(
                padding: EdgeInsets.all(14),
                child: Align(
                  alignment: Alignment.centerLeft,
                  child: Text(
                    'Operation suggestions will appear when analysis provides machining evidence.',
                    style: WorkspaceText.caption,
                  ),
                ),
              ),
          ],
        ],
      ),
    );
  }
}

class _CountPill extends StatelessWidget {
  final String label;

  const _CountPill({required this.label});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 4),
      decoration: BoxDecoration(
        color: WorkspaceColors.surfaceSoft,
        borderRadius: BorderRadius.circular(WorkspaceRadius.pill),
        border: Border.all(color: WorkspaceColors.border),
      ),
      child: Text(
        label,
        style: const TextStyle(
          color: WorkspaceColors.muted,
          fontSize: 8,
          fontWeight: FontWeight.w700,
        ),
      ),
    );
  }
}

class _PlannedOperationCard extends StatelessWidget {
  final QuoteLine line;
  final int quantity;

  const _PlannedOperationCard({required this.line, required this.quantity});

  @override
  Widget build(BuildContext context) {
    final minutes = line.unit.toLowerCase() == 'min' && quantity > 0
        ? line.quantity / quantity
        : null;
    final evidence = line.provenance?.trim().isNotEmpty == true
        ? line.provenance!
        : line.formula ?? 'Generated from the manufacturing plan.';

    return _EvidenceCardFrame(
      width: 205,
      accent: WorkspaceColors.teal,
      icon: Icons.check_circle_outline_rounded,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  line.label,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(
                    color: WorkspaceColors.ink,
                    fontSize: 10,
                    fontWeight: FontWeight.w800,
                  ),
                ),
              ),
              if (minutes != null)
                Text(
                  '${_formatMinutes(minutes)} min',
                  style: const TextStyle(
                    color: WorkspaceColors.inkSecondary,
                    fontSize: 9,
                    fontWeight: FontWeight.w700,
                    fontFeatures: [FontFeature.tabularFigures()],
                  ),
                ),
            ],
          ),
          const SizedBox(height: 6),
          const Text(
            'Included in estimate',
            style: TextStyle(
              color: WorkspaceColors.teal,
              fontSize: 8,
              fontWeight: FontWeight.w700,
            ),
          ),
          const SizedBox(height: 4),
          Expanded(
            child: Text(
              evidence,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              style: const TextStyle(
                color: WorkspaceColors.muted,
                fontSize: 8,
                height: 1.3,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _ReviewOperationCard extends StatelessWidget {
  final QuoteActionItem action;
  final VoidCallback onInclude;

  const _ReviewOperationCard({required this.action, required this.onInclude});

  @override
  Widget build(BuildContext context) {
    final confidence = action.details['confidence'];
    final price =
        action.details['suggested_unit_inr'] ??
        action.details['suggested_price_inr'];
    final confidenceText = confidence is num
        ? '${(confidence * 100).round()}% confidence'
        : 'Needs review';
    final priceText = price is num
        ? 'Suggested ₹${NumberFormat('#,##,##0.00', 'en_IN').format(price)} / pc'
        : confidenceText;

    return _EvidenceCardFrame(
      width: 218,
      accent: WorkspaceColors.amber,
      icon: Icons.rate_review_outlined,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            action.title,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: const TextStyle(
              color: WorkspaceColors.ink,
              fontSize: 10,
              fontWeight: FontWeight.w800,
            ),
          ),
          const SizedBox(height: 5),
          Expanded(
            child: Text(
              action.message,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              style: const TextStyle(
                color: WorkspaceColors.muted,
                fontSize: 8,
                height: 1.3,
              ),
            ),
          ),
          Row(
            children: [
              Expanded(
                child: Text(
                  priceText,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(
                    color: WorkspaceColors.amber,
                    fontSize: 8,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
              TextButton(
                onPressed: onInclude,
                style: TextButton.styleFrom(
                  foregroundColor: WorkspaceColors.blue,
                  padding: const EdgeInsets.symmetric(horizontal: 6),
                  minimumSize: const Size(0, 25),
                  tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                  textStyle: const TextStyle(
                    fontSize: 9,
                    fontWeight: FontWeight.w800,
                  ),
                ),
                child: const Text('Include'),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _FeatureEvidenceCard extends StatelessWidget {
  final Feature feature;

  const _FeatureEvidenceCard({required this.feature});

  @override
  Widget build(BuildContext context) {
    final evidence = <String>[];
    if (feature.diameterMm != null) {
      evidence.add('Ø${feature.diameterMm!.toStringAsFixed(1)} mm');
    }
    if (feature.depthMm != null) {
      evidence.add('depth ${feature.depthMm!.toStringAsFixed(1)} mm');
    }
    final confidence = '${(feature.confidence * 100).round()}% confidence';

    return _EvidenceCardFrame(
      width: 185,
      accent: WorkspaceColors.cyan,
      icon: Icons.straighten_rounded,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            _featureName(feature.type),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: const TextStyle(
              color: WorkspaceColors.ink,
              fontSize: 10,
              fontWeight: FontWeight.w800,
            ),
          ),
          const SizedBox(height: 5),
          Text(
            'Quantity ${feature.quantity}',
            style: const TextStyle(
              color: WorkspaceColors.inkSecondary,
              fontSize: 9,
              fontWeight: FontWeight.w600,
            ),
          ),
          const Spacer(),
          Text(
            evidence.isEmpty
                ? confidence
                : '${evidence.join(' · ')}  ·  $confidence',
            maxLines: 2,
            overflow: TextOverflow.ellipsis,
            style: const TextStyle(
              color: WorkspaceColors.muted,
              fontSize: 8,
              height: 1.3,
            ),
          ),
        ],
      ),
    );
  }
}

class _EvidenceCardFrame extends StatelessWidget {
  final double width;
  final Color accent;
  final IconData icon;
  final Widget child;

  const _EvidenceCardFrame({
    required this.width,
    required this.accent,
    required this.icon,
    required this.child,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      width: width,
      margin: const EdgeInsets.only(right: 8),
      padding: const EdgeInsets.all(9),
      decoration: BoxDecoration(
        color: WorkspaceColors.surfaceSoft,
        borderRadius: BorderRadius.circular(WorkspaceRadius.small),
        border: Border.all(color: WorkspaceColors.border),
        boxShadow: [
          BoxShadow(
            color: accent.withValues(alpha: 0.045),
            blurRadius: 10,
            offset: const Offset(0, 2),
          ),
        ],
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, size: 14, color: accent),
          const SizedBox(width: 7),
          Expanded(child: child),
        ],
      ),
    );
  }
}

String _formatMinutes(double value) => value == value.roundToDouble()
    ? value.toStringAsFixed(0)
    : value.toStringAsFixed(1);

String _featureName(String type) => type
    .split(RegExp(r'[_\s]+'))
    .where((part) => part.isNotEmpty)
    .map((part) => '${part[0].toUpperCase()}${part.substring(1)}')
    .join(' ');
