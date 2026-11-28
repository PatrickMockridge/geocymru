# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Shared XYZ tile helpers for DTM-derived raster products.

All products use the same Web Mercator tile grid and the same Wales mask so the
hillshade, hypsometric tint and terrain-RGB tiles line up exactly.
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache
from typing import cast

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.features import rasterize
from rasterio.transform import from_bounds as transform_from_bounds
from rasterio.windows import from_bounds
from shapely.geometry import Polygon
from shapely.ops import transform as shapely_transform

from geocymru.ingest.boundary import wales_shape
from geocymru.settings import WALES_BBOX

_TO_BNG = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)


@dataclass(frozen=True)
class TileRef:
    zoom: int
    x: int
    y: int
    lon_w: float
    lat_s: float
    lon_e: float
    lat_n: float
    east_min: float
    east_max: float
    north_min: float
    north_max: float


def tile_bounds(z: int, x: int, y: int) -> tuple[float, float, float, float]:
    n = 2**z
    lon_left = x / n * 360 - 180
    lon_right = (x + 1) / n * 360 - 180
    lat_top = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    lat_bottom = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1) / n))))
    return lon_left, lat_bottom, lon_right, lat_top


def tile_range(z: int) -> tuple[int, int, int, int]:
    def deg2num(lon: float, lat: float) -> tuple[int, int]:
        n = 2**z
        x = int((lon + 180) / 360 * n)
        y = int(
            (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat)))
             / math.pi) / 2 * n
        )
        return x, y

    min_lon, min_lat, max_lon, max_lat = WALES_BBOX
    x0, y0 = deg2num(min_lon, max_lat)
    x1, y1 = deg2num(max_lon, min_lat)
    return x0, y0, x1, y1


def iter_tiles(ds: rasterio.DatasetReader, zoom: int) -> Iterator[TileRef]:
    """Yield tiles in the Wales bounding box that overlap the DTM."""
    x0, y0, x1, y1 = tile_range(zoom)
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            lon_w, lat_s, lon_e, lat_n = tile_bounds(zoom, x, y)
            corners = [
                _TO_BNG.transform(lon, lat)
                for lon, lat in ((lon_w, lat_s), (lon_e, lat_s), (lon_e, lat_n), (lon_w, lat_n))
            ]
            east_min = min(c[0] for c in corners)
            east_max = max(c[0] for c in corners)
            north_min = min(c[1] for c in corners)
            north_max = max(c[1] for c in corners)
            if (
                east_max < ds.bounds.left
                or east_min > ds.bounds.right
                or north_max < ds.bounds.bottom
                or north_min > ds.bounds.top
            ):
                continue
            yield TileRef(
                zoom=zoom,
                x=x,
                y=y,
                lon_w=lon_w,
                lat_s=lat_s,
                lon_e=lon_e,
                lat_n=lat_n,
                east_min=east_min,
                east_max=east_max,
                north_min=north_min,
                north_max=north_max,
            )


def read_tile(
    ds: rasterio.DatasetReader,
    tile: TileRef,
    tile_size: int,
    nodata: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Read one tile as float32 and return (data, valid) arrays."""
    window = from_bounds(tile.east_min, tile.north_min, tile.east_max, tile.north_max, ds.transform)
    data = ds.read(
        1,
        window=window,
        out_shape=(tile_size, tile_size),
        boundless=True,
        fill_value=nodata,
        resampling=Resampling.bilinear,
    ).astype("float32")
    valid = data != nodata
    return data, valid


@lru_cache(maxsize=1)
def wales_bng_polygon() -> Polygon:
    return cast(Polygon, shapely_transform(_TO_BNG.transform, wales_shape()))


def wales_mask(tile: TileRef, tile_size: int) -> np.ndarray:
    mask = rasterize(
        [(wales_bng_polygon(), 1)],
        out_shape=(tile_size, tile_size),
        transform=transform_from_bounds(
            tile.east_min,
            tile.north_min,
            tile.east_max,
            tile.north_max,
            tile_size,
            tile_size,
        ),
        fill=0,
        dtype="uint8",
    )
    if mask is None:
        raise ValueError("could not rasterise the Wales mask")
    return mask.astype(bool)


def has_land(valid: np.ndarray, mask: np.ndarray) -> bool:
    return bool((valid & mask).any())


def fill_nodata(data: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """Replace nodata with the tile median so derived rasters have no holes."""
    if not valid.any():
        return np.zeros_like(data, dtype="float32")
    median = float(np.nanmedian(data[valid]))
    return np.where(valid, data, median).astype("float32")
