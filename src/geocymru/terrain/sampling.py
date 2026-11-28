"""Sample the Welsh DTM at many BNG coordinates."""

from __future__ import annotations

from collections.abc import Iterable

import rasterio

from geocymru.terrain.lidar import DEST


def sample_elevations(coords: Iterable[tuple[float, float]]) -> list[float | None]:
    points = list(coords)
    if not points:
        return []
    values: list[float | None] = []
    with rasterio.open(DEST) as ds:
        nodata = ds.nodata if ds.nodata is not None else -9999
        for sample in ds.sample(points):
            value = float(sample[0])
            values.append(None if value == nodata else value)
    return values
