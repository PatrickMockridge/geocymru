# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Render a hypsometric elevation tint as transparent XYZ raster tiles."""

from __future__ import annotations

from typing import Any, cast

import numpy as np


def _parse_hex(value: str) -> tuple[int, int, int]:
    text = value.lstrip("#")
    if len(text) != 6:
        raise ValueError(f"invalid colour {value!r}")
    return int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)


def _ramp_arrays(ramp: list[list[object]]) -> tuple[np.ndarray, np.ndarray]:
    stops = np.array([float(cast(Any, item[0])) for item in ramp], dtype="float64")
    colours = np.array([_parse_hex(str(item[1])) for item in ramp], dtype="float64")
    order = np.argsort(stops)
    return stops[order], colours[order]


def hypsometric_rgba(
    data: np.ndarray,
    valid: np.ndarray,
    mask: np.ndarray,
    ramp: list[list[object]],
    *,
    alpha: int = 180,
) -> np.ndarray:
    """Return an RGBA elevation-tint tile; alpha is 0 outside land."""
    stops, colours = _ramp_arrays(ramp)
    height = np.where(valid, data, stops[0])
    channels = [np.interp(height, stops, colours[:, index]) for index in range(3)]
    rgba = np.zeros((*height.shape, 4), dtype="uint8")
    for index, channel in enumerate(channels):
        rgba[..., index] = np.clip(channel, 0, 255).astype("uint8")
    rgba[..., 3] = np.where(valid & mask, alpha, 0).astype("uint8")
    return rgba
