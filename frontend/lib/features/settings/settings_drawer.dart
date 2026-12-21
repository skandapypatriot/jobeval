import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:jobeval/core/api/api_error.dart';
import 'package:jobeval/core/models/settings.dart';
import 'package:jobeval/core/state/providers.dart';
import 'package:jobeval/theme/workspace_tokens.dart';

class SettingsDrawer extends ConsumerStatefulWidget {
  final Future<void> Function()? onSaved;

  const SettingsDrawer({super.key, this.onSaved});

  @override
  ConsumerState<SettingsDrawer> createState() => _SettingsDrawerState();
}

class _SettingsDrawerState extends ConsumerState<SettingsDrawer> {
  final Map<String, TextEditingController> _controllers = {};
  bool _initialized = false;
  bool _saving = false;

  TextEditingController _controller(String key) =>
      _controllers.putIfAbsent(key, TextEditingController.new);

  void _hydrate(SettingsModel model) {
    final rates = model.pricing.rates;
    final values = <String, String>{
      'material_name': model.material.name,
      'material_density': model.material.densityKgM3.toString(),
      'material_price': model.material.pricePerKg?.toString() ?? '',
      'machine': rates.machine.toString(),
      'labor': rates.labor.toString(),
      'setup': rates.setup.toString(),
      'tool_change': rates.toolChange.toString(),
      'programming': rates.programming.toString(),
      'inspection': rates.inspection.toString(),
      'finishing': rates.finishing.toString(),
      'deburr': rates.deburr.toString(),
      'overhead': model.pricing.overheadPercent.toString(),
      'margin': model.pricing.marginPercent.toString(),
      'contingency': model.pricing.contingencyPercent.toString(),
      'tax': model.pricing.taxPercent.toString(),
    };
    for (final entry in values.entries) {
      _controller(entry.key).text = entry.value;
    }
    _initialized = true;
  }

  @override
  Widget build(BuildContext context) {
    final settingsState = ref.watch(settingsProvider);
    final settings = settingsState.valueOrNull;
    if (settings != null && !_initialized) _hydrate(settings);

    return Drawer(
      width: 410,
      backgroundColor: WorkspaceColors.canvas,
      child: SafeArea(
        child: Column(
          children: [
            _header(context),
            Expanded(
              child: settingsState.when(
                loading: () => const Center(child: CircularProgressIndicator()),
                error: (error, _) => _LoadError(
                  message: error.toString(),
                  onRetry: () => ref.invalidate(settingsProvider),
                ),
                data: (model) {
                  if (!_initialized) _hydrate(model);
                  return _settingsForm(model);
                },
              ),
            ),
            _saveBar(settings),
          ],
        ),
      ),
    );
  }

