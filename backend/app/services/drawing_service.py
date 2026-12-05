"""PDF and DXF drawing extraction.

Text and vector information is extracted deterministically from the source
file.  For scanned/raster PDFs, Nemotron-3.5-Super-VL vision-language model
on NVIDIA NIM extracts dimensions, features, material specs, and GD&T
directly from rendered page images.  Tesseract OCR is no longer used.
"""

from __future__ import annotations

import asyncio
import base64
import logging
import re
from pathlib import Path
from typing import Any

import fitz  # type: ignore

from app.services.nemotron_vlm_service import NemotronVLMService

_DIMENSION_PATTERNS = (
    ("diameter", re.compile(r"(?:Ø|DIAM(?:ETER)?)\s*([0-9]+(?:\.[0-9]+)?)", re.I)),
    ("radius", re.compile(r"(?:R|RADIUS)\s*([0-9]+(?:\.[0-9]+)?)", re.I)),
    ("depth", re.compile(r"(?:DEPTH|⌴)\s*([0-9]+(?:\.[0-9]+)?)", re.I)),
    ("thread", re.compile(r"\b(?:M|UNC|UNF)\s*([0-9]+(?:\.[0-9]+)?)", re.I)),
    ("chamfer", re.compile(r"(?:CHAMFER|CHM)\s*([0-9]+(?:\.[0-9]+)?)", re.I)),
    ("fillet_radius", re.compile(r"(?:FILLET)\s*R?\s*([0-9]+(?:\.[0-9]+)?)", re.I)),
    ("angular", re.compile(r"([0-9]+(?:\.[0-9]+)?)\s*°", re.I)),
    (
        "linear",
        re.compile(r"^([0-9]+(?:\.[0-9]+)?)\s*(?:mm|MM)?(?:\s*±\s*([0-9]+(?:\.[0-9]+)?))?$", re.I),
    ),
)

# Minimum text length to consider a PDF as having embedded text (not scanned)
_MIN_TEXT_LENGTH = 50

logger = logging.getLogger(__name__)


