# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Structural clustering, trend fitting and quarry-probe association tests."""

from __future__ import annotations

import math

import polars as pl
from shapely.geometry import LineString
from shapely.strtree import STRtree

from geocymru.infer.models import load_structure_config
from geocymru.infer.structure import (
    Anchor,
    Probe,
    _anchors,
    cluster_points,
    fault_alignment,
    match_associations,
    trend_metrics,
)


def _anchor(**overrides) -> Anchor:
    values = {
        "site_id": "anchor",
        "east": 0.0,
        "north": 0.0,
        "site_type": "mine_underground",
        "district_id": "central_wales",
        "host_unit": "U1",
        "host_unit_name": "Unit one",
        "host_period": "Silurian",
        "host_lithology": "Mudstone",
        "host_confidence": 0.9,
        "fault_distance_m": 100.0,
        "commodities": frozenset({"PB"}),
        "landform_class": "hillslope",
    }
    values.update(overrides)
    return Anchor(**values)


def _probe(**overrides) -> Probe:
    values = {
        "probe_id": "probe",
        "name": "Test quarry",
        "site_type": "quarry",
        "east": 50.0,
        "north": 0.0,
        "lon": -3.8,
        "lat": 52.4,
        "host_unit": "U1",
        "host_unit_name": "Unit one",
        "host_period": "Silurian",
        "host_lithology": "Mudstone",
        "exposure_class": "other_sedimentary",
        "commodities": frozenset({"STONE"}),
    }
    values.update(overrides)
    return Probe(**values)


def _rule(rule_id: str):
    return next(rule for rule in load_structure_config().rules if rule.id == rule_id)


def test_trend_is_east_west_with_unit_linearity():
    trend = trend_metrics([(0, 0), (1000, 0), (2000, 0), (3000, 0)])
    assert trend.strike_deg == 90.0
    assert trend.linearity == 1.0
    assert trend.length_km == 3.0


def test_trend_is_diffuse_for_a_square():
    trend = trend_metrics([(0, 0), (1000, 0), (0, 1000), (1000, 1000)])
    assert trend.linearity < 0.60


def test_cluster_requires_three_points_and_links_within_radius():
    groups = cluster_points(
        [(0.0, 0.0), (500.0, 0.0), (1000.0, 0.0), (9000.0, 0.0)],
        link_m=1000,
        max_span_m=4000,
        min_size=3,
    )
    assert groups == [[0, 1, 2]]


def test_cluster_span_is_capped():
    points = [(index * 1000.0, 0.0) for index in range(5)]
    groups = cluster_points(points, link_m=1000, max_span_m=2500, min_size=3)
    assert groups
    for group in groups:
        span = max(points[index][0] for index in group) - min(
            points[index][0] for index in group
        )
        assert span <= 2500


def test_fault_alignment_parallel_and_perpendicular():
    faults = [LineString([(0, 0), (1000, 0)])]
    tree = STRtree(faults)
    parallel, _types = fault_alignment(
        [(0, 0), (1000, 0), (2000, 0)], 90, faults, tree, [{"Fault_type": "x"}], 2000
    )
    perpendicular, _types = fault_alignment(
        [(0, 0), (1000, 0), (2000, 0)], 0, faults, tree, [{"Fault_type": "x"}], 2000
    )
    assert parallel == 1.0
    assert perpendicular == 0.0


def test_fault_alignment_without_a_trend_is_zero():
    faults = [LineString([(0, 0), (1000, 0)])]
    tree = STRtree(faults)
    assert fault_alignment([(0, 0)], None, faults, tree, [], 2000) == (0.0, [])


def test_quarry_on_mine_links_the_same_unit():
    rows, probe_hosts = match_associations(
        [_anchor()],
        [_probe()],
        [_rule("quarry_on_mine")],
        indicator_search_m=2000,
        distance_penalty=0.15,
    )
    assert len(rows) == 1
    assert rows[0]["same_unit"] is True
    assert rows[0]["rule_id"] == "quarry_on_mine"
    assert 0.75 <= rows[0]["confidence"] <= 0.85
    assert probe_hosts["anchor"]["unit_code"] == "U1"


def test_slate_probe_links_gold_by_commodity():
    rows, _hosts = match_associations(
        [_anchor(commodities=frozenset({"AU"}), host_unit="U2")],
        [
            _probe(
                site_type="workings",
                host_unit="U3",
                host_lithology="Slate",
                commodities=frozenset({"SLATE"}),
                east=1000.0,
            )
        ],
        [_rule("slate_probe_gold")],
        indicator_search_m=2000,
        distance_penalty=0.15,
    )
    assert len(rows) == 1
    assert rows[0]["rule_id"] == "slate_probe_gold"


def test_volcanic_probe_links_base_metal():
    rows, _hosts = match_associations(
        [_anchor()],
        [
            _probe(
                exposure_class="mafic_volcanic",
                east=1000.0,
                host_unit="U9",
            )
        ],
        [_rule("volcanic_probe_base_metal")],
        indicator_search_m=2000,
        distance_penalty=0.15,
    )
    assert len(rows) == 1
    assert rows[0]["rule_id"] == "volcanic_probe_base_metal"


def test_volcanic_quartz_rule_uses_a_curated_indicator():
    # Cwmystwyth quartz-sulphide indicator in BNG (EPSG:27700).
    anchor = _anchor(east=280201.0, north=274597.0, commodities=frozenset({"PB"}))
    probe = _probe(
        east=281201.0,
        north=274597.0,
        exposure_class="felsic_volcanic",
        host_unit="U9",
    )
    rows, _hosts = match_associations(
        [anchor],
        [probe],
        [_rule("volcanic_probe_quartz_base_metal")],
        indicator_search_m=2000,
        distance_penalty=0.15,
    )
    assert len(rows) == 1
    assert "pind:cwmystwyth-quartz" in rows[0]["indicator_ids"]


def test_inferred_commodities_do_not_create_anchors():
    sites = pl.DataFrame(
        [
            {
                "site_id": "x",
                "site_type": "mine_underground",
                "easting": 0.0,
                "northing": 0.0,
                "lon": -3.8,
                "lat": 52.4,
            }
        ]
    )
    assert _anchors(sites, {}, {}, {}, {}) == []


def test_association_confidence_never_exceeds_the_cap():
    rows, _hosts = match_associations(
        [_anchor()],
        [_probe(east=0.0, north=0.0)],
        [_rule("quarry_on_mine")],
        indicator_search_m=2000,
        distance_penalty=0.15,
    )
    assert rows
    assert all(row["confidence"] <= 0.85 for row in rows)
    assert all(math.isfinite(row["confidence"]) for row in rows)
