import 'dart:typed_data';

import 'report_download_stub.dart'
    if (dart.library.js_interop) 'report_download_web.dart'
    as implementation;

/// Trigger a browser download for generated report bytes.
void triggerReportDownload(Uint8List bytes, String filename) {
  implementation.triggerReportDownload(bytes, filename);
}
