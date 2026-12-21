import 'package:jobeval/core/models/json.dart';
import 'package:jobeval/core/models/drawing.dart';
import 'package:jobeval/core/models/cad.dart';
import 'package:jobeval/core/models/quote.dart';
import 'package:jobeval/core/models/quote_identity.dart';

class WorkspaceSnapshot {
  final ProjectSummary project;
  final List<AssetSummary> assets;
  final RunState? activeRun;
  final DrawingDoc? drawing;
  final CadDoc? cad;
  final ComparisonDoc? comparison;
  final QuoteDoc? estimate;
  final ConfidenceDoc? confidence;
  final String? runEventsUrl;
  final DateTime? generatedAt;

  WorkspaceSnapshot({
    required this.project,
    required this.assets,
    this.activeRun,
    this.drawing,
    this.cad,
    this.comparison,
    this.estimate,
    this.confidence,
    this.runEventsUrl,
    this.generatedAt,
  });

  factory WorkspaceSnapshot.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return WorkspaceSnapshot(
      project: ProjectSummary.fromJson(
        r.required(json, 'project', (v) => r.asMap(v)),
      ),
      assets: r.list(json['assets'], (v) => AssetSummary.fromJson(r.asMap(v))),
      activeRun: r.optional(
        json,
        'active_run',
        (v) => RunState.fromJson(r.asMap(v)),
      ),
      drawing: r.optional(
        json,
        'drawing',
        (v) => DrawingDoc.fromJson(r.asMap(v)),
      ),
      cad: r.optional(json, 'cad', (v) => CadDoc.fromJson(r.asMap(v))),
      comparison: r.optional(
        json,
        'comparison',
        (v) => ComparisonDoc.fromJson(r.asMap(v)),
      ),
      estimate: r.optional(
        json,
        'estimate',
        (v) => QuoteDoc.fromJson(r.asMap(v)),
      ),
      confidence: r.optional(
        json,
        'confidence',
        (v) => ConfidenceDoc.fromJson(r.asMap(v)),
      ),
      runEventsUrl: r.asString(r.optional(json, 'run_events_url', (v) => v)),
      generatedAt: r.optional(
        json,
        'generated_at',
        (v) => DateTime.tryParse(r.asString(v) ?? ''),
      ),
    );
  }
}

class ProjectSummary {
  final String id;
  final String name;
  final String status;
  final DateTime? createdAt;
  ProjectSummary({
    required this.id,
    required this.name,
    required this.status,
    this.createdAt,
  });
  factory ProjectSummary.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return ProjectSummary(
      id: r.asString(r.required(json, 'id', (v) => v)) ?? '',
      name: r.asString(r.required(json, 'name', (v) => v)) ?? '',
      status: r.asString(r.required(json, 'status', (v) => v)) ?? '',
      createdAt: r.optional(
        json,
        'created_at',
        (v) => DateTime.tryParse(r.asString(v) ?? ''),
      ),
    );
  }
}

class AssetSummary {
  final String id;
  final String kind;
  final String originalName;
  final int sizeBytes;
  final String sha256;
  AssetSummary({
    required this.id,
    required this.kind,
    required this.originalName,
    required this.sizeBytes,
    required this.sha256,
  });
  factory AssetSummary.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return AssetSummary(
      id: r.asString(r.required(json, 'id', (v) => v)) ?? '',
      kind: r.asString(r.required(json, 'kind', (v) => v)) ?? '',
      originalName:
          r.asString(r.required(json, 'original_name', (v) => v)) ?? '',
      sizeBytes: r.toInt(r.required(json, 'size_bytes', (v) => v)),
      sha256: r.asString(r.required(json, 'sha256', (v) => v)) ?? '',
    );
  }
}

class RunState {
  final String id;
  final String status;
  final String stage;
  final double progress;
  final String? message;
  final String? errorCode;
  final String? errorMessage;
  final DateTime? startedAt;
  final DateTime? finishedAt;
  final String? basis;

  RunState({
    required this.id,
    required this.status,
    required this.stage,
    required this.progress,
    this.message,
    this.errorCode,
    this.errorMessage,
    this.startedAt,
    this.finishedAt,
    this.basis,
  });

  bool get isTerminal =>
      status == 'completed' ||
      status == 'partial' ||
      status == 'failed' ||
      status == 'cancelled';

  factory RunState.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    final error = r.optional(json, 'error', (v) => r.asMap(v));
    return RunState(
      id: r.asString(r.required(json, 'id', (v) => v)) ?? '',
      status: r.asString(r.required(json, 'status', (v) => v)) ?? '',
      stage: r.asString(r.required(json, 'stage', (v) => v)) ?? '',
      progress: r.toDouble(r.required(json, 'progress', (v) => v)),
      message: r.asString(r.optional(json, 'message', (v) => v)),
      errorCode: r.asString(error?['code']),
      errorMessage: r.asString(error?['message']),
      startedAt: r.optional(
        json,
        'started_at',
        (v) => DateTime.tryParse(r.asString(v) ?? ''),
      ),
      finishedAt: r.optional(
        json,
        'finished_at',
        (v) => DateTime.tryParse(r.asString(v) ?? ''),
      ),
      basis: r.asString(r.optional(json, 'basis', (v) => v)),
    );
  }
}

