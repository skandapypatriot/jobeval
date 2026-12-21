import 'package:desktop_drop/desktop_drop.dart';
import 'package:flutter/material.dart';
import 'package:jobeval/core/api/api_error.dart';
import 'package:jobeval/theme/workspace_tokens.dart';

class DropZone extends StatefulWidget {
  final VoidCallback onPick;
  final ValueChanged<List<DropItem>> onFilesDropped;
  final bool uploading;
  final ApiException? error;
  final VoidCallback? onRetry;

  const DropZone({
    super.key,
    required this.onPick,
    required this.onFilesDropped,
    this.uploading = false,
    this.error,
    this.onRetry,
  });

  @override
  State<DropZone> createState() => _DropZoneState();
}

class _DropZoneState extends State<DropZone> {
  bool _dragging = false;

  @override
  Widget build(BuildContext context) {
    final accent = _dragging ? WorkspaceColors.blue : WorkspaceColors.blue;

    return DropTarget(
      enable: !widget.uploading,
      onDragEntered: (_) => setState(() => _dragging = true),
      onDragExited: (_) => setState(() => _dragging = false),
      onDragDone: (details) {
        setState(() => _dragging = false);
        if (details.files.isNotEmpty) widget.onFilesDropped(details.files);
      },
      child: ColoredBox(
        color: WorkspaceColors.canvas,
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.fromLTRB(28, 32, 28, 40),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 900),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Center(child: _Eyebrow()),
                  const SizedBox(height: 18),
                  const Text(
                    'From files to a clear quote.',
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      color: WorkspaceColors.ink,
                      fontSize: 32,
                      height: 1.15,
                      fontWeight: FontWeight.w700,
                      letterSpacing: -0.8,
                    ),
                  ),
                  const SizedBox(height: 10),
                  const Text(
                    'Bring your CAD model and engineering drawing together.\nJobEval measures the part and builds a reviewable estimate.',
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      color: WorkspaceColors.muted,
                      fontSize: 14,
                      height: 1.55,
                    ),
                  ),
                  const SizedBox(height: 30),
                  AnimatedContainer(
                    duration: const Duration(milliseconds: 180),
                    curve: Curves.easeOut,
                    decoration: BoxDecoration(
                      color: _dragging
                          ? WorkspaceColors.surfaceBlue
                          : WorkspaceColors.surface,
                      borderRadius: BorderRadius.circular(24),
                      border: Border.all(
                        color: _dragging ? accent : WorkspaceColors.border,
                        width: _dragging ? 2 : 1,
                      ),
                      boxShadow: _dragging
                          ? [
                              BoxShadow(
                                color: accent.withValues(alpha: 0.12),
                                blurRadius: 32,
                                spreadRadius: 2,
                              ),
                            ]
                          : const [],
                    ),
                    child: Padding(
                      padding: const EdgeInsets.fromLTRB(26, 30, 26, 26),
                      child: Column(
                        children: [
                          _FilePairIllustration(accent: accent),
                          const SizedBox(height: 22),
                          Text(
                            _dragging
                                ? 'Release to add your files'
                                : 'Drop your CAD model and drawing here',
                            textAlign: TextAlign.center,
                            style: const TextStyle(
                              color: WorkspaceColors.ink,
                              fontSize: 20,
                              fontWeight: FontWeight.w700,
                              letterSpacing: -0.2,
                            ),
                          ),
                          const SizedBox(height: 8),
                          const Text(
                            'Add one or both — you can upload the missing file later.',
                            textAlign: TextAlign.center,
                            style: TextStyle(
                              color: WorkspaceColors.muted,
                              fontSize: 13,
                              height: 1.45,
                            ),
                          ),
                          const SizedBox(height: 20),
                          const Wrap(
                            alignment: WrapAlignment.center,
                            spacing: 8,
                            runSpacing: 8,
                            children: [
                              _FormatChip(label: 'CAD  ·  STEP / IGES / STL'),
                              _FormatChip(label: 'DRAWING  ·  PDF / DXF'),
                              _FormatChip(label: 'ARCHIVE  ·  ZIP'),
                            ],
                          ),
                          const SizedBox(height: 24),
                          if (widget.uploading) ...[
                            const SizedBox(
                              width: 280,
                              child: LinearProgressIndicator(
                                minHeight: 3,
                                backgroundColor: WorkspaceColors.border,
                                color: WorkspaceColors.blue,
                              ),
                            ),
                            const SizedBox(height: 12),
                            const Text(
                              'Uploading files and preparing your workspace…',
                              style: TextStyle(
                                color: WorkspaceColors.inkSecondary,
                                fontSize: 12,
                              ),
                            ),
                          ] else
                            FilledButton.icon(
                              key: const Key('choose-files-button'),
                              onPressed: widget.onPick,
                              icon: const Icon(Icons.folder_open_rounded),
                              label: const Text('Choose files'),
                              style: FilledButton.styleFrom(
                                backgroundColor: WorkspaceColors.blue,
                                foregroundColor: Colors.white,
                                padding: const EdgeInsets.symmetric(
                                  horizontal: 22,
                                  vertical: 15,
                                ),
                                textStyle: const TextStyle(
                                  fontSize: 14,
                                  fontWeight: FontWeight.w700,
                                ),
                                shape: RoundedRectangleBorder(
                                  borderRadius: BorderRadius.circular(12),
                                ),
                              ),
                            ),
                          const SizedBox(height: 17),
                          const Text(
                            'Your files stay in this workspace and are only used to prepare the estimate.',
                            textAlign: TextAlign.center,
                            style: TextStyle(
                              color: WorkspaceColors.muted,
                              fontSize: 11,
                              height: 1.4,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                  if (widget.error != null) ...[
                    const SizedBox(height: 14),
                    _UploadError(error: widget.error!, onRetry: widget.onRetry),
                  ],
                  const SizedBox(height: 28),
                  const _WorkflowSteps(),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _Eyebrow extends StatelessWidget {
  const _Eyebrow();

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 7),
      decoration: BoxDecoration(
        color: WorkspaceColors.blueSoft,
        borderRadius: BorderRadius.circular(99),
        border: Border.all(color: WorkspaceColors.border),
      ),
      child: const Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(Icons.auto_awesome, color: WorkspaceColors.blue, size: 14),
          SizedBox(width: 7),
          Text(
            'CAD + DRAWING',
            style: TextStyle(
              color: WorkspaceColors.blueDeep,
              fontSize: 9,
              fontWeight: FontWeight.w800,
              letterSpacing: 1,
            ),
          ),
        ],
      ),
    );
  }
}

class _FilePairIllustration extends StatelessWidget {
  final Color accent;

  const _FilePairIllustration({required this.accent});

  @override
  Widget build(BuildContext context) {
    const model = _FileTile(
      icon: Icons.view_in_ar_rounded,
      label: '3D MODEL',
      format: '.STEP',
      color: WorkspaceColors.blue,
    );
    const drawing = _FileTile(
      icon: Icons.description_rounded,
      label: 'DRAWING',
      format: '.PDF',
      color: WorkspaceColors.teal,
    );

    return LayoutBuilder(
      builder: (context, constraints) {
        if (constraints.maxWidth < 300) {
          return Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              model,
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 8),
                child: Icon(Icons.add_rounded, color: accent, size: 21),
              ),
              drawing,
            ],
          );
        }
        return Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            model,
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 13),
              child: Icon(Icons.add_rounded, color: accent, size: 21),
            ),
            drawing,
          ],
        );
      },
    );
  }
}

