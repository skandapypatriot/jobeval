"""Identifier and hash helpers.

UUIDs are used everywhere (simple, sortable enough for a local app). The
``short_id`` helper produces the compact display ids used in documents
(``D-1-0007``) and the ``content_hash`` helper keys caches by content.
"""

from __future__ import annotations

import hashlib
import uuid


def new_id() -> str:
    """A lowercase uuid4 string."""

    return str(uuid.uuid4())


def short_hash(text: str, length: int = 8) -> str:
    """Stable short digest of a string, uppercase hex."""

    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:length].upper()


def file_sha256(path, chunk_size: int = 1024 * 1024) -> str:
    """SHA-256 of a file's bytes, streamed."""

    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def bytes_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_hash(payload: object) -> str:
    """Hash a JSON-serialisable object canonically (stable key ordering)."""

    import json

    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
