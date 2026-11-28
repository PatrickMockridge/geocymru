# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Join each site to the BGS 625k bedrock, superficial and fault layers.

The geometry is regional (1:625,000). A contained point is a statement about the
regional unit, not a site investigation; nearest-neighbour matches are capped at
0.6 confidence.
"""

from __future__ import annotations

import polars as pl
from pyproj import Transformer
from shapely import wkt
from shapely.geometry import Point
from shapely.ops import transform as shapely_transform
from shapely.strtree import STRtree

from geocymru.geo import to_bng
from geocymru.settings import NORMALIZED_DIR

_TO_BNG = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)

SITE_GEOLOGY_COLUMNS = [
    "site_id", "unit_code", "unit_name", "period", "lithology", "type",
    "process", "environment", "role", "distance_m", "fault_distance_m",
    "fault_type", "method", "basis", "confidence",
]


def _bng_geometry(value: str):
    return shapely_transform(_TO_BNG.transform, wkt.loads(value))


def _layer(name: str) -> tuple[STRtree, list[dict], list]:
    frame = pl.read_parquet(NORMALIZED_DIR / f"geology_{name}.parquet")
    geometries = [_bng_geometry(value) for value in frame["wkt"]]
    properties = frame.drop("wkt").to_dicts()
    return STRtree(geometries), properties, geometries


def _units(tree: STRtree, props: list[dict], geoms: list, point: Point) -> list[dict]:
    matches = []
    for index in tree.query(point):
        geometry = geoms[int(index)]
        if geometry.intersects(point):
            matches.append({"props": props[int(index)], "distance_m": 0.0, "inside": True})
    if matches:
        return matches
    index = tree.nearest(point)
    if index is not None:
        distance = geoms[int(index)].distance(point)
        if distance <= 500:
            return [{"props": props[int(index)], "distance_m": distance, "inside": False}]
    return []


def build_site_geology(sites: pl.DataFrame | None = None) -> pl.DataFrame:
    if sites is None:
        sites = pl.read_parquet(NORMALIZED_DIR / "sites.parquet")
    bedrock_tree, bedrock_props, bedrock_geoms = _layer("bedrock")
    superficial_tree, superficial_props, superficial_geoms = _layer("superficial")
    fault_tree, fault_props, fault_geoms = _layer("faults")

    rows: list[dict] = []
    for site in sites.to_dicts():
        east, north = site.get("easting"), site.get("northing")
        if east is None or north is None:
            if site.get("lon") is None or site.get("lat") is None:
                continue
            east, north = to_bng(site["lon"], site["lat"])
        point = Point(float(east), float(north))

        fault_distance = None
        fault_type = ""
        index = fault_tree.nearest(point)
        if index is not None:
            fault_distance = float(fault_geoms[int(index)].distance(point))
            fault_type = str(fault_props[int(index)].get("Fault_type") or "")

        for match in _units(bedrock_tree, bedrock_props, bedrock_geoms, point):
            props = match["props"]
            rows.append(
                {
                    "site_id": site["site_id"],
                    "unit_code": props.get("LEX_RCS") or "",
                    "unit_name": props.get("BASE_TERM") or "",
                    "period": props.get("PERIOD") or "",
                    "lithology": props.get("LITHOLOGY") or "",
                    "type": props.get("TYPE") or "",
                    "process": props.get("PROCESS") or "",
                    "environment": props.get("ENVIRONMENT") or "",
                    "role": "host",
                    "distance_m": match["distance_m"],
                    "fault_distance_m": fault_distance,
                    "fault_type": fault_type,
                    "method": "point_in_polygon" if match["inside"] else "nearest_500m",
                    "basis": "spatial:bgs625k:bedrock",
                    "confidence": 0.9 if match["inside"] else 0.6,
                }
            )

        for match in _units(superficial_tree, superficial_props, superficial_geoms, point):
            props = match["props"]
            rows.append(
                {
                    "site_id": site["site_id"],
                    "unit_code": props.get("LEX_ROCK") or "",
                    "unit_name": props.get("LEGEND_DESCRIPTION") or "",
                    "period": "Quaternary",
                    "lithology": props.get("LEGEND_DESCRIPTION") or "",
                    "type": "Superficial",
                    "process": props.get("PROCESS") or "",
                    "environment": props.get("ENVIRONMENT") or "",
                    "role": "cover",
                    "distance_m": match["distance_m"],
                    "fault_distance_m": fault_distance,
                    "fault_type": fault_type,
                    "method": "point_in_polygon" if match["inside"] else "nearest_500m",
                    "basis": "spatial:bgs625k:superficial",
                    "confidence": 0.85 if match["inside"] else 0.55,
                }
            )

    frame = pl.DataFrame(rows, schema={
        "site_id": pl.String, "unit_code": pl.String, "unit_name": pl.String,
        "period": pl.String, "lithology": pl.String, "type": pl.String,
        "process": pl.String, "environment": pl.String, "role": pl.String,
        "distance_m": pl.Float64, "fault_distance_m": pl.Float64,
        "fault_type": pl.String, "method": pl.String, "basis": pl.String,
        "confidence": pl.Float64,
    }).select(SITE_GEOLOGY_COLUMNS)
    frame.write_parquet(NORMALIZED_DIR / "site_geology.parquet")
    return frame
