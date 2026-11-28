# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Sample the Welsh DTM at many BNG coordinates."""

from __future__ import annotations

from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor

import rasterio

from geocymru.terrain.lidar import DEST

DEFAULT_WORKERS = 12
CHUNK_SIZE = 4096


def _sample_chunk(points: list[tuple[float, float]]) -> list[float | None]:
    values: list[float | None] = []
    with rasterio.Env(GDAL_CACHEMAX=256), rasterio.open(DEST) as ds:
        nodata = ds.nodata if ds.nodata is not None else -9999
        for sample in ds.sample(points):
            value = float(sample[0])
            values.append(None if value == nodata else value)
    return values


def sample_elevations(
    coords: Iterable[tuple[float, float]],
    *,
    workers: int = DEFAULT_WORKERS,
) -> list[float | None]:
    points = list(coords)
    if not points:
        return []
    worker_count = max(1, min(workers, (len(points) + CHUNK_SIZE - 1) // CHUNK_SIZE))
    chunks = [
        points[start : start + CHUNK_SIZE] for start in range(0, len(points), CHUNK_SIZE)
    ]
    if worker_count == 1:
        return _sample_chunk(points)
    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        results = list(executor.map(_sample_chunk, chunks))
    return [value for chunk in results for value in chunk]
