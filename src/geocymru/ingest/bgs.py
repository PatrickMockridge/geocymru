# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""BGS 1:625,000 geology from the public ArcGIS feature service.

The service returns clean WGS84 GeoJSON with BGS lithostratigraphy, age,
lithology and environment attributes. It is the open (OGL) geology layer; the
1:50,000 product is premium and is not used.
"""

from __future__ import annotations

from urllib.parse import urlencode

from geocymru.ingest.cache import fetch
from geocymru.settings import RAW_DIR, WALES_BBOX

BASE = (
    "https://services3.arcgis.com/7bJVHfju2RXdGZa4/arcgis/rest/services/"
    "BGS_625k_geology/FeatureServer"
)

LAYERS = {"faults": 0, "bedrock": 1, "superficial": 2}


def layer_url(layer_id: int) -> str:
    min_lon, min_lat, max_lon, max_lat = WALES_BBOX
    params = {
        "where": "1=1",
        "geometry": f"{min_lon},{min_lat},{max_lon},{max_lat}",
        "geometryType": "esriGeometryEnvelope",
        "inSR": "4326",
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": "*",
        "returnGeometry": "true",
        "outSR": "4326",
        "f": "geojson",
        "resultRecordCount": "2000",
    }
    return f"{BASE}/{layer_id}/query?{urlencode(params)}"


def fetch_layer(name: str, *, force: bool = False):
    if name not in LAYERS:
        raise KeyError(f"unknown BGS layer {name!r}")
    dest = RAW_DIR / "bgs" / f"{name}.geojson"
    return fetch(
        layer_url(LAYERS[name]),
        dest,
        ttl_hours=720,
        force=force,
        expected_marker='"type":"FeatureCollection"',
        min_interval=1.0,
    )
