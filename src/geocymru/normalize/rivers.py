# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Normalise the WFD named river waterbody network.

The WFS layer returns one feature per waterbody reach in EPSG:27700, with
duplicate ``wbid`` values for multipart waterbodies. We keep the raw feature
table for drift gating, dissolve by ``wbid``, clip to Wales, and link each
reach to a WFD waterbody catchment.
"""

from __future__ import annotations

import collections
from typing import Any, cast

import orjson
import polars as pl
from pyproj import Transformer
from shapely import make_valid
from shapely import wkt as shapely_wkt
from shapely.geometry import shape
from shapely.geometry.base import BaseGeometry as BaseGeometryType
from shapely.ops import transform as shapely_transform
from shapely.ops import unary_union
from shapely.strtree import STRtree

from geocymru.ingest import datamapwales
from geocymru.ingest.boundary import wales_shape
from geocymru.settings import NORMALIZED_DIR

_TO_WGS = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True)
_TO_BNG = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)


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


def _props(feature: dict[str, Any]) -> dict[str, Any]:
    raw = feature.get("properties") or {}
    return {
        "wbid": str(raw.get("wbid") or ""),
        "wb_name": str(raw.get("wb_name") or "").strip(),
        "wb_type": str(raw.get("wb_type") or ""),
        "hm_desig": str(raw.get("hm_desig") or ""),
        "rbd": str(raw.get("rbd") or ""),
        "man_catch": str(raw.get("man_catch") or ""),
        "op_catch": str(raw.get("op_catch") or ""),
        "nrw_area": str(raw.get("nrw_area") or ""),
    }


def _link_catchment(
    river_point_wgs,
    river_name: str,
    op_catch: str,
    man_catch: str,
    catchments: list[dict[str, Any]],
    tree: STRtree,
) -> tuple[float | None, str, float, int]:
    candidates = [int(index) for index in tree.query(river_point_wgs)]
    containing = [
        catchments[index]
        for index in candidates
        if catchments[index]["geometry"].contains(river_point_wgs)
    ]
    if containing:
        match = next(
            (row for row in containing if row["wb_name"].casefold() == river_name.casefold()),
            containing[0],
        )
        return float(match["area_km2"]), "waterbody", 0.85, 1
    name_matches = [
        row for row in catchments if row["wb_name"].casefold() == river_name.casefold()
    ]
    if name_matches:
        return (
            sum(float(row["area_km2"]) for row in name_matches),
            "wb_name",
            0.7,
            len(name_matches),
        )
    op_matches = [
        row for row in catchments if op_catch and row["op_catch"].casefold() == op_catch.casefold()
    ]
    if op_matches:
        return (
            sum(float(row["area_km2"]) for row in op_matches),
            "op_catch",
            0.6,
            len(op_matches),
        )
    man_matches = [
        row
        for row in catchments
        if man_catch and row["man_catch"].casefold() == man_catch.casefold()
    ]
    if man_matches:
        return (
            sum(float(row["area_km2"]) for row in man_matches),
            "man_catch",
            0.5,
            len(man_matches),
        )
    return None, "none", 0.3, 0


def normalize_rivers(*, force: bool = False) -> int:
    raw = datamapwales.fetch_layer("wfd_rivers", force=force)
    payload = orjson.loads(raw.read_bytes())
    wales_wgs = wales_shape()
    wales_bng = shapely_transform(_TO_BNG.transform, wales_wgs)

    raw_rows: list[dict[str, Any]] = []
    grouped: dict[str, list[BaseGeometryType]] = collections.defaultdict(list)
    meta: dict[str, dict[str, Any]] = {}
    for index, feature in enumerate(payload.get("features", [])):
        geometry = feature.get("geometry")
        if not geometry:
            continue
        props = _props(feature)
        geom_bng = make_valid(shape(geometry))
        if geom_bng.is_empty:
            continue
        geom_wgs = shapely_transform(_TO_WGS.transform, geom_bng)
        _, length_km = _length_km(geom_bng)
        raw_rows.append(
            {
                "source_id": "wfd_rivers",
                "source_record_id": f"wfd_rivers:{props['wbid']}:{index}",
                **props,
                "length_km": round(length_km, 4),
                "geom_wkt": geom_wgs.wkt,
                "licence_lane": "open",
            }
        )
        if props["wb_type"].casefold() != "river" or not props["wb_name"]:
            continue
        grouped[props["wbid"]].append(geom_bng)
        meta.setdefault(props["wbid"], props)

    raw_frame = pl.DataFrame(raw_rows)
    raw_frame.write_parquet(NORMALIZED_DIR / "src_wfd_rivers.parquet")

    rows: list[dict[str, Any]] = []
    for wbid, geometries in grouped.items():
        props = meta[wbid]
        dissolved = unary_union([make_valid(geom) for geom in geometries])
        clipped = dissolved.intersection(wales_bng)
        parts, length_km = _length_km(clipped)
        if not parts or length_km <= 0:
            continue
        geom_wgs = shapely_transform(_TO_WGS.transform, clipped)
        rows.append(
            {
                "river_id": f"river:{wbid}",
                **props,
                "length_km": round(length_km, 4),
                "n_parts": len(parts),
                "geom_wkt": geom_wgs.wkt,
                "geom_bng_wkt": clipped.wkt,
                "basis": "spatial:nrw-wfd-c3-2024-interim-rivers",
                "confidence": 0.85,
                "licence": "OGL-3.0",
            }
        )
    frame = pl.DataFrame(rows)

    catchments = []
    catchment_path = NORMALIZED_DIR / "wfd_catchments.parquet"
    if catchment_path.exists():
        for row in pl.read_parquet(catchment_path).to_dicts():
            geometry = shapely_wkt.loads(row["geom_wkt"])
            area_bng = shapely_transform(_TO_BNG.transform, geometry).area / 1_000_000.0
            catchments.append({**row, "area_km2": area_bng, "geometry": geometry})
    tree = STRtree([row["geometry"] for row in catchments]) if catchments else None

    links: list[dict[str, Any]] = []
    for row in frame.to_dicts():
        area = None
        source = "none"
        confidence = 0.3
        count = 0
        if tree is not None:
            point = shapely_wkt.loads(row["geom_wkt"]).representative_point()
            area, source, confidence, count = _link_catchment(
                point,
                row["wb_name"],
                row["op_catch"],
                row["man_catch"],
                catchments,
                tree,
            )
        op_area = sum(
            float(item["area_km2"])
            for item in catchments
            if row["op_catch"] and item["op_catch"].casefold() == row["op_catch"].casefold()
        )
        links.append(
            {
                "river_id": row["river_id"],
                "upstream_area_km2": round(area, 4) if area is not None else None,
                "op_catch_area_km2": round(op_area, 4) if op_area else None,
                "area_source": source,
                "match_confidence": confidence,
                "n_catchments": count,
                "catchment_basis": "spatial:nrw-wfd-c3-catchment-link",
            }
        )

    link_frame = pl.DataFrame(links)
    frame = frame.join(link_frame, on="river_id", how="left")
    frame.write_parquet(NORMALIZED_DIR / "wfd_rivers.parquet")
    link_frame.write_parquet(NORMALIZED_DIR / "wfd_river_catchments.parquet")
    return frame.height
