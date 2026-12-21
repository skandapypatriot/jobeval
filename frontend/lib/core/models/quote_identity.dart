/// Best-effort identity extracted from a project or asset name.
///
/// The original project name is never replaced; this value is only used to
/// group and label quotes in the project rail.
class QuoteIdentity {
  final String? partNumber;
  final String? poSuffix;
  final int? quantity;
  final String sourceName;

  const QuoteIdentity({
    this.partNumber,
    this.poSuffix,
    this.quantity,
    required this.sourceName,
  });

  factory QuoteIdentity.fromNames(
    String projectName, [
    Iterable<String> assetNames = const [],
  ]) {
    final names = [projectName, ...assetNames];
    return QuoteIdentity(
      partNumber: _partNumber(names),
      poSuffix: _poSuffix(names, _partNumber(names)),
      quantity: _quantity(names),
      sourceName: projectName,
    );
  }

  static String? _partNumber(List<String> names) {
    for (final name in names) {
      final upper = name.toUpperCase();

      // Handles compact engineering names such as "R2W P4113".
      final combined = RegExp(r'\b([A-Z]{1,5}\d{1,5}\s+[A-Z]{0,3}\d{2,8})\b')
          .firstMatch(upper)
          ?.group(1);
      if (combined != null) return _clean(combined);

      final labeled = RegExp(
        r'\b(?:PART\s*(?:NO\.?|NUMBER)?|P\s*\/?\s*N)\s*[:#._-]?\s*([A-Z0-9][A-Z0-9._/-]{1,30})',
      ).firstMatch(upper)?.group(1);
      if (labeled != null) {
        final value = _clean(labeled);
        if (value != null) return value;
      }

      final compact = RegExp(r'(?<![A-Z0-9])([A-Z]{1,4}\d{3,8})(?![A-Z0-9])')
          .firstMatch(upper)
          ?.group(1);
      if (compact != null) return _clean(compact);
    }
    return null;
  }

  static String? _poSuffix(List<String> names, String? partNumber) {
    for (final name in names) {
      final upper = name.toUpperCase();
      final labeled = RegExp(
        r'\b(?:PURCHASE\s*ORDER|P\s*\/?\s*O|PO)\s*[:#._-]?\s*([A-Z0-9][A-Z0-9/-]{2,30})',
      ).firstMatch(upper)?.group(1);
      if (labeled != null) {
        final value = _clean(labeled);
        if (value != null) return value;
      }
    }

    for (final name in names) {
      final candidates = RegExp(
        r'(?<![A-Z0-9])(?=[A-Z0-9-]{5,}(?![A-Z0-9-]))(?=[A-Z0-9-]*[A-Z])(?=[A-Z0-9-]*\d)[A-Z0-9]+(?:-[A-Z0-9]+)*(?![A-Z0-9-])',
      ).allMatches(name.toUpperCase()).map((match) => match.group(0)!).toList();
      for (final candidate in candidates.reversed) {
        if (partNumber != null &&
            (candidate == partNumber.toUpperCase() ||
                partNumber.toUpperCase().contains(candidate))) {
          continue;
        }
        return _clean(candidate);
      }
    }
    return null;
  }

  static int? _quantity(List<String> names) {
    for (final name in names) {
      final match = RegExp(
        r'\b(?:QTY|QUANTITY)\s*[:#._-]?\s*(\d{1,6})\b',
        caseSensitive: false,
      ).firstMatch(name);
      if (match != null) return int.tryParse(match.group(1)!);
    }
    return null;
  }

  static String? _clean(String value) {
    final cleaned = value
        .trim()
        .replaceAll(RegExp(r'[\s._/-]+$'), '')
        .replaceAll(RegExp(r'^[\s._/-]+'), '');
    return cleaned.isEmpty ? null : cleaned;
  }
}
