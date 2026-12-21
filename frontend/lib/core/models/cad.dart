import 'package:jobeval/core/models/drawing.dart';
import 'package:jobeval/core/models/json.dart';

class MeshData {
  final String format;
  final List<Map<String, dynamic>> faces;
  final bool truncated;
  final int vertexCount;
  final int triangleCount;

  MeshData({
    required this.format,
    required this.faces,
    required this.truncated,
    required this.vertexCount,
    required this.triangleCount,
  });

  factory MeshData.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return MeshData(
      format: r.asString(json['format']) ?? '',
      faces: r.list(
        json['faces'],
        (v) => Map<String, dynamic>.from(r.asMap(v)),
      ),
      truncated: r.toBoolOr(json['truncated']),
      vertexCount: r.toIntOr(json['vertex_count']),
      triangleCount: r.toIntOr(json['triangle_count']),
    );
  }
}

/// Normalized dimensions and measurements supplied with a CAD document.
class CadGeometry {
  final Map<String, dynamic> bbox;
  final Map<String, dynamic> envelope;
  final double? x;
  final double? y;
  final double? z;
  final double? volumeMm3;
  final double? surfaceAreaMm2;
  final Map<String, dynamic> raw;

  const CadGeometry({
    this.bbox = const {},
    this.envelope = const {},
    this.x,
    this.y,
    this.z,
    this.volumeMm3,
    this.surfaceAreaMm2,
    this.raw = const {},
  });

  bool get hasEnvelope => x != null && y != null && z != null;

  factory CadGeometry.fromJson(
    dynamic value, {
    Map<String, dynamic>? fallbackBbox,
  }) {
    if (value == null && fallbackBbox == null) return const CadGeometry();
    final r = JsonReader();
    final raw = r.object(value) ?? const <String, dynamic>{};
    final bbox =
        r.object(raw['bbox']) ?? fallbackBbox ?? const <String, dynamic>{};
    final envelope =
        r.object(raw['envelope']) ??
        r.object(raw['size']) ??
        const <String, dynamic>{};

    double? dimension(String key) {
      final direct = envelope[key] ?? raw[key];
      if (direct != null) return r.toDoubleOr(direct);
      final bboxSize = r.object(bbox['size']);
      if (bboxSize != null && bboxSize[key] != null) {
        return r.toDoubleOr(bboxSize[key]);
      }
      final min = r.object(bbox['min']);
      final max = r.object(bbox['max']);
      if (min != null && max != null && min[key] != null && max[key] != null) {
        return r.toDoubleOr(max[key]) - r.toDoubleOr(min[key]);
      }
      return null;
    }

    return CadGeometry(
      bbox: bbox,
      envelope: envelope,
      x: dimension('x'),
      y: dimension('y'),
      z: dimension('z'),
      volumeMm3: raw['volume_mm3'] == null
          ? null
          : r.toDoubleOr(raw['volume_mm3']),
      surfaceAreaMm2: raw['surface_area_mm2'] == null
          ? null
          : r.toDoubleOr(raw['surface_area_mm2']),
      raw: raw,
    );
  }
}

class CadDoc {
  final String? assetId;
  final String units;
  final String unitsSource;
  final Map<String, dynamic>? bbox;
  final double? volumeMm3;
  final double? surfaceAreaMm2;
  final bool isValid;
  final int featureCount;
  final String? meshUrl;

  /// Preferred native GLB/glTF URL supplied by the workspace payload.
  final String? glbUrl;

  /// Optional normalized geometry supplied by newer workspace payloads.
  final CadGeometry geometry;

  final bool meshTruncated;
  final List<Feature> features;
  final List<Warning> warnings;

  CadDoc({
    this.assetId,
    required this.units,
    required this.unitsSource,
    this.bbox,
    this.volumeMm3,
    this.surfaceAreaMm2,
    required this.isValid,
    required this.featureCount,
    this.meshUrl,
    this.glbUrl,
    this.geometry = const CadGeometry(),
    required this.meshTruncated,
    required this.features,
    required this.warnings,
  });

