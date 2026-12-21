"""Atomic, content-addressed blob storage on disk.

Keys are ``<sha256[0:2]>/<sha256>`` under ``DATA_DIR/blobs``. User filenames
never touch the filesystem. Page renders live under ``DATA_DIR/cache/pages``.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from app.core.ids import bytes_sha256  # noqa: F401 - reused via app.storage.blobs
from app.core.settings import get_settings


def blob_path(key: str) -> Path:
    return get_settings().blobs_dir / key


def put_bytes(data: bytes, sha256: str) -> str:
    """Store bytes content-addressed; return the relative key."""

    key = f"{sha256[:2]}/{sha256}"
    target = blob_path(key)
    if target.exists():
        return key
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(dir=target.parent, suffix=".part")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, target)
    except BaseException:
        with _suppress():
            os.unlink(temp_name)
        raise
    return key


def put_stream(stream, sha256: str, size_limit: int) -> str:
    """Stream an upload to its content address, enforcing the size cap."""

    key = f"{sha256[:2]}/{sha256}"
    target = blob_path(key)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(dir=target.parent, suffix=".part")
    total = 0
    try:
        with os.fdopen(fd, "wb") as sink:
            while chunk := stream.read(1024 * 1024):
                total += len(chunk)
                if total > size_limit:
                    raise ValueError("FILE_TOO_LARGE")
                sink.write(chunk)
            sink.flush()
            os.fsync(sink.fileno())
        os.replace(temp_name, target)
    except BaseException:
        with _suppress():
            os.unlink(temp_name)
        raise
    return key


def get_bytes(key: str) -> bytes:
    return blob_path(key).read_bytes()


def exists(key: str | None) -> bool:
    return bool(key) and blob_path(key).exists()


def delete(key: str) -> None:
    with _suppress():
        blob_path(key).unlink(missing_ok=True)


class _suppress:
    def __enter__(self) -> None:
        return None

    def __exit__(self, exc_type, exc, tb) -> bool:
        return True
