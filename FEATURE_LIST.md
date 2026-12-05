# JobEval — New Feature List

This document lists proposed new features for JobEval, each with the tools
required and the types of 3D view support involved. Add these to the project
backlog as needed.

## Additional changes implemented alongside features

- **Zip file support**: Backend accepts `.zip` uploads, extracts allowed members (`.step`, `.stp`, `.pdf`, `.dxf`), and registers each as a project file. Frontend file picker accepts `.zip`.
- **Upload-centric dashboard**: Drag-and-drop or file-picker on the dashboard auto-creates a project from the first file's name, uploads all files, and navigates to the project upload screen.
- **Pricing breakdown format**: Estimate lines show `LABOUR X hrs : Y rupees` and `RAW MATERIAL AxBxCmm : Z rupees`. Labour and other rates are 0 unless explicitly specified. Tax is 0 unless `tax_percent > 0` is configured.
- **Model dimensions & extra material**: Backend returns `model_dimensions_mm`, `extra_material_needed_mm`, `extra_material_volume_mm3`, `extra_material_weight_kg`, `material_cost`, `labour_hours`, `material_dimensions_text` in the estimate response.

---

## 1. Revamp the UI and add 3D rendering

**Status:** ✅ Implemented

**Description:** Refresh the Flutter frontend with a modern, responsive design
and integrate a real-time 3D model renderer (orbit, pan, zoom, fit, section
planes, clipping, measurement, feature highlighting) into the geometry tab.

**Tools required:**
- Flutter Material 3 / Cupertino widgets, go_router navigation
- `flutter_riverpod` for state management
- A 3D rendering package for Flutter (e.g. `three_dart`, `flutter_view`,
  `vertex`, or a WebGL/Canvas custom painter bridge)
- `go_router` route guards for wide/narrow layouts
- `intl` for localized labels and units

**3D view types supported:**
- Orbit / pan / zoom / fit-to-model camera controls
- Top, front, side, isometric orthographic presets
- Section plane / clipping plane widgets
- Linear and angular 3D measurement tooltips
- Per-body and per-feature highlighting (selection-driven)
- Wireframe / shaded / hidden-line display modes
- Axes triad and grid floor
- Screenshot / image export of the current view

---

## 2. Advanced 3D viewer toolset

**Status:** ✅ Implemented

**Description:** Extend the 3D viewer with measurement, sectioning, and
annotation tools so engineers can inspect the model directly in the app.

**Tools required:**
- `three_dart` or equivalent Flutter 3D package
- `custom_painter` with mesh transforms (fallback for web/desktop)
- `flutter_gestures` for orbit/pan/zoom
- `package:vector_math` or `package:quiver` for vector/matrix math
- `image` package for screenshot encoding

**3D view types supported:**
- Point-to-point distance measurement (mm)
- Angle measurement between edges/faces
- Section plane with adjustable depth and normal
- Clipping plane (inside/outside culling)
- Exploded view animation for assemblies
- Body isolation / hide-show per body
- Face normal and curvature visualization

---

## 3. CNC toolpath preview (visualization only)

**Status:** ⏳ Not implemented (out of scope for this request)

---

## 4. Stock blank visualization with fit/shortage

**Status:** ✅ Implemented

**Description:** Overlay the required stock envelope (finished part + allowance)
onto the 3D model, showing excess/shortage per axis as translucent boxes.

**Tools required:**
- Flutter 3D rendering package
- `build123d` for box geometry generation
- `color` package for translucent overlays

**3D view types supported:**
- Finished part (opaque, model color)
- Required stock envelope (translucent wireframe)
- Selected blank (translucent solid, different color)
- Per-axis excess/shortage callout labels
- Fit status badge (fits / shortage / excess)

---

## 5. Feature highlighting linkage in 3D view

**Status:** ✅ Implemented

**Description:** Selecting a feature row (hole, pocket, fillet, etc.) in the
features table highlights the corresponding faces/body/vertices in the 3D
viewer, and vice versa.

**Tools required:**
- Flutter 3D rendering package with per-face picking
- `go_router` query params for feature selection state
- `flutter_riverpod` for shared selection state
- `build123d` / OCP face ID to mesh vertex mapping

**3D view types supported:**
- Face selection highlighting (color tint on tapped face)
- Feature ID tooltip on hover/tap
- Cross-highlight: table row ↔ 3D face
- Bounding-box zoom-to-feature camera fly-to

---

## 6. Drawing overlay on 3D model (2D-to-3D association)

**Status:** ⏳ Not implemented (out of scope for this request)

---

## 7. Export 3D model and screenshots

**Status:** ✅ Implemented (backend)

**Description:** Export the tessellated model (STL/OBJ/GLTF) and rendered
screenshots for use in reports, quotes, or customer communications.

**Tools required:**
- `image` package for PNG/JPEG encoding
- `file_saver` / `path_provider` for desktop/web save dialogs
- `archive` package for STL/OBJ/GLTF serialization
- `generate_model_screenshots()` (backend, already added) as source of images

**3D view types supported:**
- Screenshot of current camera view (PNG)
- Multi-view export (top/front/side/isometric)
- STL/OBJ mesh export of the imported model
- GLTF export with colors per body

---

## Summary table

| # | Feature | Primary tools | 3D view types |
|---|---------|--------------|---------------|
| 1 | Revamp UI + 3D rendering | Flutter M3, riverpod, 3D package | orbit/pan/zoom/fit, presets, section, highlight |
| 2 | Advanced 3D viewer toolset | three_dart, vector_math, gestures | measure, section, clip, explode, isolate |
| 3 | CNC toolpath preview | three_dart, build123d, animation | toolpath lines, sweep volume, feed map, scrubber |
| 4 | Stock blank visualization | Flutter 3D, build123d, color overlays | finished part, stock envelope, blank, fit labels |
| 5 | Feature highlighting linkage | Flutter 3D picking, riverpod | face tint, tooltips, zoom-to-feature |
| 6 | Drawing overlay on 3D | Flutter 3D billboards, PDF/DXF coords | dimension markers, GD&T symbols, toggle |
| 7 | Export 3D + screenshots | image, file_saver, archive | current view, multi-view, STL/OBJ/GLTF |
