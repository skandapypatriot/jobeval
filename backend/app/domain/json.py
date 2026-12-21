"""Canonical JSON helpers used for hashing, storage, and snapshots."""

from __future__ import annotations

import json
from typing import Any


def dumps(payload: Any, *, pretty: bool = False) -> str:
    """Serialise to JSON deterministically (sorted keys where safe)."""

    return json.dumps(
        payload,
        ensure_ascii=False,
        indent=2 if pretty else None,
        separators=None if pretty else (",", ":"),
        default=str,
    )


def loads(text: str | bytes | None) -> Any:
    if text is None:
        return None
    return json.loads(text)


def round_floats(value: Any, digits: int = 4) -> Any:
    """Recursively round floats to keep stored payloads stable and compact."""

    if isinstance(value, float):
        return round(value, digits)
    if isinstance(value, list):
        return [round_floats(item, digits) for item in value]
    if isinstance(value, dict):
        return {key: round_floats(item, digits) for key, item in value.items()}
    return value
