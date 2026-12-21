"""Reports: JSON, CSV, and the printable PDF quote pack."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime

from fastapi import APIRouter, Response
from sqlalchemy import select

from app.api.deps import DbSession, ProjectPath
from app.core.errors import AppError
from app.domain.models import CadDoc, DrawingDoc, Estimate, Fusion, Project, Run

router = APIRouter()


def _collect(session, project: Project) -> dict | None:
    run = (
        session.execute(
            select(Run).where(Run.project_id == project.id).order_by(Run.created_at.desc()).limit(1)
        )
        .scalars()
        .first()
    )
    estimate = (
        session.execute(
            select(Estimate)
            .where(Estimate.project_id == project.id)
            .order_by(Estimate.created_at.desc())
            .limit(1)
        )
        .scalars()
        .first()
    )
    if estimate is None:
        return None
    drawing = (
        session.execute(select(DrawingDoc).where(DrawingDoc.run_id == run.id)).scalars().first()
        if run
        else None
    )
    cad = (
        session.execute(select(CadDoc).where(CadDoc.run_id == run.id)).scalars().first()
        if run
        else None
    )
    fusion = (
        session.execute(select(Fusion).where(Fusion.run_id == run.id)).scalars().first()
        if run
        else None
    )
    return {
        "session": session,
        "project": project,
        "run": run,
        "estimate": estimate,
        "drawing": drawing,
        "cad": cad,
        "fusion": fusion,
    }


@router.get("/projects/{project_id}/report")
def report_json(project: ProjectPath, session: DbSession) -> Response:
    parts = _collect(session, project)
    if parts is None:
        raise AppError(
            "ESTIMATE_NOT_READY", "No estimate exists yet for this project.", status_code=409
        )
    payload = _report_payload(parts)
    return Response(
        content=json.dumps(payload, indent=2, default=str),
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{_slug(parts["project"].name)}-report.json"'
        },
    )


@router.get("/projects/{project_id}/report.csv")
def report_csv(project: ProjectPath, session: DbSession) -> Response:
    parts = _collect(session, project)
    if parts is None:
        raise AppError(
            "ESTIMATE_NOT_READY", "No estimate exists yet for this project.", status_code=409
        )
    payload = _report_payload(parts)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["section", "key", "value"])
    writer.writerow(["project", "id", payload["project"]["id"]])
    writer.writerow(["project", "name", payload["project"]["name"]])
    estimate = payload["estimate"]
    writer.writerow(["estimate", "basis", estimate.get("basis")])
    writer.writerow(["estimate", "quantity", estimate.get("quantity")])
    writer.writerow(["estimate", "total", estimate.get("totals", {}).get("total")])
    writer.writerow(["estimate", "currency", estimate.get("currency")])
    writer.writerow(["estimate", "confidence", payload.get("confidence", {}).get("score")])
    for line in estimate.get("lines", []):
        writer.writerow(["line", line.get("label"), line.get("subtotal")])
    drawing = payload.get("drawing") or {}
    for page in drawing.get("pages", []):
        for dim in page.get("dimensions", []):
            writer.writerow(["dimension", dim.get("id"), f"{dim.get('value')} {dim.get('unit')}"])
    for feature in (payload.get("cad") or {}).get("features", []):
        writer.writerow(
            ["feature", feature.get("id"), f"{feature.get('type')} ({feature.get('confidence')})"]
        )
    for check in (payload.get("comparison") or {}).get("checks", []):
        writer.writerow(
            ["comparison", check.get("id"), f"{check.get('status')} {check.get('kind')}"]
        )
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{_slug(parts["project"].name)}-report.csv"'
        },
    )


@router.get("/projects/{project_id}/report.pdf")
def report_pdf(project: ProjectPath, session: DbSession) -> Response:
    parts = _collect(session, project)
    if parts is None:
        raise AppError(
            "ESTIMATE_NOT_READY", "No estimate exists yet for this project.", status_code=409
        )
    payload = _report_payload(parts)
    pdf_bytes = _render_pdf(payload)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{_slug(parts["project"].name)}-report.pdf"'
        },
    )


def _report_payload(parts: dict) -> dict:
    estimate = parts["estimate"]
    drawing = parts["drawing"]
    cad = parts["cad"]
    fusion = parts["fusion"]
    estimate_data = estimate.data or {}
    return {
        "report_version": "2.0",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "project": {
            "id": parts["project"].id,
            "name": parts["project"].name,
            "status": parts["project"].status,
            "run_id": parts["run"].id if parts["run"] else None,
            "run_status": str(parts["run"].status) if parts["run"] else None,
        },
        "estimate": {
            "basis": estimate.basis,
            "currency": estimate.currency,
            "quantity": estimate_data.get("quantity"),
            "lines": estimate_data.get("lines", []),
            "totals": estimate_data.get("totals", {}),
            "stock": estimate_data.get("stock", {}),
            "warnings": estimate_data.get("warnings", []),
        },
        "confidence": {
            "score": estimate_data.get("confidence_score"),
            "factors": estimate_data.get("confidence_factors", []),
            "penalties": estimate_data.get("confidence_penalties", []),
        },
        "drawing": drawing.data if drawing else None,
        "cad": ({k: v for k, v in (cad.data or {}).items() if k != "mesh"} if cad else None),
        "comparison": fusion.data if fusion else None,
    }


def _render_pdf(payload: dict) -> bytes:
    import pymupdf

    document = pymupdf.open()
    page = document.new_page()  # A4 portrait default 595x842
    rect = page.rect
    margin = 48
    y = margin

    def text(
        value: str,
        size: float = 10,
        fontname: str = "helv",
        bold: bool = False,
        color=(0.1, 0.1, 0.12),
    ) -> float:
        nonlocal y
        page.insert_text(
            (margin, y),
            value,
            fontsize=size,
            fontname="hebo" if bold else fontname,
            color=color,
        )
        y += size * 1.55
        return y

    project = payload["project"]
    estimate = payload["estimate"]
    confidence = payload["confidence"]
    totals = estimate.get("totals", {})

    text("JobEval Quote", size=20, bold=True)
    text(f"Project: {project['name']}  ({project['id']})", size=10)
    text(f"Generated: {payload['generated_at']}   Run status: {project.get('run_status')}", size=9)
    y += 8

    text("Estimate", size=14, bold=True)
    text(f"Basis: {estimate.get('basis')}   Quantity: {estimate.get('quantity')}", size=10)
    lines = estimate.get("lines", [])
    for line in lines:
        amount = line.get("subtotal")
        amount_text = "-" if amount is None else f"{amount:,.2f}"
        checkbox = "" if line.get("checked", True) else "(excluded) "
        label = f"{checkbox}{line.get('label')}"
        if len(label) > 58:
            label = label[:55] + "..."
        page.insert_text((margin, y), label, fontsize=9)
        page.insert_text((rect.width - margin - 70, y), amount_text, fontsize=9)
        y += 12
    y += 4
    text(
        f"Base {totals.get('base', 0):,.2f} | Overhead {totals.get('overhead', 0):,.2f} | "
        f"Margin {totals.get('margin', 0):,.2f} | Contingency {totals.get('contingency', 0):,.2f} | "
        f"Tax {totals.get('tax', 0):,.2f}",
        size=8.5,
    )
    text(
        f"TOTAL: {estimate.get('currency')} {totals.get('total', 0):,.2f}",
        size=14,
        bold=True,
    )
    y += 8

    text("Confidence", size=14, bold=True)
    text(f"Score: {confidence.get('score')} / 100", size=10)
    for factor in confidence.get("factors", []):
        text(
            f"  {factor.get('label')}: {round(factor.get('score', 0) * 100)}% "
            f"(weight {factor.get('weight')}, contributes {factor.get('contribution')})",
            size=9,
        )
    for penalty in confidence.get("penalties", []):
        text(
            f"  - {penalty.get('code')}: {penalty.get('points')} pts - {penalty.get('message')}",
            size=9,
        )
    y += 8

    drawing = payload.get("drawing")
    if drawing:
        text("Drawing analysis", size=14, bold=True)
        text(
            f"Pages: {drawing.get('page_count')}   Units: {drawing.get('units')} ({drawing.get('units_source')})   "
            f"Confidence: {round((drawing.get('confidence') or 0) * 100)}%",
            size=9,
        )
        tb = drawing.get("title_block") or {}
        compact = {
            key: (field.get("value") if isinstance(field, dict) else field)
            for key, field in tb.items()
        }
        if compact:
            text(f"Title block: {json.dumps(compact, default=str)[:180]}", size=8.5)
        material = drawing.get("material") or {}
        if material.get("name"):
            text(f"Material: {material.get('name')} {material.get('spec') or ''}", size=9)
        dims_total = 0
        for page_doc in drawing.get("pages", []):
            dims_total += len(page_doc.get("dimensions", []))
        text(f"Extracted dimensions: {dims_total}", size=9)
        y += 8

    cad = payload.get("cad")
    if cad:
        text("CAD analysis", size=14, bold=True)
        text(
            f"Units: {cad.get('units')}   Valid: {cad.get('is_valid')}   "
            f"Volume: {cad.get('volume_mm3')} mm3   Features: {len(cad.get('features', []))}",
            size=9,
        )
        bbox = (cad.get("bbox") or {}).get("size") or {}
        if bbox:
            text(f"BBox size: {bbox.get('x')} x {bbox.get('y')} x {bbox.get('z')} mm", size=9)
        y += 8

    comparison = payload.get("comparison")
    if comparison:
        text("CAD <-> drawing comparison", size=14, bold=True)
        summary = comparison.get("summary", {})
        text(
            f"Matched: {summary.get('matched')}  Mismatched: {summary.get('mismatched')}  "
            f"Drawing-only: {summary.get('drawing_only')}  Model-only: {summary.get('model_only')}",
            size=9,
        )
        for check in comparison.get("checks", [])[:14]:
            text(
                f"  {check.get('id')} {check.get('kind')}: {check.get('status')} "
                f"(drawing {json.dumps(check.get('drawing'), default=str)[:40]}, "
                f"model {json.dumps(check.get('model'), default=str)[:40]})",
                size=8,
            )
        y += 8

    warnings = estimate.get("warnings", [])
    if warnings:
        text("Warnings", size=14, bold=True)
        for warning in warnings:
            text(f"  - {warning.get('code')}: {warning.get('message')}", size=8.5)

    data = document.tobytes(deflate=True, garbage=3)
    document.close()
    return data


def _slug(name: str) -> str:
    return "".join(char if char.isalnum() else "-" for char in name)[:60].strip("-") or "project"
