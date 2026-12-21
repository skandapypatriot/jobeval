import 'package:jobeval/core/models/drawing.dart';
import 'package:jobeval/core/models/json.dart';

/// A quote estimate returned by the workspace and live re-estimate APIs.
class QuoteDoc {
  final String? id;
  final String basis;
  final String currency;
  final int quantity;
  final double? total;
  final double? subtotal;
  final double confidence;
  final List<QuoteLine> lines;
  final QuoteTotals totals;
  final List<Warning> warnings;
  final String? configHash;
  final int historyCount;

  /// Itemized quote totals. Older payloads may omit this field.
  final QuoteItemized itemized;

  /// Optional per-unit and batch views returned by newer pricing payloads.
  final QuoteCostSummary? perUnit;
  final QuoteCostSummary? batch;

  /// Audit actions that can be resolved directly from the quote workspace.
  final List<QuoteActionItem> actionItems;

  const QuoteDoc({
    this.id,
    required this.basis,
    required this.currency,
    required this.quantity,
    this.total,
    this.subtotal,
    required this.confidence,
    required this.lines,
    required this.totals,
    required this.warnings,
    this.configHash,
    required this.historyCount,
    this.itemized = const QuoteItemized(),
    this.perUnit,
    this.batch,
    this.actionItems = const [],
  });

  factory QuoteDoc.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    final totalsJson = r.object(json['totals']) ?? const <String, dynamic>{};
    return QuoteDoc(
      id: r.asString(json['id']),
      basis: r.asString(json['basis']) ?? '',
      currency: r.asString(json['currency']) ?? 'INR',
      quantity: r.toIntOr(json['quantity'], fallback: 1),
      total: json['total'] == null ? null : r.toDoubleOr(json['total']),
      subtotal: json['subtotal'] == null
          ? null
          : r.toDoubleOr(json['subtotal']),
      confidence: r.toDoubleOr(json['confidence']),
      lines: r.list(json['lines'], (v) => QuoteLine.fromJson(r.asMap(v))),
      totals: QuoteTotals.fromJson(totalsJson),
      warnings: r.list(json['warnings'], (v) => Warning.fromJson(r.asMap(v))),
      configHash: r.asString(json['config_hash']),
      historyCount: r.toIntOr(json['history_count']),
      itemized: QuoteItemized.fromJson(json['itemized']),
      perUnit: QuoteCostSummary.optionalFromJson(json['per_unit']),
      batch: QuoteCostSummary.optionalFromJson(json['batch']),
      actionItems: r.list(
        json['action_items'],
        (v) => QuoteActionItem.fromJson(r.asMap(v)),
      ),
    );
  }
}

class QuoteLine {
  final String id;
  final String group;
  final String label;
  final double quantity;
  final String unit;
  final double? rate;
  final double? subtotal;
  final bool checked;
  final bool editable;
  final String? formula;
  final String? provenance;

  const QuoteLine({
    required this.id,
    required this.group,
    required this.label,
    required this.quantity,
    required this.unit,
    this.rate,
    this.subtotal,
    required this.checked,
    required this.editable,
    this.formula,
    this.provenance,
  });

  factory QuoteLine.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return QuoteLine(
      id: r.asString(json['id']) ?? '',
      group: r.asString(json['group']) ?? 'other',
      label: r.asString(json['label']) ?? '',
      quantity: r.toDoubleOr(json['quantity'], fallback: 1),
      unit: r.asString(json['unit']) ?? '',
      rate: json['rate'] == null ? null : r.toDoubleOr(json['rate']),
      subtotal: json['subtotal'] == null
          ? null
          : r.toDoubleOr(json['subtotal']),
      checked: r.toBoolOr(json['checked'], fallback: true),
      editable: r.toBoolOr(json['editable']),
      formula: r.asString(json['formula']),
      provenance: r.asString(json['provenance']),
    );
  }
}

class QuoteTotals {
  final double base;
  final double overhead;
  final double margin;
  final double contingency;
  final double tax;
  final double total;

  const QuoteTotals({
    required this.base,
    required this.overhead,
    required this.margin,
    required this.contingency,
    required this.tax,
    required this.total,
  });

