# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Unit tests for WFD river normalisation helpers."""

from __future__ import annotations

from shapely.geometry import LineString, MultiLineString, Point, Polygon
from shapely.strtree import STRtree

from geocymru.normalize.rivers import _length_km, _line_parts, _link_catchment


def test_line_parts_multiline() -> None:
    geometry = MultiLineString(
        [
            [(0, 0), (0, 1000)],
            [(10, 10), (10, 1010)],
        ]
    )
    assert len(_line_parts(geometry)) == 2


def test_length_km() -> None:
    parts, length = _length_km(LineString([(0, 0), (0, 3000)]))
    assert len(parts) == 1
    assert length == 3.0


def test_link_catchment_contains_point() -> None:
    polygon = Polygon([(-4, 52), (-3, 52), (-3, 53), (-4, 53)])
    catchments = [
        {
            "wb_name": "Afon Test",
            "op_catch": "Test",
            "man_catch": "Test",
            "area_km2": 25.0,
            "geometry": polygon,
        }
    ]
    tree = STRtree([polygon])
    area, source, confidence, count = _link_catchment(
        Point(-3.5, 52.5), "Afon Test", "Test", "Test", catchments, tree
    )
    assert area == 25.0
    assert source == "waterbody"
    assert confidence == 0.85
    assert count == 1
