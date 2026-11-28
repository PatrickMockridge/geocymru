# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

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

from geocymru.settings import NORMALIZED_DIR
from geocymru.terrain.lidar import DEST
from geocymru.terrain.tiling import (
    fill_nodata,
    has_land,
    iter_tiles,
    read_tile,
    wales_mask,
)

MIN_ZOOM = 6
MAX_ZOOM = 11
TILE_SIZE = 256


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


def hillshade_rgba(
    data: np.ndarray,
    valid: np.ndarray,
    mask: np.ndarray,
    tile_size: int,
    east_min: float,
    east_max: float,
    north_min: float,
    north_max: float,
) -> np.ndarray:
    """Return an RGBA hillshade tile for one DTM window."""
    filled = fill_nodata(data, valid)
    res_x = (east_max - east_min) / tile_size
    res_y = (north_max - north_min) / tile_size
    grey = (_hillshade(filled, res_x, res_y) * 255).astype("uint8")
    rgba = np.zeros((tile_size, tile_size, 4), dtype="uint8")
    visible = valid & mask
    for channel in range(3):
        rgba[..., channel] = np.where(visible, grey, 0)
    rgba[..., 3] = np.where(visible, 235, 0)
    return rgba


def build_hillshade_tiles() -> dict:
    out_dir = NORMALIZED_DIR / "hillshade_tiles"
    out_dir.mkdir(parents=True, exist_ok=True)
    written = 0

    with rasterio.open(DEST) as ds:
        nodata = ds.nodata if ds.nodata is not None else -9999
        for zoom in range(MIN_ZOOM, MAX_ZOOM + 1):
            for tile in iter_tiles(ds, zoom):
                data, valid = read_tile(ds, tile, TILE_SIZE, nodata)
                if valid.sum() < 20:
                    continue
                mask = wales_mask(tile, TILE_SIZE)
                if not has_land(valid, mask):
                    continue
                rgba = hillshade_rgba(
                    data,
                    valid,
                    mask,
                    TILE_SIZE,
                    tile.east_min,
                    tile.east_max,
                    tile.north_min,
                    tile.north_max,
                )
                tile_dir = out_dir / str(zoom) / str(tile.x)
                tile_dir.mkdir(parents=True, exist_ok=True)
                Image.fromarray(rgba, mode="RGBA").save(tile_dir / f"{tile.y}.png", optimize=True)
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
