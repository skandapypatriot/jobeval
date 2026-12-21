"""Content-addressed, project-scoped cache for generated CAD models."""

from __future__ import annotations

import hashlib
import json
import os
import re
import struct
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.cad.converter import ConversionOptions, convert_to_glb
from app.core.settings import get_settings

CACHE_VERSION = "v1"
_SAFE_PART = re.compile(r"[^A-Za-z0-9_.-]+")


@dataclass(frozen=True)
class CachedModel:
    """A cached GLB and the metadata recorded beside it."""

    path: Path
    metadata: dict[str, Any]


def model_cache_path(
    *,
    project_id: str,
    asset_id: str,
    source_sha256: str,
) -> Path:
    """Return the stable cache path for a project CAD asset."""

    project = _SAFE_PART.sub("_", project_id)[:80] or "project"
    asset = _SAFE_PART.sub("_", asset_id)[:80] or "asset"
    digest = _SAFE_PART.sub("_", source_sha256)[:64] or "unknown"
    root = get_settings().data_dir / "cache" / "models" / project
    return root / f"{asset}-{digest}-{CACHE_VERSION}.glb"


def ensure_cached_glb(
    *,
    project_id: str,
    asset_id: str,
    source_sha256: str,
    source_path: Path | str,
    source_format: str,
    options: ConversionOptions | None = None,
    shape: Any | None = None,
    mesh: Any | None = None,
    units: dict[str, Any] | None = None,
) -> CachedModel:
    """Return a cached GLB, converting the source on demand when necessary."""

    target = model_cache_path(
        project_id=project_id,
        asset_id=asset_id,
        source_sha256=source_sha256,
    )
    metadata_path = target.with_suffix(".json")
    if _valid_cached_model(target):
        return CachedModel(path=target, metadata=_read_metadata(metadata_path))

    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(dir=target.parent, suffix=".glb.part")
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        result = convert_to_glb(
            source_path,
            temporary,
            source_format=source_format,
            options=options,
            shape=shape,
            mesh=mesh,
            units=units,
        )
        os.replace(temporary, target)
        metadata = result.as_dict()
        metadata["path"] = str(target)
        metadata["created_at"] = datetime.now(UTC).isoformat()
        metadata["project_id"] = project_id
        metadata["asset_id"] = asset_id
        metadata["source_sha256"] = source_sha256
        _write_metadata(metadata_path, metadata)
        return CachedModel(path=target, metadata=metadata)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def _valid_cached_model(path: Path) -> bool:
    try:
        with path.open("rb") as stream:
            header = stream.read(20)
        if len(header) < 20:
            return False
        magic, version, total_length = struct.unpack_from("<4sII", header, 0)
        return (
            magic == b"glTF"
            and version == 2
            and total_length == path.stat().st_size
        )
    except (OSError, ValueError):
        return False


def _read_metadata(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _write_metadata(path: Path, payload: dict[str, Any]) -> None:
    fd, temporary_name = tempfile.mkstemp(dir=path.parent, suffix=".json.part")
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, sort_keys=True, separators=(",", ":"))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def cached_file_sha256(path: Path | str) -> str:
    """Hash a cached model without loading it all into memory."""

    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