class _FileTile extends StatelessWidget {
  final IconData icon;
  final String label;
  final String format;
  final Color color;

  const _FileTile({
    required this.icon,
    required this.label,
    required this.format,
    required this.color,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 112,
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 13),
      decoration: BoxDecoration(
        color: WorkspaceColors.surfaceSoft,
        borderRadius: BorderRadius.circular(15),
        border: Border.all(color: WorkspaceColors.border),
      ),
      child: Column(
        children: [
          Icon(icon, size: 24, color: color),
          const SizedBox(height: 8),
          Text(
            label,
            style: const TextStyle(
              color: WorkspaceColors.inkSecondary,
              fontSize: 8,
              fontWeight: FontWeight.w800,
              letterSpacing: 0.8,
            ),
          ),
          const SizedBox(height: 3),
          Text(
            format,
            style: TextStyle(
              color: color,
              fontSize: 11,
              fontWeight: FontWeight.w700,
            ),
          ),
        ],
      ),
    );
  }
}

class _FormatChip extends StatelessWidget {
  final String label;

  const _FormatChip({required this.label});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 7),
      decoration: BoxDecoration(
        color: WorkspaceColors.surfaceSoft,
        borderRadius: BorderRadius.circular(8),
        border: Border.all(color: WorkspaceColors.border),
      ),
      child: Text(
        label,
        style: const TextStyle(
          color: WorkspaceColors.inkSecondary,
          fontSize: 10,
          fontWeight: FontWeight.w700,
        ),
      ),
    );
  }
}