  Widget _header(BuildContext context) {
    return Container(
      padding: const EdgeInsets.fromLTRB(18, 12, 12, 12),
      decoration: const BoxDecoration(
        color: WorkspaceColors.surface,
        border: Border(bottom: BorderSide(color: WorkspaceColors.border)),
      ),
      child: Row(
        children: [
          Container(
            width: 34,
            height: 34,
            decoration: BoxDecoration(
              color: WorkspaceColors.blueSoft,
              borderRadius: BorderRadius.circular(9),
            ),
            child: const Icon(
              Icons.settings_outlined,
              color: WorkspaceColors.blue,
              size: 18,
            ),
          ),
          const SizedBox(width: 10),
          const Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Estimating settings', style: WorkspaceText.title),
                SizedBox(height: 2),
                Text(
                  'Shop rates and material defaults',
                  style: WorkspaceText.caption,
                ),
              ],
            ),
          ),
          IconButton(
            tooltip: 'Close settings',
            onPressed: () => Navigator.of(context).maybePop(),
            icon: const Icon(Icons.close_rounded, size: 18),
          ),
        ],
      ),
    );
  }

  Widget _settingsForm(SettingsModel model) {
    return ListView(
      padding: const EdgeInsets.all(14),
      children: [
        _SettingsSection(
          title: 'Material defaults',
          description: 'Used as the starting point for new estimates.',
          icon: Icons.layers_outlined,
          children: [
            _field('material_name', 'Material', suffix: null),
            Row(
              children: [
                Expanded(
                  child: _field(
                    'material_density',
                    'Density',
                    suffix: 'kg/m³',
                    numeric: true,
                  ),
                ),
                const SizedBox(width: 9),
                Expanded(
                  child: _field(
                    'material_price',
                    'Material price',
                    suffix: 'INR/kg',
                    numeric: true,
                  ),
                ),
              ],
            ),
          ],
        ),
        const SizedBox(height: 12),
        _SettingsSection(
          title: 'Hourly shop rates',
          description: 'Rates feed the live itemized estimate.',
          icon: Icons.speed_outlined,
          children: [
            Row(
              children: [
                Expanded(
                  child: _field(
                    'machine',
                    'Machine',
                    suffix: 'INR/hr',
                    numeric: true,
                  ),
                ),
                const SizedBox(width: 9),
                Expanded(
                  child: _field(
                    'labor',
                    'Labor',
                    suffix: 'INR/hr',
                    numeric: true,
                  ),
                ),
              ],
            ),
            Row(
              children: [
                Expanded(
                  child: _field(
                    'setup',
                    'Setup',
                    suffix: 'INR/hr',
                    numeric: true,
                  ),
                ),
                const SizedBox(width: 9),
                Expanded(
                  child: _field(
                    'tool_change',
                    'Tool change',
                    suffix: 'INR/hr',
                    numeric: true,
                  ),
                ),
              ],
            ),
            Row(
              children: [
                Expanded(
                  child: _field(
                    'programming',
                    'Programming',
                    suffix: 'INR/hr',
                    numeric: true,
                  ),
                ),
                const SizedBox(width: 9),
                Expanded(
                  child: _field(
                    'inspection',
                    'Inspection',
                    suffix: 'INR/hr',
                    numeric: true,
                  ),
                ),
              ],
            ),
            Row(
              children: [
                Expanded(
                  child: _field(
                    'finishing',
                    'Finishing',
                    suffix: 'INR/hr',
                    numeric: true,
                  ),
                ),
                const SizedBox(width: 9),
                Expanded(
                  child: _field(
                    'deburr',
                    'Deburr',
                    suffix: 'INR/hr',
                    numeric: true,
                  ),
                ),
              ],
            ),
          ],
        ),
        const SizedBox(height: 12),
        _SettingsSection(
          title: 'Estimate adjustments',
          description: 'Applied in order to the included quote lines.',
          icon: Icons.calculate_outlined,
          children: [
            Row(
              children: [
                Expanded(
                  child: _field(
                    'overhead',
                    'Overhead',
                    suffix: '%',
                    numeric: true,
                  ),
                ),
                const SizedBox(width: 9),
                Expanded(
                  child: _field('margin', 'Margin', suffix: '%', numeric: true),
                ),
              ],
            ),
            Row(
              children: [
                Expanded(
                  child: _field(
                    'contingency',
                    'Contingency',
                    suffix: '%',
                    numeric: true,
                  ),
                ),
                const SizedBox(width: 9),
                Expanded(
                  child: _field('tax', 'Tax', suffix: '%', numeric: true),
                ),
              ],
            ),
          ],
        ),
      ],
    );
  }

  Widget _field(
    String key,
    String label, {
    required String? suffix,
    bool numeric = false,
  }) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 9),
      child: TextField(
        key: Key('settings-$key-input'),
        controller: _controller(key),
        keyboardType: numeric
            ? const TextInputType.numberWithOptions(decimal: true)
            : TextInputType.text,
        inputFormatters: numeric
            ? [FilteringTextInputFormatter.allow(RegExp(r'^\d*\.?\d*'))]
            : null,
        style: const TextStyle(
          color: WorkspaceColors.ink,
          fontSize: 12,
          fontWeight: FontWeight.w600,
        ),
        decoration: InputDecoration(
          labelText: label,
          suffixText: suffix,
          filled: true,
          fillColor: WorkspaceColors.surface,
          isDense: true,
          contentPadding: const EdgeInsets.symmetric(
            horizontal: 10,
            vertical: 12,
          ),
          border: OutlineInputBorder(
            borderRadius: BorderRadius.circular(8),
            borderSide: const BorderSide(color: WorkspaceColors.border),
          ),
          enabledBorder: OutlineInputBorder(
            borderRadius: BorderRadius.circular(8),
            borderSide: const BorderSide(color: WorkspaceColors.border),
          ),
        ),
      ),
    );
  }

  Widget _saveBar(SettingsModel? settings) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: const BoxDecoration(
        color: WorkspaceColors.surface,
        border: Border(top: BorderSide(color: WorkspaceColors.border)),
      ),
      child: SizedBox(
        width: double.infinity,
        child: FilledButton.icon(
          key: const Key('save-settings-button'),
          onPressed: settings == null || _saving ? null : () => _save(settings),
          icon: _saving
              ? const SizedBox(
                  width: 15,
                  height: 15,
                  child: CircularProgressIndicator(
                    strokeWidth: 2,
                    color: Colors.white,
                  ),
                )
              : const Icon(Icons.save_outlined, size: 16),
          label: Text(_saving ? 'Saving settings…' : 'Save shop settings'),
          style: FilledButton.styleFrom(
            backgroundColor: WorkspaceColors.blueDeep,
            foregroundColor: Colors.white,
            padding: const EdgeInsets.symmetric(vertical: 13),
          ),
        ),
      ),
    );
  }

  Future<void> _save(SettingsModel model) async {
    final materialName = _controller('material_name').text.trim();
    final density = _number('material_density');
    final materialPriceText = _controller('material_price').text.trim();
    final materialPrice = materialPriceText.isEmpty
        ? null
        : double.tryParse(materialPriceText);
    final machine = _number('machine');
    final labor = _number('labor');
    final setup = _number('setup');
    final toolChange = _number('tool_change');
    final programming = _number('programming');
    final inspection = _number('inspection');
    final finishing = _number('finishing');
    final deburr = _number('deburr');
    final overhead = _number('overhead');
    final margin = _number('margin');
    final contingency = _number('contingency');
    final tax = _number('tax');

    if (materialName.isEmpty ||
        density == null ||
        density <= 0 ||
        (materialPriceText.isNotEmpty &&
            (materialPrice == null || materialPrice < 0)) ||
        [
          machine,
          labor,
          setup,
          toolChange,
          programming,
          inspection,
          finishing,
          deburr,
        ].any((value) => value == null || value < 0) ||
        [
          overhead,
          margin,
          contingency,
          tax,
        ].any((value) => value == null || value < 0)) {
      _showMessage(
        'Check the settings fields. Rates and percentages must be zero or higher.',
      );
      return;
    }

    setState(() => _saving = true);
    try {
      final pricing = PricingSettings(
        currency: model.pricing.currency,
        rates: RatesModel(
          machine: machine!,
          labor: labor!,
          setup: setup!,
          toolChange: toolChange!,
          programming: programming!,
          inspection: inspection!,
          finishing: finishing!,
          deburr: deburr!,
        ),
        overheadPercent: overhead!,
        marginPercent: margin!,
        contingencyPercent: contingency!,
        taxPercent: tax!,
      );
      final material = MaterialSettings(
        name: materialName,
        densityKgM3: density,
        pricePerKg: materialPrice,
        allowancesMm: model.material.allowancesMm,
      );
      await ref
          .read(apiClientProvider)
          .updateSettings(SettingsUpdate(pricing: pricing, material: material));
      ref.invalidate(settingsProvider);
      await widget.onSaved?.call();
      if (mounted) {
        _showMessage('Settings saved. The estimate has been refreshed.');
      }
    } on ApiException catch (error) {
      _showMessage(error.message);
    } catch (error) {
      _showMessage('Could not save settings: $error');
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  double? _number(String key) => double.tryParse(_controller(key).text.trim());

  void _showMessage(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  @override
  void dispose() {
    for (final controller in _controllers.values) {
      controller.dispose();
    }
    super.dispose();
  }
}

class _SettingsSection extends StatelessWidget {
  final String title;
  final String description;
  final IconData icon;
  final List<Widget> children;

  const _SettingsSection({
    required this.title,
    required this.description,
    required this.icon,
    required this.children,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: WorkspaceColors.surface,
        borderRadius: BorderRadius.circular(WorkspaceRadius.medium),
        border: Border.all(color: WorkspaceColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(icon, size: 16, color: WorkspaceColors.blue),
              const SizedBox(width: 7),
              Text(
                title,
                style: const TextStyle(
                  color: WorkspaceColors.ink,
                  fontSize: 12,
                  fontWeight: FontWeight.w800,
                ),
              ),
            ],
          ),
          const SizedBox(height: 3),
          Text(description, style: WorkspaceText.caption),
          const SizedBox(height: 10),
          ...children,
        ],
      ),
    );
  }
}

class _LoadError extends StatelessWidget {
  final String message;
  final VoidCallback onRetry;

  const _LoadError({required this.message, required this.onRetry});

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(
              Icons.settings_outlined,
              color: WorkspaceColors.muted,
              size: 28,
            ),
            const SizedBox(height: 10),
            Text(
              'Could not load settings',
              style: WorkspaceText.title.copyWith(fontSize: 15),
            ),
            const SizedBox(height: 5),
            Text(
              message,
              textAlign: TextAlign.center,
              style: WorkspaceText.caption,
            ),
            const SizedBox(height: 12),
            OutlinedButton.icon(
              onPressed: onRetry,
              icon: const Icon(Icons.refresh_rounded, size: 16),
              label: const Text('Try again'),
            ),
          ],
        ),
      ),
    );
  }
}
