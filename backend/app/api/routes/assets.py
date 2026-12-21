"""Asset content and page images (with ETag caching)."""

from __future__ import annotations

from fastapi import APIRouter, Query, Response

from app.api.deps import AssetPath
from app.core.errors import not_found
from app.storage import blobs
from app.storage import images as image_store

router = APIRouter()


@router.get("/assets/{asset_id}/content")
def asset_content(asset: AssetPath) -> Response:
    if not blobs.exists(asset.storage_key):
        raise not_found("NOT_FOUND", "The asset blob is missing from storage.")
    data = blobs.get_bytes(asset.storage_key)
    return Response(
        content=data,
        media_type=asset.mime,
        headers={"Content-Disposition": f'inline; filename="{asset.original_name}"'},
    )


@router.get("/assets/{asset_id}/pages/{page_no}/image")
def page_image(
    asset: AssetPath,
    page_no: int,
    dpi: int = Query(default=150, ge=72, le=600),
) -> Response:
    from app.core.settings import get_settings

    settings = get_settings()
    rotation = 0
    data = image_store.cached_page_image(asset.sha256, dpi, page_no, rotation)
    etag = f'"page-{asset.sha256[:16]}-{dpi}-{page_no}"'
    if data is None:
        try:
            data, _width, _height = image_store.render_page_png(
                blobs.blob_path(asset.storage_key), page_no, dpi, rotation=rotation
            )
        except FileNotFoundError as exc:
            raise not_found("NOT_FOUND", "The asset blob is missing from storage.") from exc
        except Exception as exc:  # noqa: BLE001
            raise not_found("NOT_FOUND", f"Page {page_no} could not be rendered: {exc}") from exc
        image_store.store_page_image(asset.sha256, dpi, page_no, rotation, data)
    return Response(
        content=data,
        media_type="image/png",
        headers={
            "ETag": etag,
            "Cache-Control": "private, max-age=3600",
        },
    )