class IntakeResponse {
  final String projectId;
  final String runId;
  final List<AssetSummary> assets;
  final List<IgnoredFile> ignored;
  final String stream;
  IntakeResponse({
    required this.projectId,
    required this.runId,
    required this.assets,
    required this.ignored,
    required this.stream,
  });
  factory IntakeResponse.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return IntakeResponse(
      projectId: r.asString(r.required(json, 'project_id', (v) => v)) ?? '',
      runId: r.asString(r.required(json, 'run_id', (v) => v)) ?? '',
      assets: r.list(json['assets'], (v) => AssetSummary.fromJson(r.asMap(v))),
      ignored: r.list(json['ignored'], (v) => IgnoredFile.fromJson(r.asMap(v))),
      stream: r.asString(r.required(json, 'stream', (v) => v)) ?? '',
    );
  }
}

class IgnoredFile {
  final String name;
  final String reason;
  IgnoredFile({required this.name, required this.reason});
  factory IgnoredFile.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return IgnoredFile(
      name: r.asString(r.required(json, 'name', (v) => v)) ?? '',
      reason: r.asString(r.required(json, 'reason', (v) => v)) ?? '',
    );
  }
}

class ProjectList {
  final List<ProjectListItem> items;
  ProjectList({required this.items});
  factory ProjectList.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return ProjectList(
      items: r.list(json['items'], (v) => ProjectListItem.fromJson(r.asMap(v))),
    );
  }
}

class ProjectListItem {
  final String id;
  final String name;
  final String status;
  final DateTime? createdAt;

  /// Normalized metadata used by the quote rail. [name] always remains the
  /// untouched/raw project name.
  final String? partNumber;
  final String? poSuffix;
  final int? quantity;
  final List<String> assetNames;

  ProjectListItem({
    required this.id,
    required this.name,
    required this.status,
    this.createdAt,
    this.partNumber,
    this.poSuffix,
    this.quantity,
    this.assetNames = const [],
  });

  factory ProjectListItem.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    final name = r.asString(json['name']) ?? 'Untitled';
    final assets = r
        .list(json['assets'], (dynamic value) {
          if (value is String) return value;
          if (value is Map) {
            return r.asString(value['original_name']) ??
                r.asString(value['name']) ??
                '';
          }
          return '';
        })
        .where((value) => value.isNotEmpty)
        .toList();
    final inferred = QuoteIdentity.fromNames(name, assets);
    return ProjectListItem(
      id: r.asString(json['id']) ?? '',
      name: name,
      status: r.asString(json['status']) ?? 'idle',
      createdAt: r.optional(
        json,
        'created_at',
        (v) => DateTime.tryParse(r.asString(v) ?? ''),
      ),
      partNumber:
          r.asString(json['part_number']) ??
          r.asString(json['partNumber']) ??
          inferred.partNumber,
      poSuffix:
          r.asString(json['po_number']) ??
          r.asString(json['po_suffix']) ??
          r.asString(json['purchase_order']) ??
          inferred.poSuffix,
      quantity: json['quantity'] == null
          ? inferred.quantity
          : r.toIntOr(json['quantity']),
      assetNames: assets,
    );
  }
}

class EstimateRequest {
  final int quantity;
  final List<String>? includedLineIds;
  final List<String>? includedOperationIds;
  final QuoteOverrides? overrides;

  EstimateRequest({
    required this.quantity,
    this.includedLineIds,
    this.includedOperationIds,
    this.overrides,
  });

  Map<String, dynamic> toJson() => {
    'quantity': quantity,
    if (includedLineIds != null) 'included_line_ids': includedLineIds,
    if (includedOperationIds != null)
      'included_operation_ids': includedOperationIds,
    if (overrides != null && !overrides!.isEmpty)
      'overrides': overrides!.toJson(),
  };
}

class MaterialOverride {
  final String? name;
  final double? densityKgM3;
  final double? pricePerKg;

  const MaterialOverride({this.name, this.densityKgM3, this.pricePerKg});

  bool get isEmpty => name == null && densityKgM3 == null && pricePerKg == null;

  Map<String, dynamic> toJson() => {
    if (name != null) 'name': name,
    if (densityKgM3 != null) 'density_kg_m3': densityKgM3,
    if (pricePerKg != null) 'price_per_kg': pricePerKg,
  };

  MaterialOverride copyWith({
    String? name,
    double? densityKgM3,
    double? pricePerKg,
  }) {
    return MaterialOverride(
      name: name ?? this.name,
      densityKgM3: densityKgM3 ?? this.densityKgM3,
      pricePerKg: pricePerKg ?? this.pricePerKg,
    );
  }
}

class EnvelopeOverride {
  final double? x;
  final double? y;
  final double? z;

  const EnvelopeOverride({this.x, this.y, this.z});