class DrawingService:
    """Extract dimensions, notes, title data, and evidence from drawings.

    PDF pages with embedded text are parsed directly.  Raster/scanned pages
    are sent to Nemotron-3.5-Super-VL on NVIDIA NIM for vision-language
    extraction of dimensions, features, material specs, and GD&T.
    """

    def __init__(self, ocr_languages: list[str] | None = None, auto_install_ocr: bool = True) -> None:
        from app.core.config import get_settings

        settings = get_settings()
        self.ocr_languages = (
            ocr_languages or settings.OCR_LANGUAGES
            if hasattr(settings, "OCR_LANGUAGES")
            else ["en"]
        )
        # Tesseract OCR is no longer used.  Nemotron-3.5-Super-VL on NVIDIA NIM
        # handles all PDF page analysis (embedded text + raster pages).
        self.ocr_available = False
        self.ocr_reason = "Tesseract OCR disabled; Nemotron-3.5-Super-VL handles PDF analysis"
        self.vlm_service = NemotronVLMService()

    # ------------------------------------------------------------------
    # OCR helpers
    # ------------------------------------------------------------------

    async def _analyze_page_with_vlm(
        self,
        page,
        page_number: int,
    ) -> dict[str, Any]:
        """Send a rendered PDF page image to Nemotron-3.5-Super-VL for
        vision-language extraction of dimensions, features, material specs,
        and GD&T."""
        mat = fitz.Matrix(200 / 72, 200 / 72)
        pix = page.get_pixmap(matrix=mat)
        png_bytes = pix.tobytes("png")
        b64_png = base64.b64encode(png_bytes).decode("ascii")

        vlm = NemotronVLMService()
        if not vlm.is_available():
            return {
                "error": "Nemotron VLM not available (no NVIDIA NIM API key)",
                "page_number": page_number,
                "extraction_method": "nemotron_35_super_vl",
                "available": False,
            }

        try:
            result = await vlm._analyze_single_page(page_number, b64_png)
        except Exception as exc:
            logger.exception(
                "Nemotron VLM failed for page %d", page_number
            )
            return {
                "error": str(exc),
                "page_number": page_number,
                "extraction_method": "nemotron_35_super_vl",
                "available": True,
            }

        return result

    # ------------------------------------------------------------------
    # Drawing processing
    # ------------------------------------------------------------------

    async def process_drawing(self, file_path: Path, project_id: str | None = None) -> dict[str, Any]:
        path = Path(file_path)
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            result = await self._process_pdf(path)
        elif suffix == ".dxf":
            result = self._process_dxf(path)
        else:
            raise ValueError(f"Unsupported drawing format: {suffix}")
        result["source_file"] = {
            "filename": path.name,
            "path": str(path),
            "size_bytes": path.stat().st_size,
        }
        result["project_id"] = project_id
        result["ocr"] = {
            "available": False,
            "reason": "Tesseract OCR disabled; Nemotron-3.5-Super-VL handles PDF analysis",
            "used": False,
            "auto_install_attempted": False,
        }
        result["vlm"] = {
            "available": NemotronVLMService().is_available(),
            "model": NemotronVLMService().model if NemotronVLMService().is_available() else None,
            "used": result.get("vlm_used", False),
        }
        return result

    # ------------------------------------------------------------------
    # BBox helper
    # ------------------------------------------------------------------

    @staticmethod
    def _bbox(box: Any) -> list[float]:
        values = [round(float(value), 3) for value in box] if box else [0.0, 0.0, 0.0, 0.0]
        while len(values) < 4:
            values.append(0.0)
        return values[:4]

    # ------------------------------------------------------------------
    # Dimension parsing
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_dimensions(text: str, page: int, bbox: list[float], source: str, unit: str = "mm") -> list[dict[str, Any]]:
        dimensions: list[dict[str, Any]] = []
        for dimension_type, pattern in _DIMENSION_PATTERNS:
            match = pattern.search(text)
            if not match:
                continue
            try:
                value = float(match.group(1))
            except (TypeError, ValueError):
                continue
            tolerance = None
            if len(match.groups()) > 1 and match.group(2):
                tolerance = {"upper": float(match.group(2)), "lower": -float(match.group(2)), "text": match.group(0)}
            dimensions.append(
                {
                    "id": f"D-{page}-{len(dimensions):03d}",
                    "type": dimension_type,
                    "value": value,
                    "unit": unit,
                    "tolerance": tolerance,
                    "text": text,
                    "page": page,
                    "bbox": bbox,
                    "source": source,
                    "confidence": 0.92 if source.endswith("text") else 0.75,
                    "evidence": {"page": page, "bbox": bbox, "text": text, "source": source},
                }
            )
            break
        return dimensions

    @staticmethod
    def _detect_unit_from_texts(texts: list[dict[str, Any]]) -> str:
        """Detect the drawing's length unit from extracted text.

        Only converts to inches when the drawing explicitly specifies inches
        (``INCH``, ``IN``, ``"``, ``IMPERIAL``, ``DIMENSIONS ARE IN INCHES``,
        etc.).  Otherwise defaults to millimetres so no unit conversion is
        applied without the drawing's consent.
        """
        blob = " ".join(t.get("text", "") for t in texts).upper()
        inch_indicators = (
            "INCH", 'IN "', '" IN', "IMPERIAL", "DIMENSIONS ARE IN INCHES",
            "ALL DIMENSIONS IN INCHES", "UNITS: INCH", "UNITS=INCH",
        )
        if any(ind in blob for ind in inch_indicators):
            return "inch"
        # Explicit millimetre declarations keep the default (no conversion needed).
        return "mm"

    @staticmethod
    def _categorise_note(text: str) -> str:
        upper = text.upper()
        if any(word in upper for word in ("MATERIAL", "AL 6061", "ALUMIN", "STEEL", "BRASS", "COPPER")):
            return "material"
        if any(word in upper for word in ("FINISH", "ANOD", "PLATE", "PAINT", "COAT")):
            return "finish"
        if any(word in upper for word in ("TOLERANCE", "GD&T", "FLATNESS", "POSITION", "PERPENDICULAR")):
            return "gdt_or_tolerance"
        return "general"

    def _extract_gdt(self, text: str, page: int, bbox: list[float]) -> list[dict[str, Any]]:
        patterns = {
            "flatness": r"FLATNESS|⏥",
            "straightness": r"STRAIGHTNESS",
            "circularity": r"CIRCULARITY|ROUNDNESS",
            "cylindricity": r"CYLINDRICITY",
            "parallelism": r"PARALLELISM",
            "perpendicularity": r"PERPENDICULARITY",
            "angularity": r"ANGULARITY",
            "position": r"POSITION|POS",
            "concentricity": r"CONCENTRICITY",
        }
        for name, pattern in patterns.items():
            if re.search(pattern, text, re.I):
                value_match = re.search(r"([0-9]+(?:\.[0-9]+)?)", text)
                return [
                    {
                        "id": f"GT-{page}-001",
                        "type": name,
                        "value": float(value_match.group(1)) if value_match else None,
                        "datums": re.findall(r"\b([A-Z])\b", text)[:3],
                        "text": text,
                        "page": page,
                        "bbox": bbox,
                        "source": "text",
                        "confidence": 0.88,
                        "evidence": {"page": page, "bbox": bbox, "text": text},
                    }
                ]
        return []

    def _title_block(self, texts: list[dict[str, Any]]) -> dict[str, Any] | None:
        if not texts:
            return None
        candidates = sorted(
            texts, key=lambda item: (item.get("bbox", [0, 0, 0, 0])[1], item.get("bbox", [0, 0, 0, 0])[0]), reverse=True
        )
        blob = " ".join(item["text"] for item in candidates)
        fields: dict[str, Any] = {}
        patterns = {
            "part_number": r"(?:PART\s*(?:NO|NUMBER|#)|P/N)\s*[:]?\s*([A-Z0-9._-]+)",
            "revision": r"(?:REV(?:ISION)?)\s*[:]?\s*([A-Z0-9]+)",
            "material": r"(?:MATERIAL|MAT)\s*[:]?\s*([A-Za-z0-9 ._-]+)",
            "finish": r"(?:FINISH)\s*[:]?\s*([A-Za-z0-9 ._-]+)",
            "title": r"(?:TITLE|DESCRIPTION)\s*[:]?\s*([A-Za-z0-9 ._-]+)",
            "scale": r"(?:SCALE)\s*[:]?\s*([0-9:]+)",
        }
        for key, pattern in patterns.items():
            match = re.search(pattern, blob, re.I)
            if match:
                fields[key] = match.group(1).strip()
        return fields or None

    # ------------------------------------------------------------------
    # PDF processing
    # ------------------------------------------------------------------

    async def _process_pdf(self, path: Path) -> dict[str, Any]:
        path = Path(path).resolve()
        if not path.exists():
            raise FileNotFoundError(f"PDF file not found at {path}")
        try:
            document = fitz.open(str(path))
        except Exception as exc:
            raise RuntimeError(
                f"PDF parsing requires PyMuPDF (fitz). Failed to open {path}: {exc}"
            ) from exc

        pages: list[dict[str, Any]] = []
        try:
            for page_index, page in enumerate(document):
                page_number = page_index + 1
                raw_text = page.get_text("dict")
                texts: list[dict[str, Any]] = []
                dimensions: list[dict[str, Any]] = []
                notes: list[dict[str, Any]] = []
                gdt: list[dict[str, Any]] = []

                # Detect the page's length unit from embedded text before
                # parsing dimensions, so we never force mm on an inch drawing.
                page_unit = self._detect_unit_from_texts(
                    [
                        {"text": " ".join(span.get("text", "") for line in block.get("lines", []) for span in line.get("spans", []))}
                        for block in raw_text.get("blocks", [])
                        if block.get("type") == 0
                    ]
                )

                # Extract embedded text
                for block in raw_text.get("blocks", []):
                    if block.get("type") != 0:
                        continue
                    bbox = self._bbox(block.get("bbox", [0, 0, 0, 0]))
                    text = " ".join(
                        span.get("text", "")
                        for line in block.get("lines", [])
                        for span in line.get("spans", [])
                    ).strip()
                    if not text:
                        continue
                    item = {"text": text, "bbox": bbox, "page": page_number, "source": "pdf_text"}
                    texts.append(item)
                    dimensions.extend(
                        self._parse_dimensions(text, page_number, bbox, "pdf_text", unit=page_unit)
                    )
                    gdt.extend(self._extract_gdt(text, page_number, bbox))
                    notes.append(
                        {
                            "id": f"N-{page_number}-{len(notes):03d}",
                            "text": text,
                            "category": self._categorise_note(text),
                            "page": page_number,
                            "bbox": bbox,
                            "source": "pdf_text",
                            "confidence": 0.95,
                            "evidence": {"page": page_number, "bbox": bbox, "text": text},
                        }
                    )

                # Check if page has embedded text or is raster-only
                has_embedded_text = len(texts) > 0
                total_text_length = sum(len(t["text"]) for t in texts)

                # If no embedded text or too little text, send the page image
                # to Nemotron-3.5-Super-VL for vision-language extraction.
                vlm_used = False
                vlm_result: dict[str, Any] = {}
                if not has_embedded_text or total_text_length < _MIN_TEXT_LENGTH:
                    try:
                        vlm_result = await self._analyze_page_with_vlm(page, page_number)
                        vlm_used = True
                    except Exception as exc:  # pragma: no cover - defensive
                        logger.warning(
                            "Nemotron VLM failed for page %d: %s", page_number, exc
                        )
                        vlm_result = {
                            "error": str(exc),
                            "page_number": page_number,
                            "extraction_method": "nemotron_35_super_vl",
                            "available": False,
                        }

                # Merge VLM-extracted dimensions, notes, GD&T into the page.
                if vlm_used and not vlm_result.get("error"):
                    for dim in vlm_result.get("dimensions", []):
                        dim = NemotronVLMService._convert_to_metric(dim)
                        dimensions.append(
                            {
                                "id": dim.get("id", f"D-VLM-{page_number}-{len(dimensions):03d}"),
                                "type": dim.get("type", "linear"),
                                "value": dim.get("value"),
                                "unit": dim.get("unit", "mm"),
                                "text": dim.get("text", ""),
                                "tolerance": dim.get("tolerance"),
                                "page": page_number,
                                "bbox": [0.0, 0.0, 0.0, 0.0],
                                "source": "vlm_nemotron",
                                "confidence": 0.85,
                                "evidence": {
                                    "page": page_number,
                                    "bbox": [0.0, 0.0, 0.0, 0.0],
                                    "text": dim.get("text", ""),
                                    "source": "nemotron_vlm",
                                },
                                "feature": dim.get("feature"),
                            }
                        )
                    for note in vlm_result.get("notes", []):
                        notes.append(
                            {
                                "id": note.get("id", f"N-VLM-{page_number}-{len(notes):03d}"),
                                "text": note.get("text", ""),
                                "category": note.get("category", "general"),
                                "page": page_number,
                                "bbox": [0.0, 0.0, 0.0, 0.0],
                                "source": "vlm_nemotron",
                                "confidence": 0.85,
                                "evidence": {
                                    "page": page_number,
                                    "bbox": [0.0, 0.0, 0.0, 0.0],
                                    "text": note.get("text", ""),
                                    "source": "nemotron_vlm",
                                },
                            }
                        )
                    for g in vlm_result.get("gdt", []):
                        g = NemotronVLMService._convert_to_metric(g)
                        gdt.append(
                            {
                                "id": g.get("id", f"G-VLM-{page_number}-{len(gdt):03d}"),
                                "type": g.get("type", "position"),
                                "value": g.get("value"),
                                "datums": g.get("datums", []),
                                "text": g.get("text", ""),
                                "page": page_number,
                                "bbox": [0.0, 0.0, 0.0, 0.0],
                                "source": "vlm_nemotron",
                                "confidence": 0.85,
                                "evidence": {
                                    "page": page_number,
                                    "bbox": [0.0, 0.0, 0.0, 0.0],
                                    "text": g.get("text", ""),
                                    "source": "nemotron_vlm",
                                },
                            }
                        )

                vectors = []
                for drawing in page.get_drawings():
                    vectors.append(
                        {
                            "type": "vector_path",
                            "rect": self._bbox(drawing.get("rect", [0, 0, 0, 0])),
                            "item_count": len(drawing.get("items", [])),
                            "page": page_number,
                            "source": "pdf_vector",
                        }
                    )

                # Collect VLM title block and material spec at the document level.
                pages.append(
                    {
                        "page": page_number,
                        "width": round(float(page.rect.width), 3),
                        "height": round(float(page.rect.height), 3),
                        "unit": "pt",
                        "texts": texts,
                        "raw_text": texts,
                        "dimensions": dimensions,
                        "notes": notes,
                        "gdt": gdt,
                        "vectors": vectors,
                        "title_block": self._title_block(texts),
                        "source": {"format": "pdf", "page": page_number},
                        "has_embedded_text": has_embedded_text,
                        "vlm_used": vlm_used,
                        "vlm_result": vlm_result,
                        "vlm_error": vlm_result.get("error") if vlm_used else None,
                    }
                )
        finally:
            document.close()

        # Aggregate VLM title_block and material_specification from all pages.
        aggregate = self._aggregate(pages, "pdf")
        vlm_title_blocks = []
        vlm_material_specs = []
        for page_data in pages:
            vr = page_data.get("vlm_result") or {}
            tb = vr.get("title_block") or {}
            if isinstance(tb, dict) and tb:
                vlm_title_blocks.append(tb)
            ms = vr.get("material_specification") or {}
            if isinstance(ms, dict) and ms:
                vlm_material_specs.append(ms)

        if vlm_title_blocks:
            merged_tb: dict[str, Any] = {}
            for tb in vlm_title_blocks:
                for k, v in tb.items():
                    if v and k not in merged_tb:
                        merged_tb[k] = v
            if merged_tb:
                aggregate["title_block"] = merged_tb

        if vlm_material_specs:
            merged_ms: dict[str, Any] = {}
            for ms in vlm_material_specs:
                for k, v in ms.items():
                    if v and k not in merged_ms:
                        merged_ms[k] = v
            if merged_ms:
                aggregate["material_specification"] = merged_ms

        # Aggregate general_tolerance from all pages (first non-null wins - applies to entire part)
        vlm_general_tolerances = []
        for page_data in pages:
            vr = page_data.get("vlm_result") or {}
            gt = vr.get("general_tolerance") or {}
            if isinstance(gt, dict) and gt:
                vlm_general_tolerances.append(gt)

        if vlm_general_tolerances:
            merged_gt: dict[str, Any] = {}
            for gt in vlm_general_tolerances:
                for k, v in gt.items():
                    if v and k not in merged_gt:
                        merged_gt[k] = v
            if merged_gt:
                aggregate["general_tolerance"] = merged_gt

        aggregate["vlm_available"] = NemotronVLMService().is_available()
        aggregate["vlm_used"] = any(p.get("vlm_used") for p in pages)
        return aggregate

    # ------------------------------------------------------------------
    # DXF processing
    # ------------------------------------------------------------------

    def _process_dxf(self, path: Path) -> dict[str, Any]:
        try:
            import ezdxf  # type: ignore
        except Exception as exc:
            raise RuntimeError("DXF parsing requires ezdxf") from exc
        document = ezdxf.readfile(str(path))
        # Detect the DXF drawing unit up front so dimensions are recorded in
        # their native unit and only converted to mm when the drawing specifies
        # inches (never forced without the drawing's consent).
        unit_code = document.header.get("$INSUNITS", 0)
        dxf_unit = {1: "inch", 2: "feet", 4: "mm", 5: "cm", 6: "m"}.get(unit_code, "mm")
        page_texts: list[dict[str, Any]] = []
        dimensions: list[dict[str, Any]] = []
        vectors: list[dict[str, Any]] = []
        notes: list[dict[str, Any]] = []
        for entity in document.modelspace():
            dxftype = entity.dxftype()
            try:
                raw_bbox = list(entity.dxf.bbox()) if hasattr(entity.dxf, "bbox") else []
            except Exception:
                raw_bbox = []
            bbox = self._bbox(raw_bbox)
            if dxftype in {"TEXT", "MTEXT", "ATTRIB", "ATTDEF"}:
                text = entity.dxf.text if dxftype == "TEXT" else getattr(entity.dxf, "text", "")
                if not text and dxftype == "MTEXT":
                    text = entity.text
                item = {
                    "text": str(text).strip(),
                    "bbox": bbox,
                    "page": 1,
                    "source": "dxf_text",
                }
                page_texts.append(item)
                dimensions.extend(
                    self._parse_dimensions(item["text"], 1, item["bbox"], "dxf_text", unit=dxf_unit)
                )
                notes.append(
                    {
                        "id": f"N-1-{len(notes):03d}",
                        "text": item["text"],
                        "category": self._categorise_note(item["text"]),
                        "page": 1,
                        "bbox": bbox,
                        "source": "dxf_text",
                        "confidence": 0.95,
                        "evidence": {"page": 1, "bbox": bbox, "text": item["text"]},
                    }
                )
            elif dxftype == "DIMENSION":
                try:
                    measurement = float(entity.get_measurement())
                except Exception:
                    measurement = None
                text = str(entity.dxf.text if hasattr(entity.dxf, "text") else "")
                item = {
                    "id": f"D-DXF-{len(dimensions):03d}",
                    "type": "linear",
                    "value": measurement,
                    "unit": dxf_unit,
                    "text": text,
                    "page": 1,
                    "bbox": bbox,
                    "source": "dxf_dimension",
                    "confidence": 0.9,
                    "evidence": {"page": 1, "bbox": bbox, "entity": dxftype},
                }
                # DXF $INSUNITS=inch is explicit drawing consent to convert to mm.
                if dxf_unit == "inch" and isinstance(measurement, (int, float)):
                    item["value"] = round(measurement * 25.4, 3)
                    item["unit"] = "mm"
                    item["_converted_from_inch"] = True
                dimensions.append(item)
            elif dxftype in {"LINE", "CIRCLE", "ARC", "LWPOLYLINE", "POLYLINE", "SPLINE"}:
                vectors.append(
                    {
                        "type": dxftype.lower(),
                        "bbox": bbox,
                        "page": 1,
                        "source": "dxf_vector",
                    }
                )
        page = {
            "page": 1,
            "width": 0.0,
            "height": 0.0,
            "unit": dxf_unit,
            "texts": page_texts,
            "raw_text": page_texts,
            "dimensions": dimensions,
            "notes": notes,
            "gdt": [],
            "vectors": vectors,
            "title_block": self._title_block(page_texts),
            "source": {"format": "dxf", "page": 1},
            "has_embedded_text": len(page_texts) > 0,
            "ocr_used": False,
        }
        return self._aggregate([page], "dxf")

    # ------------------------------------------------------------------
    # Aggregation
    # ------------------------------------------------------------------

    @staticmethod
    def _aggregate(pages: list[dict[str, Any]], format_name: str) -> dict[str, Any]:
        all_text = [text for page in pages for text in page.get("raw_text", [])]
        all_dimensions = [dimension for page in pages for dimension in page.get("dimensions", [])]
        all_notes = [note for page in pages for note in page.get("notes", [])]
        all_gdt = [item for page in pages for item in page.get("gdt", [])]
        vectors = [item for page in pages for item in page.get("vectors", [])]
        material = next((note["text"] for note in all_notes if note["category"] == "material"), None)
        finish = next((note["text"] for note in all_notes if note["category"] == "finish"), None)
        title = next((page.get("title_block") for page in pages if page.get("title_block")), None)
        return {
            "format": format_name,
            "pages": pages,
            "total_pages": len(pages),
            "dimensions": all_dimensions,
            "notes": all_notes,
            "gdt": all_gdt,
            "vectors": vectors,
            "candidates": {
                "dimensions": all_dimensions,
                "tolerances": [d for d in all_dimensions if d.get("tolerance")],
                "material": material,
                "finish": finish,
                "title": title,
                "gdt": all_gdt,
            },
            "warnings": [] if all_text else ["No text was found; OCR may be required for scanned drawings."],
            "ocr_status": None,  # Will be filled by process_drawing
        }
