import 'package:flutter/material.dart';
import 'package:pdfrx/pdfrx.dart' as pdfrx;
import 'dart:typed_data';

/// Full-featured PDF viewer with page navigation controls.
class FullPdfViewer extends StatefulWidget {
  const FullPdfViewer({
    super.key,
    required this.documentRef,
    this.initialPage = 1,
    this.onPageChanged,
    this.onError,
  });

  final pdfrx.PdfDocumentRef documentRef;
  final int initialPage;
  final ValueChanged<int>? onPageChanged;
  final ValueChanged<String>? onError;

  @override
  State<FullPdfViewer> createState() => _FullPdfViewerState();
}

class _FullPdfViewerState extends State<FullPdfViewer> {
  late final pdfrx.PdfViewerController _controller;
  int _currentPage = 1;
  int _totalPages = 0;
  String? _error;

  @override
  void initState() {
    super.initState();
    _controller = pdfrx.PdfViewerController();
  }

  @override
  void dispose() {
    super.dispose();
  }

  void _onPageChanged(int? page) {
    if (page != null && page != _currentPage && mounted) {
      setState(() => _currentPage = page);
      widget.onPageChanged?.call(page);
    }
  }

  void _onDocumentLoadFinished(pdfrx.PdfDocumentRef docRef, bool success) {
    if (!success && mounted) {
      setState(() => _error = 'Failed to load PDF document');
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_error != null) {
      return _ErrorView(
        error: _error!,
        onRetry: () {
          setState(() => _error = null);
        },
      );
    }

    return Column(
      children: [
        Expanded(
          child: pdfrx.PdfViewer(
            widget.documentRef,
            controller: _controller,
            initialPageNumber: widget.initialPage,
            params: pdfrx.PdfViewerParams(
              onPageChanged: _onPageChanged,
              onDocumentLoadFinished: _onDocumentLoadFinished,
              errorBannerBuilder: (context, error, stackTrace, documentRef) => _ErrorBanner(
                context: context,
                error: error,
                stackTrace: stackTrace,
                documentRef: documentRef,
                onRetry: () {
                  setState(() => _error = null);
                },
              ),
              loadingBannerBuilder: (context, bytesDownloaded, totalBytes) => const Center(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    CircularProgressIndicator(),
                    SizedBox(height: 12),
                    Text('Loading PDF…'),
                  ],
                ),
              ),
            ),
          ),
        ),
        _PageNavigationBar(
          currentPage: _currentPage,
          totalPages: _totalPages,
          onPrevious: _currentPage > 1
              ? () => _controller.goToPage(pageNumber: _currentPage - 1)
              : null,
          onNext: _totalPages > 0 && _currentPage < _totalPages
              ? () => _controller.goToPage(pageNumber: _currentPage + 1)
              : null,
          onPageSelected: (page) => _controller.goToPage(pageNumber: page),
        ),
      ],
    );
  }
}

class _ErrorView extends StatelessWidget {
  const _ErrorView({required this.error, required this.onRetry});

  final String error;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(Icons.error_outline, size: 48, color: Theme.of(context).colorScheme.error),
          const SizedBox(height: 12),
          Text(error, textAlign: TextAlign.center),
          const SizedBox(height: 12),
          FilledButton.icon(
            onPressed: onRetry,
            icon: const Icon(Icons.refresh),
            label: const Text('Retry'),
          ),
        ],
      ),
    );
  }
}

class _ErrorBanner extends StatelessWidget {
  const _ErrorBanner({
    required this.context,
    required this.error,
    required this.stackTrace,
    required this.documentRef,
    required this.onRetry,
  });

  final BuildContext context;
  final Object error;
  final StackTrace? stackTrace;
  final pdfrx.PdfDocumentRef documentRef;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Container(
      color: Theme.of(this.context).colorScheme.errorContainer,
      padding: const EdgeInsets.all(16),
      child: Row(
        children: [
          Expanded(
            child: Text(
              'Failed to load PDF: $error',
              style: TextStyle(color: Theme.of(this.context).colorScheme.onErrorContainer),
            ),
          ),
          TextButton.icon(
            onPressed: onRetry,
            icon: const Icon(Icons.refresh),
            label: const Text('Retry'),
          ),
        ],
      ),
    );
  }
}

