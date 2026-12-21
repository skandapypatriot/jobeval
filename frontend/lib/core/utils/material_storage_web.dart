import 'package:web/web.dart' as web;

const _storageKey = 'jobeval.material_library.v1';

String? readMaterialLibraryJson() {
  try {
    return web.window.localStorage.getItem(_storageKey);
  } catch (_) {
    return null;
  }
}

void writeMaterialLibraryJson(String value) {
  try {
    web.window.localStorage.setItem(_storageKey, value);
  } catch (_) {
    // Storage can be unavailable in private browsing or embedded webviews.
  }
}
