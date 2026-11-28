# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Encode the Welsh DTM as Mapbox terrain-RGB tiles for MapLibre."""

from __future__ import annotations

import numpy as np

# MapLibre's raster-dem "mapbox" encoding:
#   height_m = -10000 + ((R * 65536 + G * 256 + B) * 0.1)
OFFSET_M = 10000.0
STEP_M = 0.1


def encode_terrain_rgb(
    data: np.ndarray,
    valid: np.ndarray,
    mask: np.ndarray,
    *,
    offset_m: float = OFFSET_M,
    step_m: float = STEP_M,
) -> np.ndarray:
    """Return an RGBA terrain-RGB tile; alpha is 0 outside land."""
    height = np.where(valid, data, 0.0).astype("float64")
    value = np.rint((height + offset_m) / step_m).astype("uint32")
    rgba = np.zeros((*height.shape, 4), dtype="uint8")
    rgba[..., 0] = ((value >> 16) & 0xFF).astype("uint8")
    rgba[..., 1] = ((value >> 8) & 0xFF).astype("uint8")
    rgba[..., 2] = (value & 0xFF).astype("uint8")
    rgba[..., 3] = np.where(valid & mask, 255, 0).astype("uint8")
    return rgba


def decode_terrain_rgb(red: int, green: int, blue: int) -> float:
    """Decode a terrain-RGB pixel to metres (used by tests and the readout)."""
    return -OFFSET_M + ((red * 65536 + green * 256 + blue) * STEP_M)
