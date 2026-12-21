import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:jobeval/core/models/cad.dart';
import 'package:jobeval/core/models/drawing.dart';
import 'package:jobeval/core/models/material.dart';
import 'package:jobeval/core/models/quote.dart';
import 'package:jobeval/core/models/settings.dart';
import 'package:jobeval/core/models/workspace.dart';
import 'package:jobeval/features/workspace/widgets/material_picker_sheet.dart';
import 'package:jobeval/theme/liquid_glass.dart';
import 'package:jobeval/theme/workspace_tokens.dart';
import 'package:jobeval/widgets/glass/glass_widgets.dart';

/// Editable quote assumptions presented as compact specification pills.
class SpecPillBar extends StatefulWidget {
  final QuoteDoc estimate;
  final DrawingDoc? drawing;
  final CadDoc? cad;
  final SettingsModel? settings;
  final MaterialOverride? materialOverride;
  final List<MaterialPreset> materials;
  final ValueChanged<MaterialPreset>? onSaveMaterial;
  final Future<void> Function(int quantity) onQuantityChanged;
  final Future<void> Function(MaterialOverride material) onMaterialChanged;
  final Future<void> Function(EnvelopeOverride envelope) onEnvelopeChanged;
  final Future<void> Function(ToleranceOverride tolerance) onToleranceChanged;

  const SpecPillBar({
    super.key,
    required this.estimate,
    this.drawing,
    this.cad,
    this.settings,
    this.materialOverride,
    this.materials = defaultMaterialCatalog,
    this.onSaveMaterial,
    required this.onQuantityChanged,
    required this.onMaterialChanged,
    required this.onEnvelopeChanged,
    required this.onToleranceChanged,
  });

  @override
  SpecPillBarState createState() => SpecPillBarState();
}

class SpecPillBarState extends State<SpecPillBar> {
  Future<void> editMaterial() => _editMaterial();

  Future<void> editEnvelope() => _editEnvelope();

  Future<void> editQuantity() => _editQuantity();

  Future<void> editTolerance() => _editTolerance();

  Future<void> _editQuantity() async {
    final controller = TextEditingController(
      text: widget.estimate.quantity.toString(),
    );
    final value = await _showDialog<int>(
      title: 'Batch quantity',
      body: TextField(
        key: const Key('quantity-input'),
        controller: controller,
        autofocus: true,
        keyboardType: TextInputType.number,
        inputFormatters: [FilteringTextInputFormatter.digitsOnly],
        decoration: const InputDecoration(
          labelText: 'Quantity',
          suffixText: 'pcs',
        ),
        onSubmitted: (_) {
          final parsed = int.tryParse(controller.text);
          if (parsed != null && parsed > 0) Navigator.pop(context, parsed);
        },
      ),
      confirmLabel: 'Recalculate',
      resultBuilder: () => int.tryParse(controller.text) ?? 0,
    );
    // Capture the parsed quantity before the dialog controller is disposed.
    final parsedQuantity = int.tryParse(controller.text);
    await _waitForDialogExit();
    controller.dispose();
    final quantity = (value != null && value > 0) ? value : parsedQuantity;
    if (quantity != null && quantity > 0 && quantity <= 100000) {
      await widget.onQuantityChanged(quantity);
    }
  }

