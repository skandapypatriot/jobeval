import 'package:jobeval/core/models/json.dart';

class SettingsModel {
  final PricingSettings pricing;
  final MaterialSettings material;
  final AiSettings ai;
  final AdvancedSettings advanced;
  final DateTime? updatedAt;
  SettingsModel({
    required this.pricing,
    required this.material,
    required this.ai,
    required this.advanced,
    this.updatedAt,
  });
  factory SettingsModel.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return SettingsModel(
      pricing: PricingSettings.fromJson(
        r.required(json, 'pricing', (v) => r.asMap(v)),
      ),
      material: MaterialSettings.fromJson(
        r.required(json, 'material', (v) => r.asMap(v)),
      ),
      ai: AiSettings.fromJson(r.required(json, 'ai', (v) => r.asMap(v))),
      advanced: AdvancedSettings.fromJson(
        r.required(json, 'advanced', (v) => r.asMap(v)),
      ),
      updatedAt: r.optional(
        json,
        'updated_at',
        (v) => DateTime.tryParse(r.asString(v) ?? ''),
      ),
    );
  }
  Map<String, dynamic> toJson() => {
    'pricing': pricing.toJson(),
    'material': material.toJson(),
    'ai': ai.toJson(),
    'advanced': advanced.toJson(),
  };
}

class PricingSettings {
  final String currency;
  final RatesModel rates;
  final double overheadPercent;
  final double marginPercent;
  final double contingencyPercent;
  final double taxPercent;
  PricingSettings({
    required this.currency,
    required this.rates,
    required this.overheadPercent,
    required this.marginPercent,
    required this.contingencyPercent,
    required this.taxPercent,
  });
  factory PricingSettings.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return PricingSettings(
      currency: r.asString(r.required(json, 'currency', (v) => v)) ?? '',
      rates: RatesModel.fromJson(r.required(json, 'rates', (v) => r.asMap(v))),
      overheadPercent: r.toDouble(
        r.required(json, 'overhead_percent', (v) => v),
      ),
      marginPercent: r.toDouble(r.required(json, 'margin_percent', (v) => v)),
      contingencyPercent: r.toDouble(
        r.required(json, 'contingency_percent', (v) => v),
      ),
      taxPercent: r.toDouble(r.required(json, 'tax_percent', (v) => v)),
    );
  }
  Map<String, dynamic> toJson() => {
    'currency': currency,
    'rates': rates.toJson(),
    'overhead_percent': overheadPercent,
    'margin_percent': marginPercent,
    'contingency_percent': contingencyPercent,
    'tax_percent': taxPercent,
  };
}

class RatesModel {
  final double machine;
  final double labor;
  final double setup;
  final double toolChange;
  final double programming;
  final double inspection;
  final double finishing;
  final double deburr;
  RatesModel({
    required this.machine,
    required this.labor,
    required this.setup,
    required this.toolChange,
    required this.programming,
    required this.inspection,
    required this.finishing,
    required this.deburr,
  });
  factory RatesModel.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return RatesModel(
      machine: r.toDouble(r.required(json, 'machine', (v) => v)),
      labor: r.toDouble(r.required(json, 'labor', (v) => v)),
      setup: r.toDouble(r.required(json, 'setup', (v) => v)),
      toolChange: r.toDouble(r.required(json, 'tool_change', (v) => v)),
      programming: r.toDouble(r.required(json, 'programming', (v) => v)),
      inspection: r.toDouble(r.required(json, 'inspection', (v) => v)),
      finishing: r.toDouble(r.required(json, 'finishing', (v) => v)),
      deburr: r.toDouble(r.required(json, 'deburr', (v) => v)),
    );
  }
  Map<String, dynamic> toJson() => {
    'machine': machine,
    'labor': labor,
    'setup': setup,
    'tool_change': toolChange,
    'programming': programming,
    'inspection': inspection,
    'finishing': finishing,
    'deburr': deburr,
  };
}

class MaterialSettings {
  final String name;
  final double densityKgM3;
  final double? pricePerKg;
  final AllowancesModel allowancesMm;
  MaterialSettings({
    required this.name,
    required this.densityKgM3,
    this.pricePerKg,
    required this.allowancesMm,
  });
  factory MaterialSettings.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return MaterialSettings(
      name: r.asString(r.required(json, 'name', (v) => v)) ?? '',
      densityKgM3: r.toDouble(r.required(json, 'density_kg_m3', (v) => v)),
      pricePerKg: r.optional(json, 'price_per_kg', (v) => r.toDouble(v)),
      allowancesMm: AllowancesModel.fromJson(
        r.required(json, 'allowances_mm', (v) => r.asMap(v)),
      ),
    );
  }
  Map<String, dynamic> toJson() => {
    'name': name,
    'density_kg_m3': densityKgM3,
    'price_per_kg': pricePerKg,
    'allowances_mm': allowancesMm.toJson(),
  };
}

