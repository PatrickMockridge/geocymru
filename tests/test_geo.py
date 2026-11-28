# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

import pytest

from geocymru.geo import parse_wkt_point, to_bng, to_lonlat


def test_bng_round_trip():
    lon, lat = -3.75, 52.98
    easting, northing = to_bng(lon, lat)
    lon2, lat2 = to_lonlat(easting, northing)
    assert lon2 == pytest.approx(lon, abs=1e-6)
    assert lat2 == pytest.approx(lat, abs=1e-6)


def test_parse_wkt_point():
    assert parse_wkt_point("Point(-3.75 52.98)") == (-3.75, 52.98)
    assert parse_wkt_point("") is None
    assert parse_wkt_point("Point(bad)") is None
