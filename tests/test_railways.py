# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

from geocymru.normalize.railways import (
    classify_gauge,
    classify_status,
    gauge_label,
    is_excluded_service,
    parse_gauge,
)


def test_parse_gauge_numeric() -> None:
    assert parse_gauge("597") == (597, [597])
    assert parse_gauge("1,435 mm") == (1435, [1435])


def test_parse_gauge_feet_inches() -> None:
    assert parse_gauge("4'8.5\"") == (1435, [1435])
    assert parse_gauge("2ft 3in") == (686, [686])


def test_parse_gauge_multivalued() -> None:
    assert parse_gauge("597;603") == (597, [597, 603])
    assert parse_gauge("311|381") == (311, [311, 381])


def test_parse_gauge_missing() -> None:
    assert parse_gauge(None) == (None, [])
    assert parse_gauge("") == (None, [])
    assert parse_gauge("unknown") == (None, [])


def test_classify_gauge_falls_back_to_narrow_type() -> None:
    assert classify_gauge("narrow_gauge", []) == "narrow"
    assert classify_gauge("rail", []) == "unknown"


def test_classify_gauge_mixed() -> None:
    assert classify_gauge("rail", [1435, 762]) == "mixed"


def test_gauge_label() -> None:
    assert gauge_label("rail", [1435], "standard") == "1,435 mm (standard gauge)"
    assert gauge_label("narrow_gauge", [], "narrow") == (
        "Narrow gauge (gauge not recorded)"
    )
    assert gauge_label("rail", [], "unknown") == "Gauge not recorded"


def test_is_excluded_service() -> None:
    assert is_excluded_service({"service": "siding"})
    assert is_excluded_service({"service": "yard;spur"})
    assert not is_excluded_service({"service": "freight"})


def test_status_heritage_and_current() -> None:
    assert classify_status({"railway": "narrow_gauge", "usage": "tourism"}, "current") == (
        "heritage",
        True,
        "current",
    )
    assert classify_status({"railway": "rail"}, "current") == (
        "current",
        False,
        "current",
    )


def test_current_line_with_historic_type_is_not_duplicated() -> None:
    status, heritage, layer = classify_status(
        {
            "railway": "narrow_gauge",
            "historic:railway": "narrow_gauge",
            "railway:preserved": "yes",
        },
        "historic",
    )
    assert (status, heritage, layer) == ("heritage", True, "current")


def test_closed_lifecycle_wins_over_current_type() -> None:
    assert classify_status({"railway": "rail", "disused": "yes"}, "current") == (
        "disused",
        False,
        "historic",
    )
    assert classify_status({"railway": "abandoned"}, "historic") == (
        "abandoned",
        False,
        "historic",
    )
