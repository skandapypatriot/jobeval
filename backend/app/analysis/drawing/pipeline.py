"""Per-page PDF/DXF analysis pipeline - the core drawing deliverable.

One call per asset: classify, render, (optionally) VLM, merge, and return the
normalized :class:`DrawingDocModel` plus per-page records for persistence.
Per-page failures never fail the document (§16.6).
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

from app.analysis import confidence as confidence_module
from app.analysis.drawing import merge as merge_module
from app.analysis.drawing import normalize as normalize_module
from app.analysis.drawing import prompt as prompt_module
from app.analysis.drawing.dxf import parse_dxf
from app.analysis.drawing.schema import VlmPageResult
from app.analysis.drawing.text_layer import TextLayer, classify_page, extract_text_layer
from app.analysis.drawing.vlm import VlmClient, VlmInvalidJson, VlmUnavailable, image_sha256
from app.core.errors import AppError
from app.domain.enums import PageStatus, UnitSource, VlmPolicy, VlmStatus
from app.domain.schemas import (
    AiSettings,
    DrawingDocModel,
    PageDoc,
    TitleBlockField,
    Warn,
)

logger = logging.getLogger(__name__)

PARSER_VERSION = f"drawing-3.0.0+{prompt_module.parser_version()}"


class PdfEncrypted(AppError):
    def __init__(self) -> None:
        super().__init__(
            "PDF_ENCRYPTED", "The PDF is password protected.", status_code=422
        )


class PdfTooManyPages(AppError):
    def __init__(self, pages: int, cap: int) -> None:
        super().__init__(
            "PDF_TOO_MANY_PAGES",
            f"The PDF has {pages} pages; the limit is {cap}.",
            status_code=422,
        )


class PdfInvalid(AppError):
    def __init__(self, detail: str) -> None:
        super().__init__("PDF_INVALID", f"The PDF could not be read: {detail}", status_code=422)


@dataclass
class PageRecord:
    """Everything needed to persist one drawing_pages row."""

    page_no: int
    width_pt: float
    height_pt: float
    rotation: int
    classification: str
    status: str
    confidence: float
    text_chars: int
    vector_paths: int
    image_png: bytes | None
    image_width_px: int | None
    image_height_px: int | None
    vlm_raw: dict | None
    vlm_status: str
    doc: PageDoc


@dataclass
class DrawingResult:
    doc: DrawingDocModel
    pages: list[PageRecord] = field(default_factory=list)
    warnings: list[Warn] = field(default_factory=list)


def analyze_drawing(
    *,
    pdf_path: Path | None,
    pdf_bytes: bytes | None = None,
    asset_id: str,
    sha256: str,
    ai: AiSettings,
    vlm_policy: VlmPolicy,
    page_cache: dict[str, VlmPageResult] | None = None,
    emit=None,
    cancel_check=None,
    fake_vlm: bool = False,
    original_filename: str | None = None,
) -> DrawingResult:
    """Analyse one drawing asset (synchronous entry point).

    ``emit(event_type, **payload)`` receives progress callbacks; VLM calls run
    under a bounded semaphore so concurrent pages do not flood the provider.
    ``original_filename`` is the uploaded name (not the generated blob name) and
    is used only for explicit quantity-tag reconciliation.
    """

    if pdf_path is None:
        raise AppError("VALIDATION_FAILED", "No drawing file was provided.")

    if pdf_path.suffix.lower() == ".dxf":
        data = pdf_bytes if pdf_bytes is not None else pdf_path.read_bytes()
        doc = parse_dxf(data, asset_id)
        doc.confidence = doc.pages[0].confidence if doc.pages else 0.0
        doc.filename_quantity = normalize_module.parse_filename_quantity(original_filename)
        doc.warnings = merge_module.build_document_warnings(doc)
        return DrawingResult(doc=doc)

    doc = _analyze_pdf(
        pdf_path=pdf_path,
        asset_id=asset_id,
        sha256=sha256,
        ai=ai,
        vlm_policy=vlm_policy,
        page_cache=page_cache if page_cache is not None else {},
        emit=emit,
        cancel_check=cancel_check,
        fake_vlm=fake_vlm,
        original_filename=original_filename,
    )
    return doc


def _analyze_pdf(
    *,
    pdf_path: Path,
    asset_id: str,
    sha256: str,
    ai: AiSettings,
    vlm_policy: VlmPolicy,
    page_cache: dict[str, VlmPageResult],
    emit,
    cancel_check,
    fake_vlm: bool = False,
    original_filename: str | None = None,
) -> DrawingResult:
    try:
        document = pymupdf.open(pdf_path)
    except Exception as exc:
        raise PdfInvalid(str(exc)) from exc
    with document:
        if document.needs_pass:
            raise PdfEncrypted()
        page_count = document.page_count
        if page_count < 1:
            raise PdfInvalid("The document has no pages")
        if page_count > 1000:
            raise PdfTooManyPages(page_count, 1000)

        # --- Pass 1: text/vector extraction and classification ----------------
        layers: list[TextLayer] = []
        classifications: list[str] = []
        for page_no in range(page_count):
            if cancel_check and cancel_check():
                raise AppError("RUN_CANCELLED", "Cancelled during drawing analysis.", status_code=409)
            layer = extract_text_layer(document[page_no], page_no + 1)
            layers.append(layer)
            classifications.append(classify_page(layer))

        all_texts = [span.text for layer in layers for span in layer.spans]
        units, units_confidence = normalize_module.detect_unit_from_texts(all_texts)
        if units == "unknown":
            units = "mm"
            units_source = UnitSource.ASSUMED
        else:
            units_source = UnitSource.DRAWING

        # --- VLM page selection ------------------------------------------------
        vlm_pages = _select_vlm_pages(classifications, vlm_policy, ai.max_pages)
        vlm_client = VlmClient(ai, fake=fake_vlm)
        semaphore = asyncio.Semaphore(ai.max_concurrency)

        async def _run_pages() -> dict[int, VlmPageResult | Exception]:
            results: dict[int, VlmPageResult | Exception] = {}

            async def one(page_no: int) -> None:
                async with semaphore:
                    if cancel_check and cancel_check():
                        results[page_no] = AppError(
                            "RUN_CANCELLED", "Cancelled.", status_code=409
                        )
                        return
                    layer = layers[page_no - 1]
                    image, _width_px, _height_px = _render(document, page_no - 1, ai.page_dpi)
                    cache_key = (
                        f"{image_sha256(image)}:{ai.model}:{prompt_module.parser_version()}"
                    )
                    if cache_key in page_cache:
                        results[page_no] = page_cache[cache_key]
                        return
                    context = "\n".join(span.text for span in layer.spans[:80])
                    try:
                        result = await vlm_client.extract_page(
                            image,
                            page_no,
                            page_count,
                            context_text=context,
                        )
                        page_cache[cache_key] = result
                        results[page_no] = result
                    except VlmInvalidJson as exc:
                        results[page_no] = exc
                    except VlmUnavailable as exc:
                        results[page_no] = exc

            await asyncio.gather(*(one(page_no) for page_no in vlm_pages))
            return results

        vlm_results: dict[int, VlmPageResult | Exception] = {}
        if vlm_pages:
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = None
            if loop is not None and loop.is_running():
                import concurrent.futures

                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    vlm_results = pool.submit(asyncio.run, _run_pages()).result()
            else:
                vlm_results = asyncio.run(_run_pages())
            vlm_client.close()
        vlm_unavailable = any(isinstance(exc, VlmUnavailable) for exc in vlm_results.values())

        # --- Pass 2: merge per page ----------------------------------------------
        page_records: list[PageRecord] = []
        page_docs: list[PageDoc] = []
        text_title_fields: dict[int, dict[str, tuple[str, float]]] = {}
        text_material: str | None = None
        text_bom_quantity: int | None = None
        text_bom_evidence: dict | None = None

        for page_no in range(1, page_count + 1):
            if cancel_check and cancel_check():
                raise AppError("RUN_CANCELLED", "Cancelled during drawing analysis.", status_code=409)
            layer = layers[page_no - 1]
            classification = classifications[page_no - 1]
            vlm = vlm_results.get(page_no)
            vlm_status = VlmStatus.SKIPPED
            if isinstance(vlm, VlmUnavailable):
                vlm = None
                vlm_status = VlmStatus.UNAVAILABLE
            elif isinstance(vlm, VlmInvalidJson):
                vlm = None
                vlm_status = VlmStatus.INVALID_JSON
            elif vlm is not None:
                vlm_status = VlmStatus.OK

            text_values = normalize_module.extract_values(layer, units)
            text_gdt = normalize_module.extract_gdt(layer)
            text_holes = normalize_module.extract_grouped_holes(layer)
            text_notes: list[normalize_module.ExtractedValue] = []
            title_fields = normalize_module.extract_title_fields(layer)
            if text_bom_quantity is None:
                text_bom_quantity, text_bom_evidence = normalize_module.extract_bom_quantity(
                    layer
                )
            text_title_fields[page_no] = title_fields
            if "material" in title_fields:
                text_material = title_fields["material"][0]

            page_inputs = merge_module.PageInputs(
                page_no=page_no,
                text_values=text_values,
                text_notes=text_notes,
                text_gdt=text_gdt,
                text_spans=[(span.text, span.bbox) for span in layer.spans if span.bbox],
                vlm=vlm,
                classification=classification,
                text_holes=text_holes,
            )
            page_doc = merge_module.build_page_doc(page_inputs)
            page_doc.vlm_status = str(vlm_status)
            if vlm_status == VlmStatus.INVALID_JSON:
                page_doc.status = PageStatus.PARTIAL
            page_status = PageStatus.OK
            if classification != "blank" and not (
                page_doc.dimensions
                or page_doc.hole_groups
                or page_doc.notes
                or page_doc.gdt
                or page_doc.views
            ):
                page_status = PageStatus.PARTIAL
            structured_items = (
                page_doc.dimensions
                + page_doc.hole_groups
                + page_doc.notes
                + page_doc.gdt
                + page_doc.views
            )
            extraction_failed = (
                vlm_status in {VlmStatus.INVALID_JSON, VlmStatus.UNAVAILABLE}
                and classification == "scanned"
                and not structured_items
            )
            illegible = bool(structured_items) and all(
                item.confidence < 0.5 for item in structured_items
            )
            page_doc.confidence = confidence_module.calibrate_component_confidence(
                page_doc.confidence,
                extraction_failed=extraction_failed,
                illegible=illegible,
                missing_required_view=bool(page_doc.missing_required_views),
            )

            image_png = None
            image_width = image_height = None
            try:
                image_png, image_width, image_height = _render(document, page_no - 1, ai.page_dpi)
            except Exception as exc:  # pragma: no cover - render failures are rare
                logger.warning("Page %s render failed: %s", page_no, exc)

            vlm_raw = (
                vlm.model_dump(mode="json") if isinstance(vlm, VlmPageResult) else _raw_of(vlm)
            )
            record = PageRecord(
                page_no=page_no,
                width_pt=layer.width_pt,
                height_pt=layer.height_pt,
                rotation=layer.rotation,
                classification=classification,
                status=page_status,
                confidence=page_doc.confidence,
                text_chars=layer.text_chars,
                vector_paths=layer.vector_paths,
                image_png=image_png,
                image_width_px=image_width,
                image_height_px=image_height,
                vlm_raw=vlm_raw,
                vlm_status=str(vlm_status),
                doc=page_doc,
            )
            page_records.append(record)
            page_docs.append(page_doc)
            if emit:
                emit(
                    "drawing.page",
                    page_no=page_no,
                    status=page_status,
                    confidence=page_doc.confidence,
                    counts={
                        "dimensions": len(page_doc.dimensions),
                        "hole_groups": len(page_doc.hole_groups),
                        "notes": len(page_doc.notes),
                        "gdt": len(page_doc.gdt),
                    },
                )

        # --- Document assembly ----------------------------------------------------
        doc = DrawingDocModel(
            asset_id=asset_id,
            parser_version=PARSER_VERSION,
            source={
                "format": "pdf",
                "page_count": page_count,
                "sha256": sha256,
                "original_filename": original_filename,
            },
            units=units,
            units_source=str(units_source),
            units_confidence=units_confidence if units_source == "drawing" else 0.2,
            pages=page_docs,
        )
        successful_vlm = [
            vlm_results[page_no]
            for page_no in sorted(vlm_results)
            if isinstance(vlm_results[page_no], VlmPageResult)
        ]
        title_payload = _aggregate_title_block(successful_vlm)
        title_confidence = max(
            (result.compute_page_confidence() for result in successful_vlm),
            default=0.0,
        )
        merge_module.merge_title_block(
            doc,
            title_payload,
            title_confidence,
            text_title_fields,
        )
        merge_module.merge_material(
            doc,
            _best_vlm_material(successful_vlm),
            text_material,
        )
        merge_module.merge_general_tolerance(
            doc,
            _best_vlm_general_tolerance(successful_vlm),
        )

        filename_quantity = normalize_module.parse_filename_quantity(original_filename)
        filename_evidence = normalize_module.filename_quantity_evidence(original_filename)
        vlm_bom_quantity, vlm_bom_evidence = _best_vlm_bom_quantity(successful_vlm)
        bom_quantity = (
            vlm_bom_quantity if vlm_bom_quantity is not None else text_bom_quantity
        )
        bom_evidence = vlm_bom_evidence if vlm_bom_evidence is not None else text_bom_evidence
        if bom_quantity is not None and "quantity" not in doc.title_block:
            doc.title_block["quantity"] = TitleBlockField(
                value=str(bom_quantity),
                source="text" if text_bom_quantity is not None else "vlm",
                confidence=0.8,
            )
        doc.filename_quantity = filename_quantity
        doc.bom_quantity = bom_quantity
        doc.qty_conflict = normalize_module.reconcile_quantities(
            filename_quantity,
            bom_quantity,
            filename_evidence=filename_evidence,
            bom_evidence=bom_evidence,
        )

        all_dimensions = [dimension for page in page_docs for dimension in page.dimensions]
        doc.envelope = normalize_module.extract_ordinate_envelope(
            all_dimensions,
            unit=doc.units,
        )
        doc.missing_required_views = sorted(
            {
                view
                for page in page_docs
                for view in page.missing_required_views
                if view
            }
        )

        confidences = [page.confidence for page in page_docs if page.confidence > 0]
        doc.confidence = (
            round(sum(confidences) / len(confidences), 4) if confidences else 0.0
        )
        if units_source == UnitSource.ASSUMED:
            doc.confidence = round(min(doc.confidence, 0.75), 4)
        doc.confidence = confidence_module.calibrate_component_confidence(
            doc.confidence,
            extraction_failed=any(
                page.vlm_status in {VlmStatus.INVALID_JSON, VlmStatus.UNAVAILABLE}
                and page.classification != "blank"
                and not (
                    page.dimensions
                    or page.hole_groups
                    or page.notes
                    or page.gdt
                    or page.views
                )
                for page in page_docs
            ),
            illegible=any(page.confidence < 0.5 for page in page_docs),
            missing_required_view=bool(doc.missing_required_views),
        )
        doc.warnings = merge_module.build_document_warnings(doc)
        if vlm_unavailable:
            doc.warnings.append(
                Warn(
                    code="VLM_UNAVAILABLE",
                    message=(
                        "The vision model was unavailable; pages were parsed with text/vector "
                        "data only and confidence is reduced."
                    ),
                    severity="high",
                )
            )
        return DrawingResult(doc=doc, pages=page_records)


def _aggregate_title_block(results: list[VlmPageResult]) -> dict | None:
    """Aggregate title-block fields across pages, preferring higher field evidence."""

    aggregate: dict = {}
    evidence_aggregate: dict[str, dict] = {}
    confidences: dict[str, float] = {}
    for result in results:
        payload = result.title_block.model_dump()
        field_evidence = payload.get("evidence") or {}
        for key, value in payload.items():
            if key == "evidence" or value is None or str(value).strip() == "":
                continue
            evidence = field_evidence.get(key) or {}
            confidence = float(
                evidence.get("confidence", result.compute_page_confidence()) or 0.0
            )
            if key not in aggregate or confidence >= confidences.get(key, -1.0):
                aggregate[key] = value
                confidences[key] = confidence
                evidence_aggregate[key] = dict(evidence)
    if not aggregate:
        return None
    aggregate["evidence"] = evidence_aggregate
    return aggregate


def _best_vlm_material(results: list[VlmPageResult]) -> dict | None:
    best: dict | None = None
    best_confidence = -1.0
    for result in results:
        payload = result.material_specification.model_dump()
        if not (payload.get("name") or payload.get("spec")):
            continue
        confidence = result.compute_page_confidence()
        if confidence >= best_confidence:
            best = payload
            best_confidence = confidence
    return best


def _best_vlm_general_tolerance(results: list[VlmPageResult]) -> dict | None:
    best: dict | None = None
    best_confidence = -1.0
    for result in results:
        payload = result.general_tolerance.model_dump()
        if not (payload.get("linear") is not None or payload.get("angular") is not None):
            continue
        confidence = result.compute_page_confidence()
        if confidence >= best_confidence:
            best = payload
            best_confidence = confidence
    return best


def _best_vlm_bom_quantity(
    results: list[VlmPageResult],
) -> tuple[int | None, dict | None]:
    best_quantity: int | None = None
    best_evidence: dict | None = None
    best_confidence = -1.0
    for result in results:
        quantity = result.bom_quantity
        evidence = dict(result.bom_quantity_evidence)
        if quantity is None:
            quantity = result.title_block.quantity
            title_evidence = result.title_block.evidence.get("quantity") or {}
            evidence = evidence or dict(title_evidence)
        if quantity is None:
            continue
        confidence = float(
            evidence.get("confidence", result.compute_page_confidence()) or 0.0
        )
        if confidence >= best_confidence:
            best_quantity = int(quantity)
            best_evidence = evidence
            best_confidence = confidence
    if best_quantity is None:
        return None, None
    best_evidence = best_evidence or {}
    best_evidence.setdefault("source", "vlm_bom_title_block")
    best_evidence.setdefault("value", best_quantity)
    best_evidence.setdefault("confidence", round(best_confidence, 4))
    return best_quantity, best_evidence


def _select_vlm_pages(
    classifications: list[str], policy: VlmPolicy, max_pages: int
) -> list[int]:
    """Decide which 1-based pages go to the VLM (§7.1)."""

    count = len(classifications)
    if policy == VlmPolicy.OFF:
        return []
    selected: list[int] = []
    for page_no, classification in enumerate(classifications, start=1):
        if policy == VlmPolicy.ALWAYS:
            selected.append(page_no)
        elif policy == VlmPolicy.RASTER_ONLY:
            if classification in {"scanned", "blank"}:
                selected.append(page_no)
        else:  # auto: never skip a page merely for having embedded text
            if classification in {"drawing", "scanned"} or classification == "text_dense" and count <= 12:
                selected.append(page_no)
    if len(selected) > max_pages:
        capped = selected[:max_pages]
        return capped
    return selected


def _render(document, page_index: int, dpi: int) -> tuple[bytes, int, int]:
    from app.storage.images import MAX_LONG_EDGE_PX

    page = document[page_index]
    effective_dpi = dpi
    long_edge_pt = max(page.rect.width, page.rect.height) or 1.0
    if long_edge_pt * effective_dpi / 72.0 > MAX_LONG_EDGE_PX:
        effective_dpi = int(MAX_LONG_EDGE_PX * 72.0 / long_edge_pt)
    matrix = pymupdf.Matrix(effective_dpi / 72.0, effective_dpi / 72.0)
    pixmap = page.get_pixmap(matrix=matrix, alpha=False)
    return pixmap.tobytes("png"), pixmap.width, pixmap.height


def _raw_of(value: Exception) -> dict | None:
    if isinstance(value, VlmInvalidJson):
        return {"raw": value.raw[:8000], "error": "invalid_json"}
    if isinstance(value, VlmUnavailable):
        return {"error": str(value)}
    return None
