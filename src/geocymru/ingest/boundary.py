# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Wales country boundary (ONS, Open Government Licence).

Used to clip geology that otherwise extends into England and to reject sites
outside Wales.
"""

from __future__ import annotations

from functools import lru_cache
from urllib.parse import urlencode

import orjson
from shapely import make_valid
from shapely.geometry import shape
from shapely.ops import unary_union

from geocymru.ingest.cache import fetch
from geocymru.settings import RAW_DIR

BASE = (
    "https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/"
    "Countries_December_2024_Boundaries_UK_BGC/FeatureServer/0"
)


def wales_url() -> str:
    params = {
        "where": "CTRY24NM='Wales'",
        "outFields": "CTRY24CD,CTRY24NM",
        "returnGeometry": "true",
        "outSR": "4326",
        "f": "geojson",
    }
    return f"{BASE}/query?{urlencode(params)}"


def fetch_wales(*, force: bool = False):
    dest = RAW_DIR / "ons" / "wales.geojson"
    return fetch(
        wales_url(),
        dest,
        ttl_hours=8760,
        force=force,
        expected_marker='"type":"FeatureCollection"',
        min_interval=1.0,
    )


@lru_cache(maxsize=1)
def wales_shape():
    payload = orjson.loads(fetch_wales().read_bytes())
    geometries = [make_valid(shape(feature["geometry"])) for feature in payload["features"]]
    return make_valid(unary_union(geometries))