  factory CadDoc.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return CadDoc(
      assetId: r.asString(json['asset_id']),
      units: r.asString(json['units']) ?? 'mm',
      unitsSource: r.asString(json['units_source']) ?? 'unknown',
      bbox: r.object(json['bbox']),
      volumeMm3: json['volume_mm3'] == null
          ? null
          : r.toDoubleOr(json['volume_mm3']),
      surfaceAreaMm2: json['surface_area_mm2'] == null
          ? null
          : r.toDoubleOr(json['surface_area_mm2']),
      isValid: r.toBoolOr(json['is_valid'], fallback: true),
      featureCount: r.toIntOr(json['feature_count']),
      meshUrl: r.asString(json['mesh_url']),
      glbUrl: r.asString(json['glb_url']) ?? r.asString(json['gltf_url']),
      geometry: CadGeometry.fromJson(
        json['geometry'],
        fallbackBbox: r.object(json['bbox']),
      ),
      meshTruncated: r.toBoolOr(json['mesh_truncated']),
      features: r.list(json['features'], (v) => Feature.fromJson(r.asMap(v))),
      warnings: r.list(json['warnings'], (v) => Warning.fromJson(r.asMap(v))),
    );
  }
}

class Feature {
  final String id;
  final String type;
  final double confidence;
  final double? diameterMm;
  final double? depthMm;
  final int quantity;
  final Map<String, double>? axis;
  final Map<String, double>? location;
  final String reviewState;

  Feature({
    required this.id,
    required this.type,
    required this.confidence,
    this.diameterMm,
    this.depthMm,
    required this.quantity,
    this.axis,
    this.location,
    required this.reviewState,
  });

  factory Feature.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return Feature(
      id: r.asString(json['id']) ?? '',
      type: r.asString(json['type']) ?? 'other',
      confidence: r.toDoubleOr(json['confidence']),
      diameterMm: json['diameter_mm'] == null
          ? null
          : r.toDoubleOr(json['diameter_mm']),
      depthMm: json['depth_mm'] == null ? null : r.toDoubleOr(json['depth_mm']),
      quantity: r.toIntOr(json['quantity'], fallback: 1),
      axis: _doubleMap(json['axis']),
      location: _doubleMap(json['location']),
      reviewState: r.asString(json['review_state']) ?? 'raw',
    );
  }

  static Map<String, double>? _doubleMap(dynamic value) {
    if (value is! Map) return null;
    return Map<String, double>.fromEntries(
      value.entries.map(
        (entry) => MapEntry(
          entry.key.toString(),
          entry.value is num
              ? (entry.value as num).toDouble()
              : double.tryParse(entry.value.toString()) ?? 0,
        ),
      ),
    );
  }
}

class Discrepancy {
  final String id;
  final String kind;
  final String? featureRef;
  final Map<String, dynamic>? drawing;
  final Map<String, dynamic>? model;
  final double? delta;
  final double? tolerance;
  final String status;
  final String severity;
  final String message;
  final String reviewState;

  Discrepancy({
    required this.id,
    required this.kind,
    this.featureRef,
    this.drawing,
    this.model,
    this.delta,
    this.tolerance,
    required this.status,
    required this.severity,
    required this.message,
    required this.reviewState,
  });

  factory Discrepancy.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return Discrepancy(
      id: r.asString(json['id']) ?? '',
      kind: r.asString(json['kind']) ?? '',
      featureRef: r.asString(json['feature_ref']),
      drawing: r.object(json['drawing']),
      model: r.object(json['model']),
      delta: json['delta'] == null ? null : r.toDoubleOr(json['delta']),
      tolerance: json['tolerance'] == null
          ? null
          : r.toDoubleOr(json['tolerance']),
      status: r.asString(json['status']) ?? '',
      severity: r.asString(json['severity']) ?? 'low',
      message: r.asString(json['message']) ?? '',
      reviewState: r.asString(json['review_state']) ?? 'raw',
    );
  }
}

class ComparisonDoc {
  final int matched;
  final int mismatched;
  final int drawingOnly;
  final int modelOnly;
  final int needsReview;
  final List<Discrepancy> discrepancies;
  final List<Warning> warnings;

  ComparisonDoc({
    required this.matched,
    required this.mismatched,
    required this.drawingOnly,
    required this.modelOnly,
    required this.needsReview,
    required this.discrepancies,
    required this.warnings,
  });

  factory ComparisonDoc.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return ComparisonDoc(
      matched: r.toIntOr(json['matched']),
      mismatched: r.toIntOr(json['mismatched']),
      drawingOnly: r.toIntOr(json['drawing_only']),
      modelOnly: r.toIntOr(json['model_only']),
      needsReview: r.toIntOr(json['needs_review']),
      discrepancies: r.list(
        json['discrepancies'],
        (v) => Discrepancy.fromJson(r.asMap(v)),
      ),
      warnings: r.list(json['warnings'], (v) => Warning.fromJson(r.asMap(v))),
    );
  }
}
