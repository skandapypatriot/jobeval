import 'material_storage_stub.dart'
    if (dart.library.js_interop) 'material_storage_web.dart'
    as implementation;

/// Reads the saved material library JSON when browser storage is available.
String? readMaterialLibraryJson() => implementation.readMaterialLibraryJson();

/// Persists the material library JSON when browser storage is available.
void writeMaterialLibraryJson(String value) =>
    implementation.writeMaterialLibraryJson(value);
