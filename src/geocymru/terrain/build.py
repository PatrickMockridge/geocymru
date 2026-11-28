# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Build per-site terrain metrics; optionally render hillshade and contours."""

from __future__ import annotations

import polars as pl
import rasterio

from geocymru.geo import to_bng
from geocymru.settings import NORMALIZED_DIR, RAW_DIR
from geocymru.terrain.metrics import sample_site

DTM_PATH = RAW_DIR / "lidar" / "wales_dtm_16bit_cog.tif"

COLUMNS = [
    "site_id", "elevation_m", "slope_deg", "aspect_deg", "aspect_class",
    "relief_300m", "tpi_100m", "tpi_500m", "roughness", "relative_elev_1km",
    "method", "basis", "confidence",
]


def build_terrain(sites: pl.DataFrame | None = None) -> pl.DataFrame:
    if not DTM_PATH.exists():
        raise FileNotFoundError(
            f"LiDAR DTM missing: {DTM_PATH}; run `geocymru lidar` first"
        )
    if sites is None:
        sites = pl.read_parquet(NORMALIZED_DIR / "sites.parquet")

    rows = []
    with rasterio.open(DTM_PATH) as ds:
        for site in sites.to_dicts():
            east, north = site.get("easting"), site.get("northing")
            if east is None or north is None:
                if site.get("lon") is None or site.get("lat") is None:
                    continue
                east, north = to_bng(site["lon"], site["lat"])
            metrics = sample_site(ds, float(east), float(north))
            if metrics is None:
                continue
            covered = metrics.pop("sample_count")
            rows.append(
                {
                    "site_id": site["site_id"],
                    **metrics,
                    "method": "lidar_dtm_1m",
                    "basis": "dem:lidar_dtm_1m",
                    "confidence": 0.9 if covered > 500_000 else 0.7,
                }
            )

    frame = pl.DataFrame(rows, schema={
        "site_id": pl.String, "elevation_m": pl.Float64, "slope_deg": pl.Float64,
        "aspect_deg": pl.Float64, "aspect_class": pl.String,
        "relief_300m": pl.Float64, "tpi_100m": pl.Float64,
        "tpi_500m": pl.Float64, "roughness": pl.Float64,
        "relative_elev_1km": pl.Float64, "method": pl.String,
        "basis": pl.String, "confidence": pl.Float64,
    }).select(COLUMNS)
    frame.write_parquet(NORMALIZED_DIR / "site_terrain.parquet")
    from geocymru.terrain.products import build_terrain_products

    build_terrain_products()
    return frame
