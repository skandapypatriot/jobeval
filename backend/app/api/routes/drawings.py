"""Drawing endpoints: run document, page detail."""

from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import DbSession, RunPath
from app.core.errors import not_found
from app.domain.models import DrawingDoc, DrawingPage

router = APIRouter()


@router.get("/runs/{run_id}/drawing")
def run_drawing(run: RunPath, session: DbSession) -> dict:
    rows = (
        session.execute(
            select(DrawingDoc).where(DrawingDoc.run_id == run.id).order_by(DrawingDoc.created_at)
        )
        .scalars()
        .all()
    )
    if not rows:
        raise not_found("NOT_FOUND", "This run has no drawing document.")
    doc = rows[-1]
    pages = (
        session.execute(
            select(DrawingPage).where(DrawingPage.run_id == run.id).order_by(DrawingPage.page_no)
        )
        .scalars()
        .all()
    )
    return {
        "schema_version": 1,
        "run_id": run.id,
        "asset_id": doc.asset_id,
        "parser_version": doc.parser_version,
        "units": doc.units,
        "units_source": doc.units_source,
        "confidence": doc.confidence,
        "data": doc.data,
        "pages": [
            {
                "page_no": page.page_no,
                "status": page.status,
                "classification": page.classification,
                "confidence": page.confidence,
                "text_chars": page.text_chars,
                "vector_paths": page.vector_paths,
                "image_url": f"/api/v1/assets/{page.asset_id}/pages/{page.page_no}/image"
                if page.image_key
                else None,
            }
            for page in pages
        ],
    }


@router.get("/runs/{run_id}/drawing/pages/{page_no}")
def run_drawing_page(run: RunPath, page_no: int, session: DbSession) -> dict:
    page = (
        session.execute(
            select(DrawingPage).where(
                DrawingPage.run_id == run.id, DrawingPage.page_no == page_no
            )
        )
        .scalars()
        .first()
    )
    if page is None:
        raise not_found("NOT_FOUND", f"Page {page_no} was not found for this run.")
    return {
        "schema_version": 1,
        "page_no": page.page_no,
        "width_pt": page.width_pt,
        "height_pt": page.height_pt,
        "rotation": page.rotation,
        "classification": page.classification,
        "status": page.status,
        "confidence": page.confidence,
        "text_chars": page.text_chars,
        "vector_paths": page.vector_paths,
        "data": page.data,
        "image_url": f"/api/v1/assets/{page.asset_id}/pages/{page.page_no}/image"
        if page.image_key
        else None,
    }
