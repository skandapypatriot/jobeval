import 'package:jobeval/core/models/json.dart';

class DrawingDoc {
  final String assetId;
  final int pageCount;
  final String units;
  final String unitsSource;
  final double confidence;
  final String? parserVersion;
  final List<String> materials;
  final TitleBlock titleBlock;
  final DrawingSummary summary;
  final List<PageDoc> pages;
  final List<Warning> warnings;

  /// General drawing tolerance, when normalized by the backend.
  final GeneralTolerance? generalTolerance;

  /// A quantity mismatch between the drawing/title block and the estimate.
  final QuantityConflict? qtyConflict;

  /// Quantity evidence retained by the backend drawing aggregator.
  final int? filenameQuantity;
  final int? bomQuantity;
  final Map<String, dynamic> envelope;

  DrawingDoc({
    required this.assetId,
    required this.pageCount,
    required this.units,
    required this.unitsSource,
    required this.confidence,
    this.parserVersion,
    required this.materials,
    required this.titleBlock,
    required this.summary,
    required this.pages,
    required this.warnings,
    this.generalTolerance,
    this.qtyConflict,
    this.filenameQuantity,
    this.bomQuantity,
    this.envelope = const {},
  });

  factory DrawingDoc.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return DrawingDoc(
      assetId: r.asString(json['asset_id']) ?? '',
      pageCount: r.toIntOr(json['page_count']),
      units: r.asString(json['units']) ?? 'unknown',
      unitsSource: r.asString(json['units_source']) ?? 'assumed',
      confidence: r.toDoubleOr(json['confidence']),
      parserVersion: r.asString(json['parser_version']),
      materials: r.list(json['materials'], (v) => r.asString(v) ?? ''),
      titleBlock: TitleBlock.fromJson(
        r.object(json['title_block']) ?? const <String, dynamic>{},
      ),
      summary: DrawingSummary.fromJson(
        r.object(json['summary']) ?? const <String, dynamic>{},
      ),
      pages: r.list(json['pages'], (v) => PageDoc.fromJson(r.asMap(v))),
      warnings: r.list(json['warnings'], (v) => Warning.fromJson(r.asMap(v))),
      generalTolerance: GeneralTolerance.fromJson(json['general_tolerance']),
      qtyConflict: QuantityConflict.fromJson(json['qty_conflict']),
      filenameQuantity: json['filename_quantity'] == null
          ? null
          : r.toIntOr(json['filename_quantity']),
      bomQuantity: json['bom_quantity'] == null
          ? null
          : r.toIntOr(json['bom_quantity']),
      envelope: r.object(json['envelope']) ?? const <String, dynamic>{},
    );
  }
}

class TitleBlock {
  final String? partNumber;
  final String? revision;
  final String? material;
  final String? finish;
  final String? scale;
  final String? sheet;
  final String? title;
  final String? company;

  TitleBlock({
    this.partNumber,
    this.revision,
    this.material,
    this.finish,
    this.scale,
    this.sheet,
    this.title,
    this.company,
  });

  factory TitleBlock.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return TitleBlock(
      partNumber: r.asString(json['part_number']),
      revision: r.asString(json['revision']),
      material: r.asString(json['material']),
      finish: r.asString(json['finish']),
      scale: r.asString(json['scale']),
      sheet: r.asString(json['sheet']),
      title: r.asString(json['title']),
      company: r.asString(json['company']),
    );
  }
}

class DrawingSummary {
  final int dimensions;
  final int notes;
  final int gdt;
  final int holes;

  DrawingSummary({
    required this.dimensions,
    required this.notes,
    required this.gdt,
    required this.holes,
  });

  factory DrawingSummary.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return DrawingSummary(
      dimensions: r.toIntOr(json['dimensions']),
      notes: r.toIntOr(json['notes']),
      gdt: r.toIntOr(json['gdt']),
      holes: r.toIntOr(json['holes']),
    );
  }
}

class PageDoc {
  final int pageNo;
  final double widthPt;
  final double heightPt;
  final String status;
  final String? classification;
  final String? imageUrl;
  final double confidence;
  final Map<String, int> counts;
  final List<Annotation> dimensions;

  PageDoc({
    required this.pageNo,
    required this.widthPt,
    required this.heightPt,
    required this.status,
    this.classification,
    this.imageUrl,
    required this.confidence,
    required this.counts,
    this.dimensions = const [],
  });

