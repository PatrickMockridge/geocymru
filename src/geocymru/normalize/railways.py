# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Normalise OpenStreetMap railway lines into a separate ODbL layer.

The raw table keeps every unique named or unnamed way fetched in the Wales
bbox. The clean table keeps lines that intersect Wales and are not railway
yards, sidings, spurs or crossovers. OSM is never routed through the site
register.
"""

from __future__ import annotations

import re
from typing import Any, cast

import orjson
import polars as pl
from pyproj import Transformer
from shapely import make_valid
from shapely.geometry import LineString
from shapely.geometry.base import BaseGeometry as BaseGeometryType
from shapely.ops import transform as shapely_transform
from shapely.ops import unary_union

from geocymru.ingest import osm_railways
from geocymru.ingest.boundary import wales_shape
from geocymru.settings import NORMALIZED_DIR

_TO_BNG = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)

CURRENT_RAILWAY = {
    "rail",
    "narrow_gauge",
    "light_rail",
    "preserved",
    "rack",
    "funicular",
}
CLOSED_RAILWAY = {"disused", "abandoned", "razed"}
EXCLUDED_SERVICE = {"yard", "siding", "spur", "crossover", "loop"}
STATUS_VALUES = {"current", "heritage", "disused", "abandoned", "razed"}
GAUGE_CLASSES = {"narrow", "standard", "mixed", "broad", "unknown"}

_GAUGE_NUMBER = re.compile(r"(\d+(?:[.,]\d+)?)")
_FEET_INCHES = re.compile(
    r"(\d+)\s*(?:'|ft|feet)\s*(\d+(?:\.\d+)?)?\s*(?:\"|in|inches)?",
    re.IGNORECASE,
)

RAW_SCHEMA = {
    "source_id": pl.String,
    "source_record_id": pl.String,
    "source_query": pl.String,
    "osm_type": pl.String,
    "osm_id": pl.Int64,
    "name": pl.String,
    "label": pl.String,
    "railway": pl.String,
    "usage": pl.String,
    "service": pl.String,
    "gauge_raw": pl.String,
    "gauge_mm": pl.Int64,
    "gauge_values": pl.String,
    "gauge_class": pl.String,
    "gauge_label": pl.String,
    "status": pl.String,
    "status_label": pl.String,
    "heritage": pl.Boolean,
    "layer": pl.String,
    "start_date": pl.String,
    "end_date": pl.String,
    "operator": pl.String,
    "owner": pl.String,
    "electrified": pl.String,
    "osm_url": pl.String,
    "length_km": pl.Float64,
    "geom_wkt": pl.String,
    "licence_lane": pl.String,
    "licence": pl.String,
    "attribution": pl.String,
}

CLEAN_SCHEMA = {
    **RAW_SCHEMA,
    "railway_id": pl.String,
    "n_parts": pl.Int64,
    "geom_bng_wkt": pl.String,
    "basis": pl.String,
    "in_wales": pl.Boolean,
}


def _text(value: object) -> str:
    return str(value).strip() if value is not None else ""


def _line_parts(geometry: BaseGeometryType) -> list[BaseGeometryType]:
    if geometry.is_empty:
        return []
    if geometry.geom_type in {"LineString", "LinearRing"}:
        return [geometry]
    if geometry.geom_type in {"MultiLineString", "GeometryCollection"}:
        parts: list[BaseGeometryType] = []
        for part in cast(Any, geometry).geoms:
            parts.extend(_line_parts(part))
        return parts
    return []


def _length_km(geometry: BaseGeometryType) -> tuple[list[BaseGeometryType], float]:
    parts = _line_parts(geometry)
    return parts, sum(part.length for part in parts) / 1000.0


def _parse_gauge_part(value: str) -> int | None:
    text = value.strip()
    if not text:
        return None
    feet = _FEET_INCHES.search(text)
    if feet:
        inches = float(feet.group(2) or 0)
        return round(int(feet.group(1)) * 304.8 + inches * 25.4)
    number = _GAUGE_NUMBER.search(text.replace(",", ""))
    if not number:
        return None
    millimetres = round(float(number.group(1)))
    if millimetres <= 0:
        return None
    return millimetres


def parse_gauge(value: object) -> tuple[int | None, list[int]]:
    """Parse an OSM gauge tag into millimetres.

    Supports plain millimetres, thousands separators, feet/inches and
    semicolon- or pipe-separated multi-gauge values. The first value is the
    primary gauge; all values are returned for mixed-gauge classification.
    """
    text = _text(value)
    if not text:
        return None, []
    values: list[int] = []
    for part in re.split(r"[;|]", text):
        parsed = _parse_gauge_part(part)
        if parsed is not None and parsed not in values:
            values.append(parsed)
    return (values[0] if values else None), values


def classify_gauge(railway: str, values: list[int], lifecycle: str = "") -> str:
    """Classify a gauge tag, falling back to the railway type.

    A tag containing both narrow and standard values is ``mixed``. Missing
    gauges are not guessed except where the OSM railway type is narrow gauge.
    """
    narrow = any(value < 1425 for value in values)
    standard = any(1425 <= value <= 1445 for value in values)
    broad = any(value > 1445 for value in values)
    if narrow and standard:
        return "mixed"
    if narrow:
        return "narrow"
    if standard:
        return "standard"
    if broad:
        return "broad"
    if railway == "narrow_gauge" or lifecycle == "narrow_gauge":
        return "narrow"
    return "unknown"


def gauge_label(railway: str, values: list[int], gauge_class: str) -> str:
    """Human-readable gauge label for the map popover."""
    if values:
        raw = " / ".join(f"{value:,}" for value in values)
        return f"{raw} mm ({gauge_class} gauge)"
    if gauge_class == "narrow":
        return "Narrow gauge (gauge not recorded)"
    return "Gauge not recorded"


def _service_values(tags: dict[str, object]) -> list[str]:
    return [
        part.strip().casefold()
        for part in re.split(r"[;|]", _text(tags.get("service")))
        if part.strip()
    ]


def is_excluded_service(tags: dict[str, object]) -> bool:
    """True for yards, sidings, spurs, crossovers and loops."""
    return any(value in EXCLUDED_SERVICE for value in _service_values(tags))


def _lifecycle(tags: dict[str, object]) -> tuple[str, str]:
    """Return (closed lifecycle value, lifecycle railway value).

    ``historic:railway`` is a hint about the type of a historic line, not proof
    that the line is closed, so it does not set the closed lifecycle value. It
    only supplies the railway type used for gauge fallback.
    """
    for key in ("disused", "abandoned", "razed"):
        if _text(tags.get(key)).casefold() in {"yes", "true", "1"}:
            return key, ""
    for key in ("disused:railway", "abandoned:railway", "razed:railway"):
        value = _text(tags.get(key)).casefold()
        if value:
            return key.split(":")[0], value
    historic = _text(tags.get("historic:railway")).casefold()
    return "", historic


def classify_status(tags: dict[str, object], query_layer: str) -> tuple[str, bool, str]:
    """Return (status, heritage flag, layer group).

    A current ``railway`` value wins over a lifecycle tag, so heritage lines
    tagged with ``historic:railway`` are not duplicated in the closed layer.
    """
    railway = _text(tags.get("railway")).casefold()
    usage = _text(tags.get("usage")).casefold()
    lifecycle_value, _ = _lifecycle(tags)
    preserved = (
        railway == "preserved"
        or _text(tags.get("railway:preserved")).casefold() == "yes"
        or _text(tags.get("preserved")).casefold() == "yes"
        or _text(tags.get("heritage")).casefold() == "yes"
        or usage in {"heritage", "tourism"}
    )

    if railway in CURRENT_RAILWAY:
        if lifecycle_value in CLOSED_RAILWAY:
            return lifecycle_value, False, "historic"
        return ("heritage" if preserved else "current"), preserved, "current"
    if railway in CLOSED_RAILWAY:
        return railway, False, "historic"
    if query_layer == "historic":
        status = lifecycle_value if lifecycle_value in CLOSED_RAILWAY else "disused"
        return status, False, "historic"
    if preserved:
        return "heritage", True, "current"
    return "current", False, "current"


def _feature(tags: dict[str, object], query_layer: str) -> dict[str, object]:
    railway = _text(tags.get("railway")).casefold()
    _, lifecycle_railway = _lifecycle(tags)
    gauge_raw = _text(tags.get("gauge"))
    gauge_mm, gauge_values = parse_gauge(gauge_raw)
    gauge_class = classify_gauge(railway, gauge_values, lifecycle_railway)
    status, heritage, layer = classify_status(tags, query_layer)
    name = _text(tags.get("name")) or _text(tags.get("ref"))
    return {
        "name": name,
        "label": name or "Unnamed railway line",
        "railway": railway,
        "usage": _text(tags.get("usage")),
        "service": _text(tags.get("service")),
        "gauge_raw": gauge_raw,
        "gauge_mm": gauge_mm,
        "gauge_values": ";".join(str(value) for value in gauge_values),
        "gauge_class": gauge_class,
        "gauge_label": gauge_label(railway, gauge_values, gauge_class),
        "status": status,
        "status_label": status.replace("_", " ").title(),
        "heritage": heritage,
        "layer": layer,
        "start_date": _text(tags.get("start_date")),
        "end_date": _text(tags.get("end_date")),
        "operator": _text(tags.get("operator")),
        "owner": _text(tags.get("owner")),
        "electrified": _text(tags.get("electrified")),
    }


def _geometry(element: dict[str, Any]) -> BaseGeometryType | None:
    raw = element.get("geometry")
    if not isinstance(raw, list):
        return None
    coordinates: list[tuple[float, float]] = []
    for point in raw:
        if not isinstance(point, dict):
            continue
        lon, lat = point.get("lon"), point.get("lat")
        if isinstance(lon, (int, float)) and isinstance(lat, (int, float)):
            coordinates.append((float(lon), float(lat)))
    if len(coordinates) < 2:
        return None
    geometry = make_valid(LineString(coordinates))
    return None if geometry.is_empty else geometry


def _raw_row(
    element: dict[str, Any],
    query_layer: str,
    geometry: BaseGeometryType,
) -> dict[str, Any]:
    osm_id = int(element["id"])
    tags = cast(dict[str, object], element.get("tags") or {})
    feature = _feature(tags, query_layer)
    return {
        "source_id": "osm",
        "source_record_id": f"osm:way:{osm_id}",
        "source_query": query_layer,
        "osm_type": "way",
        "osm_id": osm_id,
        **feature,
        "osm_url": f"https://www.openstreetmap.org/way/{osm_id}",
        "length_km": round(
            _length_km(shapely_transform(_TO_BNG.transform, geometry))[1], 4
        ),
        "geom_wkt": geometry.wkt,
        "licence_lane": "open_sharealike",
        "licence": "ODbL-1.0",
        "attribution": "© OpenStreetMap contributors",
    }


def _clean_row(raw: dict[str, Any], geometry: BaseGeometryType, wales_wgs) -> dict[str, Any] | None:
    if is_excluded_service({"service": raw["service"]}):
        return None
    clipped = make_valid(geometry.intersection(wales_wgs))
    parts = _line_parts(clipped)
    if not parts:
        return None
    merged = unary_union(parts)
    geom_bng = shapely_transform(_TO_BNG.transform, merged)
    parts_bng, length_km = _length_km(geom_bng)
    if not parts_bng or length_km < 0.001:
        return None
    return {
        **raw,
        "railway_id": raw["source_record_id"],
        "n_parts": len(parts_bng),
        "geom_wkt": merged.wkt,
        "geom_bng_wkt": geom_bng.wkt,
        "length_km": round(length_km, 4),
        "basis": "source:openstreetmap-way",
        "in_wales": True,
    }


def _load_elements(path) -> list[dict[str, Any]]:
    payload = orjson.loads(path.read_bytes())
    elements = payload.get("elements") if isinstance(payload, dict) else None
    if not isinstance(elements, list) or not elements:
        raise ValueError(f"Overpass payload {path} has no elements")
    return [element for element in elements if isinstance(element, dict)]


def normalize_railways(*, force: bool = False) -> int:
    """Fetch OSM railway ways and write raw and clean parquet tables."""
    current_path, historic_path = osm_railways.fetch_railways(force=force)
    wales_wgs = make_valid(wales_shape())

    unique: dict[int, tuple[str, dict[str, Any]]] = {}
    for query_layer, path in (("current", current_path), ("historic", historic_path)):
        for element in _load_elements(path):
            osm_id = element.get("id")
            if not isinstance(osm_id, int):
                continue
            geometry = _geometry(element)
            if geometry is None:
                continue
            existing = unique.get(osm_id)
            if existing is not None and existing[0] == "current":
                continue
            unique[osm_id] = (query_layer, element)

    raw_rows: list[dict[str, Any]] = []
    clean_rows: list[dict[str, Any]] = []
    for query_layer, element in unique.values():
        geometry = _geometry(element)
        if geometry is None:
            continue
        raw = _raw_row(element, query_layer, geometry)
        raw_rows.append(raw)
        clean = _clean_row(raw, geometry, wales_wgs)
        if clean is not None:
            clean_rows.append(clean)

    if not raw_rows:
        raise ValueError("OSM railway fetch produced no usable ways")

    NORMALIZED_DIR.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(raw_rows, schema=RAW_SCHEMA).write_parquet(
        NORMALIZED_DIR / "src_osm_railways.parquet"
    )
    pl.DataFrame(clean_rows, schema=CLEAN_SCHEMA).write_parquet(
        NORMALIZED_DIR / "railways.parquet"
    )
    return len(clean_rows)
