# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

from geocymru.infer.heritage import _commodities, _feature_types
from geocymru.infer.neighbours import NeighbourIndex
from geocymru.infer.rules import access_type, depth_class
from geocymru.infer.surface import landform, surface_expression
from geocymru.normalize.vocabulary import parse_products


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
