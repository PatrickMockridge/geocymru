# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

from geocymru.publish.publish import _search_index_row, _site_inference_json


def test_search_index_row_keeps_rich_site_fields():
    row = {
        "site_id": "wls:test",
        "canonical_name": "Test mine",
        "aliases": ["Old name"],
        "site_type": "mine_underground",
        "region": "Central Wales",
        "first_year": 1800,
        "last_year": 1900,
        "lat": 52.4,
        "lon": -3.8,
        "n_sources": 2,
        "status": "disused",
        "county": "Ceredigion",
        "geology_raw": "Silurian mudstone",
        "geology_code": "SIL",
        "confidence": 0.93,
    }
    result = _search_index_row(
        row,
        {"all": ["PB", "AG"], "stated": ["PB"], "observed": ["AG"], "inferred": []},
        ["minescan"],
    )
    assert result["i"] == "wls:test"
    assert result["n"] == "Test mine"
    assert result["c"] == ["PB", "AG"]
    assert result["cs"] == ["PB"]
    assert result["co"] == ["AG"]
    assert result["ci"] == []
    assert result["source_ids"] == ["minescan"]
    assert result["county"] == "Ceredigion"
    assert result["geology"] == "Silurian mudstone"
    assert result["geology_code"] == "SIL"
    assert result["last_year"] == 1900
    assert result["confidence"] == 0.93


def test_site_inference_exposes_structure_and_surface_confidence():
    payload = _site_inference_json()
    sample = next((value for value in payload.values() if value.get("structure")), None)
    if sample is None:
        return
    structure = sample["structure"]
    assert "cluster_confidence" in structure
    assert "trend_confidence" in structure
    assert "n_anchors" in structure
    assert "length_km" in structure
    assert "width_km" in structure
    assert "valley_share" in structure
    assert "surface_confidence" in sample


def test_site_inference_exposes_host_and_terrain_context():
    payload = _site_inference_json()
    sample = next(iter(payload.values()), None)
    if sample is None:
        return
    for field in (
        "host_process",
        "host_environment",
        "aspect_class",
        "tpi_500m",
        "relative_elev_1km",
    ):
        assert field in sample


def test_search_index_row_defaults_missing_rich_fields():
    row = {
        "site_id": "wls:test",
        "canonical_name": "Test mine",
        "aliases": None,
        "site_type": "workings",
        "region": "",
        "first_year": None,
        "last_year": None,
        "lat": None,
        "lon": None,
        "n_sources": 1,
        "status": "unknown",
    }
    result = _search_index_row(
        row, {"all": [], "stated": [], "observed": [], "inferred": []}, []
    )
    assert result["a"] == []
    assert result["county"] == ""
    assert result["geology"] == ""
    assert result["geology_code"] == ""
    assert result["last_year"] is None
    assert result["confidence"] is None