  factory QuoteTotals.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return QuoteTotals(
      base: r.toDoubleOr(json['base']),
      overhead: r.toDoubleOr(json['overhead']),
      margin: r.toDoubleOr(json['margin']),
      contingency: r.toDoubleOr(json['contingency']),
      tax: r.toDoubleOr(json['tax']),
      total: r.toDoubleOr(json['total']),
    );
  }
}

/// Typed representation of the itemized INR breakdown.
///
/// The API has represented this field as both a map and a list in prototype
/// payloads, so parsing accepts both without losing unknown entries.
class QuoteItemized {
  final double material;
  final double setup;
  final double machiningOps;
  final double labor;
  final double overhead;
  final double margin;
  final double contingency;
  final double tax;
  final double total;
  final Map<String, dynamic> raw;

  const QuoteItemized({
    this.material = 0,
    this.setup = 0,
    this.machiningOps = 0,
    this.labor = 0,
    this.overhead = 0,
    this.margin = 0,
    this.contingency = 0,
    this.tax = 0,
    this.total = 0,
    this.raw = const {},
  });

  bool get isEmpty => raw.isEmpty;

  factory QuoteItemized.fromJson(dynamic value) {
    if (value == null) return const QuoteItemized();
    final r = JsonReader();
    final raw = <String, dynamic>{};
    final values = <String, double>{};

    void put(String key, dynamic amount) {
      values[key] = r.toDoubleOr(amount);
    }

    if (value is Map) {
      for (final entry in value.entries) {
        final key = _normalizeItemKey(entry.key.toString());
        final amount = entry.value is Map
            ? _amountFromMap(r.object(entry.value) ?? const {})
            : entry.value;
        raw[entry.key.toString()] = entry.value;
        put(key, amount);
      }
    } else if (value is List) {
      for (var index = 0; index < value.length; index++) {
        final entry = value[index];
        if (entry is! Map) continue;
        final map = Map<String, dynamic>.from(entry);
        final key = _normalizeItemKey(
          (map['key'] ?? map['category'] ?? map['group'] ?? map['label'] ?? '')
              .toString(),
        );
        raw[key.isEmpty ? 'item_$index' : key] = map;
        put(key, _amountFromMap(map));
      }
    }

    double pick(List<String> keys, [double fallback = 0]) {
      for (final key in keys) {
        final amount = values[key];
        if (amount != null) return amount;
      }
      return fallback;
    }

    return QuoteItemized(
      material: pick(const ['material', 'materials', 'rawmaterial']),
      setup: pick(const ['setup', 'setupcost', 'machine setup']),
      machiningOps: pick(const [
        'machiningops',
        'machining',
        'operations',
        'machiningoperation',
      ]),
      labor: pick(const ['labor', 'labour']),
      overhead: pick(const ['overhead', 'overheads']),
      margin: pick(const ['margin']),
      contingency: pick(const ['contingency']),
      tax: pick(const ['tax', 'gst', 'taxes']),
      total: pick(const ['total', 'grandtotal']),
      raw: raw,
    );
  }

  static double _amountFromMap(Map<String, dynamic> map) {
    final r = JsonReader();
    for (final key in const [
      'amount',
      'value',
      'subtotal',
      'total',
      'cost',
      'inr',
    ]) {
      if (map.containsKey(key) && map[key] != null) {
        return r.toDoubleOr(map[key]);
      }
    }
    return 0;
  }

  static String _normalizeItemKey(String key) {
    return key.trim().toLowerCase().replaceAll(RegExp(r'[^a-z0-9]+'), '');
  }
}

/// A compact monetary view such as `per_unit` or `batch`.
class QuoteCostSummary {
  final double? total;
  final Map<String, dynamic> details;

  const QuoteCostSummary({this.total, this.details = const {}});

  factory QuoteCostSummary.fromJson(dynamic value) {
    if (value == null) return const QuoteCostSummary();
    final r = JsonReader();
    if (value is num) return QuoteCostSummary(total: value.toDouble());
    final map = r.object(value);
    if (map == null) return const QuoteCostSummary();
    double? total;
    for (final key in const ['total', 'amount', 'value', 'grand_total']) {
      if (map[key] != null) {
        total = r.toDoubleOr(map[key]);
        break;
      }
    }
    return QuoteCostSummary(total: total, details: map);
  }

  /// Parses an optional cost view without rendering empty legacy cards.
  static QuoteCostSummary? optionalFromJson(dynamic value) {
    if (value == null) return null;
    final summary = QuoteCostSummary.fromJson(value);
    if (summary.total == null && summary.details.isEmpty) return null;
    return summary;
  }
}

