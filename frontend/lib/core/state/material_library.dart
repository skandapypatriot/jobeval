import 'dart:convert';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:jobeval/core/models/material.dart';
import 'package:jobeval/core/utils/material_storage.dart';

/// Session/browser-persisted material library used by the quote material
/// picker. Saving an entry updates it in place by case-insensitive name.
class MaterialLibraryController extends StateNotifier<List<MaterialPreset>> {
  MaterialLibraryController({List<MaterialPreset>? initial})
    : super(initial ?? _loadInitial());

  static List<MaterialPreset> _loadInitial() {
    final raw = readMaterialLibraryJson();
    if (raw == null || raw.isEmpty) return defaultMaterialCatalog;
    try {
      final decoded = jsonDecode(raw);
      if (decoded is! List) return defaultMaterialCatalog;
      final loaded = <MaterialPreset>[];
      final seen = <String>{};
      for (final item in decoded) {
        final preset = MaterialPreset.tryFromJson(item);
        if (preset == null) continue;
        if (!seen.add(preset.name.toLowerCase())) continue;
        loaded.add(preset);
      }
      if (loaded.isEmpty) return defaultMaterialCatalog;
      for (final preset in defaultMaterialCatalog) {
        if (seen.add(preset.name.toLowerCase())) {
          loaded.add(preset);
        }
      }
      return List.unmodifiable(loaded);
    } catch (_) {
      return defaultMaterialCatalog;
    }
  }

  void save(MaterialPreset material) {
    final name = material.name.trim();
    if (name.isEmpty || material.densityKgM3 <= 0 || material.pricePerKg < 0) {
      return;
    }
    final entry = MaterialPreset(
      name: name,
      densityKgM3: material.densityKgM3,
      pricePerKg: material.pricePerKg,
      isCustom: true,
    );
    final next = [...state];
    final index = next.indexWhere(
      (item) => item.name.toLowerCase() == name.toLowerCase(),
    );
    if (index >= 0) {
      next[index] = entry;
    } else {
      next.add(entry);
    }
    state = List.unmodifiable(next);
    _persist();
  }

  void _persist() {
    try {
      writeMaterialLibraryJson(
        jsonEncode([for (final material in state) material.toJson()]),
      );
    } catch (_) {
      // The in-memory library remains usable when persistence fails.
    }
  }
}

final materialLibraryProvider =
    StateNotifierProvider<MaterialLibraryController, List<MaterialPreset>>(
      (ref) => MaterialLibraryController(),
    );