  factory PageDoc.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    final countsJson = r.object(json['counts']) ?? const <String, dynamic>{};
    return PageDoc(
      pageNo: r.toIntOr(json['page_no'], fallback: 1),
      widthPt: r.toDoubleOr(json['width_pt']),
      heightPt: r.toDoubleOr(json['height_pt']),
      status: r.asString(json['status']) ?? 'ok',
      classification: r.asString(json['classification']),
      imageUrl: r.asString(json['image_url']),
      confidence: r.toDoubleOr(json['confidence']),
      counts: Map<String, int>.fromEntries(
        countsJson.entries.map(
          (entry) => MapEntry(entry.key, r.toIntOr(entry.value)),
        ),
      ),
      dimensions: r.list(
        json['dimensions'],
        (v) => Annotation.fromJson(r.asMap(v)),
      ),
    );
  }
}

class Annotation {
  final String id;
  final String kind;
  final double? value;
  final String unit;
  final String rawText;
  final List<double> bbox;
  final List<String> sources;
  final double confidence;

  Annotation({
    required this.id,
    required this.kind,
    this.value,
    required this.unit,
    required this.rawText,
    required this.bbox,
    required this.sources,
    required this.confidence,
  });

  factory Annotation.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return Annotation(
      id: r.asString(json['id']) ?? '',
      kind: r.asString(json['kind']) ?? '',
      value: json['value'] == null ? null : r.toDoubleOr(json['value']),
      unit: r.asString(json['unit']) ?? '',
      rawText: r.asString(json['raw_text']) ?? '',
      bbox: r.list(json['bbox'], (v) => r.toDoubleOr(v)),
      sources: r.list(json['sources'], (v) => r.asString(v) ?? ''),
      confidence: r.toDoubleOr(json['confidence']),
    );
  }
}

/// General linear/angular tolerance extracted from a drawing.
class GeneralTolerance {
  final double? linearMm;
  final double? angularDeg;
  final String? unit;
  final String? source;

  const GeneralTolerance({
    this.linearMm,
    this.angularDeg,
    this.unit,
    this.source,
  });

  factory GeneralTolerance.fromJson(dynamic value) {
    if (value == null) return const GeneralTolerance();
    final r = JsonReader();
    final map = r.object(value);
    if (map == null) return const GeneralTolerance();
    return GeneralTolerance(
      linearMm: _firstNumber(r, [
        map['linear_mm'],
        map['linear'],
        map['value'],
      ]),
      angularDeg: _firstNumber(r, [
        map['angular_deg'],
        map['angular'],
        map['angle'],
      ]),
      unit: r.asString(map['unit']),
      source: r.asString(map['source']),
    );
  }

  static double? _firstNumber(JsonReader r, List<dynamic> values) {
    for (final value in values) {
      if (value != null) return r.toDoubleOr(value);
    }
    return null;
  }
}

/// Quantity conflict metadata attached to a drawing.
class QuantityConflict {
  final int? drawingQuantity;
  final int? quoteQuantity;
  final int? bomQuantity;
  final int? selectedQuantity;
  final String? message;
  final Map<String, dynamic> details;

  const QuantityConflict({
    this.drawingQuantity,
    this.quoteQuantity,
    this.bomQuantity,
    this.selectedQuantity,
    this.message,
    this.details = const {},
  });

  factory QuantityConflict.fromJson(dynamic value) {
    if (value == null) return const QuantityConflict();
    final r = JsonReader();
    final map = r.object(value);
    if (map == null) return const QuantityConflict();
    return QuantityConflict(
      drawingQuantity: _firstInt(r, [
        map['filename_quantity'],
        map['drawing_quantity'],
        map['drawing_qty'],
        map['expected'],
      ]),
      quoteQuantity: _firstInt(r, [
        map['selected_quantity'],
        map['quote_quantity'],
        map['estimate_quantity'],
        map['actual'],
      ]),
      bomQuantity: _firstInt(r, [map['bom_quantity']]),
      selectedQuantity: _firstInt(r, [map['selected_quantity']]),
      message: r.asString(map['message']) ?? r.asString(map['detail']),
      details: map,
    );
  }

  static int? _firstInt(JsonReader r, List<dynamic> values) {
    for (final value in values) {
      if (value != null) return r.toIntOr(value);
    }
    return null;
  }
}

class Warning {
  final String code;
  final String message;
  final String? action;
  final int? page;
  final String? severity;

  Warning({
    required this.code,
    required this.message,
    this.action,
    this.page,
    this.severity,
  });

  factory Warning.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return Warning(
      code: r.asString(json['code']) ?? '',
      message: r.asString(json['message']) ?? '',
      action: r.asString(json['action']),
      page: json['page'] == null ? null : r.toIntOr(json['page']),
      severity: r.asString(json['severity'])?.toLowerCase(),
    );
  }
}
