# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Generate regional contour lines from the 1 m DTM.

The contours are cartographic products at 50 m vertical interval from a 100 m
decimated DTM. They are not a survey or engineering deliverable.
"""

from __future__ import annotations

import math
from typing import Any

import contourpy
import numpy as np
import polars as pl
import rasterio
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.features import rasterize
from rasterio.transform import from_bounds as transform_from_bounds
from shapely.geometry import LineString, MultiLineString
from shapely.ops import transform as shapely_transform
from shapely.ops import unary_union

from geocymru.settings import NORMALIZED_DIR
from geocymru.terrain.lidar import DEST
from geocymru.terrain.tiling import wales_bng_polygon

_TO_WGS = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True)


def _lines(geometry: Any) -> list[LineString]:
    if isinstance(geometry, LineString):
        return [geometry] if not geometry.is_empty else []
    result: list[LineString] = []
    for part in geometry.geoms:
        if part.is_empty:
            continue
        if isinstance(part, LineString):
            result.append(part)
        elif isinstance(part, MultiLineString):
            result.extend(_lines(part))
    return result


def build_contours(settings: dict[str, Any]) -> dict[str, Any]:
    cfg = settings.get("contours", {})
    resolution = float(cfg.get("source_resolution_m", 100))
    interval = float(cfg.get("interval_m", 50))
    index_interval = float(cfg.get("index_interval_m", 250))
    min_length = float(cfg.get("min_length_m", 250))
    simplify = float(cfg.get("simplify_m", 20))

    with rasterio.open(DEST) as ds:
        nodata = ds.nodata if ds.nodata is not None else -9999
        left, bottom, right, top = ds.bounds
        cols = max(2, math.ceil((right - left) / resolution))
        rows = max(2, math.ceil((top - bottom) / resolution))
        data = ds.read(
            1,
            out_shape=(rows, cols),
            resampling=Resampling.bilinear,
        ).astype("float64")
        transform = transform_from_bounds(left, bottom, right, top, cols, rows)
        mask_array = rasterize(
            [(wales_bng_polygon(), 1)],
            out_shape=(rows, cols),
            transform=transform,
            fill=0,
            dtype="uint8",
        )
        if mask_array is None:
            raise ValueError("could not rasterise the Wales mask for contours")
        valid = (data != nodata) & mask_array.astype(bool)
        data = np.where(valid, data, 0.0)

    xs = left + (np.arange(cols) + 0.5) * (right - left) / cols
    ys = top - (np.arange(rows) + 0.5) * (top - bottom) / rows
    generator = contourpy.contour_generator(
        x=xs,
        y=ys,
        z=np.ma.MaskedArray(data, mask=~valid),
        name="serial",
    )

    rows_out: list[dict[str, Any]] = []
    max_level = int(1200 // interval) * int(interval)
    for level in np.arange(interval, max_level + 1, interval):
        segments = [
            LineString(np.asarray(points, dtype="float64").tolist())
            for points in generator.lines(float(level))
        ]
        segments = [line for line in segments if line.length >= min_length]
        if not segments:
            continue
        merged = unary_union(segments)
        for index, line in enumerate(_lines(merged)):
            simplified = line.simplify(simplify, preserve_topology=False)
            if simplified.length < min_length:
                continue
            wgs = shapely_transform(_TO_WGS.transform, simplified)
            rows_out.append(
                {
                    "contour_id": f"ctr:{int(level)}:{index}",
                    "level_m": float(level),
                    "index_contour": bool(int(level) % int(index_interval) == 0),
                    "length_km": round(simplified.length / 1000.0, 3),
                    "geom_wkt": wgs.wkt,
                    "basis": "dem:lidar_dtm_1m:contour",
                    "confidence": 0.8,
                }
            )

    frame = pl.DataFrame(rows_out)
    frame.write_parquet(NORMALIZED_DIR / "terrain_contours.parquet")
    return {
        "contours": frame.height,
        "interval_m": interval,
        "index_interval_m": index_interval,
        "source_resolution_m": resolution,
    }