  Future<void> _editMaterial() async {
    final selection = await showModalBottomSheet<MaterialPreset>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      backgroundColor: Colors.transparent,
      constraints: const BoxConstraints(maxWidth: 620),
      sheetAnimationStyle: const AnimationStyle(
        duration: Duration(milliseconds: 280),
        reverseDuration: Duration(milliseconds: 200),
      ),
      builder: (sheetContext) => MaterialPickerSheet(
        initialName: _materialName,
        initialDensity: _materialDensity,
        initialPrice: _materialPrice,
        currency: widget.estimate.currency,
        materials: widget.materials,
        onSaveMaterial: widget.onSaveMaterial,
      ),
    );
    if (selection == null) return;
    await widget.onMaterialChanged(
      MaterialOverride(
        name: selection.name,
        densityKgM3: selection.densityKgM3,
        pricePerKg: selection.pricePerKg,
      ),
    );
  }

  Future<void> _editEnvelope() async {
    final xController = TextEditingController(text: _format(_envelopeX));
    final yController = TextEditingController(text: _format(_envelopeY));
    final zController = TextEditingController(text: _format(_envelopeZ));
    final value = await _showDialog<EnvelopeOverride>(
      title: 'Envelope override',
      body: Row(
        children: [
          Expanded(
            child: TextField(
              key: const Key('envelope-x-input'),
              controller: xController,
              keyboardType: const TextInputType.numberWithOptions(
                decimal: true,
              ),
              decoration: const InputDecoration(
                labelText: 'X',
                suffixText: 'mm',
              ),
            ),
          ),
          const SizedBox(width: 8),
          Expanded(
            child: TextField(
              key: const Key('envelope-y-input'),
              controller: yController,
              keyboardType: const TextInputType.numberWithOptions(
                decimal: true,
              ),
              decoration: const InputDecoration(
                labelText: 'Y',
                suffixText: 'mm',
              ),
            ),
          ),
          const SizedBox(width: 8),
          Expanded(
            child: TextField(
              key: const Key('envelope-z-input'),
              controller: zController,
              keyboardType: const TextInputType.numberWithOptions(
                decimal: true,
              ),
              decoration: const InputDecoration(
                labelText: 'Z',
                suffixText: 'mm',
              ),
            ),
          ),
        ],
      ),
      confirmLabel: 'Apply & recalculate',
      resultBuilder: () => const EnvelopeOverride(),
    );
    // Capture the edited values before the dialog controllers are disposed.
    final x = double.tryParse(xController.text);

    final y = double.tryParse(yController.text);
    final z = double.tryParse(zController.text);
    await _waitForDialogExit();
    xController.dispose();
    yController.dispose();
    zController.dispose();
    if (value != null &&
        x != null &&
        y != null &&
        z != null &&
        x > 0 &&
        y > 0 &&
        z > 0) {
      await widget.onEnvelopeChanged(EnvelopeOverride(x: x, y: y, z: z));
    }
  }

  Future<void> _editTolerance() async {
    final linearController = TextEditingController(
      text: _format(_linearTolerance),
    );
    final angularController = TextEditingController(
      text: _format(_angularTolerance),
    );
    final value = await _showDialog<ToleranceOverride>(
      title: 'Tolerance override',
      body: Row(
        children: [
          Expanded(
            child: TextField(
              key: const Key('tolerance-linear-input'),
              controller: linearController,
              keyboardType: const TextInputType.numberWithOptions(
                decimal: true,
              ),
              decoration: const InputDecoration(
                labelText: 'Linear',
                suffixText: 'mm',
              ),
            ),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: TextField(
              key: const Key('tolerance-angular-input'),
              controller: angularController,
              keyboardType: const TextInputType.numberWithOptions(
                decimal: true,
              ),
              decoration: const InputDecoration(
                labelText: 'Angular',
                suffixText: '°',
              ),
            ),
          ),
        ],
      ),
      confirmLabel: 'Apply & recalculate',
      resultBuilder: () => const ToleranceOverride(),
    );
    // Capture the edited values before the dialog controllers are disposed.
    final linear = double.tryParse(linearController.text);
    final angular = double.tryParse(angularController.text);
    await _waitForDialogExit();
    linearController.dispose();
    angularController.dispose();
    if (value != null &&
        linear != null &&
        angular != null &&
        linear >= 0 &&
        angular >= 0) {
      await widget.onToleranceChanged(
        ToleranceOverride(linearMm: linear, angularDeg: angular),
      );
    }
  }

  Future<void> _waitForDialogExit() {
    // Keep the text controllers alive until the dialog's reverse transition
    // has removed the fields from the tree.
    return Future<void>.delayed(const Duration(milliseconds: 260));
  }

  Future<T?> _showDialog<T>({
    required String title,
    required Widget body,
    required String confirmLabel,
    required T Function() resultBuilder,
  }) {
    return showDialog<T>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: Text(title),
        content: SizedBox(width: 420, child: body),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext),
            child: const Text('Cancel'),
          ),
          FilledButton(
            key: const Key('spec-dialog-confirm'),
            onPressed: () => Navigator.pop(dialogContext, resultBuilder()),
            child: Text(confirmLabel),
          ),
        ],
      ),
    );
  }

  String _format(double? value) {
    if (value == null) return '';
    if (value == value.roundToDouble()) return value.toStringAsFixed(0);
    return value.toString();
  }

  String get _materialName {
    final overrideName = widget.materialOverride?.name?.trim();
    if (overrideName != null && overrideName.isNotEmpty) return overrideName;
    final material = widget.drawing?.titleBlock.material;
    if (material != null && material.trim().isNotEmpty) return material;
    final materials = widget.drawing?.materials ?? const <String>[];
    if (materials.isNotEmpty) return materials.first;
    return widget.settings?.material.name ?? 'Aluminum 6061';
  }

  double get _materialDensity =>
      widget.materialOverride?.densityKgM3 ??
      widget.settings?.material.densityKgM3 ??
      2700;

  double get _materialPrice =>
      widget.materialOverride?.pricePerKg ??
      widget.settings?.material.pricePerKg ??
      420;

  String get _currencySymbol =>
      widget.estimate.currency == 'INR' ? '₹' : widget.estimate.currency;

  double? get _envelopeX =>
      widget.cad?.geometry.x ??
      _drawingEnvelopeDimension('x') ??
      _bboxDimension('x');

  double? get _envelopeY =>
      widget.cad?.geometry.y ??
      _drawingEnvelopeDimension('y') ??
      _bboxDimension('y');

  double? get _envelopeZ =>
      widget.cad?.geometry.z ??
      _drawingEnvelopeDimension('z') ??
      _bboxDimension('z');

  double? _drawingEnvelopeDimension(String axis) {
    final envelope = widget.drawing?.envelope ?? const <String, dynamic>{};
    final overall = envelope['overall_size'];
    if (overall is Map && overall[axis] is num) {
      return (overall[axis] as num).toDouble();
    }
    if (envelope[axis] is num) return (envelope[axis] as num).toDouble();
    return null;
  }

  double? _bboxDimension(String axis) {
    final bbox = widget.cad?.bbox;
    if (bbox == null) return null;
    final size = bbox['size'];
    if (size is Map && size[axis] is num) return (size[axis] as num).toDouble();
    final min = bbox['min'];
    final max = bbox['max'];
    if (min is Map && max is Map && min[axis] is num && max[axis] is num) {
      return (max[axis] as num).toDouble() - (min[axis] as num).toDouble();
    }
    return null;
  }

  double get _linearTolerance =>
      widget.drawing?.generalTolerance?.linearMm ?? 0.1;

  double get _angularTolerance =>
      widget.drawing?.generalTolerance?.angularDeg ?? 0.5;

  @override
  Widget build(BuildContext context) {
    return Wrap(
      spacing: 6,
      runSpacing: 6,
      children: [
        _SpecPill(
          key: const Key('spec-pill-material'),
          label: 'Material',
          value:
              '$_materialName · $_currencySymbol${_format(_materialPrice)}/kg',
          onTap: _editMaterial,
        ),
        _SpecPill(
          key: const Key('spec-pill-envelope'),
          label: 'Envelope',
          value: _envelopeX == null
              ? 'Set size'
              : '${_format(_envelopeX)} × ${_format(_envelopeY)} × ${_format(_envelopeZ)} mm',
          onTap: _editEnvelope,
        ),
        _SpecPill(
          key: const Key('spec-pill-tolerance'),
          label: 'Tol',
          value: '±${_format(_linearTolerance)} mm',
          onTap: _editTolerance,
        ),
        _SpecPill(
          key: const Key('spec-pill-quantity'),
          label: 'Qty',
          value: widget.estimate.quantity.toString(),
          onTap: _editQuantity,
        ),
      ],
    );
  }
}

class _SpecPill extends StatelessWidget {
  final String label;
  final String value;
  final VoidCallback onTap;

  const _SpecPill({
    super.key,
    required this.label,
    required this.value,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return LiquidGlassPill(
      radius: LiquidGlassRadius.small,
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
      tint: Colors.white,
      tintOpacity: 0.86,
      baseOpacity: 0.08,
      blurSigma: LiquidGlassBlur.sigma,
      showShadow: false,
      onTap: onTap,
      semanticLabel: '$label: $value',
      semanticHint: 'Edit $label',
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 190),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(
              '[$label]',
              style: const TextStyle(
                color: WorkspaceColors.blue,
                fontSize: 10,
                fontWeight: FontWeight.w700,
              ),
            ),
            const SizedBox(width: 5),
            Flexible(
              child: Text(
                value,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(
                  color: WorkspaceColors.inkSecondary,
                  fontSize: 10,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ),
            const SizedBox(width: 3),
            const Icon(
              Icons.edit_outlined,
              size: 11,
              color: WorkspaceColors.muted,
            ),
          ],
        ),
      ),
    );
  }
}
