# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

from geocymru.normalize.railways import (
    classify_gauge,
    classify_railway_class,
    classify_status,
    era_for,
    gauge_label,
    is_excluded_service,
    parse_gauge,
    parse_year,
    render_class,
    service_recovered,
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
    assert not is_excluded_service({"service": "siding", "railway": "abandoned"})
    assert not is_excluded_service({"service": "yard", "usage": "industrial"})
    assert is_excluded_service({"service": "crossover", "railway": "abandoned"})
    assert is_excluded_service({"service": "siding", "railway": "rail", "usage": "main"})


def test_service_recovery_and_classes() -> None:
    assert service_recovered({"service": "spur", "railway": "abandoned"})
    assert not service_recovered({"service": "spur", "railway": "rail"})
    assert (
        classify_railway_class(
            {"railway": "narrow_gauge", "usage": "tourism"}, "heritage", "current"
        )
        == "preserved"
    )
    assert (
        classify_railway_class({"railway": "abandoned", "name": "Rhos Colliery"},
                               "abandoned", "historic")
        == "industrial"
    )
    assert (
        classify_railway_class(
            {"railway": "disused", "abandoned:railway": "narrow_gauge"},
            "disused",
            "historic",
        )
        == "mainline"
    )
    assert render_class("industrial", "narrow") == "narrow"
    assert render_class("industrial", "standard") == "industrial"


def test_dates_and_eras() -> None:
    assert parse_year("1836-04-20") == 1836
    assert parse_year("c. 1850") == 1850
    assert parse_year("unknown") is None
    assert era_for(1836, 1948) == ("pre-1850", "Before 1850", "start+end")
    assert era_for(None, 1960) == ("post-1950", "1950 onwards", "end")
    assert era_for(None, None) == ("unknown", "Unknown date", "none")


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
