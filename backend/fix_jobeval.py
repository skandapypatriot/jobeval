with open('app/api/v1/jobeval.py', 'r') as f:
    content = f.read()

old = '''    # Auto-populate finished dimensions from CAD geometry if not provided
    geometry = analysis_row.data.get("geometry") or analysis_row.data.get("geometry_summary") or {}

    # Try multiple locations for bbox data
    bbox = None
    for key in ["bbox", "bounding_box", "bounds"]:
        if key in geometry:
            bbox = geometry[key]
            break

    # Also check nested structure
    if bbox is None and "geometry_summary" in analysis_row.data:
        geom_summary = analysis_row.data.get("geometry_summary", {})
        bbox = geom_summary.get("bbox") or {}

    low = bbox.get("min", {}) if bbox else {}
    high = bbox.get("max", {}) if bbox else {}

    finished_size = {
        "x": float(high.get("x", 0) - low.get("x", 0)),
        "y": float(high.get("y", 0) - low.get("y", 0)),
        "z": float(high.get("z", 0) - low.get("z", 0)),
    }

    # Auto-set finished dimensions and stock allowance from model
    if not config.get("finished_bbox"):
        config["finished_bbox"] = {
            "size": finished_size,
            "bbox": {"min": low, "max": high},
        }
    # Auto-calculate stock dimensions from finished + allowance
    if not config.get("stock_dimensions"):
        allowances = config.get("allowances", {"x": 2.0, "y": 2.0, "z": 2.0})
        config["stock_dimensions"] = {
            "x": finished_size["x"] + 2 * allowances.get("x", 2.0),
            "y": finished_size["y"] + 2 * allowances.get("y", 2.0),
            "z": finished_size["z"] + 2 * allowances.get("z", 2.0),
        }'''

new = '''# Auto-populate finished dimensions from CAD geometry - ALWAYS use CAD data when available
    geometry = analysis_row.data.get("geometry") or analysis_row.data.get("geometry_summary") or {}

    # Try multiple locations for bbox data
    bbox = None
    for key in ["bbox", "bounding_box", "bounds"]:
        if key in geometry:
            bbox = geometry[key]
            break

    # Also check nested structure
    if bbox is None and "geometry_summary" in analysis_row.data:
        geom_summary = analysis_row.data.get("geometry_summary", {})
        bbox = geom_summary.get("bbox") or {}

    low = bbox.get("min", {}) if bbox else {}
    high = bbox.get("max", {}) if bbox else {}

    finished_size = {
        "x": float(high.get("x", 0) - low.get("x", 0)),
        "y": float(high.get("y", 0) - low.get("y", 0)),
        "z": float(high.get("z", 0) - low.get("z", 0)),
    }

    # Only use CAD data if we have valid dimensions (non-zero)
    has_valid_cad = finished_size["x"] > 0 or finished_size["y"] > 0 or finished_size["z"] > 0

    # Always use CAD dimensions when valid, overriding any frontend 0 values
    if has_valid_cad:
        config["finished_bbox"] = {
            "size": finished_size,
            "bbox": {"min": low, "max": high},
        }
    # Auto-calculate stock dimensions from finished + allowance
    if not config.get("stock_dimensions") or not has_valid_cad:
        allowances = config.get("allowances", {"x": 2.0, "y": 2.0, "z": 2.0})
        if has_valid_cad:
            config["stock_dimensions"] = {
                "x": finished_size["x"] + 2 * allowances.get("x", 2.0),
                "y": finished_size["y"] + 2 * allowances.get("y", 2.0),
                "z": finished_size["z"] + 2 * allowances.get("z", 2.0),
            }'''

if old in content:
    content = content.replace(old, new)
    with open('app/api/v1/jobeval.py', 'w') as f:
        f.write(content)
    print('REPLACED SUCCESSFULLY')
else:
    print('OLD STRING NOT FOUND')
    idx = content.find('Auto-populate finished dimensions')
    if idx >= 0:
        print('Found at index', idx)
        print(repr(content[idx:idx+500]))
    else:
        print('Not found at all')