class _UploadError extends StatelessWidget {
  final ApiException error;
  final VoidCallback? onRetry;

  const _UploadError({required this.error, this.onRetry});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: WorkspaceColors.dangerSoft,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(
          color: WorkspaceColors.danger.withValues(alpha: 0.35),
        ),
      ),
      child: Row(
        children: [
          const Icon(
            Icons.error_outline,
            color: WorkspaceColors.danger,
            size: 21,
          ),
          const SizedBox(width: 11),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'Upload couldn’t be completed',
                  style: TextStyle(
                    color: WorkspaceColors.danger,
                    fontSize: 12,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 3),
                Text(
                  error.message,
                  style: const TextStyle(
                    color: WorkspaceColors.inkSecondary,
                    fontSize: 12,
                  ),
                ),
              ],
            ),
          ),
          if (onRetry != null) ...[
            const SizedBox(width: 12),
            TextButton.icon(
              onPressed: onRetry,
              icon: const Icon(Icons.refresh_rounded, size: 16),
              label: const Text('Retry'),
              style: TextButton.styleFrom(
                foregroundColor: WorkspaceColors.danger,
              ),
            ),
          ],
        ],
      ),
    );
  }
}

class _WorkflowSteps extends StatelessWidget {
  const _WorkflowSteps();

  @override
  Widget build(BuildContext context) {
    const steps = [
      ('01', 'Upload files', 'CAD + drawing'),
      ('02', 'Review analysis', 'Geometry + evidence'),
      ('03', 'Build estimate', 'Editable INR quote'),
    ];

    return LayoutBuilder(
      builder: (context, constraints) {
        if (constraints.maxWidth < 480) {
          return Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              for (final (number, title, caption) in steps)
                Padding(
                  padding: const EdgeInsets.symmetric(vertical: 7),
                  child: _WorkflowStep(
                    number: number,
                    title: title,
                    caption: caption,
                    compact: true,
                  ),
                ),
            ],
          );
        }

        return Wrap(
          alignment: WrapAlignment.center,
          spacing: 30,
          runSpacing: 18,
          children: [
            for (final (number, title, caption) in steps)
              _WorkflowStep(number: number, title: title, caption: caption),
          ],
        );
      },
    );
  }
}

class _WorkflowStep extends StatelessWidget {
  final String number;
  final String title;
  final String caption;
  final bool compact;

  const _WorkflowStep({
    required this.number,
    required this.title,
    required this.caption,
    this.compact = false,
  });

  @override
  Widget build(BuildContext context) {
    final label = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          title,
          style: const TextStyle(
            color: WorkspaceColors.inkSecondary,
            fontSize: 11,
            fontWeight: FontWeight.w700,
          ),
        ),
        const SizedBox(height: 2),
        Text(
          caption,
          style: const TextStyle(color: WorkspaceColors.muted, fontSize: 10),
        ),
      ],
    );

    final numberLabel = Text(
      number,
      style: const TextStyle(
        color: WorkspaceColors.blue,
        fontSize: 11,
        fontWeight: FontWeight.w800,
      ),
    );

    if (compact) {
      return Row(
        children: [
          SizedBox(width: 24, child: numberLabel),
          const SizedBox(width: 8),
          Expanded(child: label),
        ],
      );
    }

    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [numberLabel, const SizedBox(width: 9), label],
    );
  }
}