class AllowancesModel {
  final double x;
  final double y;
  final double z;
  AllowancesModel({required this.x, required this.y, required this.z});
  factory AllowancesModel.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return AllowancesModel(
      x: r.toDouble(r.required(json, 'x', (v) => v)),
      y: r.toDouble(r.required(json, 'y', (v) => v)),
      z: r.toDouble(r.required(json, 'z', (v) => v)),
    );
  }
  Map<String, dynamic> toJson() => {'x': x, 'y': y, 'z': z};
}

class AiSettings {
  final String provider;
  final String model;
  final String baseUrl;
  final String? apiKey;
  final bool apiKeyConfigured;
  final int timeoutS;
  final int maxRetries;
  final String vlmPolicy;
  final int maxPages;
  final int pageDpi;
  final int maxConcurrency;
  AiSettings({
    required this.provider,
    required this.model,
    required this.baseUrl,
    this.apiKey,
    required this.apiKeyConfigured,
    required this.timeoutS,
    required this.maxRetries,
    required this.vlmPolicy,
    required this.maxPages,
    required this.pageDpi,
    required this.maxConcurrency,
  });
  factory AiSettings.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return AiSettings(
      provider: r.asString(r.required(json, 'provider', (v) => v)) ?? '',
      model: r.asString(r.required(json, 'model', (v) => v)) ?? '',
      baseUrl: r.asString(r.required(json, 'base_url', (v) => v)) ?? '',
      apiKey: r.asString(r.optional(json, 'api_key', (v) => v)),
      apiKeyConfigured: r.toBool(
        r.required(json, 'api_key_configured', (v) => v),
      ),
      timeoutS: r.toInt(r.required(json, 'timeout_s', (v) => v)),
      maxRetries: r.toInt(r.required(json, 'max_retries', (v) => v)),
      vlmPolicy: r.asString(r.required(json, 'vlm_policy', (v) => v)) ?? '',
      maxPages: r.toInt(r.required(json, 'max_pages', (v) => v)),
      pageDpi: r.toInt(r.required(json, 'page_dpi', (v) => v)),
      maxConcurrency: r.toInt(r.required(json, 'max_concurrency', (v) => v)),
    );
  }
  Map<String, dynamic> toJson() => {
    'provider': provider,
    'model': model,
    'base_url': baseUrl,
    if (apiKey != null) 'api_key': apiKey,
    'api_key_configured': apiKeyConfigured,
    'timeout_s': timeoutS,
    'max_retries': maxRetries,
    'vlm_policy': vlmPolicy,
    'max_pages': maxPages,
    'page_dpi': pageDpi,
    'max_concurrency': maxConcurrency,
  };
}

class AdvancedSettings {
  final String displayUnits;
  final double minFeatureConfidence;
  final double meshDeflection;
  final double meshAngle;
  final String logVerbosity;
  AdvancedSettings({
    required this.displayUnits,
    required this.minFeatureConfidence,
    required this.meshDeflection,
    required this.meshAngle,
    required this.logVerbosity,
  });
  factory AdvancedSettings.fromJson(Map<String, dynamic> json) {
    final r = JsonReader();
    return AdvancedSettings(
      displayUnits:
          r.asString(r.required(json, 'display_units', (v) => v)) ?? '',
      minFeatureConfidence: r.toDouble(
        r.required(json, 'min_feature_confidence', (v) => v),
      ),
      meshDeflection: r.toDouble(r.required(json, 'mesh_deflection', (v) => v)),
      meshAngle: r.toDouble(r.required(json, 'mesh_angle', (v) => v)),
      logVerbosity:
          r.asString(r.required(json, 'log_verbosity', (v) => v)) ?? '',
    );
  }
  Map<String, dynamic> toJson() => {
    'display_units': displayUnits,
    'min_feature_confidence': minFeatureConfidence,
    'mesh_deflection': meshDeflection,
    'mesh_angle': meshAngle,
    'log_verbosity': logVerbosity,
  };
}

class SettingsUpdate {
  final PricingSettings? pricing;
  final MaterialSettings? material;
  final AiSettings? ai;
  final AdvancedSettings? advanced;
  SettingsUpdate({this.pricing, this.material, this.ai, this.advanced});
  Map<String, dynamic> toJson() => {
    if (pricing != null) 'pricing': pricing!.toJson(),
    if (material != null) 'material': material!.toJson(),
    if (ai != null) 'ai': ai!.toJson(),
    if (advanced != null) 'advanced': advanced!.toJson(),
  };
}