class _PageNavigationBar extends StatelessWidget {
  const _PageNavigationBar({
    required this.currentPage,
    required this.totalPages,
    required this.onPrevious,
    required this.onNext,
    required this.onPageSelected,
  });

  final int currentPage;
  final int totalPages;
  final VoidCallback? onPrevious;
  final VoidCallback? onNext;
  final ValueChanged<int> onPageSelected;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      decoration: BoxDecoration(
        color: Theme.of(context).colorScheme.surface,
        border: Border(
          top: BorderSide(color: Theme.of(context).colorScheme.outlineVariant),
        ),
      ),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          IconButton(
            icon: const Icon(Icons.chevron_left),
            onPressed: onPrevious,
            tooltip: 'Previous page',
          ),
          Text(
            'Page $currentPage of $totalPages',
            style: Theme.of(context).textTheme.bodyMedium,
          ),
          IconButton(
            icon: const Icon(Icons.chevron_right),
            onPressed: onNext,
            tooltip: 'Next page',
          ),
          const SizedBox(width: 16),
          PopupMenuButton<int>(
            tooltip: 'Jump to page',
            onSelected: onPageSelected,
            itemBuilder: (context) => List.generate(
              totalPages,
              (index) => PopupMenuItem<int>(
                value: index + 1,
                child: Text('Page ${index + 1}'),
              ),
            ),
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
              decoration: BoxDecoration(
                border: Border.all(color: Theme.of(context).colorScheme.outlineVariant),
                borderRadius: BorderRadius.circular(4),
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Icon(Icons.open_in_new, size: 16),
                  const SizedBox(width: 4),
                  Text('Page $currentPage'),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Compact PDF viewer for inline/side-by-side layouts.
class CompactPdfViewer extends StatelessWidget {
  const CompactPdfViewer({
    super.key,
    required this.documentRef,
    this.maxHeight = 300,
  });

  final pdfrx.PdfDocumentRef documentRef;
  final double maxHeight;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: maxHeight,
      child: pdfrx.PdfViewer(
        documentRef,
        params: pdfrx.PdfViewerParams(
          margin: 4.0,
          backgroundColor: Theme.of(context).colorScheme.surfaceContainerHighest,
          loadingBannerBuilder: (context, bytesDownloaded, totalBytes) => const Center(
            child: CircularProgressIndicator(),
          ),
          errorBannerBuilder: (context, error, stackTrace, documentRef) => Center(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Icon(Icons.error_outline, color: Theme.of(context).colorScheme.error),
                const SizedBox(height: 8),
                Text('Failed to load PDF: $error'),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// Factory for creating PDF document references from various sources.
class PdfDocumentRefFactory {
  /// Creates a document reference from raw bytes.
  static pdfrx.PdfDocumentRef data(Uint8List bytes, {required String sourceName}) {
    return pdfrx.PdfDocumentRefData(
      bytes,
      sourceName: sourceName,
    );
  }

  /// Creates a document reference from an asset.
  static pdfrx.PdfDocumentRef asset(String assetName) {
    return pdfrx.PdfDocumentRefAsset(assetName);
  }

  /// Creates a document reference from a file path (mobile/desktop only).
  static pdfrx.PdfDocumentRef file(String path) {
    return pdfrx.PdfDocumentRefFile(path);
  }

  /// Creates a document reference from a URI (HTTP/HTTPS).
  static pdfrx.PdfDocumentRef uri(
    Uri uri, {
    Map<String, String>? headers,
    bool withCredentials = false,
    Duration? timeout,
  }) {
    return pdfrx.PdfDocumentRefUri(
      uri,
      headers: headers,
      withCredentials: withCredentials,
      timeout: timeout,
    );
  }
}