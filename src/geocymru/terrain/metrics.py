# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Per-site terrain metrics from a 1 m DTM window."""

from __future__ import annotations

import math

import numpy as np
import rasterio
from rasterio.windows import from_bounds

NODATA = -9999.0
HALF_WINDOW_M = 500


def _valid(window: np.ndarray) -> np.ndarray:
    return window[window != NODATA]


def _aspect_class(aspect: float) -> str:
    if aspect is None or math.isnan(aspect):
        return ""
    directions = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    return directions[int((aspect % 360) / 45) % 8]


def _plane_roughness(window: np.ndarray, step: int = 5) -> float:
    rows, cols = window.shape
    ys, xs = np.mgrid[0:rows:step, 0:cols:step]
    zs = window[0:rows:step, 0:cols:step]
    mask = zs != NODATA
    if mask.sum() < 10:
        return float("nan")
    design = np.column_stack([xs[mask], ys[mask], np.ones(mask.sum())])
    coefficients, *_ = np.linalg.lstsq(design, zs[mask], rcond=None)
    residual = zs[mask] - design @ coefficients
    return float(np.std(residual))


def sample_site(ds: rasterio.DatasetReader, easting: float, northing: float) -> dict | None:
    window = from_bounds(
        easting - HALF_WINDOW_M,
        northing - HALF_WINDOW_M,
        easting + HALF_WINDOW_M,
        northing + HALF_WINDOW_M,
        ds.transform,
    )
    data = ds.read(1, window=window, boundless=True, fill_value=NODATA)
    if data.size == 0:
        return None
    rows, cols = data.shape
    center_row, center_col = rows // 2, cols // 2

    if data[center_row, center_col] == NODATA:
        valid = np.argwhere(data != NODATA)
        if valid.size == 0:
            return None
        distances = ((valid[:, 0] - center_row) ** 2 + (valid[:, 1] - center_col) ** 2)
        nearest = valid[int(np.argmin(distances))]
        center_row, center_col = int(nearest[0]), int(nearest[1])

    center = float(data[center_row, center_col])

    # Slope and aspect from a 3x3 Horn kernel, in metres.
    r, c = center_row, center_col
    kernel = data[r - 1 : r + 2, c - 1 : c + 2]
    if kernel.shape != (3, 3) or (kernel == NODATA).any():
        slope = float("nan")
        aspect = float("nan")
    else:
        dzdx = (
            (kernel[0, 2] + 2 * kernel[1, 2] + kernel[2, 2])
            - (kernel[0, 0] + 2 * kernel[1, 0] + kernel[2, 0])
        ) / (8 * ds.res[0])
        dzdy = (
            (kernel[2, 0] + 2 * kernel[2, 1] + kernel[2, 2])
            - (kernel[0, 0] + 2 * kernel[0, 1] + kernel[0, 2])
        ) / (8 * ds.res[1])
        slope = math.degrees(math.atan(math.hypot(dzdx, dzdy)))
        aspect = math.degrees(math.atan2(dzdy, -dzdx)) % 360

    def _window(radius: int) -> np.ndarray:
        top = max(0, r - radius)
        bottom = min(rows, r + radius + 1)
        left = max(0, c - radius)
        right = min(cols, c + radius + 1)
        return data[top:bottom, left:right]

    inner = _valid(_window(100))
    middle = _valid(_window(300))
    whole = _valid(data)

    tpi_100 = center - float(np.mean(inner)) if inner.size else float("nan")
    tpi_500 = center - float(np.mean(whole)) if whole.size else float("nan")
    relief_300 = (
        float(np.percentile(middle, 95) - np.percentile(middle, 5))
        if middle.size
        else float("nan")
    )
    relative = (
        float((whole <= center).mean())
        if whole.size
        else float("nan")
    )
    roughness = _plane_roughness(_window(100))

    return {
        "elevation_m": round(center, 1),
        "slope_deg": None if math.isnan(slope) else round(slope, 2),
        "aspect_deg": None if math.isnan(aspect) else round(aspect, 1),
        "aspect_class": _aspect_class(aspect),
        "relief_300m": None if math.isnan(relief_300) else round(relief_300, 1),
        "tpi_100m": None if math.isnan(tpi_100) else round(tpi_100, 2),
        "tpi_500m": None if math.isnan(tpi_500) else round(tpi_500, 2),
        "roughness": None if math.isnan(roughness) else round(roughness, 2),
        "relative_elev_1km": None if math.isnan(relative) else round(relative, 3),
        "sample_count": int(whole.size),
    }
