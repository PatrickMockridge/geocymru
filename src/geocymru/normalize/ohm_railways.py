# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Normalise OpenHistoricalMap railway lines into a separate CC0 layer.

OHM is a dated historical map. This module keeps line-like railway ways that
intersect Wales and carry a CC0/public-domain licence, clips them to Wales and
records the source dates and era. It never touches the site register or the
ODbL OSM collection.
"""

from __future__ import annotations

import csv
import re
from typing import Any, cast

import orjson
import polars as pl
from shapely import make_valid
from shapely.ops import transform as shapely_transform
from shapely.ops import unary_union

from geocymru.ingest import ohm_railways
from geocymru.ingest.boundary import wales_shape
from geocymru.normalize.railways import (
    _TO_BNG,
    CLOSED_RAILWAY,
    _effective_railway,
    _geometry,
    _length_km,
    _line_parts,
    classify_gauge,
    classify_railway_class,
    era_for,
    gauge_label,
    is_excluded_service,
    parse_gauge,
    parse_year,
)
from geocymru.settings import NORMALIZED_DIR, REPORTS_DIR

LINE_TYPES = {
    "rail",
    "narrow_gauge",
    "light_rail",
    "tram",
    "tramway",
    "tramroad",
    "incline",
    "funicular",
    "preserved",
    "disused",
    "abandoned",
    "razed",
    "miniature",
}
_STATUS_VALUES = {"current", "heritage", "disused", "abandoned", "razed"}
_NON_CC0 = re.compile(r"\b(by|by-sa|nls|noncommercial|non-commercial|nc|nd)\b", re.I)

OHM_SCHEMA = {
    "source_id": pl.String,
    "source_record_id": pl.String,
    "ohm_type": pl.String,
    "ohm_id": pl.Int64,
    "name": pl.String,
    "label": pl.String,
    "railway": pl.String,
    "railway_class": pl.String,
    "usage": pl.String,
    "service": pl.String,
    "operator": pl.String,
    "ref": pl.String,
    "gauge_raw": pl.String,
    "gauge_mm": pl.Int64,
    "gauge_values": pl.String,
    "gauge_class": pl.String,
    "gauge_label": pl.String,
    "status": pl.String,
    "status_label": pl.String,
    "heritage": pl.Boolean,
    "start_date": pl.String,
    "end_date": pl.String,
    "start_year": pl.Int64,
    "end_year": pl.Int64,
    "era": pl.String,
    "era_label": pl.String,
    "date_basis": pl.String,
    "length_km": pl.Float64,
    "n_parts": pl.Int64,
    "geom_wkt": pl.String,
    "in_wales": pl.Boolean,
    "basis": pl.String,
    "ohm_url": pl.String,
    "source_note": pl.String,
    "licence_lane": pl.String,
    "licence": pl.String,
    "attribution": pl.String,
}


def _text(value: object) -> str:
    return str(value).strip() if value is not None else ""


def _licence_allowed(tags: dict[str, object]) -> bool:
    raw = _text(tags.get("license")) or _text(tags.get("licence"))
    if not raw:
        return True
    low = raw.casefold()
    if _NON_CC0.search(low):
        return False
    return any(token in low for token in ("cc0", "public domain", "public-domain", "pd"))


def _status(tags: dict[str, object]) -> tuple[str, bool]:
    railway = _text(tags.get("railway")).casefold()
    usage = _text(tags.get("usage")).casefold()
    preserved = (
        railway == "preserved"
        or _text(tags.get("railway:preserved")).casefold() == "yes"
        or _text(tags.get("preserved")).casefold() == "yes"
        or _text(tags.get("heritage")).casefold() == "yes"
        or usage in {"heritage", "tourism"}
    )
    if preserved:
        return "heritage", True
    if railway in CLOSED_RAILWAY:
        return railway, False
    if _text(tags.get("end_date")):
        return "disused", False
    return "current", False


def _row(element: dict[str, Any], geometry) -> dict[str, Any]:
    ohm_id = int(element["id"])
    tags = cast(dict[str, object], element.get("tags") or {})
    railway = _text(tags.get("railway")).casefold()
    status, heritage = _status(tags)
    gauge_raw = _text(tags.get("gauge"))
    gauge_mm, gauge_values = parse_gauge(gauge_raw)
    gauge_class = classify_gauge(
        railway or _effective_railway(tags),
        gauge_values,
        _effective_railway(tags),
    )
    start_date = _text(tags.get("start_date"))
    end_date = _text(tags.get("end_date"))
    start_year = parse_year(start_date)
    end_year = parse_year(end_date)
    era, era_label, date_basis = era_for(start_year, end_year)
    name = _text(tags.get("name")) or _text(tags.get("ref"))
    clipped = make_valid(geometry.intersection(wales_shape()))
    parts = _line_parts(clipped)
    if not parts:
        raise ValueError("empty")
    merged = unary_union(parts)
    geom_bng = shapely_transform(_TO_BNG.transform, merged)
    parts_bng, length_km = _length_km(geom_bng)
    if not parts_bng or length_km < 0.001:
        raise ValueError("empty")
    return {
        "source_id": "ohm",
        "source_record_id": f"ohm:way:{ohm_id}",
        "ohm_type": "way",
        "ohm_id": ohm_id,
        "name": name,
        "label": name or "Unnamed historical railway",
        "railway": railway,
        "railway_class": classify_railway_class(tags, status, "historic"),
        "usage": _text(tags.get("usage")),
        "service": _text(tags.get("service")),
        "operator": _text(tags.get("operator")),
        "ref": _text(tags.get("ref")),
        "gauge_raw": gauge_raw,
        "gauge_mm": gauge_mm,
        "gauge_values": ";".join(str(value) for value in gauge_values),
        "gauge_class": gauge_class,
        "gauge_label": gauge_label(railway or _effective_railway(tags), gauge_values, gauge_class),
        "status": status if status in _STATUS_VALUES else "disused",
        "status_label": status.replace("_", " ").title(),
        "heritage": heritage,
        "start_date": start_date,
        "end_date": end_date,
        "start_year": start_year,
        "end_year": end_year,
        "era": era,
        "era_label": era_label,
        "date_basis": date_basis,
        "length_km": round(length_km, 4),
        "n_parts": len(parts_bng),
        "geom_wkt": merged.wkt,
        "in_wales": True,
        "basis": "source:openhistoricalmap-way",
        "ohm_url": f"https://www.openhistoricalmap.org/way/{ohm_id}",
        "source_note": "OpenHistoricalMap CC0; non-CC0 features excluded",
        "licence_lane": "open",
        "licence": "CC0-1.0",
        "attribution": "OpenHistoricalMap contributors, CC0 1.0",
    }


def _load_elements(path) -> list[dict[str, Any]]:
    payload = orjson.loads(path.read_bytes())
    elements = payload.get("elements") if isinstance(payload, dict) else None
    if not isinstance(elements, list) or not elements:
        raise ValueError(f"OHM payload {path} has no elements")
    return [element for element in elements if isinstance(element, dict)]


def normalize_ohm_railways(*, force: bool = False) -> int:
    """Fetch OHM railway ways and write the CC0 parquet table."""
    path = ohm_railways.fetch_ohm_railways(force=force)
    raw_rows: dict[int, dict[str, Any]] = {}
    rows: dict[int, dict[str, Any]] = {}
    excluded: list[dict[str, str]] = []
    for element in _load_elements(path):
        if element.get("type") != "way":
            continue
        ohm_id = element.get("id")
        if not isinstance(ohm_id, int):
            continue
        tags = cast(dict[str, object], element.get("tags") or {})
        railway = _text(tags.get("railway")).casefold()
        if railway not in LINE_TYPES:
            continue
        if not _licence_allowed(tags):
            excluded.append(
                {
                    "ohm_id": str(ohm_id),
                    "name": _text(tags.get("name")),
                    "licence": _text(tags.get("license")) or _text(tags.get("licence")),
                }
            )
            continue
        geometry = _geometry(element)
        if geometry is None:
            continue
        try:
            row = _row(element, geometry)
        except ValueError:
            continue
        raw_rows[ohm_id] = row
        if is_excluded_service(row):
            continue
        rows[ohm_id] = row

    if not rows:
        raise ValueError("OHM railway fetch produced no usable CC0 ways")

    NORMALIZED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(list(raw_rows.values()), schema=OHM_SCHEMA).write_parquet(
        NORMALIZED_DIR / "src_ohm_railways.parquet"
    )
    pl.DataFrame(list(rows.values()), schema=OHM_SCHEMA).write_parquet(
        NORMALIZED_DIR / "ohm_railways.parquet"
    )
    with (REPORTS_DIR / "ohm_licence_exclusions.csv").open(
        "w", encoding="utf-8", newline=""
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=["ohm_id", "name", "licence"])
        writer.writeheader()
        writer.writerows(excluded)
    return len(rows)
