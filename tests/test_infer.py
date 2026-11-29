# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

import polars as pl

from geocymru.infer.build import _apply_probe_hosts, _observed_display, _refresh_joins
from geocymru.infer.heritage import (
    _commodities,
    _confidence,
    _feature_types,
    _period_precision,
)
from geocymru.infer.neighbours import NeighbourIndex
from geocymru.infer.rules import access_type, depth_class
from geocymru.infer.surface import landform, surface_expression
from geocymru.normalize.vocabulary import parse_products


def test_heritage_evidence_weighting_and_period_precision():
    assert _confidence(25, "Earthwork") > _confidence(25, "Documents")
    assert _confidence(25, "Documents") > _confidence(25, "Cropmark")
    assert _period_precision("Post Medieval") == "period"
    assert _period_precision("19th Century") == "century"
    assert _period_precision("Post Medieval; 19th Century") == "broad"
    assert _period_precision("") == "unknown"


def test_observed_display_does_not_repeat_stated_codes():
    observed = {"a": {"PB", "ZN"}, "b": {"AG"}, "c": {"CU"}}
    stated = {"a": {"PB"}, "b": set(), "c": {"CU", "AG"}}

    assert _observed_display(observed, stated) == {
        "a": {"ZN"},
        "b": {"AG"},
        "c": set(),
    }


def test_refresh_joins_includes_heritage(monkeypatch):
    calls = []
    sites = pl.DataFrame({"site_id": ["wls:test"]})
    monkeypatch.setattr(
        "geocymru.infer.build.build_site_geology",
        lambda value: calls.append(("geology", value)),
    )
    monkeypatch.setattr(
        "geocymru.infer.build.build_districts",
        lambda value: calls.append(("districts", value)),
    )
    monkeypatch.setattr(
        "geocymru.infer.build.build_quarry_exposure",
        lambda: calls.append(("quarry", None)),
    )
    monkeypatch.setattr(
        "geocymru.infer.build.build_heritage",
        lambda value: calls.append(("heritage", value)),
    )

    _refresh_joins(sites)

    assert [name for name, _ in calls] == ["geology", "districts", "quarry", "heritage"]
    assert calls[0][1] is sites and calls[1][1] is sites and calls[3][1] is sites


def _index(candidates):
    sites = []
    commodities = {}
    geology = {}
    districts = {}
    for site_id, east, north, site_type, district, period, codes in candidates:
        sites.append(
            {"site_id": site_id, "easting": east, "northing": north, "site_type": site_type}
        )
        commodities[site_id] = set(codes)
        geology[site_id] = {"period": period, "lithology": ""}
        districts[site_id] = {"district_id": district}
    return NeighbourIndex(sites, commodities, geology, districts)


def _target(site_type="workings", district="central_wales"):
    return {
        "site_id": "target",
        "easting": 0,
        "northing": 0,
        "site_type": site_type,
        "district_id": district,
    }


def test_neighbour_support_requires_three_candidates():
    index = _index(
        [
            ("a", 100, 0, "mine_underground", "central_wales", "Silurian", ["PB"]),
            ("b", 200, 0, "mine_underground", "central_wales", "Silurian", ["PB"]),
        ]
    )
    assert index.support(_target(), "workings", "central_wales", {"period": "Silurian"}, None) == []


def test_neighbour_support_primary_and_confidence():
    index = _index(
        [
            ("a", 100, 0, "mine_underground", "central_wales", "Silurian", ["PB"]),
            ("b", 200, 0, "mine_underground", "central_wales", "Silurian", ["PB"]),
            ("c", 300, 0, "mine_underground", "central_wales", "Silurian", ["PB"]),
            ("d", 250, 0, "mine_underground", "central_wales", "Silurian", ["ZN"]),
        ]
    )
    support = index.support(
        _target(),
        "workings",
        "central_wales",
        {"period": "Silurian"},
        "central_wales_quartz_sulphide",
    )
    assert support
    assert support[0].commodity == "PB"
    assert support[0].role == "primary"
    assert support[0].confidence <= 0.55
    assert "neighbour_2km" in support[0].basis


def test_neighbour_support_rejects_other_domain():
    index = _index(
        [
            ("a", 100, 0, "mine_underground", "central_wales", "Silurian", ["PB"]),
            ("b", 200, 0, "mine_underground", "central_wales", "Silurian", ["PB"]),
            ("c", 300, 0, "mine_underground", "central_wales", "Silurian", ["PB"]),
        ]
    )
    assert (
        index.support(
            _target("quarry"), "quarry", "central_wales", {"period": "Silurian"}, None
        )
        == []
    )


def test_quarry_support_is_restricted():
    index = _index(
        [
            ("a", 100, 0, "quarry", "slate_belt", "Cambrian", ["SLATE"]),
            ("b", 200, 0, "quarry", "slate_belt", "Cambrian", ["SLATE"]),
            ("c", 300, 0, "quarry", "slate_belt", "Cambrian", ["SLATE"]),
        ]
    )
    support = index.support(
        _target("quarry", "slate_belt"),
        "quarry",
        "slate_belt",
        {"period": "Cambrian"},
        "slate_quarry",
    )
    assert [item.commodity for item in support] == ["SLATE"]


def test_coalfield_prefers_coal():
    index = _index(
        [
            ("a", 100, 0, "mine_underground", "south_wales_coalfield", "Carboniferous", ["COAL"]),
            ("b", 200, 0, "mine_underground", "south_wales_coalfield", "Carboniferous", ["COAL"]),
            ("c", 300, 0, "mine_underground", "south_wales_coalfield", "Carboniferous", ["PB"]),
        ]
    )
    support = index.support(
        _target("workings", "south_wales_coalfield"),
        "workings",
        "south_wales_coalfield",
        {"period": "Carboniferous"},
        "south_wales_coal_seam",
    )
    assert support[0].commodity == "COAL"