  bool get isEmpty => x == null && y == null && z == null;

  Map<String, dynamic> toJson() => {
    if (x != null) 'x': x,
    if (y != null) 'y': y,
    if (z != null) 'z': z,
  };

  EnvelopeOverride copyWith({double? x, double? y, double? z}) {
    return EnvelopeOverride(x: x ?? this.x, y: y ?? this.y, z: z ?? this.z);
  }
}

class ToleranceOverride {
  final double? linearMm;
  final double? angularDeg;

  const ToleranceOverride({this.linearMm, this.angularDeg});

  bool get isEmpty => linearMm == null && angularDeg == null;

  Map<String, dynamic> toJson() => {
    if (linearMm != null) 'linear_mm': linearMm,
    if (angularDeg != null) 'angular_deg': angularDeg,
  };

  ToleranceOverride copyWith({double? linearMm, double? angularDeg}) {
    return ToleranceOverride(
      linearMm: linearMm ?? this.linearMm,
      angularDeg: angularDeg ?? this.angularDeg,
    );
  }
}

class QuoteOverrides {
  final MaterialOverride? material;
  final EnvelopeOverride? envelope;
  final ToleranceOverride? tolerance;

  const QuoteOverrides({this.material, this.envelope, this.tolerance});

  bool get isEmpty => material == null && envelope == null && tolerance == null;

  Map<String, dynamic> toJson() => {
    if (material != null && !material!.isEmpty) 'material': material!.toJson(),
    if (envelope != null && !envelope!.isEmpty) 'envelope': envelope!.toJson(),
    if (tolerance != null && !tolerance!.isEmpty)
      'tolerance': tolerance!.toJson(),
  };

  QuoteOverrides copyWith({
    MaterialOverride? material,
    EnvelopeOverride? envelope,
    ToleranceOverride? tolerance,
  }) {
    return QuoteOverrides(
      material: material ?? this.material,
      envelope: envelope ?? this.envelope,
      tolerance: tolerance ?? this.tolerance,
    );
  }
}

class ReestimateResponse {
  final QuoteDoc estimate;
  final ConfidenceDoc? confidence;
  ReestimateResponse({required this.estimate, this.confidence});
  factory ReestimateResponse.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return ReestimateResponse(
      estimate: QuoteDoc.fromJson(
        r.required(json, 'estimate', (v) => r.asMap(v)),
      ),
      confidence: r.optional(
        json,
        'confidence',
        (v) => ConfidenceDoc.fromJson(r.asMap(v)),
      ),
    );
  }
}

class RunView {
  final String id;
  final String projectId;
  final String status;
  final String stage;
  final double progress;
  final String? message;
  final String? errorCode;
  final String? errorMessage;
  final DateTime? startedAt;
  final DateTime? finishedAt;
  final Map<String, dynamic> options;

  RunView({
    required this.id,
    required this.projectId,
    required this.status,
    required this.stage,
    required this.progress,
    this.message,
    this.errorCode,
    this.errorMessage,
    this.startedAt,
    this.finishedAt,
    this.options = const {},
  });

  bool get isTerminal =>
      status == 'completed' ||
      status == 'partial' ||
      status == 'failed' ||
      status == 'cancelled';

  factory RunView.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return RunView(
      id: r.asString(r.required(json, 'id', (v) => v)) ?? '',
      projectId: r.asString(r.required(json, 'project_id', (v) => v)) ?? '',
      status: r.asString(r.required(json, 'status', (v) => v)) ?? '',
      stage: r.asString(r.required(json, 'stage', (v) => v)) ?? '',
      progress: r.toDouble(r.required(json, 'progress', (v) => v)),
      message: r.asString(r.optional(json, 'message', (v) => v)),
      errorCode: r.asString(r.optional(json, 'error_code', (v) => v)),
      errorMessage: r.asString(r.optional(json, 'error_message', (v) => v)),
      startedAt: r.optional(
        json,
        'started_at',
        (v) => DateTime.tryParse(r.asString(v) ?? ''),
      ),
      finishedAt: r.optional(
        json,
        'finished_at',
        (v) => DateTime.tryParse(r.asString(v) ?? ''),
      ),
      options:
          r.optional(json, 'options', (v) => Map<String, dynamic>.from(v)) ??
          {},
    );
  }
}

class RunEventItem {
  final int seq;
  final String ts;
  final String type;
  final String level;
  final Map<String, dynamic> payload;
  RunEventItem({
    required this.seq,
    required this.ts,
    required this.type,
    required this.level,
    required this.payload,
  });
  factory RunEventItem.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return RunEventItem(
      seq: r.toInt(r.required(json, 'seq', (v) => v)),
      ts: r.asString(r.required(json, 'ts', (v) => v)) ?? '',
      type: r.asString(r.required(json, 'type', (v) => v)) ?? '',
      level: r.asString(r.required(json, 'level', (v) => v)) ?? '',
      payload:
          r.optional(json, 'payload', (v) => Map<String, dynamic>.from(v)) ??
          {},
    );
  }
}
