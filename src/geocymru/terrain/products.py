# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Build all DTM-derived raster and vector products in one pass."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import rasterio
import yaml
from PIL import Image

from geocymru.settings import CONFIG_DIR, NORMALIZED_DIR
from geocymru.terrain.contours import build_contours
from geocymru.terrain.hillshade import hillshade_rgba
from geocymru.terrain.hypsometric import hypsometric_rgba
from geocymru.terrain.lidar import DEST
from geocymru.terrain.terrain_rgb import encode_terrain_rgb
from geocymru.terrain.tiling import has_land, iter_tiles, read_tile, wales_mask


def load_terrain_settings() -> dict[str, Any]:
    path = CONFIG_DIR / "terrain.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def build_terrain_products() -> dict[str, Any]:
    settings = load_terrain_settings()
    tiles_cfg = settings.get("tiles", {})
    min_zoom = int(tiles_cfg.get("min_zoom", 6))
    max_zoom = int(tiles_cfg.get("max_zoom", 11))
    tile_size = int(tiles_cfg.get("tile_size", 256))
    ramp = settings.get("hypsometric", {}).get("ramp", [])
    alpha = int(settings.get("hypsometric", {}).get("alpha", 180))
    attribution = str(settings.get("attribution", "Welsh Government LiDAR"))
    licence = str(settings.get("licence", "OGL-3.0"))

    hillshade_dir = NORMALIZED_DIR / "hillshade_tiles"
    hypsometric_dir = NORMALIZED_DIR / "hypsometric_tiles"
    terrain_rgb_dir = NORMALIZED_DIR / "terrain_rgb_tiles"
    for directory in (hillshade_dir, hypsometric_dir, terrain_rgb_dir):
        directory.mkdir(parents=True, exist_ok=True)

    counts = {"hillshade": 0, "hypsometric": 0, "terrain_rgb": 0}
    with rasterio.open(DEST) as ds:
        nodata = ds.nodata if ds.nodata is not None else -9999
        for zoom in range(min_zoom, max_zoom + 1):
            for tile in iter_tiles(ds, zoom):
                data, valid = read_tile(ds, tile, tile_size, nodata)
                if valid.sum() < 20:
                    continue
                mask = wales_mask(tile, tile_size)
                if not has_land(valid, mask):
                    continue

                products = {
                    "hillshade": (
                        hillshade_dir,
                        hillshade_rgba(
                            data,
                            valid,
                            mask,
                            tile_size,
                            tile.east_min,
                            tile.east_max,
                            tile.north_min,
                            tile.north_max,
                        ),
                    ),
                    "hypsometric": (
                        hypsometric_dir,
                        hypsometric_rgba(data, valid, mask, ramp, alpha=alpha),
                    ),
                    "terrain_rgb": (
                        terrain_rgb_dir,
                        encode_terrain_rgb(data, valid, mask),
                    ),
                }
                for name, (directory, rgba) in products.items():
                    tile_dir = directory / str(zoom) / str(tile.x)
                    tile_dir.mkdir(parents=True, exist_ok=True)
                    Image.fromarray(rgba, mode="RGBA").save(
                        tile_dir / f"{tile.y}.png", optimize=True
                    )
                    counts[name] += 1

    _write_json(
        NORMALIZED_DIR / "hillshade_tiles.json",
        {
            "path": "hillshade_tiles",
            "min_zoom": min_zoom,
            "max_zoom": max_zoom,
            "tile_size": tile_size,
            "tiles": counts["hillshade"],
            "attribution": attribution,
            "licence": licence,
        },
    )
    _write_json(
        NORMALIZED_DIR / "hypsometric_tiles.json",
        {
            "path": "hypsometric_tiles",
            "min_zoom": min_zoom,
            "max_zoom": max_zoom,
            "tile_size": tile_size,
            "tiles": counts["hypsometric"],
            "ramp": ramp,
            "opacity": settings.get("hypsometric", {}).get("opacity", 0.55),
            "attribution": attribution,
            "licence": licence,
        },
    )
    _write_json(
        NORMALIZED_DIR / "terrain_rgb_tiles.json",
        {
            "path": "terrain_rgb_tiles",
            "min_zoom": min_zoom,
            "max_zoom": max_zoom,
            "tile_size": tile_size,
            "tiles": counts["terrain_rgb"],
            "encoding": "mapbox",
            "height_formula": "-10000 + ((R*65536 + G*256 + B) * 0.1)",
            "nodata_height_m": 0,
            "attribution": attribution,
            "licence": licence,
        },
    )

    contours = build_contours(settings)
    payload = {
        "dtm_bytes": DEST.stat().st_size,
        "tiles": counts,
        "contours": contours,
        "attribution": attribution,
        "licence": licence,
    }
    _write_json(NORMALIZED_DIR / "terrain_products.json", payload)
    return payload
