import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:jobeval/core/models/material.dart';
import 'package:jobeval/theme/workspace_tokens.dart';

/// Smooth bottom-sheet material selector used while quoting.
///
/// Selecting a library card populates the density/rate fields; editing the
/// fields and applying produces a request-local material override. New
/// materials can be saved into the library without leaving the quote.
class MaterialPickerSheet extends StatefulWidget {
  final String initialName;
  final double initialDensity;
  final double initialPrice;
  final String currency;
  final List<MaterialPreset> materials;
  final ValueChanged<MaterialPreset>? onSaveMaterial;

  const MaterialPickerSheet({
    super.key,
    required this.initialName,
    required this.initialDensity,
    required this.initialPrice,
    this.currency = 'INR',
    this.materials = defaultMaterialCatalog,
    this.onSaveMaterial,
  });

  @override
  State<MaterialPickerSheet> createState() => _MaterialPickerSheetState();
}

class _MaterialPickerSheetState extends State<MaterialPickerSheet> {
  late final TextEditingController _nameController;
  late final TextEditingController _densityController;
  late final TextEditingController _priceController;
  final _nameFocus = FocusNode();
  late List<MaterialPreset> _materials;
  String? _selectedName;
  bool _creatingCustom = false;
  bool _savedNotice = false;
  String? _nameError;
  String? _densityError;
  String? _priceError;

  @override
  void initState() {
    super.initState();
    _nameController = TextEditingController(text: widget.initialName);
    _densityController = TextEditingController(
      text: _formatNumber(widget.initialDensity),
    );
    _priceController = TextEditingController(
      text: _formatNumber(widget.initialPrice),
    );
    _materials = List<MaterialPreset>.of(widget.materials);
    final initialKey = widget.initialName.trim().toLowerCase();
    final match = _materials.where(
      (material) => material.name.toLowerCase() == initialKey,
    );
    _selectedName = match.isEmpty ? null : match.first.name;
  }

  @override
  void dispose() {
    _nameController.dispose();
    _densityController.dispose();
    _priceController.dispose();
    _nameFocus.dispose();
    super.dispose();
  }

  String get _currencySymbol =>
      widget.currency == 'INR' ? '₹' : widget.currency;

  void _selectMaterial(MaterialPreset material) {
    FocusScope.of(context).unfocus();
    setState(() {
      _creatingCustom = false;
      _savedNotice = false;
      _selectedName = material.name;
      _nameError = null;
      _densityError = null;
      _priceError = null;
      _nameController.text = material.name;
      _densityController.text = _formatNumber(material.densityKgM3);
      _priceController.text = _formatNumber(material.pricePerKg);
    });
  }

