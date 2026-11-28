# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Normalise the BGS 625k layers and build a legend for the map."""

from __future__ import annotations

import collections

import orjson
import polars as pl
from shapely import make_valid
from shapely.geometry import (
    GeometryCollection,
    LineString,
    MultiLineString,
    MultiPolygon,
    Polygon,
    mapping,
    shape,
)
from shapely.ops import unary_union

from geocymru.ingest import bgs, boundary
from geocymru.settings import NORMALIZED_DIR, ensure_dirs

BEDROCK_FIELDS = [
    "LEX_RCS",
    "PERIOD",
    "PERIOD_TYPE",
    "AGE",
    "ERA",
    "TYPE",
    "BASE_TERM",
    "LITHOLOGY",
    "HEX_COLOR",
    "PROCESS",
    "ENVIRONMENT",
]
SUPERFICIAL_FIELDS = ["LEX_ROCK", "LEGEND_DESCRIPTION", "PROCESS", "ENVIRONMENT", "HEX_COLOR"]
FAULT_FIELDS = ["Fault_type"]

PERIOD_ORDER = [
    "Precambrian",
    "Cambrian",
    "Ordovician",
    "Silurian",
    "Devonian",
    "Carboniferous",
    "Permian",
    "Triassic",
    "Jurassic",
    "Cretaceous",
    "Palaeogene",
    "Neogene",
    "Quaternary",
]


def _clean_properties(properties: dict, fields: list[str]) -> dict:
    return {field: properties[field] for field in fields if properties.get(field) not in (None, "")}


def _clip(geom, wales):
    geom = make_valid(geom)
    clipped = geom.intersection(wales)
    if clipped.is_empty:
        return None
    if isinstance(clipped, GeometryCollection):
        parts = [
            part
            for part in clipped.geoms
            if isinstance(part, (Polygon, MultiPolygon, LineString, MultiLineString))
        ]
        if not parts:
            return None
        clipped = unary_union(parts)
    return clipped


def _write_layer(name: str, fields: list[str], wales) -> dict:
    payload = orjson.loads((bgs.fetch_layer(name)).read_bytes())
    features = []
    rows = []
    for feature in payload.get("features", []):
        geometry = feature.get("geometry")
        if not geometry:
            continue
        geom = _clip(shape(geometry), wales)
        if geom is None:
            continue
        properties = _clean_properties(feature.get("properties") or {}, fields)
        features.append(
            {"type": "Feature", "geometry": mapping(geom), "properties": properties}
        )
        rows.append(
            {
                "wkt": geom.wkt,
                "min_lon": geom.bounds[0],
                "min_lat": geom.bounds[1],
                "max_lon": geom.bounds[2],
                "max_lat": geom.bounds[3],
                **{key.replace(" ", "_"): value for key, value in properties.items()},
            }
        )
    dest = NORMALIZED_DIR / f"geology_{name}.geojson"
    dest.write_bytes(
        orjson.dumps({"type": "FeatureCollection", "name": name, "features": features})
    )
    if rows:
        pl.DataFrame(rows, infer_schema_length=None).write_parquet(
            NORMALIZED_DIR / f"geology_{name}.parquet"
        )
    return {"features": len(features), "path": dest}


def _legend(bedrock_path) -> list[dict]:
    payload = orjson.loads(bedrock_path.read_bytes())
    colours: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    counts: collections.Counter = collections.Counter()
    for feature in payload.get("features", []):
        properties = feature.get("properties") or {}
        period = properties.get("PERIOD") or "Unknown"
        counts[period] += 1
        colour = properties.get("HEX_COLOR")
        if colour:
            colours[period][colour] += 1
    items = []
    for period, count in counts.items():
        colour = colours[period].most_common(1)[0][0] if colours[period] else "#cbbf9f"
        items.append({"period": period, "colour": colour, "count": count})
    order = {name: index for index, name in enumerate(PERIOD_ORDER)}
    items.sort(key=lambda item: (order.get(item["period"], 99), item["period"]))
    return items


def normalize_geology(*, force: bool = False) -> dict:
    ensure_dirs()
    for name in bgs.LAYERS:
        bgs.fetch_layer(name, force=force)
    boundary.fetch_wales(force=force)
    wales = boundary.wales_shape()
    results = {
        "bedrock": _write_layer("bedrock", BEDROCK_FIELDS, wales),
        "superficial": _write_layer("superficial", SUPERFICIAL_FIELDS, wales),
        "faults": _write_layer("faults", FAULT_FIELDS, wales),
    }
    legend = _legend(results["bedrock"]["path"])
    (NORMALIZED_DIR / "geology_legend.json").write_bytes(
        orjson.dumps(legend, option=orjson.OPT_INDENT_2)
    )
    return {name: result["features"] for name, result in results.items()}
