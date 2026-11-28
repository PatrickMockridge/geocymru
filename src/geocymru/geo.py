# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Geometry helpers.

Canonical output is WGS84 (EPSG:4326). British National Grid eastings and
northings are retained on every record because the source data is natively BNG
and Welsh readers still use grid references.
"""

from __future__ import annotations

from functools import lru_cache

from pyproj import Transformer
from shapely.geometry import Point, mapping, shape
from shapely.ops import transform as shapely_transform


@lru_cache(maxsize=4)
def _transformer(source_epsg: int) -> Transformer:
    return Transformer.from_crs(f"EPSG:{source_epsg}", "EPSG:4326", always_xy=True)


def to_lonlat(easting: float, northing: float, source_epsg: int = 27700) -> tuple[float, float]:
    return _transformer(source_epsg).transform(easting, northing)


def to_bng(lon: float, lat: float) -> tuple[float, float]:
    return Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True).transform(lon, lat)


def transform_geometry(geom: dict[str, object], source_epsg: int = 27700) -> dict[str, object]:
    """Reproject a GeoJSON geometry to WGS84 and repair invalid polygons."""
    g = shape(geom)
    if not g.is_valid:
        from shapely import make_valid

        g = make_valid(g)
    projected = shapely_transform(_transformer(source_epsg).transform, g)
    return mapping(projected)


def point_wkt(lon: float, lat: float) -> str:
    return Point(lon, lat).wkt


def parse_wkt_point(value: str) -> tuple[float, float] | None:
    """Parse the simple ``Point(lon lat)`` literals returned by Wikidata."""
    if not value or not value.startswith("Point("):
        return None
    inner = value[len("Point(") :].rstrip(")")
    try:
        lon, lat = (float(part) for part in inner.split()[:2])
    except ValueError:
        return None
    return lon, lat


def geometry_wkt(geom: dict[str, object]) -> str:
    return shape(geom).wkt
