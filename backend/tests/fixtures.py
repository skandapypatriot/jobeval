"""Committed-size test fixtures generated on demand (deterministic)."""

from __future__ import annotations

import zipfile
from pathlib import Path

import pymupdf


def make_vector_pdf(path: Path, *, unit_decl: str = "UNITS: MM") -> Path:
    """A simple bracket drawing: rectangle, 4 holes, dimensions, title block."""

    document = pymupdf.open()
    page = document.new_page(width=842, height=595)  # A4 landscape
    # Part outline
    page.draw_rect(pymupdf.Rect(200, 150, 600, 400), width=1.2)
    # 4 holes
    for x in (240, 560):
        for y in (190, 360):
            page.draw_circle((x, y), 14, width=1.0)
    # Center slot
    page.draw_line((350, 275), (450, 275), width=1.0)
    page.draw_line((350, 325), (450, 325), width=1.0)
    # Dimension text
    page.insert_text((200, 140), "400", fontsize=12)
    page.insert_text((160, 150), "250", fontsize=12)
    page.insert_text((225, 180), "⌀8 ±0.1  4x", fontsize=10)
    page.insert_text((345, 270), "50", fontsize=10)
    page.insert_text((345, 340), "R3", fontsize=10)
    # Notes block
    page.insert_text((40, 500), "MATERIAL: AL 6061-T6", fontsize=11)
    page.insert_text((40, 515), "FINISH: ANODIZE", fontsize=11)
    page.insert_text((40, 530), unit_decl, fontsize=11)
    page.insert_text((40, 545), "GENERAL TOLERANCES ±0.1", fontsize=11)
    # Title block
    page.insert_text((640, 500), "PART NO: BR-1042", fontsize=11)
    page.insert_text((640, 515), "REV: C", fontsize=11)
    page.insert_text((640, 530), "SCALE 1:1", fontsize=11)
    page.insert_text((640, 545), "SHEET 1/1", fontsize=11)
    document.save(str(path))
    document.close()
    return path


def make_inch_pdf(path: Path) -> Path:
    return make_vector_pdf(path, unit_decl="ALL DIMENSIONS IN INCHES")


def make_scanned_pdf(path: Path) -> Path:
    """Rasterize the vector PDF and embed as image-only pages."""

    vector_path = path.with_name("scanned_source.pdf")
    make_vector_pdf(vector_path)
    document = pymupdf.open(str(vector_path))
    new_document = pymupdf.open()
    for page in document:
        pixmap = page.get_pixmap(dpi=110)
        new_page = new_document.new_page(width=page.rect.width, height=page.rect.height)
        new_page.insert_image(new_page.rect, pixmap=pixmap)
    new_document.save(str(path))
    new_document.close()
    document.close()
    vector_path.unlink(missing_ok=True)
    return path


def make_broken_pdf(path: Path) -> Path:
    path.write_bytes(b"%PDF-1.7\nthis file is truncated abruptly")
    return path


def make_dxf(path: Path) -> Path:
    import ezdxf

    document = ezdxf.new("R2010", setup=True)
    document.header["$INSUNITS"] = 4  # mm
    modelspace = document.modelspace()
    modelspace.add_line((0, 0), (100, 0))
    modelspace.add_line((100, 0), (100, 50))
    modelspace.add_line((100, 50), (0, 50))
    modelspace.add_line((0, 50), (0, 0))
    modelspace.add_text("BRACKET DXF", height=5).set_placement((10, 55))
    modelspace.add_text("MATERIAL: AL 6061-T6", height=3).set_placement((10, 62))
    dim = modelspace.add_linear_dim(base=(0, -10), p1=(0, 0), p2=(100, 0))
    dim.render()
    document.saveas(str(path))
    return path


def make_step(path: Path) -> Path:
    """A rectangular plate with 4 through holes via build123d."""

    from build123d import Box, Cylinder, Pos

    plate = Box(120, 80, 10)
    holes = [Pos(x, y, 0) * Cylinder(radius=4, height=20) for x in (15, 105) for y in (15, 65)]
    part = plate
    for hole in holes:
        part = part - hole
    from build123d import export_step

    export_step(part, str(path))
    return path


def make_zip(path: Path, members: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    return path
