"""Fallback material catalog used when no user-selected INR/kg rate exists.

The values below are deliberately labelled as *catalog defaults*, not live
market quotations.  They keep a geometrically valid estimate materially
priced and auditable instead of silently dropping the billet cost.  Rates
are stored as ordinary INR per kilogram and may be replaced for an estimate
through ``overrides.material.price_per_kg``.  When an override selects a
catalog material by name, its catalog density/rate fill omitted material
properties; explicit request density/rate values always take precedence.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MaterialCatalogEntry:
    name: str
    density_kg_m3: float
    price_per_kg: float
    aliases: tuple[str, ...] = ()


MATERIAL_CATALOG: tuple[MaterialCatalogEntry, ...] = (
    MaterialCatalogEntry(
        "Aluminum 6061",
        2700.0,
        420.0,
        ("al 6061", "aluminium 6061", "6061", "al 6061 t6", "aluminum 6061 t6", "6061 t6"),
    ),
    MaterialCatalogEntry(
        "Mild Steel",
        7850.0,
        95.0,
        ("steel", "mild steel", "s355", "a36"),
    ),
    MaterialCatalogEntry(
        "Stainless Steel 304",
        8000.0,
        320.0,
        ("stainless steel", "ss304", "304 stainless", "304"),
    ),
    MaterialCatalogEntry(
        "Stainless Steel 316",
        8000.0,
        420.0,
        ("ss316", "316 stainless", "316"),
    ),
    MaterialCatalogEntry("Brass", 8500.0, 650.0, ("brass 360", "360 brass")),
    MaterialCatalogEntry("Copper", 8960.0, 900.0, ("cu", "copper 110")),
    MaterialCatalogEntry(
        "Titanium Grade 5",
        4430.0,
        1250.0,
        ("ti6al4v", "titanium", "ti-6al-4v"),
    ),
    MaterialCatalogEntry("Tool Steel", 7850.0, 180.0, ("mild tool steel", "cr4")),
)

DEFAULT_CATALOG_MATERIAL = MATERIAL_CATALOG[0]


def _normalize(name: str) -> str:
    return " ".join(name.strip().lower().replace("-", " ").split())


def find_catalog_entry(name: str) -> MaterialCatalogEntry | None:
    """Return a catalog entry matching a material name or alias."""

    normalized = _normalize(name)
    for entry in MATERIAL_CATALOG:
        candidates = (entry.name, *entry.aliases)
        if any(normalized == _normalize(candidate) for candidate in candidates):
            return entry
    return None


def fallback_catalog_entry(name: str) -> tuple[MaterialCatalogEntry, bool]:
    """Resolve a fallback entry and whether it was an exact/catalog match.

    Unknown user selections deliberately fall back to Aluminum 6061.  The
    boolean lets the estimator make that fallback explicit in its warning
    and line provenance.
    """

    matched = find_catalog_entry(name)
    if matched is not None:
        return matched, True
    return DEFAULT_CATALOG_MATERIAL, False


__all__ = [
    "DEFAULT_CATALOG_MATERIAL",
    "MATERIAL_CATALOG",
    "MaterialCatalogEntry",
    "fallback_catalog_entry",
    "find_catalog_entry",
]
