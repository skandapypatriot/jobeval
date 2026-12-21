/// Small, dependency-free helpers for reading loosely typed API payloads.
///
/// The workspace aggregate is intentionally treated as an evolving contract:
/// missing optional values must not make the whole quote unusable.
class JsonReader {
  T required<T>(
    Map<String, dynamic> map,
    String key,
    T Function(dynamic) decode,
  ) {
    if (!map.containsKey(key)) {
      assert(false, 'Missing required key "$key" in $map');
      throw StateError('Missing required key "$key"');
    }
    return decode(map[key]);
  }

  T? optional<T>(
    Map<String, dynamic> map,
    String key,
    T? Function(dynamic) decode,
  ) {
    if (!map.containsKey(key) || map[key] == null) return null;
    return decode(map[key]);
  }

  List<T> list<T>(dynamic value, T Function(dynamic) decode) {
    if (value == null) return const [];
    if (value is! List) return const [];
    return value.map(decode).toList();
  }

  Map<String, dynamic>? object(dynamic value) {
    if (value == null || value is! Map) return null;
    return Map<String, dynamic>.from(value);
  }

  Map<String, dynamic> asMap(dynamic v) => Map<String, dynamic>.from(v as Map);

  String? asString(dynamic v) {
    if (v == null) return null;
    if (v is String) return v;
    return v.toString();
  }

  double toDouble(dynamic v) =>
      (v is num) ? v.toDouble() : double.parse(v.toString());

  int toInt(dynamic v) => (v is num) ? v.toInt() : int.parse(v.toString());

  bool toBool(dynamic v) => v == true;

  double toDoubleOr(dynamic value, {double fallback = 0}) {
    if (value == null) return fallback;
    if (value is num) return value.toDouble();
    return double.tryParse(value.toString()) ?? fallback;
  }

  int toIntOr(dynamic value, {int fallback = 0}) {
    if (value == null) return fallback;
    if (value is num) return value.toInt();
    return int.tryParse(value.toString()) ?? fallback;
  }

  bool toBoolOr(dynamic value, {bool fallback = false}) {
    if (value == null) return fallback;
    if (value is bool) return value;
    if (value is num) return value != 0;
    final normalized = value.toString().trim().toLowerCase();
    if (normalized == 'true' || normalized == 'yes' || normalized == '1') {
      return true;
    }
    if (normalized == 'false' || normalized == 'no' || normalized == '0') {
      return false;
    }
    return fallback;
  }
}
