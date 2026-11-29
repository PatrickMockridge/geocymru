# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Screening structure proximity is a bounded, decaying maximum."""

from __future__ import annotations

import math

import pytest
from shapely.geometry import Point
from shapely.strtree import STRtree

from geocymru.precious.screening import _decayed_max


def test_decayed_max_selects_the_strongest_nearby_feature():
    geometries = [Point(0, 0), Point(1000, 0)]
    tree = STRtree(geometries)
    value = _decayed_max(
        Point(0, 0), tree, geometries, [0.8, 0.4], scale=2000, search_m=5000
    )
    assert value == 0.8


def test_decayed_max_decays_with_distance():
    geometries = [Point(0, 0)]
    tree = STRtree(geometries)
    value = _decayed_max(
        Point(1000, 0), tree, geometries, [0.8], scale=2000, search_m=5000
    )
    assert value == pytest.approx(0.8 * math.exp(-0.5))


def test_decayed_max_is_zero_without_features():
    assert _decayed_max(Point(0, 0), None, [], [], scale=2000, search_m=5000) == 0.0
