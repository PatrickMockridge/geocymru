# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Build non-overlapping reporting units and assign sites to them."""

from __future__ import annotations

import collections

import polars as pl
from pyproj import Transformer
from shapely import make_valid, wkt
from shapely.geometry import MultiPoint, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import transform as shapely_transform
from shapely.ops import unary_union

from geocymru.ingest.boundary import wales_shape
from geocymru.precious.models import PreciousConfig, ReportingUnitSpec
from geocymru.settings import NORMALIZED_DIR

_TO_BNG = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)
_TO_WGS = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True)


def _load(name: str) -> pl.DataFrame:
    path = NORMALIZED_DIR / name
    return pl.read_parquet(path) if path.exists() else pl.DataFrame()


def _clip_wales(geom):
    return make_valid(make_valid(geom).intersection(wales_shape()))


def _wfd_geometry(boundary, catchments: pl.DataFrame):
    if catchments.height == 0:
        return None
    rows = catchments
    if boundary.name:
        rows = rows.filter(pl.col("op_catch") == boundary.name)
    if boundary.op_catch:
        rows = rows.filter(pl.col("op_catch") == boundary.op_catch)
    if boundary.name_contains:
        pattern = "|".join(boundary.name_contains)
        rows = rows.filter(pl.col("wb_name").str.contains(f"(?i){pattern}"))
    if rows.height == 0:
        return None
    return _clip_wales(unary_union([wkt.loads(value) for value in rows["geom_wkt"].to_list()]))


def _site_geometry(unit: ReportingUnitSpec, sites: pl.DataFrame, commodities: dict[str, set[str]]):
    boundary = unit.boundary
    if not boundary.bbox:
        return None
    min_lon, min_lat, max_lon, max_lat = boundary.bbox
    rows = sites.filter(
        pl.col("is_published")
        & pl.col("lon").is_not_null()
        & pl.col("lat").is_not_null()
        & (pl.col("lon") >= min_lon)
        & (pl.col("lon") <= max_lon)
        & (pl.col("lat") >= min_lat)
        & (pl.col("lat") <= max_lat)
    )
    if boundary.commodity:
        rows = rows.filter(
            pl.col("site_id").map_elements(
                lambda site_id: boundary.commodity in commodities.get(site_id, set()),
                return_dtype=pl.Boolean,
            )
        )
    if rows.height < 3:
        rows = sites.filter(
            pl.col("is_published")
            & pl.col("lon").is_not_null()
            & pl.col("lat").is_not_null()
            & (pl.col("lon") >= min_lon)
            & (pl.col("lon") <= max_lon)
            & (pl.col("lat") >= min_lat)
            & (pl.col("lat") <= max_lat)
        )
    if rows.height == 0:
        return None
    points = [
        shapely_transform(_TO_BNG.transform, Point(float(lon), float(lat)))
        for lon, lat in zip(rows["lon"].to_list(), rows["lat"].to_list(), strict=False)
    ]
    geom = MultiPoint(points).convex_hull
    geom = geom.buffer(boundary.buffer_km * 1000)
    return _clip_wales(shapely_transform(_TO_WGS.transform, geom))


