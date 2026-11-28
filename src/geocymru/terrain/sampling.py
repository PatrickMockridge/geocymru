# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Sample the Welsh DTM at many BNG coordinates."""

from __future__ import annotations

from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import rasterio

from geocymru import resources
from geocymru.terrain.lidar import DEST

CHUNK_SIZE = 4096


def _sample_bin(
    points: list[tuple[float, float]],
    *,
    path: Path,
    gdal_cachemax_mb: int,
) -> list[float | None]:
    """Open the raster once per worker and sample its points in chunks."""
    values: list[float | None] = []
    with rasterio.Env(GDAL_CACHEMAX=gdal_cachemax_mb), rasterio.open(path) as dataset:
        nodata = dataset.nodata if dataset.nodata is not None else -9999
        for start in range(0, len(points), CHUNK_SIZE):
            for sample in dataset.sample(points[start : start + CHUNK_SIZE]):
                value = float(sample[0])
                values.append(None if value == nodata else value)
    return values


def sample_elevations(
    coords: Iterable[tuple[float, float]],
    *,
    workers: int | None = None,
    gdal_cachemax_mb: int | None = None,
    path: Path = DEST,
) -> list[float | None]:
    points = list(coords)
    if not points:
        return []
    worker_count = min(
        resources.resolve_workers(workers),
        max(1, (len(points) + CHUNK_SIZE - 1) // CHUNK_SIZE),
    )
    cache_mb = (
        resources.gdal_cachemax_mb(worker_count)
        if gdal_cachemax_mb is None
        else gdal_cachemax_mb
    )
    if worker_count == 1:
        return _sample_bin(points, path=path, gdal_cachemax_mb=cache_mb)
    bin_size = (len(points) + worker_count - 1) // worker_count
    bins = [points[start : start + bin_size] for start in range(0, len(points), bin_size)]
    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        results = list(
            executor.map(
                lambda chunk: _sample_bin(chunk, path=path, gdal_cachemax_mb=cache_mb),
                bins,
            )
        )
    return [value for chunk in results for value in chunk]
