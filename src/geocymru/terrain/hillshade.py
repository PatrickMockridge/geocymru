"""Render a Wales hillshade as XYZ raster tiles from the 1 m DTM.

A single image overlay is not used: MapLibre's image source does not blend the
transparent sea correctly. Standard raster tiles with alpha are reliable.
"""

from __future__ import annotations

import json
import math

import numpy as np
import rasterio
from PIL import Image
from pyproj import Transformer
from rasterio.features import rasterize
from rasterio.transform import from_bounds as transform_from_bounds
from rasterio.windows import from_bounds
from shapely.ops import transform as shapely_transform

from geocymru.ingest.boundary import wales_shape
from geocymru.settings import NORMALIZED_DIR, WALES_BBOX
from geocymru.terrain.lidar import DEST

MIN_ZOOM = 6
MAX_ZOOM = 11
TILE_SIZE = 256


def _tile_bounds(z: int, x: int, y: int) -> tuple[float, float, float, float]:
    n = 2**z
    lon_left = x / n * 360 - 180
    lon_right = (x + 1) / n * 360 - 180
    lat_top = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    lat_bottom = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1) / n))))
    return lon_left, lat_bottom, lon_right, lat_top


def _tile_range(z: int) -> tuple[int, int, int, int]:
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


def _hillshade(data: np.ndarray, res_x: float, res_y: float) -> np.ndarray:
    dzdy, dzdx = np.gradient(data, res_y, res_x)
    slope = (math.pi / 2) - np.arctan(np.hypot(dzdx, dzdy))
    aspect = np.arctan2(-dzdx, dzdy)
    az = math.radians(315)
    alt = math.radians(45)
    shade = (
        math.sin(alt) * np.sin(slope)
        + math.cos(alt) * np.cos(slope) * np.cos(az - aspect)
    )
    return np.clip(shade, 0, 1)


def build_hillshade_tiles() -> dict:
    out_dir = NORMALIZED_DIR / "hillshade_tiles"
    out_dir.mkdir(parents=True, exist_ok=True)
    to_bng = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)
    wales_bng = shapely_transform(to_bng.transform, wales_shape())
    written = 0

    with rasterio.open(DEST) as ds:
        nodata = ds.nodata if ds.nodata is not None else -9999
        for zoom in range(MIN_ZOOM, MAX_ZOOM + 1):
            x0, y0, x1, y1 = _tile_range(zoom)
            for x in range(x0, x1 + 1):
                for y in range(y0, y1 + 1):
                    lon_w, lat_s, lon_e, lat_n = _tile_bounds(zoom, x, y)
                    corners = [
                        to_bng.transform(lon, lat)
                        for lon, lat in ((lon_w, lat_s), (lon_e, lat_s),
                                         (lon_e, lat_n), (lon_w, lat_n))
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
                    window = from_bounds(east_min, north_min, east_max, north_max, ds.transform)
                    data = ds.read(
                        1, window=window, out_shape=(TILE_SIZE, TILE_SIZE),
                        boundless=True, fill_value=nodata,
                    ).astype("float32")
                    valid = data != nodata
                    if valid.sum() < 20:
                        continue
                    mask_array = rasterize(
                        [(wales_bng, 1)],
                        out_shape=(TILE_SIZE, TILE_SIZE),
                        transform=transform_from_bounds(
                            east_min, north_min, east_max, north_max,
                            TILE_SIZE, TILE_SIZE,
                        ),
                        fill=0,
                        dtype="uint8",
                    )
                    if mask_array is None:
                        continue
                    mask = mask_array.astype(bool)
                    if not (valid & mask).any():
                        continue
                    data = np.where(valid, data, np.nan)
                    data = np.nan_to_num(data, nan=float(np.nanmedian(data)))
                    res_x = (east_max - east_min) / TILE_SIZE
                    res_y = (north_max - north_min) / TILE_SIZE
                    grey = (_hillshade(data, res_x, res_y) * 255).astype("uint8")
                    rgba = np.zeros((TILE_SIZE, TILE_SIZE, 4), dtype="uint8")
                    visible = valid & mask
                    for channel in range(3):
                        rgba[..., channel] = np.where(visible, grey, 0)
                    rgba[..., 3] = np.where(visible, 235, 0)
                    tile_dir = out_dir / str(zoom) / str(x)
                    tile_dir.mkdir(parents=True, exist_ok=True)
                    Image.fromarray(rgba, mode="RGBA").save(tile_dir / f"{y}.png", optimize=True)
                    written += 1

    payload = {
        "path": "hillshade_tiles",
        "min_zoom": MIN_ZOOM,
        "max_zoom": MAX_ZOOM,
        "tile_size": TILE_SIZE,
        "tiles": written,
        "attribution": "Welsh Government LiDAR",
        "licence": "OGL-3.0",
    }
    (NORMALIZED_DIR / "hillshade_tiles.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    return payload
