# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

from shapely.geometry import LineString

from geocymru.normalize.ohm_railways import (
    _licence_allowed,
    _row,
    _status,
)


def test_licence_filter_accepts_cc0_and_rejects_nls() -> None:
    assert _licence_allowed({})
    assert _licence_allowed({"license": "CC0-1.0"})
    assert _licence_allowed({"licence": "public domain"})
    assert not _licence_allowed(
        {
            "license": (
                "CC-BY (NLS): Reproduced with the permission of the "
                "National Library of Scotland"
            )
        }
    )
    assert not _licence_allowed({"license": "CC-BY-SA-4.0"})


def test_ohm_status_and_class() -> None:
    assert _status({"railway": "narrow_gauge", "usage": "heritage"}) == (
        "heritage",
        True,
    )
    assert _status({"railway": "rail", "end_date": "1963"}) == ("disused", False)
    assert _status({"railway": "rail"}) == ("current", False)


def test_ohm_row_keeps_dates_era_and_cc0() -> None:
    element = {
        "id": 123,
        "tags": {
            "railway": "rail",
            "name": "Taff Vale Railway",
            "start_date": "1840",
            "end_date": "1963",
            "gauge": "1435",
            "usage": "main",
        },
    }
    geometry = LineString([(-3.9, 52.4), (-3.8, 52.4)])
    row = _row(element, geometry)
    assert row["source_record_id"] == "ohm:way:123"
    assert row["licence"] == "CC0-1.0"
    assert row["era"] == "pre-1850"
    assert row["start_year"] == 1840
    assert row["end_year"] == 1963
    assert row["gauge_class"] == "standard"
