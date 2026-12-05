with open('app/api/v1/jobeval.py', 'r') as f:
    lines = f.readlines()

# Replace lines 971-1009 (0-indexed: 971 to 1008 inclusive)
# Line 971: '# Auto-populate finished dimensions from CAD geometry if not provided'
# Line 1009: last line of old block (blank line before 'estimate = pricing_service...')

new_lines = [
    '# Auto-populate finished dimensions from CAD geometry - ALWAYS use CAD data when available\n',
    '    geometry = analysis_row.data.get("geometry") or analysis_row.data.get("geometry_summary") or {}\n',
    '    \n',
    '    # Try multiple locations for bbox data\n',
    '    bbox = None\n',
    '    for key in ["bbox", "bounding_box", "bounds"]:\n',
    '        if key in geometry:\n',
    '            bbox = geometry[key]\n',
    '            break\n',
    '    \n',
    '    # Also check nested structure\n',
    '    if bbox is None and "geometry_summary" in analysis_row.data:\n',
    '        geom_summary = analysis_row.data.get("geometry_summary", {})\n',
    '        bbox = geom_summary.get("bbox") or {}\n',
    '    \n',
    '    low = bbox.get("min", {}) if bbox else {}\n',
    '    high = bbox.get("max", {}) if bbox else {}\n',
    '    \n',
    '    finished_size = {\n',
    '        "x": float(high.get("x", 0) - low.get("x", 0)),\n',
    '        "y": float(high.get("y", 0) - low.get("y", 0)),\n',
    '        "z": float(high.get("z", 0) - low.get("z", 0)),\n',
    '    }\n',
    '    \n',
    '    # Only use CAD data if we have valid dimensions (non-zero)\n',
    '    has_valid_cad = finished_size["x"] > 0 or finished_size["y"] > 0 or finished_size["z"] > 0\n',
    '    \n',
    '    # Always use CAD dimensions when valid, overriding any frontend 0 values\n',
    '    if has_valid_cad:\n',
    '        config["finished_bbox"] = {\n',
    '            "size": finished_size,\n',
    '            "bbox": {"min": low, "max": high},\n',
    '        }\n',
    '    # Auto-calculate stock dimensions from finished + allowance\n',
    '    if not config.get("stock_dimensions") or not has_valid_cad:\n',
    '        allowances = config.get("allowances", {"x": 2.0, "y": 2.0, "z": 2.0})\n',
    '        if has_valid_cad:\n',
    '            config["stock_dimensions"] = {\n',
    '                "x": finished_size["x"] + 2 * allowances.get("x", 2.0),\n',
    '                "y": finished_size["y"] + 2 * allowances.get("y", 2.0),\n',
    '                "z": finished_size["z"] + 2 * allowances.get("z", 2.0),\n',
    '            }\n',
    '    \n',
]

with open('app/api/v1/jobeval.py', 'r') as f:
    lines = f.readlines()

# Replace lines 971-1009 (0-indexed: 971 to 1008 inclusive)
# Line 971 is '# Auto-populate finished dimensions from CAD geometry if not provided'
# Line 1009 is the blank line before 'estimate = pricing_service.calculate('

new_lines = lines[:971] + new_lines + lines[1009:]

with open('app/api/v1/jobeval.py', 'w') as f:
    f.writelines(new_lines)

print('REPLACED SUCCESSFULLY')