  void _startCustomMaterial() {
    setState(() {
      _creatingCustom = true;
      _savedNotice = false;
      _selectedName = null;
      _nameError = null;
      _densityError = null;
      _priceError = null;
      _nameController.clear();
    });
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      _nameFocus.requestFocus();
    });
  }

  bool _validate() {
    final name = _nameController.text.trim();
    final density = double.tryParse(_densityController.text.trim());
    final price = double.tryParse(_priceController.text.trim());
    final nameError = name.isEmpty ? 'Enter a material name' : null;
    final densityError = density == null || density <= 0
        ? 'Enter a density above 0'
        : null;
    final priceError = price == null || price < 0
        ? 'Enter a rate of 0 or more'
        : null;
    setState(() {
      _nameError = nameError;
      _densityError = densityError;
      _priceError = priceError;
    });
    return nameError == null && densityError == null && priceError == null;
  }

  MaterialPreset? _currentPreset() {
    if (!_validate()) return null;
    final name = _nameController.text.trim();
    final density = double.parse(_densityController.text.trim());
    final price = double.parse(_priceController.text.trim());
    final existing = _materials.where(
      (material) => material.name.toLowerCase() == name.toLowerCase(),
    );
    return MaterialPreset(
      name: name,
      densityKgM3: density,
      pricePerKg: price,
      isCustom: existing.isEmpty ? true : existing.first.isCustom,
    );
  }

  bool get _hasUnsavedChanges {
    final name = _nameController.text.trim().toLowerCase();
    final density = double.tryParse(_densityController.text.trim());
    final price = double.tryParse(_priceController.text.trim());
    if (name.isEmpty || density == null || price == null) return false;
    final matches = _materials.where(
      (material) => material.name.toLowerCase() == name,
    );
    if (matches.isEmpty) return true;
    final existing = matches.first;
    return (existing.densityKgM3 - density).abs() > 0.001 ||
        (existing.pricePerKg - price).abs() > 0.001;
  }

  void _saveToLibrary() {
    final preset = _currentPreset();
    if (preset == null) return;
    final entry = preset.copyWith(isCustom: true);
    widget.onSaveMaterial?.call(entry);
    setState(() {
      final index = _materials.indexWhere(
        (material) => material.name.toLowerCase() == entry.name.toLowerCase(),
      );
      if (index >= 0) {
        _materials[index] = entry;
      } else {
        _materials.add(entry);
      }
      _selectedName = entry.name;
      _creatingCustom = false;
      _savedNotice = true;
      _nameError = null;
      _densityError = null;
      _priceError = null;
    });
  }

  void _apply() {
    final preset = _currentPreset();
    if (preset == null) return;
    if (_creatingCustom) {
      widget.onSaveMaterial?.call(preset.copyWith(isCustom: true));
    }
    Navigator.of(context).pop(preset);
  }

  @override
  Widget build(BuildContext context) {
    final media = MediaQuery.of(context);
    final maxHeight = (media.size.height * 0.9 - media.padding.top).clamp(
      360.0,
      760.0,
    );
    return AnimatedPadding(
      duration: const Duration(milliseconds: 180),
      curve: Curves.easeOutCubic,
      padding: EdgeInsets.only(bottom: media.viewInsets.bottom),
      child: Container(
        constraints: BoxConstraints(maxHeight: maxHeight),
        clipBehavior: Clip.antiAlias,
        decoration: const BoxDecoration(
          color: WorkspaceColors.canvas,
          borderRadius: BorderRadius.vertical(top: Radius.circular(22)),
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const _SheetHandle(),
            _header(context),
            Flexible(
              child: SingleChildScrollView(
                padding: const EdgeInsets.fromLTRB(16, 14, 16, 16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    _libraryHeader(),
                    const SizedBox(height: 8),
                    _libraryGrid(),
                    const SizedBox(height: 16),
                    _fieldsCard(),
                  ],
                ),
              ),
            ),
            _footer(context),
          ],
        ),
      ),
    );
  }

  Widget _header(BuildContext context) {
    return Container(
      padding: const EdgeInsets.fromLTRB(18, 4, 10, 12),
      decoration: const BoxDecoration(
        color: WorkspaceColors.surface,
        border: Border(bottom: BorderSide(color: WorkspaceColors.border)),
      ),
      child: Row(
        children: [
          Container(
            width: 36,
            height: 36,
            decoration: BoxDecoration(
              color: WorkspaceColors.surfaceBlue,
              borderRadius: BorderRadius.circular(10),
              border: Border.all(color: WorkspaceColors.blueSoft),
            ),
            child: const Icon(
              Icons.layers_outlined,
              color: WorkspaceColors.blue,
              size: 18,
            ),
          ),
          const SizedBox(width: 10),
          const Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Material & stock rate',
                  style: TextStyle(
                    color: WorkspaceColors.ink,
                    fontSize: 15,
                    fontWeight: FontWeight.w800,
                    letterSpacing: -0.15,
                  ),
                ),
                SizedBox(height: 2),
                Text(
                  'Switch the part material or tune density and INR/kg live',
                  style: WorkspaceText.caption,
                ),
              ],
            ),
          ),
          IconButton(
            key: const Key('material-sheet-close'),
            tooltip: 'Close material picker',
            onPressed: () => Navigator.of(context).maybePop(),
            icon: const Icon(Icons.close_rounded, size: 19),
          ),
        ],
      ),
    );
  }

  Widget _libraryHeader() {
    return Row(
      children: [
        const Expanded(
          child: Text(
            'MATERIAL LIBRARY',
            style: TextStyle(
              color: WorkspaceColors.inkSecondary,
              fontSize: 9,
              fontWeight: FontWeight.w800,
              letterSpacing: 0.65,
            ),
          ),
        ),
        AnimatedSwitcher(
          duration: const Duration(milliseconds: 180),
          child: KeyedSubtree(
            key: ValueKey(_creatingCustom),
            child: TextButton.icon(
              key: const Key('material-add-custom'),
              onPressed: _startCustomMaterial,
              style: TextButton.styleFrom(
                foregroundColor: WorkspaceColors.blue,
                visualDensity: VisualDensity.compact,
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                minimumSize: const Size(0, 30),
              ),
              icon: const Icon(Icons.add_rounded, size: 15),
              label: Text(
                _creatingCustom ? 'New material' : 'Add material',
                style: const TextStyle(
                  fontSize: 10,
                  fontWeight: FontWeight.w800,
                ),
              ),
            ),
          ),
        ),
      ],
    );
  }

  Widget _libraryGrid() {
    return LayoutBuilder(
      builder: (context, constraints) {
        final twoColumns = constraints.maxWidth >= 430;
        final cardWidth = twoColumns
            ? (constraints.maxWidth - 8) / 2
            : constraints.maxWidth;
        return Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            for (final material in _materials)
              SizedBox(
                width: cardWidth,
                child: _MaterialOptionCard(
                  material: material,
                  selected:
                      !_creatingCustom &&
                      _selectedName?.toLowerCase() ==
                          material.name.toLowerCase(),
                  currencySymbol: _currencySymbol,
                  onTap: () => _selectMaterial(material),
                ),
              ),
          ],
        );
      },
    );
  }

  Widget _fieldsCard() {
    final showSaveToLibrary = !_creatingCustom && _hasUnsavedChanges;
    return Container(
      padding: const EdgeInsets.fromLTRB(12, 12, 12, 10),
      decoration: BoxDecoration(
        color: WorkspaceColors.surface,
        borderRadius: BorderRadius.circular(WorkspaceRadius.medium),
        border: Border.all(color: WorkspaceColors.border),
        boxShadow: const [
          BoxShadow(
            color: Color(0x0A17212B),
            blurRadius: 12,
            offset: Offset(0, 3),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              const Expanded(
                child: Text(
                  'COST & DENSITY',
                  style: TextStyle(
                    color: WorkspaceColors.inkSecondary,
                    fontSize: 9,
                    fontWeight: FontWeight.w800,
                    letterSpacing: 0.65,
                  ),
                ),
              ),
              AnimatedSwitcher(
                duration: const Duration(milliseconds: 180),
                child: _creatingCustom
                    ? const _SoftBadge(
                        key: ValueKey('new'),
                        label: 'New material',
                        color: WorkspaceColors.blue,
                        background: WorkspaceColors.blueSoft,
                      )
                    : _selectedName != null
                    ? _SoftBadge(
                        key: ValueKey(_selectedName),
                        label: 'Selected',
                        color: WorkspaceColors.green,
                        background: WorkspaceColors.greenSoft,
                      )
                    : const SizedBox.shrink(),
              ),
            ],
          ),
          const SizedBox(height: 9),
          TextField(
            key: const Key('material-name-input'),
            controller: _nameController,
            focusNode: _nameFocus,
            textCapitalization: TextCapitalization.words,
            textInputAction: TextInputAction.next,
            onChanged: (_) => setState(() {
              _savedNotice = false;
              _nameError = null;
            }),
            style: const TextStyle(
              color: WorkspaceColors.ink,
              fontSize: 12,
              fontWeight: FontWeight.w600,
            ),
            decoration: InputDecoration(
              labelText: 'Material name',
              errorText: _nameError,
              prefixIcon: const Icon(
                Icons.category_outlined,
                size: 17,
                color: WorkspaceColors.muted,
              ),
            ),
          ),
          const SizedBox(height: 10),
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: TextField(
                  key: const Key('material-density-input'),
                  controller: _densityController,
                  keyboardType: const TextInputType.numberWithOptions(
                    decimal: true,
                  ),
                  inputFormatters: [
                    FilteringTextInputFormatter.allow(RegExp(r'[0-9.]')),
                  ],
                  textInputAction: TextInputAction.next,
                  onChanged: (_) => setState(() {
                    _savedNotice = false;
                    _densityError = null;
                  }),
                  style: const TextStyle(
                    color: WorkspaceColors.ink,
                    fontSize: 12,
                    fontWeight: FontWeight.w600,
                    fontFeatures: [FontFeature.tabularFigures()],
                  ),
                  decoration: InputDecoration(
                    labelText: 'Density',
                    suffixText: 'kg/m³',
                    errorText: _densityError,
                  ),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: TextField(
                  key: const Key('material-price-input'),
                  controller: _priceController,
                  keyboardType: const TextInputType.numberWithOptions(
                    decimal: true,
                  ),
                  inputFormatters: [
                    FilteringTextInputFormatter.allow(RegExp(r'[0-9.]')),
                  ],
                  textInputAction: TextInputAction.done,
                  onSubmitted: (_) => _apply(),
                  onChanged: (_) => setState(() {
                    _savedNotice = false;
                    _priceError = null;
                  }),
                  style: const TextStyle(
                    color: WorkspaceColors.ink,
                    fontSize: 12,
                    fontWeight: FontWeight.w600,
                    fontFeatures: [FontFeature.tabularFigures()],
                  ),
                  decoration: InputDecoration(
                    labelText: 'Material price',
                    suffixText: '$_currencySymbol/kg',
                    errorText: _priceError,
                  ),
                ),
              ),
            ],
          ),
          AnimatedSize(
            duration: const Duration(milliseconds: 200),
            curve: Curves.easeOutCubic,
            child: AnimatedSwitcher(
              duration: const Duration(milliseconds: 180),
              child: _creatingCustom || _savedNotice || showSaveToLibrary
                  ? Padding(
                      key: ValueKey(
                        '$_creatingCustom-$_savedNotice-$showSaveToLibrary',
                      ),
                      padding: const EdgeInsets.only(top: 8),
                      child: Row(
                        children: [
                          Expanded(
                            child: Text(
                              _creatingCustom
                                  ? 'Apply will add this material to your library.'
                                  : _savedNotice
                                  ? 'Saved to your material library.'
                                  : 'Adjusted rate for this material.',
                              style: TextStyle(
                                color: _savedNotice
                                    ? WorkspaceColors.green
                                    : WorkspaceColors.muted,
                                fontSize: 9,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                          ),
                          if (showSaveToLibrary)
                            TextButton(
                              key: const Key('material-save-library'),
                              onPressed: _saveToLibrary,
                              style: TextButton.styleFrom(
                                visualDensity: VisualDensity.compact,
                                padding: const EdgeInsets.symmetric(
                                  horizontal: 8,
                                  vertical: 4,
                                ),
                                minimumSize: const Size(0, 28),
                              ),
                              child: const Text(
                                'Save to library',
                                style: TextStyle(
                                  fontSize: 10,
                                  fontWeight: FontWeight.w800,
                                ),
                              ),
                            ),
                        ],
                      ),
                    )
                  : const SizedBox.shrink(),
            ),
          ),
        ],
      ),
    );
  }

  Widget _footer(BuildContext context) {
    return Container(
      padding: const EdgeInsets.fromLTRB(16, 10, 16, 14),
      decoration: const BoxDecoration(
        color: WorkspaceColors.surface,
        border: Border(top: BorderSide(color: WorkspaceColors.border)),
      ),
      child: Row(
        children: [
          Expanded(
            child: TextButton(
              key: const Key('spec-dialog-cancel'),
              onPressed: () => Navigator.of(context).pop(),
              style: TextButton.styleFrom(
                foregroundColor: WorkspaceColors.inkSecondary,
                padding: const EdgeInsets.symmetric(vertical: 13),
              ),
              child: const Text('Cancel'),
            ),
          ),
          const SizedBox(width: 8),
          Expanded(
            flex: 2,
            child: FilledButton.icon(
              key: const Key('spec-dialog-confirm'),
              onPressed: _apply,
              icon: const Icon(Icons.check_rounded, size: 17),
              label: AnimatedSwitcher(
                duration: const Duration(milliseconds: 180),
                child: Text(
                  _creatingCustom ? 'Add & apply' : 'Apply & recalculate',
                  key: ValueKey(_creatingCustom),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                ),
              ),
              style: FilledButton.styleFrom(
                backgroundColor: WorkspaceColors.blueDeep,
                foregroundColor: Colors.white,
                padding: const EdgeInsets.symmetric(vertical: 14),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _SheetHandle extends StatelessWidget {
  const _SheetHandle();

  @override
  Widget build(BuildContext context) {
    return Container(
      color: WorkspaceColors.surface,
      alignment: Alignment.center,
      padding: const EdgeInsets.only(top: 9, bottom: 3),
      child: Container(
        width: 38,
        height: 4,
        decoration: BoxDecoration(
          color: WorkspaceColors.borderStrong,
          borderRadius: BorderRadius.circular(WorkspaceRadius.pill),
        ),
      ),
    );
  }
}

class _SoftBadge extends StatelessWidget {
  final String label;
  final Color color;
  final Color background;

  const _SoftBadge({
    super.key,
    required this.label,
    required this.color,
    required this.background,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 3),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(WorkspaceRadius.pill),
      ),
      child: Text(
        label,
        style: TextStyle(
          color: color,
          fontSize: 8,
          fontWeight: FontWeight.w800,
          letterSpacing: 0.2,
        ),
      ),
    );
  }
}

class _MaterialOptionCard extends StatelessWidget {
  final MaterialPreset material;
  final bool selected;
  final String currencySymbol;
  final VoidCallback onTap;

  const _MaterialOptionCard({
    required this.material,
    required this.selected,
    required this.currencySymbol,
    required this.onTap,
  });

  String get _keyName => material.name
      .toLowerCase()
      .replaceAll(RegExp(r'[^a-z0-9]+'), '-')
      .replaceAll(RegExp(r'^-+|-+$'), '');

  @override
  Widget build(BuildContext context) {
    return Material(
      color: Colors.transparent,
      child: InkWell(
        key: Key('material-preset-$_keyName'),
        onTap: onTap,
        borderRadius: BorderRadius.circular(10),
        splashColor: WorkspaceColors.blue.withValues(alpha: 0.08),
        highlightColor: WorkspaceColors.blue.withValues(alpha: 0.04),
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 200),
          curve: Curves.easeOutCubic,
          padding: const EdgeInsets.fromLTRB(10, 9, 8, 9),
          decoration: BoxDecoration(
            color: selected
                ? WorkspaceColors.surfaceBlue
                : WorkspaceColors.surface,
            borderRadius: BorderRadius.circular(10),
            border: Border.all(
              color: selected ? WorkspaceColors.blue : WorkspaceColors.border,
              width: selected ? 1.4 : 1,
            ),
            boxShadow: selected
                ? [
                    BoxShadow(
                      color: WorkspaceColors.blue.withValues(alpha: 0.12),
                      blurRadius: 12,
                      offset: const Offset(0, 4),
                    ),
                  ]
                : const [],
          ),
          child: Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Row(
                      children: [
                        Flexible(
                          child: Text(
                            material.name,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: TextStyle(
                              color: selected
                                  ? WorkspaceColors.blueDeep
                                  : WorkspaceColors.ink,
                              fontSize: 10.5,
                              fontWeight: FontWeight.w800,
                            ),
                          ),
                        ),
                        if (material.isCustom) ...[
                          const SizedBox(width: 5),
                          Container(
                            padding: const EdgeInsets.symmetric(
                              horizontal: 5,
                              vertical: 2,
                            ),
                            decoration: BoxDecoration(
                              color: WorkspaceColors.tealSoft,
                              borderRadius: BorderRadius.circular(
                                WorkspaceRadius.pill,
                              ),
                            ),
                            child: const Text(
                              'Custom',
                              style: TextStyle(
                                color: WorkspaceColors.teal,
                                fontSize: 7,
                                fontWeight: FontWeight.w800,
                              ),
                            ),
                          ),
                        ],
                      ],
                    ),
                    const SizedBox(height: 3),
                    Text(
                      '${_formatNumber(material.densityKgM3)} kg/m³  ·  '
                      '$currencySymbol${_formatNumber(material.pricePerKg)}/kg',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(
                        color: WorkspaceColors.muted,
                        fontSize: 8.5,
                        fontWeight: FontWeight.w600,
                        fontFeatures: [FontFeature.tabularFigures()],
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 5),
              AnimatedSwitcher(
                duration: const Duration(milliseconds: 180),
                transitionBuilder: (child, animation) =>
                    ScaleTransition(scale: animation, child: child),
                child: selected
                    ? const Icon(
                        Icons.check_circle_rounded,
                        key: ValueKey('selected'),
                        size: 17,
                        color: WorkspaceColors.blue,
                      )
                    : const Icon(
                        Icons.radio_button_unchecked_rounded,
                        key: ValueKey('unselected'),
                        size: 17,
                        color: WorkspaceColors.borderStrong,
                      ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

String _formatNumber(double value) {
  if (value == value.roundToDouble()) return value.toStringAsFixed(0);
  final fixed = value.toStringAsFixed(2);
  return fixed.replaceFirst(RegExp(r'\.?0+$'), '');
}
