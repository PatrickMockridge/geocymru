# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Normalise NRW WFD river waterbody catchments for reporting units."""

from __future__ import annotations

import orjson
import polars as pl
from shapely import make_valid
from shapely.geometry import shape
from shapely.ops import transform as shapely_transform

from geocymru.ingest import datamapwales
from geocymru.ingest.boundary import wales_shape
from geocymru.settings import NORMALIZED_DIR


def normalize_catchments(*, force: bool = False) -> int:
    raw = datamapwales.fetch_layer("wfd_catchments", force=force)
    payload = orjson.loads(raw.read_bytes())
    wales = wales_shape()
    rows = []
    for index, feature in enumerate(payload.get("features", [])):
        props = feature.get("properties") or {}
        geometry = feature.get("geometry")
        if not geometry:
            continue
        geom = shapely_transform(
            __import__("pyproj").Transformer.from_crs(
                "EPSG:27700", "EPSG:4326", always_xy=True
            ).transform,
            shape(geometry),
        )
        geom = make_valid(geom).intersection(wales)
        if geom.is_empty:
            continue
        rows.append(
            {
                "catchment_id": str(props.get("objectid") or index),
                "wb_name": str(props.get("wb_name") or ""),
                "op_catch": str(props.get("op_catch") or ""),
                "man_catch": str(props.get("man_catch") or ""),
                "rbd": str(props.get("rbd") or ""),
                "area_km2": round(abs(geom.area), 6),
                "geom_wkt": geom.wkt,
            }
        )
    frame = pl.DataFrame(rows)
    frame.write_parquet(NORMALIZED_DIR / "wfd_catchments.parquet")
    return frame.height
