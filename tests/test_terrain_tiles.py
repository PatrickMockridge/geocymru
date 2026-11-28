# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Terrain tile encoding tests (no DTM required)."""

from __future__ import annotations

import numpy as np

from geocymru.terrain.hypsometric import hypsometric_rgba
from geocymru.terrain.terrain_rgb import decode_terrain_rgb, encode_terrain_rgb


def test_terrain_rgb_round_trip() -> None:
    data = np.array([[0.0, 100.0], [500.0, 1085.0]], dtype="float32")
    valid = np.ones_like(data, dtype=bool)
    mask = np.ones_like(data, dtype=bool)
    rgba = encode_terrain_rgb(data, valid, mask)
    for row in range(data.shape[0]):
        for col in range(data.shape[1]):
            red, green, blue = (int(rgba[row, col, index]) for index in range(3))
            assert abs(decode_terrain_rgb(red, green, blue) - float(data[row, col])) < 0.2


def test_terrain_rgb_alpha_outside_land() -> None:
    data = np.array([[100.0, 100.0]], dtype="float32")
    valid = np.ones_like(data, dtype=bool)
    mask = np.array([[True, False]])
    rgba = encode_terrain_rgb(data, valid, mask)
    assert rgba[0, 0, 3] == 255
    assert rgba[0, 1, 3] == 0


def test_hypsometric_ramp_interpolates() -> None:
    ramp = [[0, "#000000"], [100, "#ffffff"]]
    data = np.array([[0.0, 100.0]], dtype="float32")
    valid = np.ones_like(data, dtype=bool)
    mask = np.ones_like(data, dtype=bool)
    rgba = hypsometric_rgba(data, valid, mask, ramp, alpha=180)
    assert tuple(rgba[0, 0, :3]) == (0, 0, 0)
    assert tuple(rgba[0, 1, :3]) == (255, 255, 255)
    assert rgba[0, 0, 3] == 180
    assert rgba[0, 1, 3] == 180
