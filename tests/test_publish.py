# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

from geocymru.publish.publish import _search_index_row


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
    result = _search_index_row(row, ["PB"])
    assert result["i"] == "wls:test"
    assert result["n"] == "Test mine"
    assert result["c"] == ["PB"]
    assert result["county"] == "Ceredigion"
    assert result["geology"] == "Silurian mudstone"
    assert result["geology_code"] == "SIL"
    assert result["last_year"] == 1900
    assert result["confidence"] == 0.93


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
    result = _search_index_row(row, [])
    assert result["a"] == []
    assert result["county"] == ""
    assert result["geology"] == ""
    assert result["geology_code"] == ""
    assert result["last_year"] is None
    assert result["confidence"] is None
