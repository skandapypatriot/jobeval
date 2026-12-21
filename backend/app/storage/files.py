"""Upload validation: magic-byte sniffing, kind detection, ZIP handling."""

from __future__ import annotations

import posixpath
import zipfile
from dataclasses import dataclass
from io import BytesIO
from pathlib import PurePosixPath

from app.core.errors import AppError
from app.domain.enums import AssetKind

MAGIC_CHECKS: list[tuple[bytes, AssetKind]] = []

MIME_BY_KIND = {
    AssetKind.CAD_STEP: "application/step",
    AssetKind.CAD_STL: "model/stl",
    AssetKind.DRAWING_PDF: "application/pdf",
    AssetKind.DRAWING_DXF: "application/dxf",
}


def _build_magic_checks() -> None:  # pragma: no cover - trivial wiring
    MAGIC_CHECKS.clear()
    MAGIC_CHECKS.extend(
        [
            (b"%PDF-", AssetKind.DRAWING_PDF),
            (b"ISO-10303-21", AssetKind.CAD_STEP),
        ]
    )


_build_magic_checks()


def sniff_bytes(data: bytes) -> str | None:
    """Return the detected MIME-ish signature or None."""

    if data.startswith(b"%PDF-"):
        return "application/pdf"
    if data[:512].find(b"ISO-10303-21") != -1:
        return "application/step"
    if _looks_like_iges(data):
        return "model/iges"
    stripped = data.lstrip(b"\xef\xbb\xbf\r\n \t")
    if stripped[:7] == b"0\nSECTI" or stripped[:9].startswith(b"0\r\nSECTI"):
        return "application/dxf"
    if stripped[:5] == b"solid" and b"facet" in data[:4096]:
        return "model/stl"
    if data[:4] == b"PK\x03\x04":
        return "application/zip"
    return None


def _looks_like_iges(data: bytes) -> bool:
    """Recognize the fixed-width IGES start section without trusting the name."""

    first = data[:80]
    if len(first) < 9:
        return False
    try:
        text = first.decode("ascii")
    except UnicodeDecodeError:
        return False
    # IGES starts with either "S" (start) or "A" (combined start), followed
    # by a right-aligned sequence number.  The exact column differs between
    # start and combined-start sections, so accept leading whitespace.
    sequence = text[1:16].lstrip()
    return bool(text[0] in {"S", "A"} and sequence[:1].isdigit())


@dataclass
class ParsedFile:
    name: str
    data: bytes
    kind: AssetKind
    mime: str
    extension: str
    provenance: str = "upload"  # upload | archive:<inner-name>


SUPPORTED_EXTENSIONS: dict[str, AssetKind] = {
    ".step": AssetKind.CAD_STEP,
    ".stp": AssetKind.CAD_STEP,
    ".iges": AssetKind.CAD_STEP,
    ".igs": AssetKind.CAD_STEP,
    ".stl": AssetKind.CAD_STL,
    ".pdf": AssetKind.DRAWING_PDF,
    ".dxf": AssetKind.DRAWING_DXF,
}

IGES_EXTENSIONS = {".iges", ".igs"}

ARCHIVE_EXTENSIONS = {".zip"}
MAX_INNER_FILE_BYTES = 200 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 50


def classify(name: str, data: bytes) -> ParsedFile | None:
    """Classify an uploaded file by magic bytes, falling back to extension.

    Returns ``None`` when the file is unsupported. Raises ``FILE_TOO_LARGE``
    never here (size is checked by the caller before reading).
    """

    extension = PurePosixPath(name.replace("\\", "/")).suffix.lower()
    mime = sniff_bytes(data)
    if mime == "application/pdf":
        return _parsed(name, data, AssetKind.DRAWING_PDF, mime, extension)
    if mime == "application/step":
        return _parsed(name, data, AssetKind.CAD_STEP, mime, extension)
    if mime == "model/iges":
        return _parsed(name, data, AssetKind.CAD_STEP, mime, extension)
    if mime == "application/dxf":
        return _parsed(name, data, AssetKind.DRAWING_DXF, mime, extension)
    if mime == "model/stl":
        return _parsed(name, data, AssetKind.CAD_STL, mime, extension)
    if mime == "application/zip" or extension in ARCHIVE_EXTENSIONS:
        return _parsed(name, data, AssetKind.ARCHIVE, "application/zip", extension)
    if extension in SUPPORTED_EXTENSIONS:
        # Extension claims support but magic disagrees; trust the extension
        # for DXF (ASCII without strict header), STL (binary variants), and
        # IGES (whose global section is not always available to a sniffer).
        kind = SUPPORTED_EXTENSIONS[extension]
        if extension in IGES_EXTENSIONS:
            extension_mime = "model/iges"
        else:
            extension_mime = mime or MIME_BY_KIND.get(kind, "application/octet-stream")
        return _parsed(name, data, kind, extension_mime, extension)
    return None


def _parsed(name: str, data: bytes, kind: AssetKind, mime: str, extension: str) -> ParsedFile:
    return ParsedFile(
        name=name,
        data=data,
        kind=kind,
        mime=mime or "application/octet-stream",
        extension=extension.lstrip(".") or "bin",
    )


def extract_archive(data: bytes) -> tuple[list[ParsedFile], list[dict[str, str]]]:
    """Extract supported members of a ZIP archive safely.

    Returns ``(files, ignored)``. Rejects path traversal and caps sizes.
    """

    ignored: list[dict[str, str]] = []
    files: list[ParsedFile] = []
    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            members = archive.infolist()
            if len(members) > MAX_ARCHIVE_ENTRIES:
                raise AppError(
                    "UNSUPPORTED_FILE",
                    f"Archive contains more than {MAX_ARCHIVE_ENTRIES} entries.",
                    status_code=422,
                )
            for member in members:
                if member.is_dir():
                    continue
                name = posixpath.basename(member.filename.replace("\\", "/"))
                if not name:
                    continue
                if member.file_size > MAX_INNER_FILE_BYTES:
                    ignored.append({"name": name, "reason": "FILE_TOO_LARGE"})
                    continue
                inner = PurePosixPath(name)
                if ".." in inner.parts or inner.parts and inner.parts[0] == "/":
                    ignored.append({"name": name, "reason": "UNSUPPORTED_FILE"})
                    continue
                extension = inner.suffix.lower()
                if extension not in SUPPORTED_EXTENSIONS:
                    ignored.append({"name": name, "reason": "UNSUPPORTED_FILE"})
                    continue
                inner_data = archive.read(member)
                parsed = classify(name, inner_data)
                if parsed is None:
                    ignored.append({"name": name, "reason": "UNSUPPORTED_FILE"})
                    continue
                parsed.provenance = f"archive:{member.filename}"
                files.append(parsed)
    except zipfile.BadZipFile as exc:
        raise AppError(
            "UNSUPPORTED_FILE", "The archive is not a valid ZIP file.", status_code=422
        ) from exc
    return files, ignored
