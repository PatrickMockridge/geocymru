# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Tests for bulk DTM sampling."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from geocymru.terrain import sampling

SIZE = 32


def _write_raster(path: Path) -> None:
    data = np.arange(SIZE * SIZE, dtype=np.int16).reshape(SIZE, SIZE)
    data[0, 0] = -9999
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=SIZE,
        width=SIZE,
        count=1,
        dtype="int16",
        crs="EPSG:27700",
        transform=from_origin(0, SIZE, 1, 1),
        nodata=-9999,
    ) as dataset:
        dataset.write(data, 1)


def _points(count: int) -> list[tuple[float, float]]:
    points: list[tuple[float, float]] = []
    for index in range(count):
        col = index % SIZE
        row = (index // SIZE) % SIZE
        points.append((col + 0.5, SIZE - row - 0.5))
    return points


def test_workers_preserve_order_and_values(tmp_path: Path) -> None:
    path = tmp_path / "dtm.tif"
    _write_raster(path)
    points = _points(20)
    serial = sampling.sample_elevations(points, workers=1, path=path)
    parallel = sampling.sample_elevations(points, workers=4, path=path)
    assert parallel == serial
    assert len(serial) == len(points)
    assert serial[0] is None
    assert all(value is not None for value in serial[1:])


def test_one_dataset_open_per_worker(tmp_path: Path, monkeypatch) -> None:
    path = tmp_path / "dtm.tif"
    _write_raster(path)
    points = _points(3 * sampling.CHUNK_SIZE)
    opens: list[object] = []
    real_open = rasterio.open

    def counting_open(*args, **kwargs):
        opens.append(args)
        return real_open(*args, **kwargs)

    monkeypatch.setattr(
        sampling,
        "rasterio",
        SimpleNamespace(open=counting_open, Env=rasterio.Env),
    )
    values = sampling.sample_elevations(points, workers=2, path=path)
    assert len(values) == len(points)
    assert len(opens) == 2


def test_empty_input_returns_empty() -> None:
    assert sampling.sample_elevations([], path=Path("unused.tif")) == []


def test_invalid_workers_raise(tmp_path: Path) -> None:
    path = tmp_path / "dtm.tif"
    _write_raster(path)
    with pytest.raises(ValueError):
        sampling.sample_elevations([(0.5, 0.5)], workers=0, path=path)
