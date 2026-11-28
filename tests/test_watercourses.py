# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Tests for the alluvial reach scoring helpers."""

from __future__ import annotations

import itertools

import numpy as np
import pytest
from shapely.geometry import GeometryCollection, LineString, MultiLineString, Point

from geocymru.precious.watercourses import (
    _bng,
    _bng_many,
    _concavity,
    _gradient_score,
    _merge_parts,
    _parts,
    _sample_points,
)


def test_gradient_score_peaks_in_placer_range() -> None:
    assert _gradient_score(0.0) == 0.0
    assert _gradient_score(4.0) > 0.9
    assert _gradient_score(100.0) < _gradient_score(4.0)


def test_concavity_positive_for_flattening_profile() -> None:
    values = [0.0, 10.0, 20.0, 21.0, 22.0, 23.0]
    assert _concavity(values) > 0.5


def test_concavity_needs_four_points() -> None:
    assert _concavity([0.0, 1.0, 2.0]) == 0.0


def test_parts_splits_multiline() -> None:
    geometry = MultiLineString(
        [
            [(0, 0), (0, 1000)],
            [(10, 10), (10, 1010)],
        ]
    )
    assert len(_parts(geometry)) == 2
    assert len(_parts(LineString([(0, 0), (0, 1000)]))) == 1


def test_sample_points_uses_250m_spacing() -> None:
    points = _sample_points(LineString([(0, 0), (0, 1000)]))
    assert len(points) == 5
    assert points[1] == (0.0, 250.0)


def _noded_line(length: float = 1000.0, step: float = 2.5) -> list[LineString]:
    nodes = [(0.0, float(y)) for y in np.arange(0.0, length, step)]
    nodes.append((0.0, length))
    return [LineString([start, end]) for start, end in itertools.pairwise(nodes)]


def test_merge_parts_dissolves_noded_slivers() -> None:
    merged = _merge_parts(_noded_line())
    assert merged.geom_type == "LineString"
    assert merged.length == pytest.approx(1000.0)
    assert len(_sample_points(merged)) == 5


def test_merge_parts_deduplicates_duplicate_segments() -> None:
    parts = _noded_line()
    merged = _merge_parts(parts + parts)
    assert merged.length == pytest.approx(1000.0)


def test_merge_parts_unions_overlapping_lines() -> None:
    merged = _merge_parts(
        [LineString([(0, 0), (0, 1000)]), LineString([(0, 500), (0, 1500)])]
    )
    assert merged.length == pytest.approx(1500.0)


def test_merge_parts_handles_empty_input() -> None:
    assert _merge_parts([]).is_empty


def test_noded_line_samples_at_250m_after_merge() -> None:
    merged = _merge_parts(_noded_line(5000.0))
    assert merged.length == pytest.approx(5000.0)
    assert len(_sample_points(merged)) == (5000 // 250) + 1


def test_parts_handles_geometry_collection() -> None:
    collection = GeometryCollection(
        [
            LineString([(0, 0), (0, 10)]),
            LineString([(0, 20), (0, 30)]),
            Point(0, 0),
        ]
    )
    assert len(_parts(collection)) == 2


def test_bng_many_matches_scalar_projection() -> None:
    value = LineString([(-3.0, 52.0), (-2.9, 52.1)]).wkt
    single = _bng(value)
    batch = _bng_many([value])[0]
    np.testing.assert_allclose(
        np.asarray(single.coords), np.asarray(batch.coords), atol=1e-3
    )