def build_units(config: PreciousConfig) -> tuple[list[dict], list[dict], list[dict]]:
    sites = _load("sites.parquet")
    commodity_rows = _load("site_commodities.parquet")
    catchments = _load("wfd_catchments.parquet")
    commodities: dict[str, set[str]] = collections.defaultdict(set)
    for row in commodity_rows.filter(
        pl.col("evidence_class").is_in(["stated", "observed"])
    ).to_dicts():
        commodities[row["site_id"]].add(row["commodity"])

    geometries: dict[str, BaseGeometry] = {}
    for unit in config.units:
        if unit.boundary.type in {"wfd_op_catch", "wfd_wb_name"}:
            geom = _wfd_geometry(unit.boundary, catchments)
        elif unit.boundary.type == "site_envelope":
            geom = _site_geometry(unit, sites, commodities)
        elif unit.boundary.type == "polygon" and unit.boundary.polygon:
            geom = _clip_wales(Polygon(unit.boundary.polygon))
        else:
            geom = None
        if geom is not None and not geom.is_empty:
            geometries[unit.id] = geom

    # Enforce a non-overlapping partition: higher priority wins.
    ordered = sorted(config.units, key=lambda unit: unit.priority, reverse=True)
    kept: list[BaseGeometry] = []
    for unit in ordered:
        geom = geometries.get(unit.id)
        if geom is None:
            continue
        if kept:
            geom = make_valid(geom.difference(unary_union(kept)))
        if geom.is_empty:
            geometries.pop(unit.id, None)
            continue
        geometries[unit.id] = geom
        kept.append(geom)

    unit_rows = []
    for unit in config.units:
        geom = geometries.get(unit.id)
        if geom is None:
            continue
        bng = shapely_transform(_TO_BNG.transform, geom)
        unit_rows.append(
            {
                "unit_id": unit.id,
                "name": unit.name,
                "parent_region": unit.parent_region,
                "commodity": unit.commodity,
                "deposit_model": unit.deposit_model,
                "boundary_source": unit.boundary.type,
                "source_feature_id": unit.boundary.name or unit.boundary.op_catch or "",
                "boundary_basis": unit.boundary.type,
                "priority": unit.priority,
                "area_km2": round(abs(bng.area) / 1_000_000, 3),
                "geom_wkt": geom.wkt,
                "citation_ids": ";".join(unit.citation_ids),
                "notes": unit.notes,
            }
        )

    unit_geoms = {row["unit_id"]: wkt.loads(row["geom_wkt"]) for row in unit_rows}
    priorities = {unit.id: unit.priority for unit in config.units}
    wales = wales_shape()
    site_rows = []
    precious_site_ids = {
        site_id
        for site_id, codes in commodities.items()
        if codes & {"AU", "AG", "PB", "ZN", "CU"}
    }
    for site in sites.filter(
        pl.col("is_published") & pl.col("site_id").is_in(sorted(precious_site_ids))
    ).to_dicts():
        site_id = site["site_id"]
        lon, lat = site.get("lon"), site.get("lat")
        if lon is None or lat is None:
            site_rows.append(_unassigned(site_id, "missing coordinates"))
            continue
        point = Point(float(lon), float(lat))
        if not wales.contains(point):
            site_rows.append(_unassigned(site_id, "outside Wales"))
            continue
        containing = [unit_id for unit_id, geom in unit_geoms.items() if geom.contains(point)]
        if containing:
            unit_id = max(containing, key=lambda value: priorities.get(value, 0))
            site_rows.append(
                {
                    "site_id": site_id,
                    "unit_id": unit_id,
                    "assignment_method": "point_in_polygon",
                    "distance_m": 0.0,
                    "confidence": 0.9,
                    "review_flag": "",
                }
            )
            continue
        nearest = min(
            unit_geoms.items(),
            key=lambda item: shapely_transform(_TO_BNG.transform, item[1]).distance(
                shapely_transform(_TO_BNG.transform, point)
            ),
            default=None,
        )
        if nearest is not None:
            distance = shapely_transform(_TO_BNG.transform, nearest[1]).distance(
                shapely_transform(_TO_BNG.transform, point)
            )
            if distance <= 2000:
                site_rows.append(
                    {
                        "site_id": site_id,
                        "unit_id": nearest[0],
                        "assignment_method": "nearest_2km",
                        "distance_m": round(distance, 1),
                        "confidence": 0.5,
                        "review_flag": "near_unit_boundary",
                    }
                )
                continue
        site_rows.append(_unassigned(site_id, "no unit within 2 km"))

    region_rows = [
        {
            "region_id": region.id,
            "name": region.name,
            "citation_ids": ";".join(region.citation_ids),
        }
        for region in config.regions
    ]
    return unit_rows, site_rows, region_rows


def _unassigned(site_id: str, note: str) -> dict:
    return {
        "site_id": site_id,
        "unit_id": "unit:unassigned",
        "assignment_method": "unassigned",
        "distance_m": None,
        "confidence": 0.0,
        "review_flag": note,
    }