def test_parse_wikidata_products():
    assert parse_products(["gold ore"]) == ["AU"]
    assert parse_products(["copper ore", "lead ore"]) == ["CU", "PB"]
    assert parse_products(["slate"]) == ["SLATE"]
    assert parse_products(["unobtainium"]) == []


def test_landform_thresholds():
    assert landform(10, 20, "mine_underground", 2) == "ridge"
    assert landform(3, 20, "mine_underground", 2) == "spur"
    assert landform(0, 1, "mine_underground", 2) == "plateau"
    assert landform(0, 20, "mine_underground", 2) == "hillslope"
    assert landform(-7, 20, "mine_underground", 2) == "valley_floor"
    assert landform(-3, 20, "quarry", 10) == "pit"


def test_access_rules():
    site = {"site_type": "mine_underground", "canonical_name": "Nant y Garw Adit"}
    assert access_type(site, {"adit"}, "central_wales", "valley_floor", 20, {"PB"})[0] == (
        "adit_drainage"
    )
    quarry = {"site_type": "quarry", "canonical_name": "Penrhyn Quarry"}
    assert access_type(quarry, set(), "slate_belt", "plateau", 2, {"SLATE"})[0] == "quarry_bench"
    coal = {"site_type": "mine_underground", "canonical_name": "Tower Colliery"}
    assert access_type(
        coal, set(), "south_wales_coalfield", "spur", 8, {"COAL"}
    )[0] == "shaft_or_drift"


def test_depth_classes():
    assert depth_class("quarry_bench", "slate_belt", {"SLATE"})[0] == "surface_0_30m"
    assert depth_class("adit_drainage", "central_wales", {"PB"})[0] == "shallow_0_100m"
    assert (
        depth_class("shaft", "south_wales_coalfield", {"COAL"})[0] == "deep_100_500m"
    )
    assert depth_class("shaft", "central_wales", {"PB"})[0] == "moderate_30_300m"


def test_surface_expression():
    assert (
        surface_expression("adit_drainage", "valley_floor", {"adit"}, "mine_underground")[0]
        == "valley_side_adit"
    )
    assert (
        surface_expression("shaft", "ridge", {"shaft"}, "mine_underground")[0]
        == "ridge_shaft_field"
    )
    assert (
        surface_expression("quarry_bench", "plateau", set(), "quarry")[0]
        == "quarry_terrace"
    )


def test_heritage_mapping():
    assert "shaft" in _feature_types("MINE SHAFT")
    assert "adit" in _feature_types("ADIT; LEVEL")
    assert "spoil" in _feature_types("SPOIL HEAP")
    assert _commodities("LEAD MINE") == ["PB"]
    assert _commodities("COAL MINE") == ["COAL"]
    assert _commodities("SLATE QUARRY") == ["SLATE"]


def test_trend_weight_boosts_aligned_candidates():
    sites = [
        {"site_id": "east", "easting": 100.0, "northing": 0.0,
         "site_type": "mine_underground"},
        {"site_id": "north", "easting": 0.0, "northing": 100.0,
         "site_type": "mine_underground"},
    ]
    commodities = {"east": {"PB"}, "north": {"ZN"}}
    geology = {
        "east": {"period": "Silurian", "lithology": ""},
        "north": {"period": "Silurian", "lithology": ""},
    }
    districts = {
        "east": {"district_id": "central_wales"},
        "north": {"district_id": "central_wales"},
    }
    index = NeighbourIndex(
        sites,
        commodities,
        geology,
        districts,
        trends_by_site={
            "target": {
                "cluster_id": "cl:test",
                "strike_deg": 90.0,
                "confidence": 1.0,
            }
        },
    )
    near = index._near(_target(), "workings", "central_wales", 2000)
    bonuses = {
        candidate.site_type + str(candidate.easting): bonus
        for _, candidate, _, bonus in near
    }
    assert bonuses["mine_underground100.0"] == 1.25
    assert bonuses["mine_underground0.0"] == 1.0


def test_no_trend_keeps_neighbour_weights_flat():
    index = _index(
        [
            ("a", 100, 0, "mine_underground", "central_wales", "Silurian", ["PB"]),
            ("b", 0, 100, "mine_underground", "central_wales", "Silurian", ["ZN"]),
        ]
    )
    near = index._near(_target(), "workings", "central_wales", 2000)
    assert all(bonus == 1.0 for _, _, _, bonus in near)


def test_probe_host_fallback_only_weak_or_missing():
    probe = {
        "association_id": "assoc:quarry_same_host:a:p",
        "unit_code": "U1",
        "unit_name": "Unit one",
        "period": "Silurian",
        "lithology": "Mudstone",
        "confidence": 0.9,
    }
    hosts = {}
    assert _apply_probe_hosts(hosts, {"a": probe}) == 1
    assert hosts["a"]["method"] == "quarry_probe"
    assert hosts["a"]["confidence"] == 0.8
    assert hosts["a"]["basis"].endswith("assoc:quarry_same_host:a:p")

    strong = {"a": {"confidence": 0.9, "basis": "spatial:bgs625k:bedrock"}}
    assert _apply_probe_hosts(strong, {"a": probe}) == 0
    assert strong["a"]["basis"] == "spatial:bgs625k:bedrock"

    weak = {"a": {"confidence": 0.6, "basis": "spatial:bgs625k:bedrock"}}
    assert _apply_probe_hosts(weak, {"a": probe}) == 1
    assert weak["a"]["method"] == "quarry_probe"
