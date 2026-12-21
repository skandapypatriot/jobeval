import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:jobeval/core/api/api_client.dart';
import 'package:jobeval/core/models/drawing.dart';
import 'package:jobeval/theme/workspace_tokens.dart';
import 'package:pdfrx/pdfrx.dart';

/// Renders the uploaded drawing PDF with pdfrx, with a raster-page fallback
/// for browsers/native runtimes where the PDF document cannot be opened.
class PageCanvas extends StatefulWidget {
  final DrawingDoc drawing;

  const PageCanvas({super.key, required this.drawing});

  @override
  State<PageCanvas> createState() => _PageCanvasState();
}

class _PageCanvasState extends State<PageCanvas> {
  static const int _page = 1;

  Uint8List? _pdfBytes;
  Uint8List? _rasterBytes;
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadPage();
  }

  Future<void> _loadPage() async {
    setState(() {
      _loading = true;
      _error = null;
    });

    try {
      final api = ApiClient();
      final response = await api.assetContent(assetId: widget.drawing.assetId);
      final bytes = Uint8List.fromList(response.data as List<int>);
      if (!_looksLikePdf(bytes)) {
        throw const FormatException('The drawing asset is not a PDF document.');
      }
      if (mounted) setState(() => _pdfBytes = bytes);
    } catch (error) {
      try {
        final api = ApiClient();
        final response = await api.pageImage(
          assetId: widget.drawing.assetId,
          pageNo: _page,
          dpi: 180,
        );
        if (mounted) {
          setState(() {
            _rasterBytes = Uint8List.fromList(response.data as List<int>);
            _error = null;
          });
        }
      } catch (_) {
        if (mounted) {
          setState(() => _error = 'Drawing page could not be loaded.');
        }
      }
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  bool _looksLikePdf(Uint8List bytes) {
    if (bytes.length < 4) return false;
    return bytes[0] == 0x25 &&
        bytes[1] == 0x50 &&
        bytes[2] == 0x44 &&
        bytes[3] == 0x46;
  }

  @override
  Widget build(BuildContext context) {
    final page = widget.drawing.pages.isNotEmpty
        ? widget.drawing.pages.first
        : null;
    return ColoredBox(
      color: WorkspaceColors.canvas,
      child: Column(
        children: [
          Container(
            height: 32,
            padding: const EdgeInsets.symmetric(horizontal: 12),
            alignment: Alignment.centerLeft,
            decoration: const BoxDecoration(
              color: WorkspaceColors.surfaceSoft,
              border: Border(bottom: BorderSide(color: WorkspaceColors.border)),
            ),
            child: Row(
              children: [
                const Icon(
                  Icons.description_outlined,
                  size: 15,
                  color: WorkspaceColors.inkSecondary,
                ),
                const SizedBox(width: 6),
                Text(
                  'Page ${page?.pageNo ?? _page} / ${widget.drawing.pageCount}',
                  style: const TextStyle(
                    color: WorkspaceColors.ink,
                    fontSize: 11,
                    fontWeight: FontWeight.w600,
                  ),
                ),
                const Spacer(),
                Text(
                  widget.drawing.units.toUpperCase(),
                  style: const TextStyle(
                    fontSize: 10,
                    color: WorkspaceColors.muted,
                    fontWeight: FontWeight.w700,
                    letterSpacing: 0.5,
                  ),
                ),
              ],
            ),
          ),
          Expanded(child: _buildContent()),
        ],
      ),
    );
  }

  Widget _buildContent() {
    if (_loading) {
      return const Center(child: CircularProgressIndicator());
    }
    if (_error != null) {
      return Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(
              Icons.broken_image_outlined,
              size: 38,
              color: WorkspaceColors.muted,
            ),
            const SizedBox(height: 8),
            Text(_error!, style: WorkspaceText.body),
            TextButton(onPressed: _loadPage, child: const Text('Retry')),
          ],
        ),
      );
    }
    if (_pdfBytes != null) {
      return PdfViewer.data(
        _pdfBytes!,
        sourceName: 'drawing-${widget.drawing.assetId}.pdf',
        params: const PdfViewerParams(
          backgroundColor: WorkspaceColors.canvas,
          margin: 12,
          pageDropShadow: BoxShadow(
            color: Color(0x22000000),
            blurRadius: 7,
            offset: Offset(0, 2),
          ),
        ),
      );
    }
    if (_rasterBytes != null) {
      return InteractiveViewer(
        minScale: 0.5,
        maxScale: 5,
        child: Center(child: Image.memory(_rasterBytes!, fit: BoxFit.contain)),
      );
    }
    return const Center(
      child: Text('Drawing page unavailable', style: WorkspaceText.body),
    );
  }
}