/// A warning/action returned by the audit layer.
class QuoteActionItem {
  final String id;
  final String kind;
  final String title;
  final String message;
  final String severity;
  final String? operationId;
  final String? lineId;
  final String actionLabel;
  final bool actionable;
  final Map<String, dynamic> details;

  QuoteActionItem({
    required this.id,
    required this.kind,
    required this.title,
    required this.message,
    required this.severity,
    this.operationId,
    this.lineId,
    required this.actionLabel,
    required this.actionable,
    this.details = const {},
  });

  factory QuoteActionItem.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    final action = json['action'];
    final actionMap = action is Map
        ? Map<String, dynamic>.from(action)
        : const <String, dynamic>{};
    final kind =
        (r.asString(json['kind']) ??
                r.asString(json['type']) ??
                r.asString(actionMap['type']) ??
                '')
            .toLowerCase();
    final operationId =
        r.asString(json['operation_id']) ??
        r.asString(json['operationId']) ??
        r.asString(actionMap['operation_id']);
    final actionText = action is String
        ? action
        : r.asString(actionMap['label']);
    final message =
        r.asString(json['message']) ??
        r.asString(json['description']) ??
        r.asString(actionMap['message']) ??
        '';
    final title =
        r.asString(json['title']) ??
        r.asString(json['label']) ??
        r.asString(json['code']) ??
        (message.isEmpty ? 'Review required' : message.split('\n').first);
    final explicitActionable = json.containsKey('actionable')
        ? r.toBoolOr(json['actionable'])
        : null;
    final looksActionable =
        operationId != null ||
        kind.contains('include') ||
        (actionText?.toLowerCase().contains('include') ?? false);

    return QuoteActionItem(
      id:
          r.asString(json['id']) ??
          r.asString(json['code']) ??
          r.asString(actionMap['id']) ??
          '',
      kind: kind,
      title: title,
      message: message.isEmpty ? title : message,
      severity: (r.asString(json['severity']) ?? 'medium').toLowerCase(),
      operationId: operationId,
      lineId: r.asString(json['line_id']) ?? r.asString(json['lineId']),
      actionLabel:
          r.asString(json['action_label']) ??
          r.asString(json['button_label']) ??
          actionText ??
          (operationId == null ? 'Review' : 'Include operation'),
      actionable: explicitActionable ?? looksActionable,
      details: {
        ...actionMap,
        for (final key in const [
          'confidence',
          'suggested_unit_inr',
          'suggested_batch_inr',
          'suggested_inr',
          'suggested_price_inr',
          'reason',
        ])
          if (json[key] != null) key: json[key],
      },
    );
  }
}

class ConfidenceDoc {
  final int score;
  final List<ConfidenceFactor> factors;
  final List<ConfidencePenalty> penalties;

  ConfidenceDoc({
    required this.score,
    required this.factors,
    required this.penalties,
  });

  factory ConfidenceDoc.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return ConfidenceDoc(
      score: r.toIntOr(json['score']),
      factors: r.list(
        json['factors'],
        (v) => ConfidenceFactor.fromJson(r.asMap(v)),
      ),
      penalties: r.list(
        json['penalties'],
        (v) => ConfidencePenalty.fromJson(r.asMap(v)),
      ),
    );
  }
}

class ConfidenceFactor {
  final String key;
  final String label;
  final double weight;
  final double score;
  final double contribution;

  ConfidenceFactor({
    required this.key,
    required this.label,
    required this.weight,
    required this.score,
    required this.contribution,
  });

  factory ConfidenceFactor.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return ConfidenceFactor(
      key: r.asString(json['key']) ?? '',
      label: r.asString(json['label']) ?? '',
      weight: r.toDoubleOr(json['weight']),
      score: r.toDoubleOr(json['score']),
      contribution: r.toDoubleOr(json['contribution']),
    );
  }
}

class ConfidencePenalty {
  final String code;
  final double points;
  final String message;

  ConfidencePenalty({
    required this.code,
    required this.points,
    required this.message,
  });

  factory ConfidencePenalty.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return ConfidencePenalty(
      code: r.asString(json['code']) ?? '',
      points: r.toDoubleOr(json['points']),
      message: r.asString(json['message']) ?? '',
    );
  }
}
