# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

import numpy as np
import pytest
from rasterio.io import MemoryFile
from rasterio.transform import from_origin

from geocymru.terrain.metrics import sample_site


def _plane_dataset(mem: MemoryFile, nodata_corner: bool = False):
    width = height = 1001
    data = np.tile(np.arange(width) * 0.1 + 100, (height, 1)).astype("float32")
    if nodata_corner:
        data[0:10, 0:10] = -9999
    dataset = mem.open(
        driver="GTiff",
        width=width,
        height=height,
        count=1,
        dtype="float32",
        crs="EPSG:27700",
        transform=from_origin(0, height, 1, 1),
    )
    dataset.write(data, 1)
    return dataset


def test_plane_slope_and_elevation():
    with MemoryFile() as mem, _plane_dataset(mem) as dataset:
        metrics = sample_site(dataset, 500.5, 500.5)
    assert metrics is not None
    assert metrics["elevation_m"] == pytest.approx(150, abs=1)
    assert metrics["slope_deg"] == pytest.approx(5.71, abs=0.2)
    assert metrics["relief_300m"] > 40
    assert abs(metrics["tpi_100m"]) < 1


def test_nodata_corner_is_masked():
    with MemoryFile() as mem, _plane_dataset(mem, nodata_corner=True) as dataset:
        metrics = sample_site(dataset, 500.5, 500.5)
    assert metrics is not None
    assert metrics["elevation_m"] == pytest.approx(150, abs=1)
    assert metrics["sample_count"] < 1001 * 1001
