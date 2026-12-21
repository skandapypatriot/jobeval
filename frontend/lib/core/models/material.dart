/// A selectable material with the physical properties needed by the estimator.
///
/// Density and price are stored per material so a quote can switch the part
/// material without editing global shop settings. The built-in entries mirror
/// the backend pricing catalog; custom entries are added from the material
/// picker while quoting.
class MaterialPreset {
  final String name;
  final double densityKgM3;
  final double pricePerKg;
  final bool isCustom;

  const MaterialPreset({
    required this.name,
    required this.densityKgM3,
    required this.pricePerKg,
    this.isCustom = false,
  });

  factory MaterialPreset.fromJson(Map<String, dynamic> json) {
    final name = json['name'];
    final density = json['density_kg_m3'];
    final price = json['price_per_kg'];
    final parsedDensity = density is num
        ? density.toDouble()
        : double.tryParse('$density');
    final parsedPrice = price is num
        ? price.toDouble()
        : double.tryParse('$price');
    if (name is! String ||
        name.trim().isEmpty ||
        parsedDensity == null ||
        parsedDensity <= 0 ||
        parsedPrice == null ||
        parsedPrice < 0) {
      throw const FormatException('Invalid material preset');
    }
    return MaterialPreset(
      name: name.trim(),
      densityKgM3: parsedDensity,
      pricePerKg: parsedPrice,
      isCustom: json['is_custom'] == true,
    );
  }

  static MaterialPreset? tryFromJson(dynamic value) {
    if (value is! Map) return null;
    try {
      return MaterialPreset.fromJson(Map<String, dynamic>.from(value));
    } catch (_) {
      return null;
    }
  }

  Map<String, dynamic> toJson() => {
    'name': name,
    'density_kg_m3': densityKgM3,
    'price_per_kg': pricePerKg,
    'is_custom': isCustom,
  };

  MaterialPreset copyWith({
    String? name,
    double? densityKgM3,
    double? pricePerKg,
    bool? isCustom,
  }) {
    return MaterialPreset(
      name: name ?? this.name,
      densityKgM3: densityKgM3 ?? this.densityKgM3,
      pricePerKg: pricePerKg ?? this.pricePerKg,
      isCustom: isCustom ?? this.isCustom,
    );
  }
}

const List<MaterialPreset> defaultMaterialCatalog = [
  MaterialPreset(name: 'Aluminum 6061', densityKgM3: 2700, pricePerKg: 420),
  MaterialPreset(name: 'Mild Steel', densityKgM3: 7850, pricePerKg: 95),
  MaterialPreset(
    name: 'Stainless Steel 304',
    densityKgM3: 8000,
    pricePerKg: 320,
  ),
  MaterialPreset(
    name: 'Stainless Steel 316',
    densityKgM3: 8000,
    pricePerKg: 420,
  ),
  MaterialPreset(name: 'Brass', densityKgM3: 8500, pricePerKg: 650),
  MaterialPreset(name: 'Copper', densityKgM3: 8960, pricePerKg: 900),
  MaterialPreset(name: 'Titanium Grade 5', densityKgM3: 4430, pricePerKg: 1250),
  MaterialPreset(name: 'Tool Steel', densityKgM3: 7850, pricePerKg: 180),
];
